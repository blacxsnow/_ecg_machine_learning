"""Audit the PhysioNet Challenge 2020 1.0.2 dataset.

This audit is deliberately separate from the PTB-XL / PTB analyses.  It
inventories the six public training sources, verifies the published checksum
manifest, validates a sample of signals, and quantifies the overlap with the
existing PTB-XL 1.0.3 and PTB Diagnostic ECG Database copies in ``datasets/``.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import polars as pl

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from ecg_ml.config import FIGURES_DIR

DEFAULT_ROOT = Path("datasets/challenge-2020-1.0.2")
TABLES = FIGURES_DIR.parent / "tables" / "challenge_2020_audit"
REPORT = FIGURES_DIR.parent / "reports" / "challenge_2020_audit.md"
PTBXL_EXISTING = (
    Path("datasets")
    / "ptb-xl-a-large-publicly-available-electrocardiography-dataset-1.0.3"
)
PTB_EXISTING = Path("datasets") / "ptb-diagnostic-ecg-database-1.0.0"
CHUNK = 1024 * 1024


def _resolve_root(path: Path) -> Path:
    path = Path(path).expanduser().resolve()
    if (path / "training").is_dir():
        return path
    candidates = [
        child
        for child in path.iterdir()
        if child.is_dir() and (child / "training").is_dir()
    ]
    if len(candidates) == 1:
        return candidates[0]
    raise FileNotFoundError(f"Could not locate a 'training' directory under {path}")


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(CHUNK), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _parse_gain(field: str) -> tuple[float | None, float | None, str]:
    match = re.match(r"([0-9.]+)(?:\(([-0-9]+)\))?(?:/([A-Za-z]+))?", field)
    if not match:
        return None, None, ""
    gain = float(match.group(1))
    baseline = float(match.group(2)) if match.group(2) is not None else 0.0
    units = match.group(3) or ""
    return gain, baseline, units


def _parse_offset(fmt: str) -> int:
    match = re.search(r"\+(\d+)$", fmt)
    return int(match.group(1)) if match else 0


def parse_header(path: Path) -> dict[str, object]:
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    if not lines:
        raise ValueError(f"empty header: {path}")
    first = lines[0].split()
    if len(first) < 4:
        raise ValueError(f"invalid first header line: {path}: {lines[0]!r}")
    record_id, n_sig, fs, n_samples = first[0], int(first[1]), float(first[2]), int(first[3])

    leads: list[str] = []
    formats: set[str] = set()
    gains: set[float] = set()
    units: set[str] = set()
    offsets: set[int] = set()
    signal_files: set[str] = set()
    for line in lines[1:]:
        if line.startswith("#") or not line.strip():
            continue
        parts = line.split()
        if len(parts) < 9:
            continue
        signal_files.add(parts[0])
        formats.add(parts[1])
        gain, baseline, unit = _parse_gain(parts[2])
        if gain is not None:
            gains.add(gain)
        if unit:
            units.add(unit.lower())
        offsets.add(_parse_offset(parts[1]))
        leads.append(parts[-1])

    comments = [line[1:].strip() for line in lines if line.startswith("#")]
    age = sex = dx = None
    for comment in comments:
        lower = comment.lower()
        if lower.startswith("age:"):
            age = comment.split(":", 1)[1].strip()
        elif lower.startswith("sex:"):
            sex = comment.split(":", 1)[1].strip()
        elif lower.startswith("dx:"):
            dx = comment.split(":", 1)[1].strip()

    signal_ext = ""
    if signal_files:
        signal_ext = Path(sorted(signal_files)[0]).suffix.lower()

    return {
        "record_id": record_id,
        "n_sig": n_sig,
        "fs": fs,
        "n_samples": n_samples,
        "duration_s": n_samples / fs if fs else None,
        "leads": ",".join(leads),
        "lead_count": len(leads),
        "formats": ",".join(sorted(formats)),
        "offsets": ",".join(str(value) for value in sorted(offsets)),
        "gains": ",".join(str(value) for value in sorted(gains)),
        "units": ",".join(sorted(units)),
        "signal_ext": signal_ext,
        "age": age,
        "sex": sex,
        "dx": dx,
    }


def collect_inventory(root: Path) -> pl.DataFrame:
    rows: list[dict[str, object]] = []
    training = root / "training"
    for source_dir in sorted(training.iterdir()):
        if not source_dir.is_dir():
            continue
        source = source_dir.name
        for group_dir in sorted(source_dir.iterdir()):
            if not group_dir.is_dir():
                continue
            group = group_dir.name
            for header in sorted(group_dir.glob("*.hea")):
                info = parse_header(header)
                signal = header.with_suffix(info["signal_ext"] or ".mat")
                if not signal.is_file():
                    candidates = [p for p in header.parent.glob(header.stem + ".*") if p.suffix != ".hea"]
                    signal = candidates[0] if candidates else signal
                rows.append(
                    {
                        "source": source,
                        "group": group,
                        "header": header.relative_to(root).as_posix(),
                        "signal": signal.relative_to(root).as_posix(),
                        "header_bytes": header.stat().st_size,
                        "signal_bytes": signal.stat().st_size if signal.is_file() else 0,
                        **info,
                    }
                )
    return pl.DataFrame(rows)


def source_summary(inventory: pl.DataFrame) -> pl.DataFrame:
    rows = []
    for source in sorted(inventory["source"].unique().to_list()):
        subset = inventory.filter(pl.col("source") == source)
        rows.append(
            {
                "source": source,
                "groups": subset["group"].n_unique(),
                "records": subset.height,
                "fs_values": ",".join(
                    str(int(value)) for value in sorted(subset["fs"].unique().to_list())
                ),
                "n_sig_values": ",".join(
                    str(int(value))
                    for value in sorted(subset["n_sig"].unique().to_list())
                ),
                "duration_min_s": float(subset["duration_s"].min()),
                "duration_median_s": float(subset["duration_s"].median()),
                "duration_max_s": float(subset["duration_s"].max()),
                "lead_sets": subset["leads"].n_unique(),
                "formats": ",".join(
                    sorted({part for value in subset["formats"].to_list() for part in value.split(",")})
                ),
                "signal_ext": ",".join(sorted(subset["signal_ext"].unique().to_list())),
                "total_signal_bytes": int(subset["signal_bytes"].sum()),
                "total_size_bytes": int(
                    (subset["signal_bytes"] + subset["header_bytes"]).sum()
                ),
            }
        )
    return pl.DataFrame(rows)


def group_summary(inventory: pl.DataFrame) -> pl.DataFrame:
    return (
        inventory.group_by(["source", "group"])
        .agg(
            pl.len().alias("records"),
            pl.col("signal_bytes").sum().alias("signal_bytes"),
            pl.col("duration_s").min().alias("duration_min_s"),
            pl.col("duration_s").max().alias("duration_max_s"),
        )
        .sort(["source", "group"])
    )


def verify_checksums(root: Path) -> tuple[dict[str, object], pl.DataFrame]:
    manifest = root / "SHA256SUMS.txt"
    expected: dict[str, str] = {}
    for line in manifest.read_text(encoding="utf-8", errors="replace").splitlines():
        parts = line.split(maxsplit=1)
        if len(parts) == 2:
            expected[parts[1].strip()] = parts[0].strip()

    failures: list[dict[str, str]] = []
    missing: list[str] = []
    ok = 0
    start = time.perf_counter()
    for index, (relative, digest) in enumerate(expected.items(), start=1):
        path = root / relative
        if not path.is_file():
            missing.append(relative)
            continue
        actual = _sha256_file(path)
        if actual != digest:
            failures.append(
                {"path": relative, "expected": digest, "actual": actual}
            )
        else:
            ok += 1
        if index % 5000 == 0:
            print(f"checksums {index}/{len(expected)}", flush=True)

    summary = {
        "manifest": manifest.relative_to(root).as_posix(),
        "files_expected": len(expected),
        "files_ok": ok,
        "files_failed": len(failures),
        "files_missing": len(missing),
        "elapsed_seconds": time.perf_counter() - start,
    }
    failure_rows = failures + [
        {"path": path, "expected": "", "actual": "MISSING"} for path in missing
    ]
    return summary, pl.DataFrame(
        failure_rows,
        schema={"path": pl.String, "expected": pl.String, "actual": pl.String},
    )


def validate_signals(
    root: Path, inventory: pl.DataFrame, *, per_source: int = 5
) -> pl.DataFrame:
    import scipy.io

    rows = []
    for source in sorted(inventory["source"].unique().to_list()):
        subset = inventory.filter(pl.col("source") == source).head(per_source)
        for record in subset.iter_rows(named=True):
            signal_path = root / record["signal"]
            header_path = root / record["header"]
            method = ""
            signal = None
            try:
                record_obj = None
                try:
                    import wfdb

                    record_obj = wfdb.rdrecord(str(header_path.with_suffix("")))
                    signal = record_obj.p_signal
                    method = "wfdb"
                except Exception:
                    record_obj = None
                if signal is None:
                    data = scipy.io.loadmat(str(signal_path))
                    key = next((key for key in data if not key.startswith("__")), None)
                    if key is None:
                        raise ValueError("no MATLAB variable")
                    signal = np.asarray(data[key], dtype=float)
                    if signal.ndim != 2:
                        raise ValueError("signal is not 2-D")
                    if signal.shape[0] == record["n_sig"]:
                        signal = signal.T
                    method = f"scipy:{key}"
                rows.append(
                    {
                        "source": source,
                        "record_id": record["record_id"],
                        "n_sig": record["n_sig"],
                        "fs": record["fs"],
                        "n_samples": record["n_samples"],
                        "loaded_shape": f"{signal.shape[0]}x{signal.shape[1]}",
                        "finite": bool(np.isfinite(signal).all()),
                        "min": float(np.nanmin(signal)),
                        "max": float(np.nanmax(signal)),
                        "method": method,
                    }
                )
            except Exception as exc:
                rows.append(
                    {
                        "source": source,
                        "record_id": record["record_id"],
                        "n_sig": record["n_sig"],
                        "fs": record["fs"],
                        "n_samples": record["n_samples"],
                        "loaded_shape": "",
                        "finite": False,
                        "min": None,
                        "max": None,
                        "method": f"ERROR: {type(exc).__name__}: {exc}",
                    }
                )
    return pl.DataFrame(rows)


def _payload_hash(path: Path, offset: int, expected_bytes: int) -> str:
    with path.open("rb") as handle:
        handle.seek(offset)
        data = handle.read(expected_bytes)
    return _sha256_bytes(data)


def ptbxl_overlap(
    root: Path,
    inventory: pl.DataFrame,
    existing_root: Path,
) -> tuple[
    dict[str, object],
    pl.DataFrame,
    pl.DataFrame,
    pl.DataFrame,
]:
    challenge = inventory.filter(pl.col("source") == "ptb-xl")
    challenge_hashes: dict[str, list[str]] = defaultdict(list)
    for record in challenge.iter_rows(named=True):
        offset = int(str(record["offsets"]).split(",")[0] or 0)
        expected = int(record["n_samples"]) * int(record["n_sig"]) * 2
        digest = _payload_hash(root / record["signal"], offset, expected)
        challenge_hashes[digest].append(record["record_id"])

    existing_hashes: dict[str, list[str]] = {}
    existing_files = sorted((existing_root / "records500").glob("*/*.dat"))
    for path in existing_files:
        digest = _sha256_file(path)
        existing_hashes.setdefault(digest, []).append(path.stem)

    matched = sorted(set(challenge_hashes) & set(existing_hashes))
    challenge_only = sorted(set(challenge_hashes) - set(existing_hashes))
    existing_only = sorted(set(existing_hashes) - set(challenge_hashes))

    matches = []
    for digest in matched:
        for challenge_id in challenge_hashes[digest]:
            for existing_id in existing_hashes[digest]:
                matches.append(
                    {
                        "challenge_record": challenge_id,
                        "existing_record": existing_id,
                        "sha256": digest,
                    }
                )

    duplicate_rows = []
    duplicate_groups = 0
    duplicate_extra = 0
    for digest, record_ids in sorted(challenge_hashes.items()):
        if len(record_ids) > 1:
            duplicate_groups += 1
            duplicate_extra += len(record_ids) - 1
            for record_id in record_ids:
                duplicate_rows.append(
                    {
                        "record_id": record_id,
                        "sha256": digest,
                        "group_size": len(record_ids),
                        "group_records": ",".join(sorted(record_ids)),
                    }
                )

    challenge_only_rows = []
    for digest in challenge_only:
        for record_id in challenge_hashes[digest]:
            challenge_only_rows.append(
                {"record_id": record_id, "sha256": digest}
            )

    summary = {
        "challenge_source": "ptb-xl",
        "challenge_records": challenge.height,
        "existing_dataset": existing_root.name,
        "existing_records": len(existing_files),
        "challenge_unique_hashes": len(challenge_hashes),
        "existing_unique_hashes": len(existing_hashes),
        "exact_signal_matches": len(matched),
        "challenge_records_matched": sum(
            len(challenge_hashes[digest]) for digest in matched
        ),
        "existing_records_matched": sum(
            len(existing_hashes[digest]) for digest in matched
        ),
        "challenge_only_hashes": len(challenge_only),
        "challenge_only_records": len(challenge_only_rows),
        "challenge_duplicate_groups": duplicate_groups,
        "challenge_duplicate_extra_records": duplicate_extra,
        "existing_only_hashes": len(existing_only),
        "method": "SHA-256 of raw int16 payload; challenge MATLAB offset honoured",
    }
    return (
        summary,
        pl.DataFrame(
            matches,
            schema={
                "challenge_record": pl.String,
                "existing_record": pl.String,
                "sha256": pl.String,
            },
        ),
        pl.DataFrame(
            duplicate_rows,
            schema={
                "record_id": pl.String,
                "sha256": pl.String,
                "group_size": pl.Int64,
                "group_records": pl.String,
            },
        ),
        pl.DataFrame(
            challenge_only_rows,
            schema={"record_id": pl.String, "sha256": pl.String},
        ),
    )


def ptb_overlap(
    root: Path,
    inventory: pl.DataFrame,
    existing_root: Path,
) -> dict[str, object]:
    challenge = inventory.filter(pl.col("source") == "ptb")
    existing = sorted(existing_root.glob("**/*.hea"))
    durations = (
        challenge.group_by("n_samples")
        .agg(pl.len().alias("records"))
        .sort("n_samples")
        .to_dicts()
    )
    return {
        "challenge_source": "ptb",
        "challenge_records": challenge.height,
        "existing_dataset": existing_root.name,
        "existing_records": len(existing),
        "challenge_fs": sorted(challenge["fs"].unique().to_list()),
        "existing_fs": sorted(
            {
                parse_header(path)["fs"]
                for path in existing
            }
        ),
        "challenge_leads": sorted(challenge["lead_count"].unique().to_list()),
        "existing_leads": sorted(
            {
                parse_header(path)["lead_count"]
                for path in existing
            }
        ),
        "challenge_gains": sorted(
            {
                gain
                for value in challenge["gains"].to_list()
                for gain in str(value).split(",")
                if gain
            }
        ),
        "existing_gains": sorted(
            {
                gain
                for path in existing
                for gain in str(parse_header(path)["gains"]).split(",")
                if gain
            }
        ),
        "challenge_sample_counts": durations,
        "method": (
            "Source-level comparison. Challenge PTB uses renumbered IDs, 12 of "
            "the original 15 leads, gain 1000 instead of 2000, and "
            "variable-length recordings (mostly 115.2 s or 120.012 s; only 32 "
            "records are 38.4 s), so byte-level identity is not expected."
        ),
        "exact_signal_matches": None,
    }


def incart_qc(root: Path, inventory: pl.DataFrame) -> pl.DataFrame:
    """Scan every INCART record for non-finite samples, lead by lead."""

    import wfdb

    rows = []
    subset = inventory.filter(pl.col("source") == "st_petersburg_incart")
    for record in subset.iter_rows(named=True):
        try:
            rec = wfdb.rdrecord(str((root / record["header"]).with_suffix("")))
            signal = rec.p_signal
            for index, lead in enumerate(rec.sig_name):
                column = signal[:, index]
                nonfinite = ~np.isfinite(column)
                count = int(nonfinite.sum())
                if count:
                    rows.append(
                        {
                            "record_id": record["record_id"],
                            "lead": str(lead),
                            "n_samples": int(rec.sig_len),
                            "nonfinite_samples": count,
                            "first_bad_sample": int(np.argmax(nonfinite)),
                            "error": None,
                        }
                    )
        except Exception as exc:
            rows.append(
                {
                    "record_id": record["record_id"],
                    "lead": "",
                    "n_samples": int(record["n_samples"]),
                    "nonfinite_samples": -1,
                    "first_bad_sample": -1,
                    "error": f"{type(exc).__name__}: {exc}",
                }
            )
    return pl.DataFrame(
        rows,
        schema={
            "record_id": pl.String,
            "lead": pl.String,
            "n_samples": pl.Int64,
            "nonfinite_samples": pl.Int64,
            "first_bad_sample": pl.Int64,
            "error": pl.String,
        },
    )


def figure_sources(summary: pl.DataFrame, path: Path) -> None:
    fig, axis = plt.subplots(figsize=(9, 4.8))
    order = summary.sort("records", descending=True)
    axis.bar(order["source"], order["records"])
    axis.set_ylabel("Records")
    axis.set_title("Challenge 2020 training records by source")
    axis.tick_params(axis="x", rotation=30)
    axis.grid(axis="y", alpha=0.3)
    for index, value in enumerate(order["records"]):
        axis.text(index, value, str(value), ha="center", va="bottom", fontsize=8)
    fig.tight_layout()
    fig.savefig(path, dpi=180, bbox_inches="tight")
    plt.close(fig)


def write_report(
    root: Path,
    inventory: pl.DataFrame,
    summary: pl.DataFrame,
    groups: pl.DataFrame,
    checksums: dict[str, object],
    validation: pl.DataFrame,
    ptbxl: dict[str, object],
    ptbxl_duplicates: pl.DataFrame,
    ptbxl_challenge_only: pl.DataFrame,
    ptb: dict[str, object],
    incart_issues: pl.DataFrame,
    path: Path,
) -> None:
    total_records = inventory.height
    total_bytes = int(
        (inventory["signal_bytes"] + inventory["header_bytes"]).sum()
    )
    lines = [
        "# PhysioNet Challenge 2020 1.0.2 — Dataset Audit",
        "",
        f"- Dataset root: `{root}`",
        f"- Total training records: **{total_records}**",
        f"- Total training payload: **{total_bytes / 1e9:.2f} GB** "
        f"(**{total_bytes / (1024**3):.2f} GiB**)",
        f"- Public sources: **{summary.height}**",
        "",
        "## 1. Integrity",
        "",
        f"- SHA-256 manifest entries: **{checksums['files_expected']}**",
        f"- Verified: **{checksums['files_ok']}**",
        f"- Failed: **{checksums['files_failed']}**",
        f"- Missing: **{checksums['files_missing']}**",
        f"- Checksum pass time: {checksums['elapsed_seconds']:.1f} s",
        "",
        "## 2. Source inventory",
        "",
        "| Source | Groups | Records | fs (Hz) | Leads | Duration min/median/max (s) | Format | Signal bytes |",
        "|---|---:|---:|---|---:|---|---:|---:|",
    ]
    for row in summary.iter_rows(named=True):
        lines.append(
            f"| {row['source']} | {row['groups']} | {row['records']} | "
            f"{row['fs_values']} | {row['n_sig_values']} | "
            f"{row['duration_min_s']:.1f} / {row['duration_median_s']:.1f} / {row['duration_max_s']:.1f} | "
            f"{row['formats']} | {row['total_signal_bytes'] / 1e9:.2f} GB |"
        )
    lines += [
        "",
        "Duration note: the project page describes CPSC records as 6-60 s, but the",
        "released files include longer records (up to 144 s in CPSC 2018 and 98 s in",
        "CPSC 2018 extra). Duration must be read from each header, not assumed.",
        "",
        "## 3. Signal validation (sample)",
        "",
        "| Source | Record | Shape | Finite | Min | Max | Method |",
        "|---|---|---|---:|---:|---:|---|",
    ]
    for row in validation.iter_rows(named=True):
        lines.append(
            f"| {row['source']} | {row['record_id']} | {row['loaded_shape']} | "
            f"{row['finite']} | {row['min']} | {row['max']} | {row['method']} |"
        )
    lines += [
        "",
        "## 3b. Data-quality findings",
        "",
        f"- INCART records with non-finite samples: "
        f"**{incart_issues['record_id'].n_unique()}** records, "
        f"**{incart_issues.height}** record-lead rows.",
    ]
    if incart_issues.height:
        lines += [
            "",
            "| Record | Lead | Samples | Non-finite | First bad |",
            "|---|---|---:|---:|---:|",
        ]
        for row in incart_issues.iter_rows(named=True):
            lines.append(
                f"| {row['record_id']} | {row['lead']} | {row['n_samples']} | "
                f"{row['nonfinite_samples']} | {row['first_bad_sample']} |"
            )
        lines += [
            "",
            "These are source-data defects, not reader failures. The affected leads",
            "contain NaN values and must be masked or excluded before signal analysis.",
        ]
    lines += [
        "",
        "## 4. Overlap with existing datasets",
        "",
        "### PTB-XL",
        "",
        f"- Challenge `ptb-xl`: **{ptbxl['challenge_records']}** records",
        f"- Existing `{ptbxl['existing_dataset']}`: **{ptbxl['existing_records']}** records",
        f"- Exact raw-int16 signal matches: **{ptbxl['exact_signal_matches']}** unique hashes",
        f"- Challenge records matched: **{ptbxl['challenge_records_matched']}**",
        f"- Existing records matched: **{ptbxl['existing_records_matched']}**",
        f"- Challenge-only hashes: {ptbxl['challenge_only_hashes']}",
        f"- Challenge-only records: **{ptbxl['challenge_only_records']}**",
        f"- Duplicate signal groups: **{ptbxl['challenge_duplicate_groups']}** "
        f"(**{ptbxl['challenge_duplicate_extra_records']}** extra records)",
        f"- Existing-only hashes: {ptbxl['existing_only_hashes']}",
        "",
    ]
    if ptbxl_challenge_only.height:
        lines += ["Challenge-only records:", ""]
        for row in ptbxl_challenge_only.iter_rows(named=True):
            lines.append(f"- `{row['record_id']}`")
        lines.append("")
    if ptbxl_duplicates.height:
        lines += ["Duplicate signal groups:", ""]
        for row in ptbxl_duplicates.iter_rows(named=True):
            if row["record_id"] == row["group_records"].split(",")[0]:
                lines.append(f"- `{row['group_records']}`")
        lines.append("")
    lines += [
        "Interpretation: the challenge PTB-XL signal set is effectively the existing",
        "PTB-XL 1.0.3 set (all 21,799 records match exactly) plus two unique records",
        "and 36 exact duplicate records. It is not an independent cohort.",
        "",
        "### PTB Diagnostic ECG Database",
        "",
        f"- Challenge `ptb`: **{ptb['challenge_records']}** records",
        f"- Existing `{ptb['existing_dataset']}`: **{ptb['existing_records']}** records",
        f"- Challenge sampling rates: {ptb['challenge_fs']}",
        f"- Existing sampling rates: {ptb['existing_fs']}",
        f"- Challenge lead counts: {ptb['challenge_leads']}",
        f"- Existing lead counts: {ptb['existing_leads']}",
        f"- Challenge gains: {ptb['challenge_gains']}",
        f"- Existing gains: {ptb['existing_gains']}",
        "",
        "Challenge PTB sample-count distribution:",
        "",
        "| Samples | Duration (s) | Records |",
        "|---:|---:|---:|",
    ]
    for item in ptb["challenge_sample_counts"]:
        lines.append(
            f"| {item['n_samples']} | "
            f"{item['n_samples'] / ptb['challenge_fs'][0]:.1f} | "
            f"{item['records']} |"
        )
    lines += [
        "",
        ptb["method"],
        "",
        "## 5. Additional sources",
        "",
        "The public release also contains CPSC 2018, CPSC 2018 extra, Georgia, and",
        "St Petersburg INCART. These are not present in the existing PTB/PTB-XL",
        "directories and should be treated as new, non-overlapping sources.",
        "",
        "## 6. Test partition",
        "",
        "The public 1.0.2 archive contains `training/` only. No hidden challenge",
        "test partition or test labels are included. Any claim about the withheld",
        "test set cannot be audited from this download.",
        "",
        "## 7. Recommendation",
        "",
        "- Keep `challenge-2020-1.0.2` in its own namespace; do not pool it with",
        "  PTB-XL or PTB until the overlapping `ptb-xl` and `ptb` sources are",
        "  deduplicated.",
        "- Use the additional sources (CPSC 2018, CPSC 2018 extra, Georgia,",
        "  INCART) only after checking their own label mappings.",
        "- The challenge `.mat` files are MATLAB-v4 wrappers with a 24-byte header;",
        "  WFDB reads them through the `16x1+24` offset.",
        "",
        "## 8. Outputs",
        "",
        "- `source_summary.csv`",
        "- `group_summary.csv`",
        "- `record_inventory.csv`",
        "- `checksum_failures.csv`",
        "- `signal_validation.csv`",
        "- `overlap_ptbxl_matches.csv`",
        "- `ptbxl_duplicates.csv`",
        "- `ptbxl_challenge_only.csv`",
        "- `incart_nonfinite.csv`",
        "- `overlap_summary.json`",
        "- `records_per_source.png`",
    ]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    parser.add_argument("--table-dir", type=Path, default=TABLES)
    parser.add_argument("--report", type=Path, default=REPORT)
    parser.add_argument("--skip-checksums", action="store_true")
    parser.add_argument("--per-source-validation", type=int, default=5)
    args = parser.parse_args(argv)

    root = _resolve_root(args.root)
    args.table_dir.mkdir(parents=True, exist_ok=True)
    args.report.parent.mkdir(parents=True, exist_ok=True)

    print(f"Auditing {root}", flush=True)
    inventory = collect_inventory(root)
    summary = source_summary(inventory)
    groups = group_summary(inventory)
    inventory.write_csv(args.table_dir / "record_inventory.csv")
    summary.write_csv(args.table_dir / "source_summary.csv")
    groups.write_csv(args.table_dir / "group_summary.csv")

    if args.skip_checksums:
        checksums = {
            "manifest": "skipped",
            "files_expected": 0,
            "files_ok": 0,
            "files_failed": 0,
            "files_missing": 0,
            "elapsed_seconds": 0.0,
        }
        failures = pl.DataFrame(
            schema={"path": pl.String, "expected": pl.String, "actual": pl.String}
        )
    else:
        checksums, failures = verify_checksums(root)
    failures.write_csv(args.table_dir / "checksum_failures.csv")

    validation = validate_signals(
        root, inventory, per_source=args.per_source_validation
    )
    validation.write_csv(args.table_dir / "signal_validation.csv")

    incart_issues = incart_qc(root, inventory)
    incart_issues.write_csv(args.table_dir / "incart_nonfinite.csv")

    overlap: dict[str, object] = {}
    if (PTBXL_EXISTING / "records500").is_dir():
        (
            ptbxl_summary,
            ptbxl_matches,
            ptbxl_duplicates,
            ptbxl_challenge_only,
        ) = ptbxl_overlap(root, inventory, PTBXL_EXISTING)
        ptbxl_matches.write_csv(args.table_dir / "overlap_ptbxl_matches.csv")
        ptbxl_duplicates.write_csv(args.table_dir / "ptbxl_duplicates.csv")
        ptbxl_challenge_only.write_csv(
            args.table_dir / "ptbxl_challenge_only.csv"
        )
        overlap["ptb-xl"] = ptbxl_summary
    else:
        ptbxl_summary = {
            "challenge_source": "ptb-xl",
            "challenge_records": int(
                inventory.filter(pl.col("source") == "ptb-xl").height
            ),
            "existing_dataset": str(PTBXL_EXISTING),
            "existing_records": 0,
            "exact_signal_matches": 0,
            "challenge_records_matched": 0,
            "existing_records_matched": 0,
            "challenge_only_hashes": 0,
            "challenge_only_records": 0,
            "challenge_duplicate_groups": 0,
            "challenge_duplicate_extra_records": 0,
            "existing_only_hashes": 0,
            "method": "existing PTB-XL not found",
        }
        ptbxl_duplicates = pl.DataFrame(
            schema={
                "record_id": pl.String,
                "sha256": pl.String,
                "group_size": pl.Int64,
                "group_records": pl.String,
            }
        )
        ptbxl_challenge_only = pl.DataFrame(
            schema={"record_id": pl.String, "sha256": pl.String}
        )
        overlap["ptb-xl"] = ptbxl_summary

    if PTB_EXISTING.is_dir():
        ptb_summary = ptb_overlap(root, inventory, PTB_EXISTING)
    else:
        ptb_summary = {
            "challenge_source": "ptb",
            "challenge_records": int(
                inventory.filter(pl.col("source") == "ptb").height
            ),
            "existing_dataset": str(PTB_EXISTING),
            "existing_records": 0,
            "challenge_fs": [],
            "existing_fs": [],
            "challenge_leads": [],
            "existing_leads": [],
            "challenge_gains": [],
            "existing_gains": [],
            "challenge_sample_counts": [],
            "method": "existing PTB not found",
            "exact_signal_matches": None,
        }
    overlap["ptb"] = ptb_summary

    (args.table_dir / "overlap_summary.json").write_text(
        json.dumps(overlap, indent=2, sort_keys=True, default=str) + "\n",
        encoding="utf-8",
    )

    figure_sources(summary, args.table_dir / "records_per_source.png")
    write_report(
        root,
        inventory,
        summary,
        groups,
        checksums,
        validation,
        ptbxl_summary,
        ptbxl_duplicates,
        ptbxl_challenge_only,
        ptb_summary,
        incart_issues,
        args.report,
    )

    print(
        json.dumps(
            {
                "root": str(root),
                "records": inventory.height,
                "sources": summary.height,
                "checksums": checksums,
                "ptbxl_overlap": ptbxl_summary,
                "ptbxl_duplicates": ptbxl_duplicates.height,
                "ptbxl_challenge_only": ptbxl_challenge_only.height,
                "ptb_overlap": ptb_summary,
                "incart_nonfinite_rows": incart_issues.height,
                "tables": str(args.table_dir),
                "report": str(args.report),
            },
            indent=2,
            default=str,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
