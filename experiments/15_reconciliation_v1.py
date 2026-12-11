"""Build the versioned reconciliation layer for Challenge 2020.

This script implements Phases 1-3, prepares the Phase 4-5 manual review
workbooks, builds a Phase 6 draft inventory, and records the Phase 7 scorer
adapter contract.  It never modifies original signals, annotations, the dedup
artifacts, the canonical inventory, or the 41,947-record modelling inventory.

Outputs are written under a new versioned directory:

    results/tables/challenge2020_reconciliation_v1/
    results/figures/challenge2020_reconciliation_v1/
    results/reports/challenge2020_reconciliation_v1.md
"""

from __future__ import annotations

import ast
import csv
import hashlib
import json
import random
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import polars as pl
import wfdb

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from ecg_ml.challenge2020 import (
    AUDIT_DIR,
    DATASET_ROOT,
    LEADS,
    PTBXL_ROOT,
    load_scored_codes,
)
from ecg_ml.reconciliation import (
    CANONICAL_MERGES,
    MAPPING_VERSION,
    canonical_name,
    canonical_to_evaluator,
    canonical_training_codes,
    load_evaluator_classes,
    load_label_mapping,
    map_original_codes,
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEDUP = PROJECT_ROOT / "results/tables/challenge2020_dedup"
RECON_AUDIT = PROJECT_ROOT / "results/tables/challenge2020_conflict_reconciliation"
TABLES = PROJECT_ROOT / "results/tables/challenge2020_reconciliation_v1"
FIGURES = PROJECT_ROOT / "results/figures/challenge2020_reconciliation_v1"
REPORT = PROJECT_ROOT / "results/reports/challenge2020_reconciliation_v1.md"

SEED = 20261209
WAVEFORM_CLASSES = ["427172004", "17338001", "284470004", "63593006"]
WAVEFORM_PER_STRATUM = 4
REVIEW_CHECKLIST = (
    "1) Confirm every retained diagnosis is supported by the waveform. "
    "2) Do not treat an omitted diagnosis as a negative. "
    "3) Distinguish complementary positives from incomplete annotation. "
    "4) Check source-specific coding conventions. "
    "5) Record genuine disagreement separately. "
    "6) Approve a union only when each diagnosis is independently valid."
)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def parse_json_list(value: object) -> list:
    if value in (None, "", "null"):
        return []
    if isinstance(value, list):
        return value
    return json.loads(str(value))


def parse_json_dict(value: object) -> dict:
    if value in (None, "", "null"):
        return {}
    if isinstance(value, dict):
        return value
    text = str(value)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        # PTB-XL scp_codes use Python-style single quotes.
        parsed = ast.literal_eval(text)
        if not isinstance(parsed, dict):
            raise
        return parsed


def fmt_labels(codes: list[str], label_map: dict[str, dict[str, str]]) -> str:
    parts = []
    for code in codes:
        abbreviation = label_map.get(code, {}).get("abbreviation", code)
        parts.append(f"{abbreviation} ({code})")
    return "; ".join(parts)


def write_json(path: Path, payload: object) -> None:
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")


# ---------------------------------------------------------------------------
# Phase 1: immutable baseline manifest
# ---------------------------------------------------------------------------
def build_baseline_manifest() -> dict:
    inputs = [
        DEDUP / "dedup_summary.json",
        DEDUP / "canonical_inventory.parquet",
        DEDUP / "duplicate_groups.csv",
        DEDUP / "annotation_conflicts.csv",
        DEDUP / "record_mapping.parquet",
        RECON_AUDIT / "conflict_audit.parquet",
        RECON_AUDIT / "reconciliation_summary.json",
        AUDIT_DIR / "record_inventory.csv",
    ]
    manifest = {
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "policy": (
            "Original signals, original annotations, dedup artifacts, and the "
            "41,947-record modelling inventory are immutable. This layer is additive."
        ),
        "inputs": [
            {
                "path": str(path.relative_to(PROJECT_ROOT)),
                "exists": path.exists(),
                "bytes": path.stat().st_size if path.exists() else None,
                "sha256": sha256_file(path) if path.exists() else None,
            }
            for path in inputs
        ],
    }
    write_json(TABLES / "baseline_manifest.json", manifest)
    return manifest


def verify_baseline_manifest(manifest: dict) -> dict:
    changed = []
    for item in manifest["inputs"]:
        path = PROJECT_ROOT / item["path"]
        current = sha256_file(path) if path.exists() else None
        if current != item["sha256"]:
            changed.append(
                {
                    "path": item["path"],
                    "expected_sha256": item["sha256"],
                    "current_sha256": current,
                }
            )
    result = {
        "verified_utc": datetime.now(timezone.utc).isoformat(),
        "unchanged": not changed,
        "changed": changed,
    }
    write_json(TABLES / "baseline_verification.json", result)
    return result


# ---------------------------------------------------------------------------
# Phase 2A: terminology mapping
# ---------------------------------------------------------------------------
def build_terminology_tables() -> tuple[pl.DataFrame, pl.DataFrame]:
    official = load_label_mapping()
    scored = load_scored_codes()
    canonical = canonical_training_codes(scored)
    canonical_set = set(canonical)

    rows = []
    for code in scored:
        meta = official.get(code, {})
        target = CANONICAL_MERGES.get(code, code)
        if code in CANONICAL_MERGES:
            policy = "merge_synonym"
            rationale = (
                "Official Challenge mapping treats the pair as the same diagnosis; "
                "the original code is retained in provenance."
            )
        elif code in {'713427006', '59118001'}:
            policy = "keep_separate"
            rationale = (
                "The official scorer treats CRBBB/RBBB as equivalent, but the project "
                "keeps them separate for training to preserve the complete/incomplete "
                "and source-specific distinction."
            )
        else:
            policy = "identity"
            rationale = "Scored class retained unchanged."
        rows.append(
            {
                "mapping_version": MAPPING_VERSION,
                "original_code": code,
                "original_abbreviation": meta.get("abbreviation", code),
                "original_description": meta.get("description", ""),
                "original_status": "scored",
                "canonical_training_code": target,
                "canonical_training_label": canonical_name(target, official),
                "canonical_in_training_space": target in canonical_set,
                "policy": policy,
                "rationale": rationale,
                "official_challenge_note": meta.get("notes", ""),
                "official_mapping_reference": "third_party/evaluation-2020/dx_mapping_scored.csv",
                "snomed_browser_url": f"https://browser.ihtsdotools.org/?perspective=full&conceptId1={code}",
            }
        )

    term = pl.DataFrame(rows)

    # Add the two synonym source codes explicitly if they are not already rows.
    # They are scored in the Challenge, so they normally are present; this keeps
    # the table robust if the official mapping changes.
    present = set(term["original_code"].to_list())
    extra = []
    for code, target in CANONICAL_MERGES.items():
        if code in present:
            continue
        meta = official.get(code, {})
        extra.append(
            {
                "mapping_version": MAPPING_VERSION,
                "original_code": code,
                "original_abbreviation": meta.get("abbreviation", code),
                "original_description": meta.get("description", ""),
                "original_status": meta.get("scored", "scored"),
                "canonical_training_code": target,
                "canonical_training_label": canonical_name(target, official),
                "canonical_in_training_space": target in canonical_set,
                "policy": "merge_synonym",
                "rationale": "Synonym merged into the canonical training label.",
                "official_challenge_note": meta.get("notes", ""),
                "official_mapping_reference": "third_party/evaluation-2020/dx_mapping_scored.csv",
                "snomed_browser_url": f"https://browser.ihtsdotools.org/?perspective=full&conceptId1={code}",
            }
        )
    if extra:
        term = pl.concat([term, pl.DataFrame(extra)], how="vertical_relaxed")

    term.write_csv(TABLES / "terminology_mapping.csv")

    merge_rows = []
    for target in sorted(set(CANONICAL_MERGES.values())):
        sources = [target] + [code for code, value in CANONICAL_MERGES.items() if value == target]
        merge_rows.append(
            {
                "mapping_version": MAPPING_VERSION,
                "canonical_code": target,
                "canonical_label": canonical_name(target, official),
                "source_codes": json.dumps(sources),
                "source_labels": json.dumps([official.get(code, {}).get("abbreviation", code) for code in sources]),
                "policy": "merge_synonym",
                "rule": "Map every source code to the canonical representative; preserve original code in provenance.",
            }
        )
    merges = pl.DataFrame(merge_rows)
    merges.write_csv(TABLES / "synonym_merge_rules.csv")
    return term, merges


# ---------------------------------------------------------------------------
# Phase 2B: reproducible waveform review package
# ---------------------------------------------------------------------------
def _plot_record(row: dict, output: Path) -> dict:
    header = DATASET_ROOT / str(row["header"])
    record = wfdb.rdrecord(str(header.with_suffix("")))
    signal = np.asarray(record.p_signal, dtype=float)
    fs = float(record.fs)
    # Center 10 s at native rate, matching the modelling convention; this is a
    # review display, not a diagnostic transformation.
    native_length = int(round(10.0 * fs))
    if signal.shape[0] > native_length:
        start = (signal.shape[0] - native_length) // 2
        signal = signal[start : start + native_length]
    t = np.arange(signal.shape[0]) / fs

    names = list(record.sig_name)
    order = [names.index(lead) for lead in LEADS if lead in names]
    if len(order) != 12:
        order = list(range(min(12, len(names))))
    plotted = signal[:, order]
    scale = float(np.nanpercentile(np.abs(plotted), 99.5))
    scale = max(scale, 0.1)

    fig, axes = plt.subplots(12, 1, figsize=(12, 14), sharex=True)
    for i, ax in enumerate(axes):
        if i < plotted.shape[1]:
            ax.plot(t, plotted[:, i], linewidth=0.7, color="black")
            ax.set_ylabel(LEADS[i] if i < len(LEADS) else str(i), rotation=0, labelpad=18)
        ax.set_ylim(-scale, scale)
        ax.grid(True, linewidth=0.3, alpha=0.5)
        ax.set_yticks([])
    axes[-1].set_xlabel("Time (s)")
    dx = row.get("dx_acronyms") or []
    fig.suptitle(
        f"{row['record_id']} | {row['source']} | {', '.join(dx) if dx else 'no labelled dx'}",
        fontsize=10,
    )
    fig.tight_layout(rect=(0, 0, 1, 0.98))
    output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output, dpi=120)
    plt.close(fig)
    return {
        "rendered": True,
        "fs": fs,
        "n_samples_plotted": int(signal.shape[0]),
        "duration_plotted_s": float(signal.shape[0] / fs),
        "display_scale_mv": scale,
    }


def build_waveform_review() -> tuple[pl.DataFrame, dict]:
    inventory = pl.read_csv(AUDIT_DIR / "record_inventory.csv", infer_schema_length=10000)
    records = []
    for row in inventory.iter_rows(named=True):
        dx = set(str(row["dx"]).split(",")) if row["dx"] else set()
        records.append({**row, "dx_set": dx})

    rng = random.Random(SEED)
    manifest_rows = []
    for code in WAVEFORM_CLASSES:
        subset = [r for r in records if code in r["dx_set"]]
        by_source: dict[str, list[dict]] = defaultdict(list)
        for row in subset:
            by_source[row["source"]].append(row)
        for source in sorted(by_source):
            candidates = sorted(by_source[source], key=lambda r: (r["group"], r["record_id"]))
            n = min(WAVEFORM_PER_STRATUM, len(candidates))
            selected = rng.sample(candidates, n)
            for row in selected:
                figure = FIGURES / "waveforms" / code / f"{source}__{row['record_id']}.png"
                render = {"rendered": False}
                try:
                    render = _plot_record(row, figure)
                except Exception as exc:  # keep the review package usable
                    render = {"rendered": False, "error": str(exc)}
                manifest_rows.append(
                    {
                        "sample_id": f"{code}::{source}::{row['record_id']}",
                        "class_code": code,
                        "class_abbreviation": load_label_mapping().get(code, {}).get("abbreviation", code),
                        "source": source,
                        "group": row["group"],
                        "record_id": row["record_id"],
                        "challenge_key": f"{source}/{row['group']}/{row['record_id']}",
                        "signal_path": str(row["signal"]),
                        "header_path": str(row["header"]),
                        "age": row["age"],
                        "sex": row["sex"],
                        "all_dx_codes": json.dumps(sorted(row["dx_set"])),
                        "all_dx_abbreviations": json.dumps(
                            [
                                load_label_mapping().get(dx, {}).get("abbreviation", dx)
                                for dx in sorted(row["dx_set"])
                            ]
                        ),
                        "figure_path": str(figure.relative_to(PROJECT_ROOT)) if render.get("rendered") else "",
                        "selection_seed": SEED,
                        "selection_stratum": f"{code}::{source}",
                        "rendered": bool(render.get("rendered")),
                        "render_error": render.get("error", ""),
                        "fs": render.get("fs"),
                        "duration_plotted_s": render.get("duration_plotted_s"),
                        "display_scale_mv": render.get("display_scale_mv"),
                    }
                )

    manifest = pl.DataFrame(manifest_rows)
    manifest.write_csv(TABLES / "waveform_review_manifest.csv")

    # HTML index
    html = [
        "<!doctype html><html><head><meta charset='utf-8'>",
        "<title>PVC/VPB and PAC/SVPB waveform review</title>",
        "<style>body{font-family:sans-serif;margin:24px}table{border-collapse:collapse;width:100%}",
        "td,th{border:1px solid #ccc;padding:4px;vertical-align:top;font-size:12px}",
        "img{max-width:640px}</style></head><body>",
        "<h1>PVC/VPB and PAC/SVPB waveform review</h1>",
        f"<p>Seed <code>{SEED}</code>. Records sampled within class × source strata. "
        "Each image shows 12 leads with a shared, record-specific symmetric scale.</p>",
        "<table><tr><th>Sample</th><th>Source</th><th>Record</th><th>Labels</th><th>Waveform</th></tr>",
    ]
    for row in manifest_rows:
        if row["figure_path"]:
            relative = Path(row["figure_path"]).relative_to("results")
            image = f"<img src='../../{relative}' alt='{row['sample_id']}'>"
        else:
            image = f"<em>not rendered: {row['render_error']}</em>"
        html.append(
            "<tr>"
            f"<td>{row['class_abbreviation']}</td>"
            f"<td>{row['source']}</td>"
            f"<td>{row['record_id']}</td>"
            f"<td>{', '.join(json.loads(row['all_dx_abbreviations']))}</td>"
            f"<td>{image}</td>"
            "</tr>"
        )
    html.append("</table></body></html>")
    (TABLES / "waveform_review.html").write_text("\n".join(html) + "\n", encoding="utf-8")

    summary = {
        "seed": SEED,
        "classes": WAVEFORM_CLASSES,
        "per_stratum": WAVEFORM_PER_STRATUM,
        "n_samples": len(manifest_rows),
        "n_rendered": int(sum(1 for row in manifest_rows if row["rendered"])),
        "by_class": dict(Counter(row["class_code"] for row in manifest_rows)),
        "by_source": dict(Counter(row["source"] for row in manifest_rows)),
    }
    write_json(TABLES / "waveform_review_summary.json", summary)
    return manifest, summary


# ---------------------------------------------------------------------------
# Phase 3: infer and document the SCP -> SNOMED mapping from PTB-XL
# ---------------------------------------------------------------------------
def _load_scp_descriptions() -> dict[str, str]:
    path = PTBXL_ROOT / "scp_statements.csv"
    descriptions = {}
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.reader(handle)
        next(reader)
        for row in reader:
            if row:
                descriptions[row[0]] = row[1] if len(row) > 1 else ""
    return descriptions


def build_scp_mapping() -> tuple[pl.DataFrame, dict[str, dict]]:
    official = load_label_mapping()
    descriptions = _load_scp_descriptions()

    inventory = pl.read_csv(AUDIT_DIR / "record_inventory.csv", infer_schema_length=10000)
    ptb = inventory.filter(pl.col("source") == "ptb-xl")
    labels = {
        row["record_id"]: set(str(row["dx"]).split(",")) if row["dx"] else set()
        for row in ptb.iter_rows(named=True)
    }

    matches: dict[str, int] = {}
    with (AUDIT_DIR / "overlap_ptbxl_matches.csv").open(newline="", encoding="utf-8-sig") as handle:
        for row in csv.DictReader(handle):
            matches[row["challenge_record"]] = int(str(row["existing_record"]).split("_")[0])

    meta = {
        int(row["ecg_id"]): row
        for row in pl.read_csv(PTBXL_ROOT / "ptbxl_database.csv").iter_rows(named=True)
    }

    from collections import Counter as _Counter

    scp_n: _Counter = _Counter()
    scp_labels: dict[str, _Counter] = defaultdict(_Counter)
    for record_id, ecg_id in matches.items():
        if record_id not in labels or ecg_id not in meta:
            continue
        scp = parse_json_dict(meta[ecg_id]["scp_codes"])
        for code in scp:
            scp_n[code] += 1
            for dx in labels[record_id]:
                scp_labels[code][dx] += 1

    rows = []
    lookup: dict[str, dict] = {}
    for code in sorted(scp_n):
        n = scp_n[code]
        counts = scp_labels[code]
        full = [dx for dx, count in counts.items() if count == n]
        if len(full) == 1:
            mapped = full[0]
            confidence = "verified_all_records"
            recall = 1.0
            exceptions = 0
        elif len(full) > 1:
            mapped = ""
            confidence = "ambiguous_all_records"
            recall = 1.0
            exceptions = 0
        elif counts:
            mapped, top_count = max(counts.items(), key=lambda item: item[1])
            recall = top_count / n
            exceptions = n - top_count
            if recall >= 0.99:
                confidence = "high_confidence_with_exceptions"
            else:
                mapped = ""
                confidence = "unmapped_or_not_deterministic"
        else:
            mapped = ""
            confidence = "unmapped_no_snomed_label"
            recall = 0.0
            exceptions = n

        snomed_meta = official.get(mapped, {})
        lookup[code] = {
            "scp_code": code,
            "scp_description": descriptions.get(code, ""),
            "snomed_code": mapped,
            "snomed_abbreviation": snomed_meta.get("abbreviation", ""),
            "snomed_description": snomed_meta.get("description", ""),
            "snomed_status": snomed_meta.get("scored", ""),
            "n_records_with_scp": n,
            "n_records_with_mapped_label": n - exceptions if mapped else 0,
            "recall": recall,
            "exceptions": exceptions,
            "mapping_confidence": confidence,
            "method": "Derived by exact co-occurrence across the 21,835 matched PTB-XL Challenge records.",
            "source": "ptbxl_database.csv scp_codes + Challenge #Dx headers",
        }
        rows.append(lookup[code])

    table = pl.DataFrame(rows)
    table.write_csv(TABLES / "ptbxl_scp_to_snomed.csv")

    summary = {
        "matched_records": len(matches),
        "scp_codes_total": len(rows),
        "verified_all_records": sum(1 for row in rows if row["mapping_confidence"] == "verified_all_records"),
        "high_confidence_with_exceptions": sum(
            1 for row in rows if row["mapping_confidence"] == "high_confidence_with_exceptions"
        ),
        "ambiguous": sum(1 for row in rows if row["mapping_confidence"] == "ambiguous_all_records"),
        "unmapped": sum(
            1
            for row in rows
            if row["mapping_confidence"] in {"unmapped_or_not_deterministic", "unmapped_no_snomed_label"}
        ),
    }
    write_json(TABLES / "ptbxl_scp_mapping_summary.json", summary)
    return table, lookup


# ---------------------------------------------------------------------------
# Phase 3: official PTB-XL conflict resolution
# ---------------------------------------------------------------------------
def build_ptbxl_resolution(scp_lookup: dict[str, dict]) -> tuple[pl.DataFrame, dict]:
    official = load_label_mapping()
    audit = pl.read_parquet(RECON_AUDIT / "conflict_audit.parquet")
    ptb = audit.filter(pl.col("sources").str.contains("ptb-xl"))
    meta = {
        int(row["ecg_id"]): row
        for row in pl.read_csv(PTBXL_ROOT / "ptbxl_database.csv").iter_rows(named=True)
    }

    rows = []
    for row in ptb.iter_rows(named=True):
        consensus = parse_json_dict(row["official_ptbxl_consensus_scp"])
        keep_id = row["official_ptbxl_keep_id"]
        if not consensus and keep_id is not None and int(keep_id) in meta:
            consensus = parse_json_dict(meta[int(keep_id)]["scp_codes"])

        mapped_codes: list[str] = []
        mapped_details = []
        unmapped: list[str] = []
        zero_likelihood: list[str] = []
        confidence_flags = []
        for scp_code, likelihood in consensus.items():
            mapped = scp_lookup.get(scp_code)
            if not mapped or not mapped["snomed_code"]:
                unmapped.append(scp_code)
                continue
            mapped_codes.append(mapped["snomed_code"])
            mapped_details.append(
                {
                    "scp_code": scp_code,
                    "likelihood": likelihood,
                    "snomed_code": mapped["snomed_code"],
                    "snomed_abbreviation": mapped["snomed_abbreviation"],
                    "mapping_confidence": mapped["mapping_confidence"],
                }
            )
            confidence_flags.append(mapped["mapping_confidence"])
            if float(likelihood) == 0.0:
                zero_likelihood.append(scp_code)

        mapped_meta = map_original_codes(mapped_codes)
        training_space = set(canonical_training_codes())
        proposed_training_space = [
            code for code in mapped_meta["canonical"] if code in training_space
        ]
        retained = None
        retained_record_id = (
            f"HR{int(keep_id):05d}" if keep_id is not None else None
        )
        records = [
            json.loads(record) if isinstance(record, str) else record
            for record in parse_json_list(row["records"])
        ]
        if retained_record_id:
            for record in records:
                if record.get("record_id") == retained_record_id:
                    retained = record
                    break
        if retained is None and keep_id is not None:
            for record in records:
                if record.get("ecg_id") == int(keep_id):
                    retained = record
                    break
        retained_labels = list(retained.get("dx", [])) if retained else []

        if unmapped or mapped_meta["unknown"]:
            status = "official_resolution_unresolved"
        else:
            status = "official_resolution_verified"

        if "unmapped_or_not_deterministic" in confidence_flags or "unmapped_no_snomed_label" in confidence_flags:
            mapping_confidence = "unresolved"
        elif "ambiguous_all_records" in confidence_flags:
            mapping_confidence = "ambiguous"
        elif "high_confidence_with_exceptions" in confidence_flags:
            mapping_confidence = "high_confidence_with_exceptions"
        else:
            mapping_confidence = "verified"

        notes = []
        if zero_likelihood:
            notes.append(
                "SCP likelihood 0.0 is treated as an unspecified/unknown likelihood, not as a negative; "
                "PTB-XL uses 0 for unknown likelihoods."
            )
        if unmapped:
            notes.append(f"Unmapped SCP codes: {', '.join(unmapped)}.")
        if mapped_meta["unscored_preserved"]:
            notes.append(
                "Mapped SNOMED codes outside the 27 scored classes are preserved in provenance: "
                + ", ".join(mapped_meta["unscored_preserved"])
                + "."
            )
        if mapping_confidence == "high_confidence_with_exceptions":
            notes.append("At least one SCP mapping was supported by >=99% but not 100% of matched records.")

        union = parse_json_list(row["union_labels"])
        rows.append(
            {
                "mapping_version": MAPPING_VERSION,
                "duplicate_group_id": row["duplicate_group_id"],
                "canonical_id": row["canonical_id"],
                "official_changelog_change": row["official_ptbxl_change"],
                "official_keep_ecg_id": keep_id,
                "official_keep_challenge_record": retained_record_id,
                "official_consensus_scp": json.dumps(consensus, sort_keys=True),
                "official_consensus_derived": row["official_ptbxl_consensus_derived"],
                "mapped_snomed_all": json.dumps(mapped_codes),
                "mapped_snomed_details": json.dumps(mapped_details, sort_keys=True),
                "mapped_snomed_abbreviations": json.dumps(
                    [official.get(code, {}).get("abbreviation", code) for code in mapped_codes]
                ),
                "unmapped_scp_codes": json.dumps(unmapped),
                "zero_likelihood_scp_codes": json.dumps(zero_likelihood),
                "unscored_snomed_preserved": json.dumps(mapped_meta["unscored_preserved"]),
                "proposed_canonical_snomed_all": json.dumps(mapped_meta["canonical"]),
                "proposed_canonical_snomed_abbreviations": json.dumps(
                    [canonical_name(code, official) for code in mapped_meta["canonical"]]
                ),
                "proposed_training_space_codes": json.dumps(proposed_training_space),
                "proposed_training_space_abbreviations": json.dumps(
                    [canonical_name(code, official) for code in proposed_training_space]
                ),
                "retained_record_challenge_labels": json.dumps(retained_labels),
                "retained_record_challenge_abbreviations": json.dumps(
                    [official.get(code, {}).get("abbreviation", code) for code in retained_labels]
                ),
                "original_union_labels": json.dumps(union),
                "original_union_abbreviations": json.dumps(
                    [official.get(code, {}).get("abbreviation", code) for code in union]
                ),
                "mapping_confidence": mapping_confidence,
                "status": status,
                "inclusion_status": "excluded_pending_approval",
                "manual_review_required": True,
                "review_notes": " ".join(notes),
                "evidence": row["evidence"],
            }
        )

    table = pl.DataFrame(rows)
    table.write_csv(TABLES / "ptbxl_official_resolution.csv")
    summary = {
        "groups_total": len(rows),
        "verified": sum(1 for row in rows if row["status"] == "official_resolution_verified"),
        "unresolved": sum(1 for row in rows if row["status"] == "official_resolution_unresolved"),
        "high_confidence_with_exceptions": sum(
            1 for row in rows if row["mapping_confidence"] == "high_confidence_with_exceptions"
        ),
        "by_mapping_confidence": dict(Counter(row["mapping_confidence"] for row in rows)),
    }
    write_json(TABLES / "ptbxl_official_resolution_summary.json", summary)
    return table, summary


# ---------------------------------------------------------------------------
# Phase 4-5: manual review workbooks
# ---------------------------------------------------------------------------
def build_review_workbooks() -> dict:
    official = load_label_mapping()
    audit = pl.read_parquet(RECON_AUDIT / "conflict_audit.parquet")
    canonical = pl.read_parquet(DEDUP / "canonical_inventory.parquet")
    canonical_by_id = {row["canonical_id"]: row for row in canonical.iter_rows(named=True)}
    ptbxl_by_id = {}
    ptbxl_path = TABLES / "ptbxl_official_resolution.csv"
    if ptbxl_path.exists():
        ptbxl_by_id = {
            row["canonical_id"]: row
            for row in pl.read_csv(ptbxl_path).iter_rows(named=True)
        }

    rows = []
    for row in audit.iter_rows(named=True):
        records = []
        for record in parse_json_list(row["records"]):
            records.append(json.loads(record) if isinstance(record, str) else record)
        annotations = " | ".join(
            f"{record.get('record_id', '?')} ({record.get('source', '?')}): "
            + ", ".join(record.get("dx_acronyms", []))
            for record in records
        )
        snomed_by_record = " | ".join(
            f"{record.get('record_id', '?')}: "
            + (", ".join(record.get("dx", [])) or "none")
            for record in records
        )
        record_ids = [record.get("record_id", "") for record in records]
        sources = sorted({record.get("source", "") for record in records})
        union_codes = parse_json_list(row["union_labels"])
        shared_codes = parse_json_list(row["shared_labels"])
        differing_codes = parse_json_list(row["differing_labels"])
        candidate_codes = parse_json_list(row["candidate_composite"]) if row["candidate_composite"] else []
        inv = canonical_by_id.get(row["canonical_id"], {})
        if row["status"] == "official_consensus_available":
            review_bucket = "ptbxl_official"
        else:
            review_bucket = {
                "compatible_complementary": "compatible",
                "hierarchical_or_granularity": "hierarchical",
                "unclear_or_alternative": "alternative",
                "potentially_contradictory": "contradictory",
                "unclear_unknown_code": "unknown",
            }.get(row["classification"], row["classification"])

        ptbxl_row = ptbxl_by_id.get(row["canonical_id"], {})
        rows.append(
            {
                "review_bucket": review_bucket,
                "duplicate_group_id": row["duplicate_group_id"],
                "canonical_id": row["canonical_id"],
                "record_ids": json.dumps(record_ids),
                "sources": json.dumps(sources),
                "n_records": row["n_records"],
                "original_annotations": annotations,
                "original_snomed_by_record": snomed_by_record,
                "shared_snomed": json.dumps(shared_codes),
                "union_snomed": json.dumps(union_codes),
                "differing_snomed": json.dumps(differing_codes),
                "shared_labels": json.dumps(
                    [official.get(code, {}).get("abbreviation", code) for code in shared_codes]
                ),
                "union_labels": json.dumps(
                    [official.get(code, {}).get("abbreviation", code) for code in union_codes]
                ),
                "differing_labels": json.dumps(
                    [official.get(code, {}).get("abbreviation", code) for code in differing_codes]
                ),
                "relation_pairs": row["relation_pairs"],
                "candidate_composite": row["candidate_composite"],
                "candidate_composite_names": json.dumps(
                    [official.get(code, {}).get("abbreviation", code) for code in candidate_codes]
                ),
                "proposed_action": row["proposed_action"],
                "evidence": row["evidence"],
                "signal_path": inv.get("signal_path", ""),
                "header_path": inv.get("header_path", ""),
                "patient_id": inv.get("patient_id"),
                "waveform_reference": inv.get("signal_path", ""),
                "review_checklist": REVIEW_CHECKLIST,
                "review_decision": "",
                "approved_composite_labels": "",
                "reviewer": "",
                "review_date": "",
                "reviewer_notes": "",
                "inclusion_status": "excluded_pending_review",
                "ptbxl_official_consensus_scp": ptbxl_row.get("official_consensus_scp", ""),
                "ptbxl_mapped_snomed": ptbxl_row.get("mapped_snomed_abbreviations", ""),
                "ptbxl_proposed_snomed_all": ptbxl_row.get("proposed_canonical_snomed_abbreviations", ""),
                "ptbxl_proposed_training_space": ptbxl_row.get("proposed_training_space_abbreviations", ""),
                "ptbxl_unscored_preserved": ptbxl_row.get("unscored_snomed_preserved", ""),
                "ptbxl_mapping_confidence": ptbxl_row.get("mapping_confidence", ""),
                "ptbxl_resolution_status": ptbxl_row.get("status", ""),
                "ptbxl_review_notes": ptbxl_row.get("review_notes", ""),
            }
        )

    combined = pl.DataFrame(rows)
    combined.write_csv(TABLES / "review_workbook_all_357.csv")

    buckets = {
        "compatible": "review_workbook_compatible.csv",
        "hierarchical": "review_workbook_hierarchical.csv",
        "alternative": "review_workbook_alternative.csv",
        "ptbxl_official": "review_workbook_ptbxl_official.csv",
        "contradictory": "review_workbook_contradictory.csv",
        "unknown": "review_workbook_unknown.csv",
    }
    counts = {}
    for bucket, filename in buckets.items():
        subset = combined.filter(pl.col("review_bucket") == bucket)
        subset.write_csv(TABLES / filename)
        counts[bucket] = subset.height

    summary = {
        "total_groups": combined.height,
        "buckets": counts,
        "files": {bucket: filename for bucket, filename in buckets.items()},
        "instruction": (
            "The user performs manual adjudication. This script does not approve any union. "
            "Every group remains excluded until review_decision is recorded and reviewed."
        ),
    }
    write_json(TABLES / "review_workbook_summary.json", summary)

    readme = [
        "# Manual review workbook — 357 conflicting duplicate groups",
        "",
        "These files are prepared for manual adjudication. No group has been approved or",
        "reintegrated. The original annotations and signal paths are preserved.",
        "",
        "| Bucket | Groups | File |",
        "|---|---:|---|",
        f"| compatible (non-PTB-XL) | {counts.get('compatible', 0)} | `review_workbook_compatible.csv` |",
        f"| hierarchical (non-PTB-XL) | {counts.get('hierarchical', 0)} | `review_workbook_hierarchical.csv` |",
        f"| alternative (non-PTB-XL) | {counts.get('alternative', 0)} | `review_workbook_alternative.csv` |",
        f"| PTB-XL official resolution | {counts.get('ptbxl_official', 0)} | `review_workbook_ptbxl_official.csv` |",
        f"| contradictory | {counts.get('contradictory', 0)} | `review_workbook_contradictory.csv` |",
        f"| unknown | {counts.get('unknown', 0)} | `review_workbook_unknown.csv` |",
        "",
        "## Review rules",
        "",
        "A union is approved only when every retained diagnosis is independently supported",
        "as a valid positive annotation for the same recording. Do not infer that an omitted",
        "diagnosis is negative. Do not approve a union merely because the diagnoses can",
        "coexist clinically. Alternative rhythm interpretations must not be unioned.",
        "",
        "## Columns",
        "",
        "- `original_annotations`: per-record original label abbreviations.",
        "- `original_snomed_by_record`: per-record original SNOMED codes.",
        "- `shared_snomed`, `union_snomed`, `differing_snomed`: original code sets.",
        "- `candidate_composite` / `candidate_composite_names`: rule-based candidate codes",
        "  and mapped names; not an approval.",
        "- `waveform_reference`: relative signal path under the Challenge dataset root.",
        "- `review_decision`: record one of `approve_union`, `keep_original`, `exclude`, `unresolved`.",
        "- `approved_composite_labels`: explicit codes/abbreviations if approved.",
        "- `reviewer`, `review_date`, `reviewer_notes`: adjudication provenance.",
        "- `ptbxl_*`: official SCP consensus, mapped SNOMED, training-space subset,",
        "  unscored preserved labels, mapping confidence and status (PTB-XL groups only).",
        "",
        "For the 14 PTB-XL groups, `ptbxl_official_resolution.csv` is the authoritative",
        "mapping table; the workbook repeats the key fields for review convenience.",
        "",
        "The full checklist is repeated in the `review_checklist` column.",
    ]
    (TABLES / "review_workbook_README.md").write_text("\n".join(readme) + "\n", encoding="utf-8")
    return summary


# ---------------------------------------------------------------------------
# Phase 6: draft reconciled inventory and prevalence tables
# ---------------------------------------------------------------------------
def _audit_status(row: dict) -> str:
    if row["status"] == "official_consensus_available":
        return "official_resolution_verified"
    return {
        "compatible_complementary": "compatible_review_pending",
        "hierarchical_or_granularity": "hierarchical_review_pending",
        "unclear_or_alternative": "alternative_interpretation",
        "potentially_contradictory": "contradictory",
        "unclear_unknown_code": "unresolved_provenance",
    }.get(row["classification"], "unresolved_provenance")


def build_reconciled_inventory() -> tuple[pl.DataFrame, dict]:
    official = load_label_mapping()
    canonical = pl.read_parquet(DEDUP / "canonical_inventory.parquet")
    audit = pl.read_parquet(RECON_AUDIT / "conflict_audit.parquet")
    audit_by_id = {row["canonical_id"]: row for row in audit.iter_rows(named=True)}
    canonical_set = set(canonical_training_codes())
    ptbxl_status = {}
    ptbxl_path = TABLES / "ptbxl_official_resolution.csv"
    if ptbxl_path.exists():
        ptbxl_status = {
            row["canonical_id"]: row["status"]
            for row in pl.read_csv(ptbxl_path).iter_rows(named=True)
        }

    rows = []
    for row in canonical.iter_rows(named=True):
        labels = parse_json_list(row["dx_resolved"])
        mapped = map_original_codes(labels)
        conflict = row["conflict_status"] == "conflict"
        audit_row = audit_by_id.get(row["canonical_id"]) if conflict else None

        if conflict and audit_row is not None:
            reconciliation_status = _audit_status(audit_row)
            if row["canonical_id"] in ptbxl_status:
                reconciliation_status = ptbxl_status[row["canonical_id"]]
            reconciliation_policy = audit_row["proposed_action"]
            candidate = audit_row["candidate_composite"]
            manual = bool(audit_row["manual_review_required"])
            evidence = audit_row["evidence"]
            canonical_training_labels = None
        else:
            reconciliation_status = "not_affected"
            reconciliation_policy = "Existing dedup policy; no conflict."
            candidate = None
            manual = False
            evidence = ""
            canonical_training_labels = [
                code for code in mapped["canonical"] if code in canonical_set
            ]

        if row["modelling_status"] == "included":
            inclusion_status = "included"
        elif conflict:
            inclusion_status = "excluded_pending_reconciliation"
        else:
            inclusion_status = row["modelling_status"]

        rows.append(
            {
                "inventory_version": f"{MAPPING_VERSION}-draft",
                "canonical_id": row["canonical_id"],
                "canonical_origin": row["canonical_origin"],
                "source": row["source"],
                "canonical_challenge_key": row["canonical_challenge_key"],
                "canonical_challenge_record_id": row["canonical_challenge_record_id"],
                "patient_id": row["patient_id"],
                "signal_sha256": row["signal_sha256"],
                "signal_path": row["signal_path"],
                "header_path": row["header_path"],
                "original_labels": json.dumps(mapped["original"]),
                "original_label_abbreviations": json.dumps(
                    [official.get(code, {}).get("abbreviation", code) for code in mapped["original"]]
                ),
                "canonical_training_labels": (
                    json.dumps(canonical_training_labels)
                    if canonical_training_labels is not None
                    else None
                ),
                "canonical_training_abbreviations": (
                    json.dumps([canonical_name(code, official) for code in canonical_training_labels])
                    if canonical_training_labels is not None
                    else None
                ),
                "unscored_preserved": json.dumps(mapped["unscored_preserved"]),
                "unknown_labels": json.dumps(mapped["unknown"]),
                "conflict_status": row["conflict_status"],
                "modelling_status": row["modelling_status"],
                "reconciliation_status": reconciliation_status,
                "reconciliation_policy": reconciliation_policy,
                "candidate_composite": candidate,
                "manual_review_required": manual,
                "inclusion_status": inclusion_status,
                "evidence_refs": evidence,
                "mapping_version": MAPPING_VERSION,
            }
        )

    table = pl.DataFrame(
        rows, infer_schema_length=max(len(rows), 1), strict=False
    )
    table.write_parquet(TABLES / "canonical_inventory_reconciled_v1_draft.parquet")
    table.write_csv(TABLES / "canonical_inventory_reconciled_v1_draft.csv")

    summary = {
        "inventory_version": f"{MAPPING_VERSION}-draft",
        "records_total": table.height,
        "by_inclusion_status": dict(Counter(table["inclusion_status"].to_list())),
        "by_reconciliation_status": dict(Counter(table["reconciliation_status"].to_list())),
        "by_source": dict(Counter(table["source"].to_list())),
        "original_modelling_inventory_unchanged": 41947,
        "note": (
            "Draft only. Conflicting groups remain excluded; no group has been reintegrated. "
            "The original 41,947-record inventory is unchanged."
        ),
    }
    write_json(TABLES / "reconciled_inventory_summary.json", summary)
    return table, summary


def build_prevalence_tables() -> dict:
    official = load_label_mapping()
    canonical = pl.read_parquet(DEDUP / "canonical_inventory.parquet")
    included = canonical.filter(pl.col("modelling_status") == "included")
    scored = load_scored_codes()
    scored_set = set(scored)
    canonical_codes = canonical_training_codes(scored)

    original_support = Counter()
    canonical_support = Counter()
    source_rows = []
    unscored = Counter()
    unknown = Counter()
    unscored_sources: dict[str, Counter] = defaultdict(Counter)
    unknown_sources: dict[str, Counter] = defaultdict(Counter)
    synonym_pairs = {
        "PVC": ("427172004", "17338001"),
        "PAC": ("284470004", "63593006"),
    }
    synonym_stats = {name: Counter() for name in synonym_pairs}
    merge_cooc: dict[str, dict[str, Counter]] = {
        name: defaultdict(Counter) for name in synonym_pairs
    }

    per_source = defaultdict(
        lambda: {
            "records": 0,
            "with_scored": 0,
            "scored_positives": 0,
            "canonical_with_scored": 0,
            "canonical_positives": 0,
            "with_unscored": 0,
        }
    )

    for row in included.iter_rows(named=True):
        labels = parse_json_list(row["dx_resolved"])
        mapped = map_original_codes(labels)
        source = row["source"]
        per_source[source]["records"] += 1
        if any(code in scored_set for code in mapped["original"]):
            per_source[source]["with_scored"] += 1
        per_source[source]["scored_positives"] += sum(1 for code in set(mapped["original"]) if code in scored_set)
        canonical_on_record = set(mapped["canonical"]) & set(canonical_codes)
        if canonical_on_record:
            per_source[source]["canonical_with_scored"] += 1
        per_source[source]["canonical_positives"] += len(canonical_on_record)
        if mapped["unscored_preserved"]:
            per_source[source]["with_unscored"] += 1
        for code in set(mapped["original"]):
            if code in scored_set:
                original_support[code] += 1
            elif code in official:
                unscored[code] += 1
                unscored_sources[code][source] += 1
            else:
                unknown[code] += 1
                unknown_sources[code][source] += 1
        for code in set(mapped["canonical"]):
            if code in set(canonical_codes):
                canonical_support[code] += 1
        canonical_on_record = set(mapped["canonical"])
        for name, (primary, synonym) in synonym_pairs.items():
            has_primary = primary in labels
            has_synonym = synonym in labels
            synonym_stats[name][primary] += int(has_primary)
            synonym_stats[name][synonym] += int(has_synonym)
            synonym_stats[name]["both"] += int(has_primary and has_synonym)
            synonym_stats[name]["union"] += int(has_primary or has_synonym)
            for other in canonical_codes:
                if other == primary or other not in canonical_on_record:
                    continue
                merge_cooc[name][other]["primary"] += int(has_primary)
                merge_cooc[name][other]["synonym"] += int(has_synonym)
                merge_cooc[name][other]["union"] += int(has_primary or has_synonym)

    n = included.height
    original_rows = []
    for code in scored:
        meta = official.get(code, {})
        original_rows.append(
            {
                "space": "original",
                "class_code": code,
                "abbreviation": meta.get("abbreviation", code),
                "description": meta.get("description", ""),
                "positive_records": original_support[code],
                "prevalence_pct": 100.0 * original_support[code] / n,
            }
        )
    canonical_rows = []
    for code in canonical_codes:
        meta = official.get(code, {})
        canonical_rows.append(
            {
                "space": "canonical_training",
                "class_code": code,
                "abbreviation": canonical_name(code, official),
                "description": meta.get("description", ""),
                "positive_records": canonical_support[code],
                "prevalence_pct": 100.0 * canonical_support[code] / n,
            }
        )
    prevalence = pl.DataFrame(original_rows + canonical_rows)
    prevalence.write_csv(TABLES / "class_prevalence_before_after.csv")

    merge_rows = []
    for name, (primary, synonym) in synonym_pairs.items():
        merge_rows.append(
            {
                "canonical_label": name,
                "primary_code": primary,
                "primary_label": official.get(primary, {}).get("abbreviation", primary),
                "primary_support": original_support[primary],
                "synonym_code": synonym,
                "synonym_label": official.get(synonym, {}).get("abbreviation", synonym),
                "synonym_support": original_support[synonym],
                "both_support": synonym_stats[name]["both"],
                "union_support": synonym_stats[name]["union"],
                "canonical_support_after": canonical_support[primary],
            }
        )
    pl.DataFrame(merge_rows).write_csv(TABLES / "synonym_merge_impact.csv")

    merge_cooc_rows = []
    for name, (primary, synonym) in synonym_pairs.items():
        for other, counts in sorted(merge_cooc[name].items()):
            merge_cooc_rows.append(
                {
                    "canonical_label": name,
                    "other_code": other,
                    "other_label": canonical_name(other, official),
                    "primary_and_other": counts["primary"],
                    "synonym_and_other": counts["synonym"],
                    "union_and_other_after": counts["union"],
                }
            )
    pl.DataFrame(merge_cooc_rows).write_csv(TABLES / "cooccurrence_merge_impact.csv")

    source_rows = [
        {
            "source": source,
            **values,
            "pct_with_scored": 100.0 * values["with_scored"] / values["records"] if values["records"] else 0.0,
        }
        for source, values in sorted(per_source.items())
    ]
    pl.DataFrame(source_rows).write_csv(TABLES / "source_counts_before_after.csv")

    def _label_rows(counter, sources):
        rows = []
        for code, count in counter.most_common():
            meta = official.get(code, {})
            rows.append(
                {
                    "code": code,
                    "abbreviation": meta.get("abbreviation", code),
                    "description": meta.get("description", ""),
                    "status": meta.get("scored", "unknown"),
                    "count": count,
                    "sources": json.dumps(dict(sources[code], sort_keys=True)),
                }
            )
        return rows

    unscored_rows = _label_rows(unscored, unscored_sources)
    unknown_rows = _label_rows(unknown, unknown_sources)
    pl.DataFrame(unscored_rows).write_csv(TABLES / "unscored_labels.csv")
    pl.DataFrame(unknown_rows).write_csv(TABLES / "unknown_labels.csv")

    # Canonical co-occurrence, long format.
    cooc = Counter()
    for row in included.iter_rows(named=True):
        codes = [code for code in map_original_codes(parse_json_list(row["dx_resolved"]))["canonical"] if code in set(canonical_codes)]
        unique = sorted(set(codes))
        for i, a in enumerate(unique):
            for b in unique[i + 1 :]:
                cooc[(a, b)] += 1
    cooc_rows = [
        {
            "class_a": a,
            "class_a_label": canonical_name(a, official),
            "class_b": b,
            "class_b_label": canonical_name(b, official),
            "cooccurrence": count,
        }
        for (a, b), count in sorted(cooc.items(), key=lambda item: (-item[1], item[0]))
    ]
    pl.DataFrame(cooc_rows).write_csv(TABLES / "canonical_class_cooccurrence.csv")

    summary = {
        "records_scored": n,
        "original_classes": len(scored),
        "canonical_classes": len(canonical_codes),
        "original_total_positive_labels": sum(original_support.values()),
        "canonical_total_positive_labels": sum(canonical_support.values()),
        "synonym_merge": merge_rows,
        "unscored_code_count": len(unscored_rows),
        "unscored_positive_labels": sum(unscored.values()),
        "unknown_code_count": len(unknown_rows),
        "unknown_positive_labels": sum(unknown.values()),
    }
    write_json(TABLES / "prevalence_summary.json", summary)
    return summary


# ---------------------------------------------------------------------------
# Label provenance by source
# ---------------------------------------------------------------------------
def build_source_label_provenance() -> dict:
    inventory = pl.read_csv(AUDIT_DIR / "record_inventory.csv", infer_schema_length=10000)
    source_counts = Counter(inventory["source"].to_list())

    ptbxl_meta = pl.read_csv(PTBXL_ROOT / "ptbxl_database.csv")
    matches: list[int] = []
    with (AUDIT_DIR / "overlap_ptbxl_matches.csv").open(newline="", encoding="utf-8-sig") as handle:
        for row in csv.DictReader(handle):
            matches.append(int(str(row["existing_record"]).split("_")[0]))
    by_ecg = {
        int(row["ecg_id"]): row for row in ptbxl_meta.iter_rows(named=True)
    }
    weighted = [by_ecg[ecg_id] for ecg_id in matches if ecg_id in by_ecg]
    n_weighted = len(weighted)
    n_local = ptbxl_meta.height
    n_challenge = source_counts.get("ptb-xl", n_weighted + 2)
    n_unique = len(set(ecg_id for ecg_id in matches if ecg_id in by_ecg))

    def count_true(column: str) -> int:
        return sum(1 for row in weighted if bool(row[column]))

    def count_false(column: str) -> int:
        return sum(1 for row in weighted if not bool(row[column]))

    def pct(value: int) -> float:
        return 100.0 * value / n_weighted if n_weighted else 0.0

    initial_auto_true = count_true("initial_autogenerated_report")
    initial_auto_false = count_false("initial_autogenerated_report")
    validated_true = count_true("validated_by_human")
    validated_false = count_false("validated_by_human")
    second_opinion_true = count_true("second_opinion")
    validated_by_nonnull = sum(1 for row in weighted if row["validated_by"] is not None)
    folds_9_10 = sum(1 for row in weighted if int(row["strat_fold"]) in (9, 10))

    ptbxl_rows = [
        {
            "metric": "local_ptbxl_1_0_3_records",
            "count": n_local,
            "denominator": n_local,
            "percent": 100.0,
            "notes": "Local PTB-XL 1.0.3 release.",
        },
        {
            "metric": "challenge_ptbxl_records_total",
            "count": n_challenge,
            "denominator": n_challenge,
            "percent": 100.0,
            "notes": "All Challenge PTB-XL records.",
        },
        {
            "metric": "challenge_ptbxl_records_matched_to_local",
            "count": n_weighted,
            "denominator": n_challenge,
            "percent": 100.0 * n_weighted / n_challenge if n_challenge else 0.0,
            "notes": "Challenge PTB-XL records with a matching local ecg_id.",
        },
        {
            "metric": "unique_local_records_in_challenge_subset",
            "count": n_unique,
            "denominator": n_local,
            "percent": 100.0 * n_unique / n_local if n_local else 0.0,
            "notes": "All local PTB-XL records appear in the Challenge subset.",
        },
        {
            "metric": "initial_autogenerated_report_true",
            "count": initial_auto_true,
            "denominator": n_weighted,
            "percent": pct(initial_auto_true),
            "notes": "Initial report generated by the ECG device.",
        },
        {
            "metric": "initial_autogenerated_report_false",
            "count": initial_auto_false,
            "denominator": n_weighted,
            "percent": pct(initial_auto_false),
            "notes": "No indication of an automatically generated initial report.",
        },
        {
            "metric": "validated_by_human_true",
            "count": validated_true,
            "denominator": n_weighted,
            "percent": pct(validated_true),
            "notes": "PTB-XL conservative human-validation flag.",
        },
        {
            "metric": "validated_by_human_false",
            "count": validated_false,
            "denominator": n_weighted,
            "percent": pct(validated_false),
            "notes": "Not certainly human-validated; not proof of a purely machine label.",
        },
        {
            "metric": "second_opinion_true",
            "count": second_opinion_true,
            "denominator": n_weighted,
            "percent": pct(second_opinion_true),
            "notes": "A second, potentially deviating cardiologist opinion is recorded.",
        },
        {
            "metric": "validated_by_nonnull",
            "count": validated_by_nonnull,
            "denominator": n_weighted,
            "percent": pct(validated_by_nonnull),
            "notes": "A validating cardiologist identifier is present.",
        },
        {
            "metric": "strat_fold_9_or_10",
            "count": folds_9_10,
            "denominator": n_weighted,
            "percent": pct(folds_9_10),
            "notes": "PTB-XL higher-label-quality folds with at least one human evaluation.",
        },
        {
            "metric": "challenge_only_records_not_in_local_1_0_3",
            "count": 2,
            "denominator": n_challenge,
            "percent": 100.0 * 2 / n_challenge if n_challenge else 0.0,
            "notes": "HR03832 and HR11838; not present in local PTB-XL 1.0.3.",
        },
    ]
    pl.DataFrame(ptbxl_rows).write_csv(TABLES / "ptbxl_label_provenance_counts.csv")

    sources = [
        {
            "source": "ptb-xl",
            "challenge_records": source_counts.get("ptb-xl", 0),
            "challenge_label_provenance": (
                "Mixed human/machine. About 67% human cardiologist initial report, 31% "
                "machine/ECG-device initial report, 2% no initial report. About 74% "
                "certainly human-validated and 26% not certainly validated. Folds 9-10 "
                "have higher label quality. The Challenge uses 1.0.1-era SCP labels "
                "projected to SNOMED."
            ),
            "outside_challenge_labelling": (
                "PTB-XL 1.0.3 retains SCP-ECG statements, likelihoods, validated_by, "
                "second_opinion, initial_autogenerated_report and validated_by_human. "
                "Versions 1.0.2/1.0.3 removed duplicate signals and published consensus "
                "labels for duplicates."
            ),
            "key_difference": (
                "The Challenge does not apply the 1.0.2/1.0.3 duplicate removal or "
                "consensus labels; it uses a coarser SNOMED projection of the older "
                "1.0.1-era labels."
            ),
            "evidence_confidence": "verified_official",
            "evidence_refs": (
                "PhysioNet PTB-XL 1.0.3; Wagner et al. 2020 Scientific Data; "
                "ptbxl_v102_changelog.txt; ptbxl_v103_changelog.txt"
            ),
            "notes": (
                f"Challenge subset: {n_weighted} matched records; "
                f"{initial_auto_true} ({pct(initial_auto_true):.1f}%) initial machine report; "
                f"{validated_false} ({pct(validated_false):.1f}%) not certainly human-validated; "
                f"{second_opinion_true} second opinions; {folds_9_10} records in folds 9-10."
            ),
        },
        {
            "source": "ptb",
            "challenge_records": source_counts.get("ptb", 0),
            "challenge_label_provenance": (
                "Clinical diagnostic summaries written in a cardiology department; human "
                "clinical labels, not machine labels. The Challenge maps the diagnoses to "
                "SNOMED."
            ),
            "outside_challenge_labelling": (
                "Full PTB Diagnostic ECG Database: 549 records from 294 subjects, 15 leads, "
                "detailed clinical summaries including history, infarction details, "
                "catheterization, ventriculography, echocardiography and haemodynamics."
            ),
            "key_difference": (
                "The Challenge uses a 516-record, 12-lead subset with a SNOMED projection; "
                "the free-text clinical detail is not preserved as labels."
            ),
            "evidence_confidence": "verified_source_documentation",
            "evidence_refs": "PhysioNet PTB Diagnostic ECG Database 1.0.0",
            "notes": "Exact annotation/adjudication protocol is not stated in the Challenge release.",
        },
        {
            "source": "st_petersburg_incart",
            "challenge_records": source_counts.get("st_petersburg_incart", 0),
            "challenge_label_provenance": (
                "Record-level diagnoses clinically confirmed by enzyme assays, coronary "
                "angiography, electrophysiological study or pressure monitoring where "
                "needed. Beat annotations were automatic plus manual correction, but the "
                "Challenge labels are the record diagnoses, not the beat annotations."
            ),
            "outside_challenge_labelling": (
                "Full INCART: 75 records from 32 Holter records, 30 minutes each, 12 leads, "
                "over 175,000 beat annotations; record diagnoses are in the headers and "
                "files-patients-diagnoses.txt."
            ),
            "key_difference": (
                "The Challenge uses 74 records and the record-level diagnoses mapped to "
                "SNOMED; the beat annotations are not the label source."
            ),
            "evidence_confidence": "verified_source_documentation",
            "evidence_refs": "PhysioNet St Petersburg INCART 1.0.0",
            "notes": "Do not confuse automatic+manual beat annotations with the record labels.",
        },
        {
            "source": "cpsc_2018",
            "challenge_records": source_counts.get("cpsc_2018", 0),
            "challenge_label_provenance": (
                "Human expert/cardiologist annotation. Secondary descriptions commonly "
                "report two cardiologists, sometimes with additional review. The Challenge "
                "preserves the original labels and maps them to SNOMED."
            ),
            "outside_challenge_labelling": (
                "CPSC 2018 public training set: 6,877 records, 9 classes, with its own hidden "
                "test set. The underlying labels are the same reference diagnoses."
            ),
            "key_difference": (
                "The Challenge adds SNOMED encoding; the CPSC 2018 hidden test set is "
                "sequestered and is not part of the public Challenge training data."
            ),
            "evidence_confidence": "medium_high",
            "evidence_refs": (
                "CPSC 2018 (Liu et al. 2018); Challenge 2020 data page and paper. "
                "Original paper text was not directly retrieved; exact reader count is not "
                "verified from the Challenge release."
            ),
            "notes": "Human annotation is well supported; the exact adjudication protocol is not documented in the release.",
        },
        {
            "source": "cpsc_2018_extra",
            "challenge_records": source_counts.get("cpsc_2018_extra", 0),
            "challenge_label_provenance": (
                "Same CPSC 2018 source and annotation process. CPSC-Extra is unused CPSC "
                "2018 data, explicitly not the CPSC 2018 test data."
            ),
            "outside_challenge_labelling": (
                "CPSC-Extra is not part of the original CPSC 2018 public training set. It "
                "shares the CPSC source but its annotation protocol is less explicitly "
                "documented."
            ),
            "key_difference": (
                "The Challenge exposes this unused CPSC data as a separate training source."
            ),
            "evidence_confidence": "medium",
            "evidence_refs": "Challenge 2020 data page; CPSC 2018",
            "notes": "Treat as CPSC-source labels with less independent provenance documentation.",
        },
        {
            "source": "georgia",
            "challenge_records": source_counts.get("georgia", 0),
            "challenge_label_provenance": (
                "Likely machine-generated 12SL labels, possibly human-overread. The Challenge "
                "paper warns that some databases have human-overread machine labels but does "
                "not name them. G12EC comes from the Emory MUSE ecosystem. The G12EC release "
                "exposes only one SNOMED label set with no per-record provenance flag."
            ),
            "outside_challenge_labelling": (
                "There is no separate public G12EC release outside the Challenge. The full "
                "20,672 records were split across the 2020/2021 Challenges. The underlying "
                "Emory MUSE data has separate 12SL software labels and physician overreads "
                "(documented in the later Harvard-Emory ECG Database), but G12EC does not "
                "expose that split."
            ),
            "key_difference": (
                "G12EC provides one SNOMED label set without record-level provenance; the "
                "underlying Emory source has richer separate machine and physician labels."
            ),
            "evidence_confidence": "medium_low_inference",
            "evidence_refs": (
                "Challenge 2020 data page and paper; Challenge 2021 paper; "
                "Harvard-Emory ECG Database (MUSE/12SL documentation)"
            ),
            "notes": (
                "This is an inference, not an official per-source statement. The G12EC "
                "provenance must be confirmed with the data providers before treating "
                "disagreements as cardiologist disagreement."
            ),
        },
    ]
    pl.DataFrame(sources).write_csv(TABLES / "source_label_provenance.csv")

    summary = {
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "official_per_source_provenance_table_available": False,
        "challenge_paper_statement": (
            "Labels were machine-generated, over-read by a single cardiologist, or "
            "adjudicated by multiple cardiologists; the Challenge did not change the "
            "original labels."
        ),
        "ptbxl": {
            "challenge_records_total": n_challenge,
            "challenge_records_matched": n_weighted,
            "local_records": n_local,
            "unique_local_records_in_challenge": n_unique,
            "initial_autogenerated_report_true": initial_auto_true,
            "initial_autogenerated_report_true_pct": pct(initial_auto_true),
            "validated_by_human_false": validated_false,
            "validated_by_human_false_pct": pct(validated_false),
            "second_opinion_true": second_opinion_true,
            "validated_by_nonnull": validated_by_nonnull,
            "strat_fold_9_or_10": folds_9_10,
            "challenge_only_records": 2,
        },
        "sources": sources,
    }
    write_json(TABLES / "source_label_provenance_summary.json", summary)
    return summary


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------
def write_report(
    baseline: dict,
    waveform_summary: dict,
    scp_summary: dict,
    ptbxl_summary: dict,
    review_summary: dict,
    inventory_summary: dict,
    prevalence_summary: dict,
    baseline_verification: dict,
    provenance_summary: dict,
) -> None:
    evaluator = load_evaluator_classes()
    canonical = canonical_training_codes()
    lines = [
        "# Challenge 2020 — Reconciliation and Training-Label Standardisation",
        "",
        f"Generated: {datetime.now(timezone.utc).isoformat()}  ",
        f"Mapping version: `{MAPPING_VERSION}`",
        "",
        "This is an additive reconciliation layer. It does not modify original signals,",
        "original annotations, the dedup artifacts, the canonical inventory, or the",
        "41,947-record modelling inventory. All conflicting groups remain excluded.",
        "",
        "## 1. Immutable baseline (Phase 1)",
        "",
        f"- Input artifacts hashed: **{len(baseline['inputs'])}**",
        f"- All inputs present: **{all(item['exists'] for item in baseline['inputs'])}**",
        "- Baseline manifest: `baseline_manifest.json`",
        f"- Post-run integrity check unchanged: **{baseline_verification['unchanged']}**",
        "- The original 41,947-record inventory is unchanged.",
        "",
        "### 1.1 Label provenance by source",
        "",
        "The Challenge paper reports mixed label provenance but does not publish a",
        "per-source provenance table. The following is the strongest available evidence;",
        "confidence and references are recorded in `source_label_provenance.csv`.",
        "",
        "| Source | Challenge labels | Same dataset outside Challenge | Confidence |",
        "|---|---|---|---|",
    ]
    for source in provenance_summary["sources"]:
        lines.append(
            f"| `{source['source']}` | {source['challenge_label_provenance']} | "
            f"{source['outside_challenge_labelling']} | `{source['evidence_confidence']}` |"
        )
    ptbxl = provenance_summary["ptbxl"]
    lines += [
        "",
        "**PTB-XL quantitative audit.** In the matched Challenge PTB-XL subset:",
        f"**{ptbxl['initial_autogenerated_report_true']}/"
        f"{ptbxl['challenge_records_matched']} "
        f"({ptbxl['initial_autogenerated_report_true_pct']:.1f}%)** have an initial",
        "machine/ECG-device report; "
        f"**{ptbxl['validated_by_human_false']}/"
        f"{ptbxl['challenge_records_matched']} "
        f"({ptbxl['validated_by_human_false_pct']:.1f}%)** are not certainly",
        "human-validated; "
        f"**{ptbxl['second_opinion_true']}** have a second opinion; and",
        f"**{ptbxl['strat_fold_9_or_10']}** are in folds 9-10.",
        "",
        "Only PTB-XL exposes these per-record flags. CPSC, CPSC-Extra, and G12EC headers",
        "contain only `#Dx` codes, with no per-record annotator or machine/human flag.",
        "",
        "**Implications for reconciliation.** PTB-XL official consensus is the strongest",
        "resolution because the maintainers documented duplicate handling and label",
        "provenance. CPSC/CPSC-Extra conflicts are most plausibly human annotation",
        "variability, but the exact reader protocol is not documented. Georgia conflicts",
        "have the weakest provenance confidence and should not be treated as cardiologist",
        "disagreement without provider confirmation. PTB and INCART are clinically grounded,",
        "but the Challenge SNOMED mapping can still lose clinical detail.",
        "",
        "## 2. Terminology harmonisation (Phase 2)",
        "",
        "Canonical training space: **25 classes**. PVC/VPB are merged into `PVC`;",
        "PAC/SVPB are merged into `PAC`; CRBBB and RBBB remain separate.",
        "",
        "This is a **proposed** mapping version. No model has been trained with it, and",
        "it remains subject to the manual review and approval process.",
        "",
        "| Original | Canonical | Policy |",
        "|---|---|---|",
        "| VPB (`17338001`) | PVC (`427172004`) | merge synonym |",
        "| PVC (`427172004`) | PVC (`427172004`) | identity |",
        "| SVPB (`63593006`) | PAC (`284470004`) | merge synonym |",
        "| PAC (`284470004`) | PAC (`284470004`) | identity |",
        "| CRBBB (`713427006`) | CRBBB (`713427006`) | keep separate |",
        "| RBBB (`59118001`) | RBBB (`59118001`) | keep separate |",
        "",
        "Files: `terminology_mapping.csv`, `synonym_merge_rules.csv`.",
        "",
        "### Waveform review package",
        "",
        f"- Samples: **{waveform_summary['n_samples']}** across class × source strata.",
        f"- Rendered: **{waveform_summary['n_rendered']}**.",
        f"- Seed: `{waveform_summary['seed']}`.",
        "- Manifest: `waveform_review_manifest.csv`; visual index: `waveform_review.html`.",
        "- Waveform similarity is supporting QC evidence, not proof of terminology equivalence.",
        "",
        "## 3. PTB-XL official resolution (Phase 3)",
        "",
        "No official SCP→SNOMED table was released with the Challenge. The mapping was",
        "derived transparently from exact co-occurrence across the matched PTB-XL Challenge",
        "records, then audited code by code.",
        "",
        f"- SCP codes assessed: **{scp_summary['scp_codes_total']}**.",
        f"- Verified in every matched record: **{scp_summary['verified_all_records']}**.",
        f"- High confidence with exceptions (>=99%): **{scp_summary['high_confidence_with_exceptions']}**.",
        f"- Ambiguous: **{scp_summary['ambiguous']}**; unmapped: **{scp_summary['unmapped']}**.",
        f"- PTB-XL conflict groups: **{ptbxl_summary['groups_total']}**.",
        f"- Officially resolved: **{ptbxl_summary['verified']}**; unresolved: **{ptbxl_summary['unresolved']}**.",
        f"- Groups using a >=99% but not 100% SCP mapping (`LAFB`/`IVCD`): "
        f"**{ptbxl_summary['high_confidence_with_exceptions']}**.",
        "- All 14 remain excluded pending approval; official targets are in `ptbxl_official_resolution.csv`.",
        "- The table reports all mapped SNOMED codes and, separately, the subset that",
        "  belongs to the 25-class canonical training space. Unscored SNOMED codes remain",
        "  in provenance and are not silently discarded.",
        "",
        "## 4. Manual review workbooks (Phases 4–5)",
        "",
        f"- Compatible/complementary (non-PTB-XL): **{review_summary['buckets'].get('compatible', 0)}**.",
        f"- Hierarchical/granularity (non-PTB-XL): **{review_summary['buckets'].get('hierarchical', 0)}**.",
        f"- Alternative (non-PTB-XL): **{review_summary['buckets'].get('alternative', 0)}**.",
        f"- PTB-XL official resolution (Phase 3): **{review_summary['buckets'].get('ptbxl_official', 0)}**.",
        f"- Contradictory: **{review_summary['buckets'].get('contradictory', 0)}**.",
        f"- Unknown: **{review_summary['buckets'].get('unknown', 0)}**.",
        "",
        "No group is approved automatically. See `review_workbook_README.md`.",
        "",
        "The 14 PTB-XL groups are handled by the official v1.0.3 consensus/retained-label",
        "decision in `ptbxl_official_resolution.csv`; they are listed separately in",
        "`review_workbook_ptbxl_official.csv` and are not counted in the 184/158/1",
        "non-PTB-XL manual buckets.",
        "",
        "## 5. Draft reconciled inventory (Phase 6)",
        "",
        f"- Records: **{inventory_summary['records_total']}**.",
        f"- Inclusion status: `{json.dumps(inventory_summary['by_inclusion_status'], sort_keys=True)}`.",
        f"- Reconciliation status: `{json.dumps(inventory_summary['by_reconciliation_status'], sort_keys=True)}`.",
        "- File: `canonical_inventory_reconciled_v1_draft.parquet` / `.csv`.",
        "- This is a draft; conflicting groups are excluded, not reintegrated.",
        "",
        "### Class support",
        "",
        f"- Scored modelling records: **{prevalence_summary['records_scored']}**.",
        f"- Original 27-class positive labels: **{prevalence_summary['original_total_positive_labels']}**.",
        f"- Canonical 25-class positive labels: **{prevalence_summary['canonical_total_positive_labels']}**.",
        f"- Unscored positive labels preserved: **{prevalence_summary['unscored_positive_labels']}** "
        f"across **{prevalence_summary['unscored_code_count']}** codes (mapped but outside the 27 scored classes).",
        f"- Unknown positive labels preserved: **{prevalence_summary['unknown_positive_labels']}** "
        f"across **{prevalence_summary['unknown_code_count']}** codes.",
        "- The canonical training space is the 25 scored classes. Unscored/unknown labels",
        "  remain in provenance and are not silently discarded.",
        "- Files: `class_prevalence_before_after.csv`, `synonym_merge_impact.csv`,",
        "  `cooccurrence_merge_impact.csv`, `source_counts_before_after.csv`,",
        "  `canonical_class_cooccurrence.csv`, `unscored_labels.csv`, `unknown_labels.csv`.",
        "",
        "## 6. Official scorer compatibility (Phase 7)",
        "",
        f"- Canonical training classes: **{len(canonical)}**.",
        f"- Evaluator classes after official equivalence merging: **{len(evaluator)}**.",
        "- Adapter: `ecg_ml.reconciliation.canonical_to_evaluator`.",
        "- Tests: `tests/test_reconciliation.py` (4 tests, including an exact comparison",
        "  against the official scorer's equivalent-class merge semantics).",
        "- Binary adapter uses `max`; scalar adapter can use `mean` to match the scorer.",
        "",
        "## 7. Phases 8–9: not started",
        "",
        "The cohort and partitions are **not frozen**. No model training or architecture",
        "comparison has started. Phase 8 must wait for manual adjudication of the review",
        "workbooks; Phase 9 must wait for a frozen inventory and partition manifest.",
        "",
        "## 8. Limitations",
        "",
        "- The SCP→SNOMED mapping is inferred, not an official released table; it is",
        "  auditable and flags exceptions, but a PTB-XL/Challenge maintainer should confirm it.",
        "- Waveform figures support QC; they are not a cardiologist adjudication.",
        "- The review workbooks are prepared but not adjudicated.",
        "- Unscored SNOMED labels are preserved in provenance but cannot be training targets",
        "  in the 27-class model output space.",
        "- Patient identifiers remain unavailable for CPSC, CPSC-Extra, Georgia, and PTB.",
        "",
        "## 9. Artifacts",
        "",
        "All new files are under:",
        "",
        "- `results/tables/challenge2020_reconciliation_v1/`",
        "- `results/figures/challenge2020_reconciliation_v1/`",
        "- `results/reports/challenge2020_reconciliation_v1.md`",
        "",
    ]
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    TABLES.mkdir(parents=True, exist_ok=True)
    FIGURES.mkdir(parents=True, exist_ok=True)
    REPORT.parent.mkdir(parents=True, exist_ok=True)

    print("Phase 1: baseline manifest")
    baseline = build_baseline_manifest()
    print("Phase 1.1: label provenance by source")
    provenance_summary = build_source_label_provenance()
    print("Phase 2A: terminology mapping")
    build_terminology_tables()
    print("Phase 2B: waveform review package")
    _, waveform_summary = build_waveform_review()
    print("Phase 3: SCP -> SNOMED mapping")
    _, scp_lookup = build_scp_mapping()
    scp_summary = json.loads(
        (TABLES / "ptbxl_scp_mapping_summary.json").read_text(encoding="utf-8")
    )
    print("Phase 3: PTB-XL official resolution")
    _, ptbxl_summary = build_ptbxl_resolution(scp_lookup)
    print("Phase 4-5: review workbooks")
    review_summary = build_review_workbooks()
    print("Phase 6: draft reconciled inventory")
    _, inventory_summary = build_reconciled_inventory()
    print("Phase 6: prevalence tables")
    prevalence_summary = build_prevalence_tables()
    print("Baseline integrity verification")
    baseline_verification = verify_baseline_manifest(baseline)
    # Remove a stale pre-split artifact from earlier runs, if present.
    (TABLES / "unmapped_labels.csv").unlink(missing_ok=True)
    print("Report")
    write_report(
        baseline,
        waveform_summary,
        scp_summary,
        ptbxl_summary,
        review_summary,
        inventory_summary,
        prevalence_summary,
        baseline_verification,
        provenance_summary,
    )

    print(
        json.dumps(
            {
                "waveform": waveform_summary,
                "scp": scp_summary,
                "ptbxl": ptbxl_summary,
                "review": review_summary,
                "inventory": inventory_summary,
                "prevalence": prevalence_summary,
            },
            indent=2,
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
