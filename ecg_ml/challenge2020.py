"""Challenge 2020 deduplication, canonical inventory and input conventions.

The original Challenge dataset is never modified.  This module computes exact
signal identity from the raw int16 payload, maps duplicate records to canonical
identities, records annotation conflicts, and builds the fixed-length model
input convention used by the baseline CNN.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections import defaultdict
from pathlib import Path

import numpy as np
import polars as pl
from scipy import signal as scipy_signal
from tqdm import tqdm

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATASET_ROOT = PROJECT_ROOT / "datasets/challenge-2020-1.0.2"
AUDIT_DIR = PROJECT_ROOT / "results/tables/challenge_2020_audit"
EVAL_DIR = PROJECT_ROOT / "third_party/evaluation-2020"
PTBXL_ROOT = (
    PROJECT_ROOT
    / "datasets/ptb-xl-a-large-publicly-available-electrocardiography-dataset-1.0.3"
)

LEADS = ["I", "II", "III", "aVR", "aVL", "aVF", "V1", "V2", "V3", "V4", "V5", "V6"]
SOURCE_ORDER = [
    "cpsc_2018",
    "cpsc_2018_extra",
    "georgia",
    "ptb",
    "ptb-xl",
    "st_petersburg_incart",
]
TARGET_FS = 500
TARGET_SECONDS = 10
TARGET_LENGTH = TARGET_FS * TARGET_SECONDS
RAIL_FRACTION_LIMIT = 0.5


def load_scored_codes() -> list[str]:
    """Return the 27 scored SNOMED codes in the official weights order."""

    path = EVAL_DIR / "dx_mapping_scored.csv"
    codes: list[str] = []
    with path.open(encoding="utf-8-sig") as handle:
        header = handle.readline()
        if "SNOMED" not in header:
            raise ValueError(f"unexpected header: {header!r}")
        for line in handle:
            parts = line.split(",")
            if len(parts) > 1:
                code = parts[1].strip()
                if code:
                    codes.append(code)
    if len(codes) != 27:
        raise AssertionError(f"expected 27 scored codes, found {len(codes)}")
    return codes


def load_label_map() -> dict[str, dict[str, object]]:
    """Return SNOMED code -> description/abbreviation/scored metadata."""

    mapping: dict[str, dict[str, object]] = {}
    for name, scored in [
        ("dx_mapping_scored.csv", True),
        ("dx_mapping_unscored.csv", False),
    ]:
        path = EVAL_DIR / name
        if not path.exists():
            continue
        with path.open(encoding="utf-8-sig") as handle:
            import csv

            for row in csv.DictReader(handle):
                code = (row.get("SNOMED CT Code") or "").strip()
                if code:
                    mapping[code] = {
                        "name": (row.get("Dx") or "").strip(),
                        "acronym": (row.get("Abbreviation") or "").strip(),
                        "scored": scored,
                    }
    return mapping


def parse_dx(value: str | None) -> list[str]:
    if not value:
        return []
    return [part.strip() for part in str(value).split(",") if part.strip()]


def natural_group(name: str):
    match = re.fullmatch(r"g(\d+)", name)
    return (0, int(match.group(1))) if match else (1, name)


def challenge_key(source: str, group: str, record_id: str) -> str:
    return f"{source}/{group}/{record_id}"


def load_inventory() -> pl.DataFrame:
    return pl.read_csv(
        AUDIT_DIR / "record_inventory.csv", infer_schema_length=10000
    )


def load_audit_ptbxl_hashes() -> dict[str, str]:
    """Challenge PTB-XL record -> raw int16 SHA-256 from the completed audit."""

    mapping: dict[str, str] = {}
    matches = pl.read_csv(AUDIT_DIR / "overlap_ptbxl_matches.csv")
    for row in matches.iter_rows(named=True):
        mapping[str(row["challenge_record"])] = str(row["sha256"])
    only = pl.read_csv(AUDIT_DIR / "ptbxl_challenge_only.csv")
    for row in only.iter_rows(named=True):
        mapping[str(row["record_id"])] = str(row["sha256"])
    return mapping


def load_audit_ptbxl_matches() -> dict[str, str]:
    """Challenge PTB-XL record -> existing PTB-XL record ID."""

    mapping: dict[str, str] = {}
    matches = pl.read_csv(AUDIT_DIR / "overlap_ptbxl_matches.csv")
    for row in matches.iter_rows(named=True):
        mapping[str(row["challenge_record"])] = str(row["existing_record"])
    return mapping


def load_ptbxl_patients() -> dict[int, str]:
    metadata = pl.read_csv(PTBXL_ROOT / "ptbxl_database.csv")
    return {
        int(row["ecg_id"]): str(row["patient_id"])
        for row in metadata.iter_rows(named=True)
    }


def compute_signal_qc(
    inventory: pl.DataFrame,
    *,
    dataset_root: Path = DATASET_ROOT,
) -> pl.DataFrame:
    """Hash the raw int16 payload and count sentinel/rail samples."""

    rows = []
    for row in tqdm(
        inventory.iter_rows(named=True),
        total=inventory.height,
        desc="hash challenge signals",
    ):
        path = dataset_root / row["signal"]
        offset = int(str(row["offsets"]).split(",")[0] or 0)
        expected = int(row["n_samples"]) * int(row["n_sig"]) * 2
        with path.open("rb") as handle:
            handle.seek(offset)
            data = handle.read(expected)
        if len(data) != expected:
            raise ValueError(f"short payload for {path}: {len(data)} != {expected}")
        digest = hashlib.sha256(data).hexdigest()
        values = np.frombuffer(data, dtype="<i2")
        sentinel = int(np.count_nonzero(values == -32768))
        positive_rail = int(np.count_nonzero(values == 32767))
        rows.append(
            {
                "source": row["source"],
                "group": row["group"],
                "record_id": row["record_id"],
                "challenge_key": challenge_key(
                    row["source"], row["group"], row["record_id"]
                ),
                "signal_sha256": digest,
                "n_values": int(values.size),
                "sentinel_count": sentinel,
                "positive_rail_count": positive_rail,
                "rail_fraction": float((sentinel + positive_rail) / values.size),
            }
        )
    return pl.DataFrame(rows)


def _canonical_sort_key(record: dict) -> tuple:
    matched = record.get("existing_record") is not None
    source_rank = (
        SOURCE_ORDER.index(record["source"])
        if record["source"] in SOURCE_ORDER
        else len(SOURCE_ORDER)
    )
    return (
        0 if matched else 1,
        source_rank,
        natural_group(record["group"]),
        record["record_id"],
    )


def build_canonical_inventory(
    inventory: pl.DataFrame,
    qc: pl.DataFrame,
    *,
    ptbxl_matches: dict[str, str] | None = None,
    ptbxl_patients: dict[int, str] | None = None,
    scored_codes: list[str] | None = None,
) -> tuple[pl.DataFrame, pl.DataFrame, pl.DataFrame, pl.DataFrame]:
    """Return canonical inventory, record mapping, duplicate groups, conflicts."""

    ptbxl_matches = ptbxl_matches or {}
    ptbxl_patients = ptbxl_patients or {}
    scored_codes = scored_codes or load_scored_codes()
    scored_set = set(scored_codes)

    qc_by_key = {
        row["challenge_key"]: row for row in qc.iter_rows(named=True)
    }

    records = []
    for row in inventory.iter_rows(named=True):
        key = challenge_key(row["source"], row["group"], row["record_id"])
        qc_row = qc_by_key[key]
        existing = ptbxl_matches.get(row["record_id"])
        records.append(
            {
                **row,
                "challenge_key": key,
                "signal_sha256": qc_row["signal_sha256"],
                "sentinel_count": qc_row["sentinel_count"],
                "positive_rail_count": qc_row["positive_rail_count"],
                "rail_fraction": qc_row["rail_fraction"],
                "existing_record": existing,
                "dx_list": parse_dx(row["dx"]),
            }
        )

    groups: dict[str, list[dict]] = defaultdict(list)
    for record in records:
        groups[record["signal_sha256"]].append(record)

    canonical_rows = []
    mapping_rows = []
    duplicate_rows = []
    conflict_rows = []

    for group_index, (digest, members) in enumerate(
        sorted(groups.items()), start=1
    ):
        members = sorted(members, key=_canonical_sort_key)
        canonical = members[0]
        group_size = len(members)

        if canonical["existing_record"] is not None:
            canonical_id = f"ptbxl-local:{canonical['existing_record']}"
            canonical_origin = "ptb-xl-1.0.3"
        else:
            canonical_id = f"challenge:{canonical['challenge_key']}"
            canonical_origin = "challenge-2020"

        patient_id = None
        if canonical["existing_record"] is not None:
            ecg_id = int(str(canonical["existing_record"]).split("_")[0])
            patient_id = ptbxl_patients.get(ecg_id)

        dx_by_record = {
            member["challenge_key"]: member["dx_list"] for member in members
        }
        label_sets = {tuple(sorted(labels)) for labels in dx_by_record.values()}
        if group_size == 1:
            conflict_status = "none"
        elif len(label_sets) == 1:
            conflict_status = "agree"
        else:
            conflict_status = "conflict"

        resolved_dx = None
        if conflict_status in {"none", "agree"}:
            resolved_dx = sorted(next(iter(label_sets)))

        sentinel_count = int(canonical["sentinel_count"])
        positive_rail_count = int(canonical["positive_rail_count"])
        rail_fraction = float(canonical["rail_fraction"])
        if sentinel_count > 0:
            qc_status = "nonfinite"
        elif rail_fraction > RAIL_FRACTION_LIMIT:
            qc_status = "extreme_rail"
        else:
            qc_status = "ok"

        if qc_status == "nonfinite":
            modelling_status = "excluded_nonfinite"
            exclusion_reason = "raw int16 -32768 sentinel maps to non-finite samples"
        elif qc_status == "extreme_rail":
            modelling_status = "excluded_extreme_rail"
            exclusion_reason = (
                f"rail fraction {rail_fraction:.3f} exceeds {RAIL_FRACTION_LIMIT}"
            )
        elif conflict_status == "conflict":
            modelling_status = "excluded_unresolved_conflict"
            exclusion_reason = (
                "duplicate signals carry conflicting diagnostic annotations"
            )
        else:
            modelling_status = "included"
            exclusion_reason = ""

        canonical_rows.append(
            {
                "canonical_id": canonical_id,
                "canonical_origin": canonical_origin,
                "source": canonical["source"],
                "canonical_challenge_key": canonical["challenge_key"],
                "canonical_challenge_record_id": canonical["record_id"],
                "canonical_group": canonical["group"],
                "challenge_record_ids": json.dumps([m["challenge_key"] for m in members]),
                "n_original_records": group_size,
                "patient_id": patient_id,
                "signal_sha256": digest,
                "fs": float(canonical["fs"]),
                "n_samples": int(canonical["n_samples"]),
                "duration_s": float(canonical["duration_s"]),
                "n_sig": int(canonical["n_sig"]),
                "leads": canonical["leads"],
                "units": canonical["units"],
                "signal_path": canonical["signal"],
                "header_path": canonical["header"],
                "dx_resolved": json.dumps(resolved_dx) if resolved_dx is not None else None,
                "dx_by_record": json.dumps(dx_by_record, sort_keys=True),
                "conflict_status": conflict_status,
                "sentinel_count": sentinel_count,
                "positive_rail_count": positive_rail_count,
                "rail_fraction": rail_fraction,
                "qc_status": qc_status,
                "modelling_status": modelling_status,
                "exclusion_reason": exclusion_reason,
                "split_group_id": patient_id if patient_id is not None else canonical_id,
                "scored_label_count": (
                    len([c for c in resolved_dx if c in scored_set])
                    if resolved_dx is not None
                    else 0
                ),
            }
        )

        for member in members:
            mapping_rows.append(
                {
                    "challenge_key": member["challenge_key"],
                    "source": member["source"],
                    "group": member["group"],
                    "record_id": member["record_id"],
                    "signal_sha256": digest,
                    "canonical_id": canonical_id,
                    "is_canonical": member is canonical,
                    "group_size": group_size,
                    "conflict_status": conflict_status,
                    "dx": json.dumps(member["dx_list"]),
                    "modelling_status": modelling_status,
                }
            )

        if group_size > 1:
            duplicate_rows.append(
                {
                    "duplicate_group_id": f"dup{group_index:05d}",
                    "signal_sha256": digest,
                    "group_size": group_size,
                    "canonical_id": canonical_id,
                    "canonical_origin": canonical_origin,
                    "challenge_keys": json.dumps([m["challenge_key"] for m in members]),
                    "sources": json.dumps(sorted({m["source"] for m in members})),
                    "conflict_status": conflict_status,
                    "dx_by_record": json.dumps(dx_by_record, sort_keys=True),
                    "resolved_dx": json.dumps(resolved_dx) if resolved_dx is not None else None,
                    "qc_status": qc_status,
                    "modelling_status": modelling_status,
                }
            )
            if conflict_status == "conflict":
                conflict_rows.append(
                    {
                        "duplicate_group_id": f"dup{group_index:05d}",
                        "signal_sha256": digest,
                        "canonical_id": canonical_id,
                        "challenge_keys": json.dumps([m["challenge_key"] for m in members]),
                        "dx_by_record": json.dumps(dx_by_record, sort_keys=True),
                        "proposed_resolution": "retain original annotations; no resolved labels",
                        "rationale": (
                            "identical signals carry different SNOMED label sets; "
                            "do not union or arbitrarily select annotations"
                        ),
                        "status": "unresolved_pending_scientific_review",
                    }
                )

    canonical = pl.DataFrame(canonical_rows)
    mapping = pl.DataFrame(mapping_rows)
    duplicates = pl.DataFrame(duplicate_rows)
    conflicts = pl.DataFrame(conflict_rows)
    return canonical, mapping, duplicates, conflicts


def summarise_dedup(
    inventory: pl.DataFrame,
    canonical: pl.DataFrame,
    mapping: pl.DataFrame,
    duplicates: pl.DataFrame,
    conflicts: pl.DataFrame,
) -> dict[str, object]:
    original = inventory.height
    canonical_count = canonical.height
    duplicate_extra = original - canonical_count
    included = canonical.filter(pl.col("modelling_status") == "included").height

    by_source_rows = []
    for source in SOURCE_ORDER:
        original_n = inventory.filter(pl.col("source") == source).height
        canonical_n = canonical.filter(pl.col("source") == source).height
        included_n = canonical.filter(
            (pl.col("source") == source)
            & (pl.col("modelling_status") == "included")
        ).height
        by_source_rows.append(
            {
                "source": source,
                "original_records": original_n,
                "canonical_records": canonical_n,
                "duplicate_extra_records": original_n - canonical_n,
                "modelling_included": included_n,
            }
        )

    summary = {
        "original_records": original,
        "exact_duplicate_groups": duplicates.height,
        "duplicate_extra_records": duplicate_extra,
        "canonical_recordings": canonical_count,
        "unresolved_annotation_conflicts": conflicts.height,
        "excluded_nonfinite": canonical.filter(
            pl.col("modelling_status") == "excluded_nonfinite"
        ).height,
        "excluded_extreme_rail": canonical.filter(
            pl.col("modelling_status") == "excluded_extreme_rail"
        ).height,
        "excluded_unresolved_conflict": canonical.filter(
            pl.col("modelling_status") == "excluded_unresolved_conflict"
        ).height,
        "final_modelling_inventory": included,
        "by_source": by_source_rows,
    }
    return summary


def write_json(path: Path, data: object) -> None:
    path.write_text(
        json.dumps(data, indent=2, sort_keys=True, default=str) + "\n",
        encoding="utf-8",
    )


# ---------------------------------------------------------------------------
# Input convention
# ---------------------------------------------------------------------------
def resample_signal(signal: np.ndarray, fs: float, target_fs: int = TARGET_FS) -> np.ndarray:
    """Resample (T, 12) to target_fs with polyphase filtering."""

    values = np.asarray(signal, dtype=float)
    if values.ndim != 2:
        raise ValueError("signal must be (samples, leads)")
    if abs(fs - target_fs) < 1e-9:
        return values
    if fs <= 0:
        raise ValueError("fs must be positive")
    up = int(target_fs)
    down = int(round(fs))
    gcd = np.gcd(up, down)
    up //= int(gcd)
    down //= int(gcd)
    return scipy_signal.resample_poly(values, up, down, axis=0)


def fixed_length(
    signal: np.ndarray,
    target_length: int = TARGET_LENGTH,
    *,
    center: bool = True,
) -> np.ndarray:
    """Center-crop or symmetric zero-pad (samples, leads) to target_length."""

    values = np.asarray(signal, dtype=float)
    length = values.shape[0]
    if length == target_length:
        return values
    if length > target_length:
        start = (length - target_length) // 2
        return values[start : start + target_length]
    pad_total = target_length - length
    before = pad_total // 2 if center else 0
    after = pad_total - before
    return np.pad(values, ((before, after), (0, 0)), mode="constant")


def preprocess_signal(
    signal: np.ndarray,
    fs: float,
    *,
    target_fs: int = TARGET_FS,
    target_length: int = TARGET_LENGTH,
    center_mean: bool = True,
    crop_before_resample: bool = True,
) -> np.ndarray:
    """Resample, fixed-length crop/pad, optional per-lead centering.

    For long recordings the 10 s centre window is taken at the native sampling
    rate before resampling, which avoids resampling the full 30 min INCART
    records.  Shorter recordings are resampled in full and symmetric
    zero-padded.  Returns (12, target_length) float32, preserving lead order.
    """

    values = np.asarray(signal, dtype=float)
    if crop_before_resample:
        native_length = int(round(target_length / target_fs * fs))
        if values.shape[0] > native_length:
            start = (values.shape[0] - native_length) // 2
            values = values[start : start + native_length]
    values = resample_signal(values, fs, target_fs)
    values = fixed_length(values, target_length)
    if center_mean:
        values = values - values.mean(axis=0, keepdims=True)
    return np.ascontiguousarray(values.T, dtype=np.float32)


def labels_to_multihot(
    labels: list[str],
    scored_codes: list[str],
) -> np.ndarray:
    index = {code: i for i, code in enumerate(scored_codes)}
    vector = np.zeros(len(scored_codes), dtype=np.float32)
    for code in labels:
        if code in index:
            vector[index[code]] = 1.0
    return vector
