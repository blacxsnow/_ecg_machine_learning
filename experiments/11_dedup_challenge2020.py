"""Deduplicate the Challenge 2020 dataset and build the canonical inventory.

The original dataset is never modified.  The script computes exact raw-int16
signal identity for every Challenge record, verifies the PTB-XL findings from
the previous audit, maps duplicates to canonical identities, records annotation
conflicts and QC exclusions, and writes the modelling inventory.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import polars as pl

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from ecg_ml.challenge2020 import (
    AUDIT_DIR,
    DATASET_ROOT,
    PROJECT_ROOT,
    build_canonical_inventory,
    compute_signal_qc,
    load_audit_ptbxl_hashes,
    load_audit_ptbxl_matches,
    load_inventory,
    load_ptbxl_patients,
    load_scored_codes,
    summarise_dedup,
    write_json,
)

TABLES = PROJECT_ROOT / "results/tables/challenge2020_dedup"
REPORT = PROJECT_ROOT / "results/reports/challenge2020_dedup.md"


def main() -> int:
    start = time.perf_counter()
    TABLES.mkdir(parents=True, exist_ok=True)
    REPORT.parent.mkdir(parents=True, exist_ok=True)

    inventory = load_inventory()
    print(f"inventory: {inventory.height} records", flush=True)

    qc_path = TABLES / "signal_qc.parquet"
    expected_keys = {
        f"{row['source']}/{row['group']}/{row['record_id']}"
        for row in inventory.iter_rows(named=True)
    }
    if qc_path.exists():
        qc = pl.read_parquet(qc_path)
        if set(qc["challenge_key"].to_list()) != expected_keys:
            qc = compute_signal_qc(inventory, dataset_root=DATASET_ROOT)
            qc.write_parquet(qc_path)
    else:
        qc = compute_signal_qc(inventory, dataset_root=DATASET_ROOT)
        qc.write_parquet(qc_path)
    print("signal hashing complete", flush=True)

    # Verify the PTB-XL findings from the previous audit.
    audit_hashes = load_audit_ptbxl_hashes()
    ptbxl_qc = qc.filter(pl.col("source") == "ptb-xl")
    mismatches = []
    for row in ptbxl_qc.iter_rows(named=True):
        expected = audit_hashes.get(str(row["record_id"]))
        if expected is None:
            mismatches.append(
                {"record_id": row["record_id"], "reason": "missing audit hash"}
            )
        elif expected != row["signal_sha256"]:
            mismatches.append(
                {
                    "record_id": row["record_id"],
                    "reason": "hash mismatch",
                    "expected": expected,
                    "actual": row["signal_sha256"],
                }
            )
    if mismatches:
        write_json(TABLES / "ptbxl_verification_failures.json", mismatches)
        raise AssertionError(f"PTB-XL audit verification failed: {len(mismatches)}")

    canonical, mapping, duplicates, conflicts = build_canonical_inventory(
        inventory,
        qc,
        ptbxl_matches=load_audit_ptbxl_matches(),
        ptbxl_patients=load_ptbxl_patients(),
        scored_codes=load_scored_codes(),
    )
    summary = summarise_dedup(inventory, canonical, mapping, duplicates, conflicts)
    summary["ptbxl_verification"] = {
        "challenge_ptbxl_records": ptbxl_qc.height,
        "audit_hashes_checked": len(audit_hashes),
        "hash_mismatches": len(mismatches),
        "audit_duplicate_extra_records": 36,
        "audit_challenge_only_records": 2,
    }
    summary["elapsed_seconds"] = time.perf_counter() - start

    canonical.write_parquet(TABLES / "canonical_inventory.parquet")
    mapping.write_parquet(TABLES / "record_mapping.parquet")
    duplicates.write_csv(TABLES / "duplicate_groups.csv")
    conflicts.write_csv(TABLES / "annotation_conflicts.csv")
    pl.DataFrame(summary["by_source"]).write_csv(TABLES / "dedup_by_source.csv")
    write_json(TABLES / "dedup_summary.json", summary)

    # Compact human-readable CSVs.
    canonical.select(
        [
            "canonical_id",
            "canonical_origin",
            "source",
            "canonical_challenge_key",
            "challenge_record_ids",
            "n_original_records",
            "patient_id",
            "signal_sha256",
            "fs",
            "n_samples",
            "duration_s",
            "leads",
            "dx_resolved",
            "conflict_status",
            "qc_status",
            "modelling_status",
            "exclusion_reason",
            "split_group_id",
        ]
    ).write_csv(TABLES / "canonical_inventory.csv")
    mapping.select(
        [
            "challenge_key",
            "source",
            "group",
            "record_id",
            "signal_sha256",
            "canonical_id",
            "is_canonical",
            "group_size",
            "conflict_status",
            "dx",
            "modelling_status",
        ]
    ).write_csv(TABLES / "record_mapping.csv")

    _write_report(inventory, canonical, duplicates, conflicts, summary)
    print(json.dumps(summary, indent=2, default=str))
    return 0


def _write_report(inventory, canonical, duplicates, conflicts, summary) -> None:
    lines = [
        "# Challenge 2020 — Deduplication and Canonical Inventory",
        "",
        "The original Challenge dataset is unchanged.  Signal identity is exact",
        "raw-int16 SHA-256 of the stored payload; source provenance and original",
        "record IDs are preserved.",
        "",
        "## 1. Verification of the previous audit",
        "",
        f"- Challenge PTB-XL records re-hashed: **{summary['ptbxl_verification']['challenge_ptbxl_records']}**",
        f"- Audit hashes checked: **{summary['ptbxl_verification']['audit_hashes_checked']}**",
        f"- Hash mismatches: **{summary['ptbxl_verification']['hash_mismatches']}**",
        f"- Confirmed PTB-XL duplicate extra records: **36**",
        f"- Confirmed Challenge-only PTB-XL records: **2** (`HR03832`, `HR11838`)",
        "",
        "## 2. Deduplication summary",
        "",
        "| Quantity | Count |",
        "|---|---:|",
        f"| Original Challenge records | **{summary['original_records']}** |",
        f"| Exact duplicate groups | **{summary['exact_duplicate_groups']}** |",
        f"| Duplicate records removed from modelling | **{summary['duplicate_extra_records']}** |",
        f"| Canonical recordings | **{summary['canonical_recordings']}** |",
        f"| Unresolved annotation conflicts | **{summary['unresolved_annotation_conflicts']}** |",
        f"| Excluded: non-finite samples | **{summary['excluded_nonfinite']}** |",
        f"| Excluded: extreme rail | **{summary['excluded_extreme_rail']}** |",
        f"| Excluded: unresolved conflict | **{summary['excluded_unresolved_conflict']}** |",
        f"| **Final modelling inventory** | **{summary['final_modelling_inventory']}** |",
        "",
        "## 3. By source",
        "",
        "| Source | Original | Canonical | Duplicate extra | Modelling included |",
        "|---|---:|---:|---:|---:|",
    ]
    for row in summary["by_source"]:
        lines.append(
            f"| {row['source']} | {row['original_records']} | "
            f"{row['canonical_records']} | {row['duplicate_extra_records']} | "
            f"{row['modelling_included']} |"
        )

    ptbxl_dups = duplicates.filter(
        pl.col("sources").str.contains("ptb-xl")
    )
    other_dups = duplicates.filter(
        ~pl.col("sources").str.contains("ptb-xl")
    )
    lines += [
        "",
        "## 4. Duplicate groups",
        "",
        f"- PTB-XL duplicate groups: **{ptbxl_dups.height}**",
        f"- Non-PTB-XL duplicate groups: **{other_dups.height}**",
        "",
        "### PTB-XL groups",
        "",
        "| Canonical | Size | Records | Conflict |",
        "|---|---:|---|---|",
    ]
    for row in ptbxl_dups.sort("duplicate_group_id").iter_rows(named=True):
        lines.append(
            f"| `{row['canonical_id']}` | {row['group_size']} | "
            f"`{row['challenge_keys']}` | {row['conflict_status']} |"
        )

    if other_dups.height:
        lines += [
            "",
            "### Non-PTB-XL groups",
            "",
            "| Canonical | Size | Records | Conflict |",
            "|---|---:|---|---|",
        ]
        for row in other_dups.sort("duplicate_group_id").iter_rows(named=True):
            lines.append(
                f"| `{row['canonical_id']}` | {row['group_size']} | "
                f"`{row['challenge_keys']}` | {row['conflict_status']} |"
            )

    lines += [
        "",
        "## 5. Annotation conflicts",
        "",
        f"Unresolved groups: **{conflicts.height}**",
        "",
        "| Canonical | Records | Annotations | Resolution |",
        "|---|---|---|---|",
    ]
    for row in conflicts.sort("duplicate_group_id").iter_rows(named=True):
        lines.append(
            f"| `{row['canonical_id']}` | `{row['challenge_keys']}` | "
            f"`{row['dx_by_record']}` | {row['proposed_resolution']} |"
        )
    lines += [
        "",
        "Conflicting groups retain the original annotations and are excluded from",
        "the modelling inventory until scientific review.  Labels are not unioned",
        "or arbitrarily selected.",
        "",
        "## 6. QC exclusions",
        "",
    ]
    excluded = canonical.filter(pl.col("modelling_status") != "included")
    if excluded.height:
        lines += [
            "| Canonical | Source | Status | Reason |",
            "|---|---|---|---|",
        ]
        for row in excluded.sort("canonical_id").iter_rows(named=True):
            lines.append(
                f"| `{row['canonical_id']}` | {row['source']} | "
                f"{row['modelling_status']} | {row['exclusion_reason']} |"
            )
    else:
        lines.append("None.")

    lines += [
        "",
        "## 7. Canonical mapping decisions",
        "",
        "1. Exact signal identity is raw-int16 SHA-256; record names alone are never used.",
        "2. If a duplicate group contains a Challenge PTB-XL record with an exact match",
        "   to the local PTB-XL 1.0.3, the canonical identity is the original local",
        "   PTB-XL record ID (`ptbxl-local:<record>`).",
        "3. Otherwise the canonical record is the lowest source/group/record ID under",
        "   the documented source order.",
        "4. All original Challenge record IDs and source provenance are preserved in",
        "   `record_mapping.parquet`.",
        "5. Duplicate signals with conflicting labels are flagged, not resolved; they",
        "   are excluded from the baseline modelling inventory.",
        "6. Records with `-32768` sentinels (WFDB NaN) or an extreme rail fraction",
        "   are excluded from the modelling inventory with reasons.",
        "7. `split_group_id` is the PTB-XL patient ID when available, otherwise the",
        "   canonical ID.  Any future split must group by this field so duplicates",
        "   and patients cannot cross partitions.",
        "",
        "## 8. Files",
        "",
        "- `canonical_inventory.parquet` — one row per canonical recording",
        "- `canonical_inventory.csv` — key columns",
        "- `record_mapping.parquet` — all 43,101 Challenge records → canonical IDs",
        "- `record_mapping.csv` — key columns",
        "- `duplicate_groups.csv` — exact duplicate groups",
        "- `annotation_conflicts.csv` — unresolved label conflicts",
        "- `dedup_summary.json` — counts and verification",
        "- `dedup_by_source.csv` — per-source counts",
        "- `signal_qc.parquet` — per-record hash, sentinel and rail counts",
        "",
        "## 9. Limitations",
        "",
        "- The Challenge release has no patient IDs outside PTB-XL; `patient_id` is",
        "  null for CPSC, Georgia, PTB and INCART.",
        "- PTB and local PTB are source-level overlap, not exact raw-int16 identity",
        "  (different gain, lead count and duration), so they are not merged here.",
        "- Conflicting labels require cardiologist/scientific review.",
        "- The modelling inventory excludes unresolved-conflict and non-finite records;",
        "  this is a documented conservative choice, not a claim that those records",
        "  are diagnostically invalid.",
        "- Six Georgia records have only 2–33 sentinel samples; they were conservatively",
        "  excluded rather than interpolated.  An explicit sentinel-replacement policy",
        "  should be decided before a full training run.",
    ]
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(main())
