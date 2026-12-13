#!/usr/bin/env python3
"""Build a Workbench-compatible review queue from a full-signal audit CSV.

The full-signal audit stores dataset-native identifiers (``record_uid``) and
absolute source paths. The Workbench addresses records through adapter-specific
IDs such as ``g1/A0718`` or ``files/p1002/p10021927/s40001297/40001297``.

This script maps audit rows onto the dataset links used by the viewer and writes
a queue with explicit ``db`` and ``record`` columns. It also chooses a review
lead from the flagged lead lists when one is available.

Typical use::

    conda run -n medresearch python experiments/33_build_review_queue.py \
        --input results/tables/full_signal_audit/manual_review_queue.csv \
        --out results/tables/full_signal_audit/workbench_review_queue.csv

    conda run -n medresearch python experiments/33_build_review_queue.py \
        --input results/tables/full_signal_audit/manual_review_priority.csv \
        --out results/tables/full_signal_audit/workbench_review_priority.csv

Row-level output is local-only. Do not commit generated queue files that contain
ISP or MIMIC identifiers.
"""

from __future__ import annotations

import argparse
import csv
import os
from pathlib import Path

import numpy as np
import wfdb

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_LINKS = PROJECT_ROOT / "datasets" / "ecg-workbench-links"

# Flags that make a record part of the high-confidence priority subset. This
# matches the definition used for manual_review_priority.csv.
PRIORITY_FLAGS = {
    "load_error",
    "nonfinite",
    "digital_rail",
    "all_zero",
    "flatline",
    "lead_count_mismatch",
    "unit_mismatch",
    "calibration_mismatch",
    "manifest_qc",
    "cache_all_zero",
}

DEFAULT_12 = [
    "I", "II", "III", "aVR", "aVL", "aVF",
    "V1", "V2", "V3", "V4", "V5", "V6",
]
LOWER_12 = [lead.lower() for lead in DEFAULT_12]
UPPER_12 = [lead.upper() for lead in DEFAULT_12]

LEAD_NAMES = {
    # MIMIC uses the WFDB header order: aVF precedes aVL.
    "mimic": ["I", "II", "III", "aVR", "aVF", "aVL",
              "V1", "V2", "V3", "V4", "V5", "V6"],
    "ikem": ["V1", "V2", "V3", "V4", "V5", "V6", "II", "I"],
    "incart": UPPER_12,
    "ptbxl_local": UPPER_12,
    "ludb": LOWER_12,
    "isp": LOWER_12,
    "ptb_local": [lead.lower() for lead in DEFAULT_12] + ["vx", "vy", "vz"],
    # MIT-BIH lead order varies per record and is resolved in the viewer.
    "mitdb": [],
}

LONG_DBS = {"ptb_local", "incart", "mitdb", "brugada", "ludb"}
DIGITAL_LIMITS = {
    "16": (-32768, 32767),
    "24": (-8388608, 8388607),
    "32": (-2147483648, 2147483647),
    # 8-bit ISP uses a symmetric +/-127 code range; -128 never occurs.
    # Treat -127 as the negative rail so sustained negative plateaus are
    # caught (a true -128 sample would also satisfy <= -127).
    "80": (-127, 127),
    "212": (-2048, 2047),
    "310": (-1024, 1023),
}
RAIL_MIN_RUN = 5

QUEUE_FIELDS = [
    "db",
    "record",
    "lead",
    "lead_index",
    "review_segment",
    "window_start_s",
    "raw_duration_s",
    "audit_window",
    "lead_default",
    "units",
    "rail_run_max",
    "rail_position_s",
    "rail_rule",
    "flagged_leads",
    "flagged_lead_indices",
    "flatline_leads",
    "flatline_lead_indices",
    "all_zero",
    "n_leads",
    "dataset",
    "record_uid",
    "flags",
    "priority",
    "max_p2p",
    "max_abs",
    "rail_samples",
    "nonfinite_samples",
    "source_path",
]


def _split(value: str | None) -> list[str]:
    return [item for item in (value or "").split("|") if item]


def _truthy(value: str | None) -> bool:
    return (value or "").strip().lower() in {"1", "true", "yes", "y"}


def _load_db_roots(links_dir: Path) -> list[tuple[str, Path]]:
    roots: list[tuple[str, Path]] = []
    for entry in sorted(links_dir.iterdir()):
        if entry.is_dir():
            roots.append((entry.name, Path(os.path.realpath(entry))))
    # Longest roots first so nested dataset names cannot shadow one another.
    roots.sort(key=lambda item: len(str(item[1])), reverse=True)
    return roots


def _audit_path(raw: str, source_root: Path) -> Path:
    path = Path(raw)
    if not path.is_absolute():
        path = source_root / path
    return Path(os.path.realpath(path))


def _strip_signal_suffix(record: str) -> str:
    for suffix in (".mat", ".dat", ".hea", ".atr"):
        if record.endswith(suffix):
            return record[: -len(suffix)]
    return record


def _map_by_path(source_path: str, source_root: Path,
                 roots: list[tuple[str, Path]]) -> tuple[str, str] | None:
    path = _audit_path(source_path, source_root)
    for db, root in roots:
        try:
            relative = path.relative_to(root)
        except ValueError:
            continue
        return db, _strip_signal_suffix(relative.as_posix())
    return None


def _map_cohort_uid(record_uid: str) -> tuple[str, str] | None:
    if record_uid.startswith("challenge:"):
        remainder = record_uid[len("challenge:"):]
        parts = remainder.split("/", 1)
        if len(parts) == 2:
            return parts[0], parts[1]
    for prefix, db in (
        ("chapman:", "chapman"),
        ("ptbxl:", "ptbxl_local"),
        ("incart:", "incart"),
    ):
        if record_uid.startswith(prefix):
            identifier = record_uid[len(prefix):]
            if db == "incart":
                return db, f"files/{identifier}"
            return db, identifier
    if record_uid.startswith("ptb:"):
        return "ptb_local", record_uid[len("ptb:"):]
    return None


def _resolve_record(row: dict[str, str], source_root: Path,
                    roots: list[tuple[str, Path]]) -> tuple[str, str] | None:
    dataset = (row.get("dataset") or "").strip()
    record_uid = (row.get("record_uid") or "").strip()

    if dataset == "ikem":
        record = (row.get("source_record_id") or "").strip()
        return ("ikem", record) if record else None

    mapped = _map_by_path(row.get("source_path") or "", source_root, roots)
    if mapped:
        return mapped

    if dataset == "cohort":
        fallback = _map_cohort_uid(record_uid)
        if fallback:
            return fallback

    # Last resort: a direct dataset name plus its source record id.
    record = (row.get("source_record_id") or "").strip()
    if dataset and record:
        return dataset, record
    return None


def _lead_index(row: dict[str, str]) -> int | None:
    for column in ("rail_leads", "nonfinite_leads", "flatline_leads"):
        values = _split(row.get(column))
        if values:
            try:
                return int(values[0])
            except ValueError:
                continue
    return None


def _lead_name(db: str, index: int | None) -> str:
    if index is None:
        return ""
    names = LEAD_NAMES.get(db, DEFAULT_12)
    if 0 <= index < len(names):
        return names[index]
    return ""


def _default_review_lead(db: str) -> tuple[int, str]:
    """Pick a stable lead for rows whose audit flag is record-level."""
    if db == "ikem":
        return 6, "II"
    if db == "mitdb":
        return 0, ""
    names = LEAD_NAMES.get(db, DEFAULT_12)
    if len(names) > 1:
        return 1, names[1]
    if names:
        return 0, names[0]
    return 0, ""


def _lead_indices(row: dict[str, str]) -> list[int]:
    """Union of all flagged lead indices, sorted by signal position."""
    indices: set[int] = set()
    for column in ("rail_leads", "nonfinite_leads", "flatline_leads"):
        for value in _split(row.get(column)):
            try:
                indices.add(int(value))
            except ValueError:
                continue
    return sorted(indices)


def _lead_names(db: str, indices: list[int]) -> list[str]:
    names = LEAD_NAMES.get(db, DEFAULT_12)
    if not names:
        return []
    return [
        names[index] if 0 <= index < len(names) else ""
        for index in indices
    ]


def _source_flatline_indices(root: Path | None, record: str) -> list[int]:
    """Detect exact flatline leads in the raw source centre window.

    The cohort cache resamples long records before the audit.  A nonzero
    constant lead (for example a rail/sentinel) can acquire artificial
    variation from resampling edge effects.  Re-checking the source catches
    those leads without rebuilding the frozen cache.
    """
    if root is None:
        return []
    try:
        sig, fields = wfdb.rdsamp(str(root / record))
        names = [str(name).strip().upper() for name in fields["sig_name"]]
        indices = []
        for lead in DEFAULT_12:
            if lead.upper() not in names:
                return []
            indices.append(names.index(lead.upper()))
        arr = np.asarray(sig, dtype=float)[:, indices]
        fs = float(fields["fs"])
        native = int(round(10.0 * fs))
        start = max(0, (arr.shape[0] - native) // 2)
        window = arr[start:start + native]
        return [
            index for index in range(len(DEFAULT_12))
            if np.ptp(window[:, index]) <= 1e-12
        ]
    except Exception:
        return []


def _runs(mask: np.ndarray) -> list[tuple[int, int]]:
    values = np.concatenate([[False], np.asarray(mask, dtype=bool), [False]])
    changes = np.diff(values.astype(int))
    starts = np.where(changes == 1)[0]
    ends = np.where(changes == -1)[0]
    return [(int(start), int(end - start)) for start, end in zip(starts, ends)]


def _max_run(mask: np.ndarray) -> int:
    runs = _runs(mask)
    return max((length for _, length in runs), default=0)


_IKEM_INDEX: dict[str, dict[int, tuple[Path, int, int]]] = {}


def _ikem_index(root: Path) -> dict[int, tuple[Path, int, int]]:
    """Map exam id -> (HDF5 path, row position, real length)."""
    key = str(root)
    cached = _IKEM_INDEX.get(key)
    if cached is not None:
        return cached
    index: dict[int, tuple[Path, int, int]] = {}
    parts = sorted(root.glob("exams_part_*.hdf5"))
    if parts:
        import h5py

        for path in parts:
            with h5py.File(path, "r") as handle:
                ids = np.asarray(handle["exam_id"][:], dtype=np.int64)
                lengths = np.asarray(handle["real_lengths"][:], dtype=np.int32)
            for pos, exam in enumerate(ids):
                index[int(exam)] = (path, pos, int(lengths[pos]))
    _IKEM_INDEX[key] = index
    return index


def _source_digital(
    root: Path,
    record: str,
    db: str,
) -> tuple[np.ndarray, list[str]] | None:
    """Return raw ADC codes and per-lead formats for one source record."""
    if db == "ikem":
        try:
            exam = int(record)
        except ValueError:
            return None
        entry = _ikem_index(root).get(exam)
        if entry is None:
            return None
        import h5py

        path, pos, length = entry
        with h5py.File(path, "r") as handle:
            raw = np.asarray(handle["tracings"][pos], dtype=np.int16)
        if 0 < length <= raw.shape[0]:
            raw = raw[:length]
        return raw.astype(np.int64), ["16"] * raw.shape[1]
    try:
        record_obj = wfdb.rdrecord(str(root / record), physical=False)
        digital = np.asarray(record_obj.d_signal, dtype=np.int64)
        formats = [str(item) for item in record_obj.fmt]
    except Exception:
        return None
    return digital, formats


def _source_rail_info(
    root: Path | None,
    record: str,
    db: str = "",
) -> list[tuple[int, int, int, int]] | None:
    """Return per-lead (index, max_run, first_sample, total_run) at the limit."""
    if root is None:
        return None
    source = _source_digital(root, record, db)
    if source is None:
        return None
    digital, formats = source
    leads: list[tuple[int, int, int, int]] = []
    for index in range(digital.shape[1]):
        fmt = formats[index] if index < len(formats) else formats[0]
        limits = DIGITAL_LIMITS.get(fmt)
        if limits is None:
            continue
        low, high = limits
        mask = (digital[:, index] <= low) | (digital[:, index] >= high)
        runs = [item for item in _runs(mask) if item[1] >= RAIL_MIN_RUN]
        if runs:
            leads.append((
                index,
                max(length for _, length in runs),
                min(start for start, _ in runs),
                sum(length for _, length in runs),
            ))
    return leads


def centre_window(sig_len: int, fs: float) -> tuple[int, str]:
    """Return (segment_index, exact window_start_s) for a centre-cropped cache."""
    segment_samples = int(round(10.0 * fs))
    if segment_samples <= 0:
        return 0, "0"
    start = max(0, (sig_len - segment_samples) // 2)
    return start // segment_samples, f"{start / fs:g}"


def _review_info(
    db: str,
    root: Path | None,
    record: str,
    dataset: str,
    flags: str,
    lead_index: int | None,
) -> tuple[int | None, str, str, str, str]:
    """Return (lead_index, segment, window_start_s, raw_duration_s, audit_window)."""
    if root is None:
        return lead_index, "0", "0", "", "full record"
    if db not in LONG_DBS and dataset != "cohort":
        return lead_index, "0", "0", "", "full record"

    try:
        header = wfdb.rdheader(str(root / record))
        sig_len = int(header.sig_len)
        fs = float(header.fs)
    except Exception:
        return lead_index, "0", "0", "", "full record"
    if sig_len <= 0 or fs <= 0:
        return lead_index, "0", "0", "", "full record"

    duration = sig_len / fs
    segment_samples = int(round(10.0 * fs))
    if segment_samples <= 0:
        return lead_index, "0", "0", f"{duration:.3f}", "full record"

    if dataset == "cohort":
        # The frozen cohort audit reads the cache, which centre-crops long
        # records to a 10 s window.
        segment, window_start_s = centre_window(sig_len, fs)
        label = "centre 10 s" if duration > 10.5 else "full record"
        return lead_index, str(segment), window_start_s, f"{duration:.3f}", label

    if duration <= 10.5:
        return lead_index, "0", "0", f"{duration:.3f}", "full record"

    flag_set = set(_split(flags))
    anomaly_flags = {
        "digital_rail", "nonfinite", "extreme_amplitude",
        "outlier_max_p2p", "outlier_max_abs",
    }
    if not (flag_set & anomaly_flags):
        return lead_index, "0", "0", f"{duration:.3f}", "full record"

    try:
        sig, fields = wfdb.rdsamp(str(root / record))
        values = np.asarray(sig, dtype=float)
        raw_fs = float(fields.get("fs") or fs)
        segment_samples = int(round(10.0 * raw_fs))
        index = int(lead_index) if lead_index is not None else None

        if "extreme_amplitude" in flag_set or "outlier_max_p2p" in flag_set:
            n_segments = (values.shape[0] + segment_samples - 1) // segment_samples
            if index is None:
                # The audit's extreme-amplitude flag is record-wide.  Start
                # from the lead with the largest full-record peak-to-peak.
                best_full = -1.0
                best_index = 0
                for lead in range(values.shape[1]):
                    column = values[:, lead]
                    column = column[np.isfinite(column)]
                    if column.size == 0:
                        continue
                    value = float(np.ptp(column))
                    if value > best_full:
                        best_full = value
                        best_index = lead
                index = best_index
            best_p2p = -1.0
            best_segment = 0
            for candidate in range(n_segments):
                window = values[
                    candidate * segment_samples:(candidate + 1) * segment_samples,
                    index,
                ]
                window = window[np.isfinite(window)]
                if window.size == 0:
                    continue
                value = float(np.ptp(window))
                if value > best_p2p:
                    best_p2p = value
                    best_segment = candidate
            segment = best_segment
        elif "nonfinite" in flag_set:
            finite = np.isfinite(values)
            if index is not None and index < values.shape[1] and not finite[:, index].all():
                sample = int(np.argmin(finite[:, index]))
            else:
                candidates = [
                    i for i in range(values.shape[1])
                    if not finite[:, i].all()
                ]
                index = candidates[0] if candidates else (index or 0)
                sample = int(np.argmin(finite[:, index]))
            segment = sample // segment_samples
        else:
            magnitude = np.abs(values)
            magnitude = np.where(np.isfinite(magnitude), magnitude, np.nan)
            if index is None or index >= values.shape[1]:
                index = int(np.nanargmax(np.nanmax(magnitude, axis=0)))
            sample = int(np.nanargmax(magnitude[:, index]))
            segment = sample // segment_samples

        return index, str(segment), str(segment * 10), f"{duration:.3f}", "anomaly segment"
    except Exception:
        return lead_index, "0", "0", f"{duration:.3f}", "full record"


def _priority(row: dict[str, str]) -> bool:
    if "priority" in row:
        return _truthy(row.get("priority"))
    return bool(set(_split(row.get("flags"))) & PRIORITY_FLAGS)


def _validate(row: dict[str, str], roots: dict[str, Path]) -> str | None:
    db = row["db"]
    record = row["record"]
    if db == "ikem":
        return None
    root = roots.get(db)
    if root is None:
        return f"unknown db {db}"
    for candidate in (root / record, root / f"{record}.hea"):
        if candidate.exists():
            return None
    return f"missing {db}/{record}"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--input",
        default="results/tables/full_signal_audit/manual_review_queue.csv",
        help="Audit CSV to normalise (queue or priority file).",
    )
    parser.add_argument(
        "--out",
        default="results/tables/full_signal_audit/workbench_review_queue.csv",
        help="Destination CSV.",
    )
    parser.add_argument(
        "--links",
        default=str(DEFAULT_LINKS),
        help="Workbench dataset-links directory.",
    )
    parser.add_argument(
        "--source-root",
        default="",
        help=(
            "Root that relative audit source paths are resolved against. "
            "Defaults to the parent of the linked datasets directory."
        ),
    )
    parser.add_argument(
        "--drop-flatline",
        action="store_true",
        help="Omit records with any exact flatline lead from the generated queue.",
    )
    parser.add_argument(
        "--source-flatline",
        action="store_true",
        help=(
            "For cohort rows, re-check exact flatline from the raw source "
            "centre window in addition to the cached audit flags."
        ),
    )
    parser.add_argument(
        "--source-rail",
        action="store_true",
        help="Recheck digital rail with a sustained-run rule from the raw source.",
    )
    parser.add_argument(
        "--keep-records",
        default="",
        help=(
            "CSV with dataset,record columns; records whose only audit flag is "
            "removed are retained with a manual_review flag."
        ),
    )
    parser.add_argument(
        "--drop-records",
        default="",
        help="CSV with a record_uid column; matching rows are omitted.",
    )
    parser.add_argument(
        "--validate",
        action="store_true",
        help="Check that each mapped record has a readable WFDB header.",
    )
    parser.add_argument(
        "--quiet",
        action="store_true",
        help="Suppress the per-dataset summary.",
    )
    args = parser.parse_args()

    project_root = PROJECT_ROOT
    links_dir = Path(args.links)
    source = Path(args.input)
    if not source.is_absolute():
        source = project_root / source
    destination = Path(args.out)
    if not destination.is_absolute():
        destination = project_root / destination

    if not source.exists():
        raise SystemExit(f"input not found: {source}")
    if not links_dir.is_dir():
        raise SystemExit(f"dataset links not found: {links_dir}")

    roots = _load_db_roots(links_dir)
    root_map = dict(roots)
    if args.source_root:
        source_root = Path(args.source_root).expanduser().resolve()
    else:
        source_root = Path(os.path.realpath(links_dir)).parent.parent

    rows: list[dict[str, str]] = []
    skipped: list[str] = []
    dropped_flatline = 0
    dropped_records = 0
    skipped_unflagged = 0
    drop_uids: set[str] = set()
    if args.drop_records:
        with Path(args.drop_records).open(newline="", encoding="utf-8") as handle:
            drop_uids = {
                (row.get("record_uid") or "").strip()
                for row in csv.DictReader(handle)
                if (row.get("record_uid") or "").strip()
            }
    keep_pairs: set[tuple[str, str]] = set()
    if args.keep_records:
        with Path(args.keep_records).open(newline="", encoding="utf-8") as handle:
            keep_pairs = {
                (
                    (row.get("dataset") or "").strip(),
                    (row.get("record") or "").strip(),
                )
                for row in csv.DictReader(handle)
                if (row.get("record") or "").strip()
            }
    with source.open(newline="", encoding="utf-8") as handle:
        for raw in csv.DictReader(handle):
            mapped = _resolve_record(raw, source_root, roots)
            if mapped is None:
                skipped.append(f"{raw.get('dataset')}:{raw.get('record_uid')}")
                continue
            record_uid = (raw.get("record_uid") or "").strip()
            if record_uid and record_uid in drop_uids:
                dropped_records += 1
                continue
            db, record = mapped
            dataset = raw.get("dataset") or db
            flat_indices = [
                int(value)
                for value in _split(raw.get("flatline_leads"))
                if value.lstrip("-").isdigit()
            ]
            if args.source_flatline and dataset == "cohort":
                flat_indices = sorted(
                    set(flat_indices)
                    | set(_source_flatline_indices(root_map.get(db), record))
                )
            if args.drop_flatline and flat_indices:
                dropped_flatline += 1
                continue

            flags = raw.get("flags") or ""
            rail_run_max = ""
            rail_position_s = ""
            rail_rule = ""
            rail_primary = None
            hard: list[tuple[int, int, int, int]] = []
            short: list[tuple[int, int, int, int]] = []
            if args.source_rail and "digital_rail" in _split(flags):
                rail_info = _source_rail_info(root_map.get(db), record, db)
                if rail_info is not None:
                    isp = db == "isp"
                    hard_threshold = 10 if isp else RAIL_MIN_RUN
                    hard = [
                        item for item in rail_info
                        if item[1] >= hard_threshold
                    ]
                    short = [
                        item for item in rail_info
                        if RAIL_MIN_RUN <= item[1] < hard_threshold
                    ] if isp else []

                    if hard:
                        chosen = hard
                        raw["rail_leads"] = "|".join(str(item[0]) for item in chosen)
                        raw["rail_samples"] = str(sum(item[3] for item in chosen))
                        rail_run_max = str(max(item[1] for item in chosen))
                        rail_rule = "sustained_run_10" if isp else "sustained_run_5"
                        rail_primary = chosen[0][0]
                    elif short:
                        flags = "|".join(
                            item for item in _split(flags)
                            if item != "digital_rail"
                        )
                        if "quantization_peak" not in _split(flags):
                            flags = "|".join(filter(None, [flags, "quantization_peak"]))
                        raw["rail_leads"] = "|".join(str(item[0]) for item in short)
                        raw["rail_samples"] = str(sum(item[3] for item in short))
                        rail_run_max = str(max(item[1] for item in short))
                        rail_rule = "quantization_peak"
                        rail_primary = short[0][0]
                    else:
                        flags = "|".join(
                            item for item in _split(flags)
                            if item != "digital_rail"
                        )
                        if not flags and (dataset, record) in keep_pairs:
                            flags = "manual_review"
                        if not flags:
                            skipped_unflagged += 1
                            continue
                        raw["rail_leads"] = ""
                        raw["rail_samples"] = "0"

                    if rail_primary is not None:
                        fs = float(raw.get("fs") or 0)
                        first = min(
                            item[2] for item in (hard or short)
                        )
                        rail_position_s = f"{first / fs:.3f}" if fs else ""
                    raw["flags"] = flags

            index = _lead_index(raw)
            if index is None and rail_primary is not None:
                index = rail_primary
            elif rail_primary is not None and index not in {
                item[0] for item in (hard or short)
            }:
                index = rail_primary
            if index is None and flat_indices:
                index = flat_indices[0]
            lead_default = False
            if index is None:
                index, _ = _default_review_lead(db)
                lead_default = True
            flags = raw.get("flags") or ""
            indices = sorted(set(_lead_indices(raw)) | set(flat_indices))
            flagged_names = _lead_names(db, indices)
            flat_names = _lead_names(db, flat_indices)
            index, segment, window_start, raw_duration, audit_window = _review_info(
                db, root_map.get(db), record, dataset, flags, index
            )
            units = (raw.get("units") or "mV").strip()
            max_p2p = raw.get("max_p2p") or ""
            max_abs = raw.get("max_abs") or ""
            if db == "isp":
                # "mkv" is microvolts; normalise queue metrics to millivolts.
                if max_p2p:
                    max_p2p = f"{float(max_p2p) / 1000.0:.6g}"
                if max_abs:
                    max_abs = f"{float(max_abs) / 1000.0:.6g}"
                units = "mV"
            rows.append({
                "db": db,
                "record": record,
                "lead": _lead_name(db, index),
                "lead_index": "" if index is None else str(index),
                "review_segment": segment,
                "window_start_s": window_start,
                "raw_duration_s": raw_duration,
                "audit_window": audit_window,
                "lead_default": "true" if lead_default else "false",
                "units": units,
                "rail_run_max": rail_run_max,
                "rail_position_s": rail_position_s,
                "rail_rule": rail_rule,
                "flagged_leads": "|".join(name for name in flagged_names if name),
                "flagged_lead_indices": "|".join(str(item) for item in indices),
                "flatline_leads": "|".join(name for name in flat_names if name),
                "flatline_lead_indices": "|".join(str(item) for item in flat_indices),
                "all_zero": raw.get("all_zero") or "",
                "n_leads": raw.get("n_leads") or "",
                "dataset": raw.get("dataset") or db,
                "record_uid": raw.get("record_uid") or "",
                "flags": flags,
                "priority": "1" if _priority(raw) else "0",
                "max_p2p": max_p2p,
                "max_abs": max_abs,
                "rail_samples": raw.get("rail_samples") or "",
                "nonfinite_samples": raw.get("nonfinite_samples") or "",
                "source_path": raw.get("source_path") or "",
            })

    rows.sort(key=lambda row: (
        0 if row["priority"] == "1" else 1,
        row["db"],
        row["record"],
    ))

    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=QUEUE_FIELDS)
        writer.writeheader()
        writer.writerows(rows)

    if not args.quiet:
        by_db: dict[str, list[int]] = {}
        for row in rows:
            counts = by_db.setdefault(row["db"], [0, 0])
            counts[0] += 1
            if row["priority"] == "1":
                counts[1] += 1
        print(f"wrote {len(rows):,} rows to {destination}")
        if dropped_flatline:
            print(f"dropped {dropped_flatline:,} records with a flatline lead")
        if dropped_records:
            print(f"dropped {dropped_records:,} records from the auto-screen list")
        if skipped_unflagged:
            print(f"skipped {skipped_unflagged:,} source-rail-only false positives")
        for db in sorted(by_db):
            total, priority = by_db[db]
            print(f"  {db:24s} {total:7,d} total {priority:7,d} priority")
        if skipped:
            print(f"skipped {len(skipped):,} unmapped rows")
            for item in skipped[:10]:
                print(f"  {item}")

    if args.validate:
        missing = []
        for row in rows:
            problem = _validate(row, root_map)
            if problem:
                missing.append(problem)
                if len(missing) >= 20:
                    break
        if missing:
            print(f"validation: {len(missing) if len(missing) >= 20 else len(missing)} problems shown")
            for item in missing[:20]:
                print(f"  {item}")
            return 1
        print("validation: all mapped records resolved")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
