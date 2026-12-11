"""Audit Challenge 2020 duplicate groups with conflicting annotations.

This is an investigation/proposal script.  It does not modify the original
dataset, the dedup artifacts, the canonical inventory, or the modelling
inventory.  It writes new audit tables and a report for scientific review.
"""

from __future__ import annotations

import ast
import json
import re
from collections import Counter
from itertools import combinations
from pathlib import Path

import polars as pl

import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from ecg_ml.challenge2020 import (
    AUDIT_DIR,
    PTBXL_ROOT,
    load_label_map,
    load_scored_codes,
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEDUP = PROJECT_ROOT / "results/tables/challenge2020_dedup"
TABLES = PROJECT_ROOT / "results/tables/challenge2020_conflict_reconciliation"
REPORT = PROJECT_ROOT / "results/reports/challenge2020_conflict_reconciliation.md"

# ---------------------------------------------------------------------------
# Curated label relations
# ---------------------------------------------------------------------------
LABELS = {
    "RBBB": "59118001",
    "CRBBB": "713427006",
    "IRBBB": "713426002",
    "LBBB": "164909002",
    "ILBBB": "251120003",
    "LAFB": "445118002",
    "LAD": "39732003",
    "RAD": "47665007",
    "IAVB": "270492004",
    "LPR": "164947007",
    "AF": "164889003",
    "AFL": "164890007",
    "AFAFL": "195080001",
    "NSR": "426783006",
    "SA": "427393009",
    "SB": "426177001",
    "STach": "427084000",
    "Brady": "426627000",
    "PAC": "284470004",
    "SVPB": "63593006",
    "PVC": "427172004",
    "VPB": "17338001",
    "VEB": "164884008",
    "MI": "164865005",
    "OldMI": "164867002",
    "MIs": "164861001",
    "AnMI": "54329005",
    "CMI": "413844008",
    "NSSTTA": "428750005",
    "STIAb": "164930006",
    "STE": "164931005",
    "STD": "429622005",
    "TAb": "164934002",
    "TInv": "59931005",
    "LVH": "164873001",
}

RELATIONS: list[dict[str, str]] = []


def add_relation(a: str, b: str, relation: str, rationale: str, source: str) -> None:
    RELATIONS.append(
        {
            "code_a": LABELS[a],
            "code_b": LABELS[b],
            "abbreviation_a": a,
            "abbreviation_b": b,
            "relation": relation,
            "rationale": rationale,
            "source": source,
        }
    )


# Official Challenge equivalence pairs
add_relation("RBBB", "CRBBB", "equivalent", "Official Challenge equivalent classes", "Challenge scoring code")
add_relation("PVC", "VPB", "equivalent", "Official Challenge equivalent classes", "Challenge scoring code")
add_relation("PAC", "SVPB", "equivalent", "Official Challenge equivalent classes", "Challenge scoring code")

# Same-family / severity / granularity
add_relation("IRBBB", "RBBB", "related", "Incomplete vs complete RBBB severity", "Clinical coding")
add_relation("IRBBB", "CRBBB", "related", "Incomplete vs complete RBBB severity", "Clinical coding")
add_relation("ILBBB", "LBBB", "related", "Incomplete vs complete LBBB severity", "Clinical coding")
add_relation("IAVB", "LPR", "related", "First-degree AV block and prolonged PR overlap", "Clinical coding")
add_relation("Brady", "SB", "related", "Sinus bradycardia is a subtype of bradycardia", "Clinical coding")
add_relation("TAb", "TInv", "related", "T-wave inversion is a T-wave abnormality", "Clinical coding")
add_relation("LAFB", "LAD", "related", "LAFB can produce left axis deviation", "Clinical coding")
add_relation("NSR", "SA", "related", "Sinus arrhythmia is a sinus rhythm variant", "Clinical coding")
add_relation("NSR", "SB", "related", "Sinus bradycardia is a rate-specific sinus rhythm", "Clinical coding")
add_relation("NSR", "STach", "related", "Sinus tachycardia is a rate-specific sinus rhythm", "Clinical coding")
add_relation("AF", "AFAFL", "related", "AFAFL is a combined AF/AFL label", "Clinical coding")
add_relation("AFL", "AFAFL", "related", "AFAFL is a combined AF/AFL label", "Clinical coding")
add_relation("VEB", "PVC", "related", "Ventricular ectopics vs PVC family", "Clinical coding")
add_relation("VEB", "VPB", "related", "Ventricular ectopics vs VPB family", "Clinical coding")

# MI family
mi_names = ["MI", "OldMI", "MIs", "AnMI", "CMI"]
for a, b in combinations(mi_names, 2):
    add_relation(a, b, "related", "Myocardial infarction family", "Clinical coding")

# ST/T family
st_names = ["NSSTTA", "STIAb", "STE", "STD"]
for a, b in combinations(st_names, 2):
    add_relation(a, b, "related", "ST/T abnormality family", "Clinical coding")

# Alternative interpretations
add_relation("AF", "AFL", "alternative", "Alternative atrial rhythm interpretation", "Clinical coding")
add_relation("LBBB", "IRBBB", "alternative", "Alternative bundle-branch interpretation", "Clinical coding")

# Strong mutually exclusive pairs
for a, b in [
    ("NSR", "AF"),
    ("NSR", "AFL"),
    ("NSR", "AFAFL"),
    ("LBBB", "RBBB"),
    ("LBBB", "CRBBB"),
    ("LAD", "RAD"),
    ("Brady", "STach"),
]:
    add_relation(a, b, "mutually_exclusive", "Cannot both describe the same recording", "Clinical coding")


RELATION_LOOKUP: dict[frozenset[str], str] = {}
for item in RELATIONS:
    RELATION_LOOKUP[frozenset((item["code_a"], item["code_b"]))] = item["relation"]


def relation(a: str, b: str) -> str | None:
    if a == b:
        return None
    return RELATION_LOOKUP.get(frozenset((a, b)))


# ---------------------------------------------------------------------------
# PTB-XL changelog
# ---------------------------------------------------------------------------
def parse_ptbxl_changelog(path: Path) -> list[dict[str, object]]:
    text = path.read_text(encoding="utf-8", errors="replace")
    parts = re.split(r"####\s*Change\s+(\d+)", text)
    entries = []
    for index in range(1, len(parts), 2):
        change = int(parts[index])
        block = parts[index + 1]
        drops = [int(x) for x in re.findall(r"drop row with ecg_id=(\d+)", block)]
        keeps = [int(x) for x in re.findall(r"keep row with ecg_id=(\d+)", block)]
        consensus_match = re.search(r"consensus:\s*(\{[^}]*\})", block)
        consensus = ast.literal_eval(consensus_match.group(1)) if consensus_match else None
        derived_match = re.search(r"consensus label derived from:\s*(.*)", block)
        derived = derived_match.group(1).strip() if derived_match else ""
        entries.append(
            {
                "change": change,
                "drop_ids": drops,
                "keep_id": keeps[0] if keeps else None,
                "consensus_scp": consensus,
                "consensus_derived": derived,
            }
        )
    return entries


def main() -> int:
    TABLES.mkdir(parents=True, exist_ok=True)
    REPORT.parent.mkdir(parents=True, exist_ok=True)

    conflicts = pl.read_csv(
        DEDUP / "annotation_conflicts.csv", infer_schema_length=10000
    )
    inventory = pl.read_csv(
        AUDIT_DIR / "record_inventory.csv", infer_schema_length=10000
    )
    canonical = pl.read_parquet(DEDUP / "canonical_inventory.parquet")
    label_map = load_label_map()
    scored_codes = load_scored_codes()

    inventory_by_key = {
        f"{row['source']}/{row['group']}/{row['record_id']}": row
        for row in inventory.iter_rows(named=True)
    }
    canonical_by_id = {
        row["canonical_id"]: row for row in canonical.iter_rows(named=True)
    }

    # PTB-XL metadata and changelog
    ptbxl_meta = {}
    ptbxl_csv = PTBXL_ROOT / "ptbxl_database.csv"
    if ptbxl_csv.exists():
        for row in pl.read_csv(ptbxl_csv).iter_rows(named=True):
            ptbxl_meta[int(row["ecg_id"])] = row
    hr_to_existing = {}
    matches_path = AUDIT_DIR / "overlap_ptbxl_matches.csv"
    if matches_path.exists():
        for row in pl.read_csv(matches_path).iter_rows(named=True):
            hr_to_existing[str(row["challenge_record"])] = str(row["existing_record"])
    changelog = parse_ptbxl_changelog(PTBXL_ROOT / "ptbxl_v103_changelog.txt")

    # Relation table output
    pl.DataFrame(RELATIONS).write_csv(TABLES / "label_relations.csv")
    changelog_rows = []
    for entry in changelog:
        changelog_rows.append(
            {
                "change": entry["change"],
                "drop_ids": json.dumps(entry["drop_ids"]),
                "keep_id": entry["keep_id"],
                "consensus_scp": (
                    json.dumps(entry["consensus_scp"], sort_keys=True)
                    if entry["consensus_scp"] is not None
                    else None
                ),
                "consensus_derived": entry["consensus_derived"],
            }
        )
    pl.DataFrame(changelog_rows).write_csv(TABLES / "ptbxl_official_duplicates.csv")

    rows = []
    for group in conflicts.iter_rows(named=True):
        keys = json.loads(group["challenge_keys"])
        dx_by_record = json.loads(group["dx_by_record"])
        record_sets = {key: set(dx_by_record.get(key, [])) for key in keys}
        union = set().union(*record_sets.values())
        shared = set.intersection(*record_sets.values()) if record_sets else set()
        differing = {
            code for code in union if any(code not in labels for labels in record_sets.values())
        }

        record_details = []
        sources = set()
        existing_ids = set()
        for key in keys:
            source, group_name, record_id = key.split("/")
            sources.add(source)
            inv = inventory_by_key.get(key, {})
            meta = {
                "record_id": record_id,
                "challenge_key": key,
                "source": source,
                "group": group_name,
                "age": inv.get("age"),
                "sex": inv.get("sex"),
                "dx": sorted(record_sets[key]),
                "dx_acronyms": [
                    label_map.get(code, {}).get("acronym", code)
                    for code in sorted(record_sets[key])
                ],
            }
            if source == "ptb-xl":
                existing = hr_to_existing.get(record_id)
                if existing:
                    meta["existing_record"] = existing
                    try:
                        ecg_id = int(str(existing).split("_")[0])
                        existing_ids.add(ecg_id)
                        meta["ecg_id"] = ecg_id
                        local = ptbxl_meta.get(ecg_id)
                        if local:
                            meta["patient_id"] = local.get("patient_id")
                            meta["report"] = local.get("report")
                            meta["scp_codes"] = local.get("scp_codes")
                            meta["strat_fold"] = local.get("strat_fold")
                            meta["validated_by"] = local.get("validated_by")
                            meta["second_opinion"] = local.get("second_opinion")
                    except (TypeError, ValueError):
                        pass
            record_details.append(meta)

        # PTB-XL official consensus match
        official_change = None
        official_consensus = None
        official_derived = ""
        if existing_ids:
            best = None
            best_overlap = 0
            for entry in changelog:
                entry_ids = set(entry["drop_ids"])
                if entry["keep_id"] is not None:
                    entry_ids.add(int(entry["keep_id"]))
                overlap = len(existing_ids & entry_ids)
                if overlap > best_overlap:
                    best = entry
                    best_overlap = overlap
            if best is not None and best_overlap:
                official_change = best
                official_consensus = best["consensus_scp"]
                official_derived = best["consensus_derived"]
                if official_consensus is None and best["keep_id"] is not None:
                    local = ptbxl_meta.get(int(best["keep_id"]))
                    if local and local.get("scp_codes"):
                        try:
                            official_consensus = ast.literal_eval(local["scp_codes"])
                        except (ValueError, SyntaxError):
                            official_consensus = None
                        official_derived = (
                            "retained record labels (no consensus change)"
                        )

        # Relation pairs among labels where at least one is differing
        pairs = []
        for a, b in combinations(sorted(union), 2):
            if a not in differing and b not in differing:
                continue
            rel = relation(a, b)
            if rel is None:
                continue
            pairs.append(
                {
                    "a": a,
                    "b": b,
                    "a_abbr": label_map.get(a, {}).get("acronym", a),
                    "b_abbr": label_map.get(b, {}).get("acronym", b),
                    "relation": rel,
                }
            )

        unknown = [code for code in union if code not in label_map]
        mutual = [p for p in pairs if p["relation"] == "mutually_exclusive"]
        alternative = [p for p in pairs if p["relation"] == "alternative"]
        related = [p for p in pairs if p["relation"] == "related"]
        equivalent = [p for p in pairs if p["relation"] == "equivalent"]

        # Equivalent-only: all differing labels belong to equivalent pairs and
        # there are no unrelated differing labels.
        differing_pairs = [
            p for p in pairs if p["a"] in differing and p["b"] in differing
        ]
        equivalent_only = (
            len(differing) >= 2
            and bool(differing_pairs)
            and all(p["relation"] == "equivalent" for p in differing_pairs)
            and all(
                any(p["a"] == code or p["b"] == code for p in differing_pairs)
                for code in differing
            )
        )

        if unknown:
            classification = "unclear_unknown_code"
        elif equivalent_only:
            classification = "equivalent_only"
        elif mutual:
            classification = "potentially_contradictory"
        elif alternative:
            classification = "unclear_or_alternative"
        elif related:
            classification = "hierarchical_or_granularity"
        else:
            classification = "compatible_complementary"

        # Candidate composite
        if official_consensus is not None:
            candidate = official_consensus
            candidate_system = "SCP-ECG (official PTB-XL consensus)"
        elif classification in {
            "equivalent_only",
            "compatible_complementary",
            "hierarchical_or_granularity",
        }:
            candidate = sorted(union)
            candidate_system = "SNOMED-CT (candidate union)"
        else:
            candidate = None
            candidate_system = None

        if official_consensus is not None:
            proposed_action = (
                "Use the official PTB-XL v1.0.3 consensus labels for the retained "
                "record; do not union the Challenge SNOMED labels. Map the SCP "
                "consensus to SNOMED or use the retained record annotation."
            )
            confidence = "high"
            manual_review = False
            status = "official_consensus_available"
        elif classification == "equivalent_only":
            proposed_action = (
                "Normalize equivalent codes to the official representative; "
                "no label loss; no cardiologist review required."
            )
            confidence = "high"
            manual_review = False
            status = "proposed_equivalent"
        elif classification == "compatible_complementary":
            proposed_action = (
                "Propose a union with full provenance; require a documented "
                "review before adopting into the modelling inventory."
            )
            confidence = "medium"
            manual_review = True
            status = "proposed_union_pending_review"
        elif classification == "hierarchical_or_granularity":
            proposed_action = (
                "Review the hierarchy/granularity relation; choose the most "
                "specific label or an approved union. Do not auto-merge."
            )
            confidence = "medium-low"
            manual_review = True
            status = "expert_review_required"
        elif classification == "unclear_or_alternative":
            proposed_action = (
                "Expert cardiologist review; alternative interpretations cannot "
                "be merged automatically."
            )
            confidence = "low"
            manual_review = True
            status = "expert_review_required"
        elif classification == "potentially_contradictory":
            proposed_action = (
                "Expert cardiologist review; do not union. Retain original "
                "annotations and keep the group out of training."
            )
            confidence = "low"
            manual_review = True
            status = "contradictory_review_required"
        else:
            proposed_action = (
                "Unknown code(s); expert review and code mapping required before "
                "any use."
            )
            confidence = "low"
            manual_review = True
            status = "unknown_code_review_required"

        evidence_parts = [
            f"Exact raw-int16 signal identity: {group['signal_sha256']}.",
            f"Sources: {', '.join(sorted(sources))}.",
            f"Relation pairs: {json.dumps(pairs, sort_keys=True)}.",
        ]
        if official_change is not None:
            evidence_parts.append(
                "PTB-XL v1.0.3 changelog Change "
                f"{official_change['change']}: drop {official_change['drop_ids']}, "
                f"keep {official_change['keep_id']}, consensus "
                f"{json.dumps(official_consensus, sort_keys=True)}; derived from "
                f"{official_derived}."
            )

        rows.append(
            {
                "duplicate_group_id": group["duplicate_group_id"],
                "canonical_id": group["canonical_id"],
                "signal_sha256": group["signal_sha256"],
                "sources": json.dumps(sorted(sources)),
                "n_records": len(keys),
                "records": json.dumps(record_details, sort_keys=True),
                "shared_labels": json.dumps(sorted(shared)),
                "union_labels": json.dumps(sorted(union)),
                "differing_labels": json.dumps(sorted(differing)),
                "relation_pairs": json.dumps(pairs, sort_keys=True),
                "classification": classification,
                "candidate_composite": json.dumps(candidate, sort_keys=True) if candidate is not None else None,
                "candidate_label_system": candidate_system,
                "official_ptbxl_change": official_change["change"] if official_change else None,
                "official_ptbxl_keep_id": official_change["keep_id"] if official_change else None,
                "official_ptbxl_consensus_scp": json.dumps(official_consensus, sort_keys=True) if official_consensus else None,
                "official_ptbxl_consensus_derived": official_derived or None,
                "evidence": " ".join(evidence_parts),
                "proposed_action": proposed_action,
                "confidence": confidence,
                "manual_review_required": manual_review,
                "status": status,
            }
        )

    audit = pl.DataFrame(rows)
    audit.write_csv(TABLES / "conflict_audit.csv")
    audit.write_parquet(TABLES / "conflict_audit.parquet")

    classification_counts = dict(
        Counter(audit["classification"].to_list())
    )
    source_mix_counts = dict(
        Counter(audit["sources"].to_list())
    )
    status_counts = dict(Counter(audit["status"].to_list()))
    official = audit.filter(pl.col("status") == "official_consensus_available")
    non_official = audit.filter(pl.col("status") != "official_consensus_available")
    non_official_counts = dict(Counter(non_official["classification"].to_list()))
    summary = {
        "total_conflict_groups": audit.height,
        "classification_counts": classification_counts,
        "source_mix_counts": source_mix_counts,
        "status_counts": status_counts,
        "ptbxl_groups_total": int(
            audit.filter(pl.col("sources").str.contains("ptb-xl")).height
        ),
        "ptbxl_official_consensus_groups": int(official.height),
        "non_ptbxl_groups": int(non_official.height),
        "non_ptbxl_classification_counts": non_official_counts,
        "equivalent_only_groups": classification_counts.get("equivalent_only", 0),
        "contains_equivalent_pair_groups": int(
            audit.filter(pl.col("relation_pairs").str.contains("equivalent")).height
        ),
        "union_candidate_groups": (
            non_official_counts.get("compatible_complementary", 0)
            + non_official_counts.get("equivalent_only", 0)
        ),
        "hierarchical_review_groups": non_official_counts.get(
            "hierarchical_or_granularity", 0
        ),
        "alternative_groups": non_official_counts.get(
            "unclear_or_alternative", 0
        ),
        "contradictory_groups": non_official_counts.get(
            "potentially_contradictory", 0
        ),
        "unknown_groups": non_official_counts.get("unclear_unknown_code", 0),
        "requires_expert_review": int(non_official.height),
        "genuinely_contradictory_or_unresolved": (
            non_official_counts.get("potentially_contradictory", 0)
            + non_official_counts.get("unclear_or_alternative", 0)
            + non_official_counts.get("unclear_unknown_code", 0)
        ),
        "manual_review_required_count": int(audit["manual_review_required"].sum()),
        "high_confidence_groups": (
            int(official.height) + non_official_counts.get("equivalent_only", 0)
        ),
    }
    (TABLES / "reconciliation_summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )

    _write_report(summary, audit, changelog)
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


def _write_report(summary, audit, changelog) -> None:
    source_parts = []
    for key, value in summary["source_mix_counts"].items():
        names = json.loads(key)
        source_parts.append(f"`{' + '.join(names)}`: {value}")
    lines = [
        "# Challenge 2020 — Duplicate ECG Annotations and Reconciliation Proposal",
        "",
        "This is an investigation and proposal.  No original signal, annotation,",
        "dedup artifact, canonical inventory, or modelling inventory was modified.",
        "",
        "## 1. External evidence",
        "",
        "### 1.1 Official PTB-XL duplicate policy",
        "",
        "The PTB-XL PhysioNet page (version 1.0.3, published 9 Nov 2022) states:",
        "",
        "> 1.0.2 Removed 36 records with identical raw waveform data (keeping in doubt",
        "> records with higher ECG ID and preferentially removing records from test",
        "> folds 9 and 10 ...).",
        ">",
        "> 1.0.3 Removed two further duplicates (former triplicates). Decided to report",
        "> consensus labels for all duplicate records (also those modified in 1.0.2)",
        "> as the samples were annotated as independent samples. The original labels",
        "> of all duplicate records were appended to the 'record' field for later",
        "> reference.",
        "",
        "Source: <https://physionet.org/content/ptb-xl/1.0.3/> (official dataset release notes).",
        "",
        "This is the strongest official evidence: PTB-XL **removed duplicate signals**",
        "and used **consensus labels**, because the duplicates had been annotated as",
        "independent samples. It did not blindly union the labels. The local v1.0.3",
        "changelog also lists the exact drop/keep IDs and consensus derivations;",
        "see `ptbxl_official_duplicates.csv`.",
        "",
        "### 1.2 Official Challenge documentation",
        "",
        "The Challenge 2020 paper (Perez Alday et al., *Physiological Measurement*, 2021,",
        "<https://doi.org/10.1088/1361-6579/abc960>) states:",
        "",
        "> The quality of the label depended on the clinical or research practices and",
        "> included labels that were machine-generated, over-read by a single",
        "> cardiologist, and adjudicated by multiple cardiologists.",
        "",
        "And:",
        "",
        "> We did not change the original data or labels from the databases, except ...",
        "> to add approximate SNOMED CT codes as the diagnoses for the recordings ...",
        "",
        "And, on equivalent classes:",
        "",
        "> ... PAC and SVPB, PVC and VPB, CRBBB and RBBB are scored as if they were the",
        "> same class ... However, we did not change the labels in the training or test",
        "> data to make these classes identical to preserve any institutional",
        "> preferences or other information in the data.",
        "",
        "The Challenge data page (v1.0.2, published 2022-07-29,",
        "<https://physionet.org/content/challenge-2020/1.0.2/>) also warns:",
        "",
        "> ... there are bound to be some errors or debatable labels in each database.",
        "> ... Part of the Challenge is to work out how to deal with these issues.",
        "",
        "The same page defines CPSC-Extra as:",
        "",
        "> unused data (CPSC-Extra Database) from the China Physiological Signal",
        "> Challenge in 2018 (CPSC2018) ... The unused/extra data from the CPSC2018 is",
        "> NOT the test data from the CPSC2018.",
        "",
        "Verified facts: labels have heterogeneous provenance; the Challenge preserved",
        "original labels; official equivalence is applied only in scoring.",
        "",
        "### 1.3 Peer-reviewed dataset paper",
        "",
        "PTB-XL (Wagner et al., *Scientific Data*, 2020,",
        "<https://doi.org/10.1038/s41597-020-0495-6>) describes up to two cardiologist",
        "annotations per record, multiple SCP-ECG statements, and higher-quality folds",
        "9 and 10. This explains why two copies of one signal can carry different",
        "labels: they were separate annotation events, not a single label set.",
        "",
        "### 1.4 Independent technical analysis",
        "",
        "Ruben Abbou, *Repeated ECGs, unassessed diagnoses and missing patient",
        "identifiers in public ECG datasets* (November 2026),",
        "<https://rubenabbou.com/work/repeated-ecgs-public-datasets>, reports:",
        "",
        "> In three other Challenge datasets, it found ECGs published two to four",
        "> times: 505 of the 6,877 ECGs of CPSC 2018, 137 of the 3,453 of its",
        "> supplement, and 186 of the 10,344 of Georgia.",
        "",
        "> All 481 pairs inside these datasets are identical sample for sample over",
        "> their full length.",
        "",
        "> The two copies of one ECG carried different diagnoses in 33 of the 70 pairs",
        "> of the CPSC 2018 supplement and in 17 of the 38 pairs of PTB-XL.",
        "",
        "> ... a search of the Challenge papers and the literature ... found no report",
        "> of the repeated ECGs inside CPSC 2018, its supplement or Georgia, nor of",
        "> the different diagnoses carried by copies of one ECG.",
        "",
        "This is an independent, non-peer-reviewed technical analysis; it cites the",
        "PTB-XL changelogs and the Challenge documentation. Its Georgia count",
        "(92 groups / 186 ECGs) matches this audit exactly; its CPSC/PTB-XL counts",
        "are close but differ slightly because it fingerprints the first 10 s rounded",
        "to 10 µV, while this audit uses full-length exact raw int16 SHA-256.",
        "",
        "### 1.5 GitHub and forum search",
        "",
        "Search date: **2026-12-09**.",
        "",
        "A GitHub issue search on the official Challenge repositories",
        "(`evaluation-2020`, `physionetchallenges.github.io`) returned no specific",
        "duplicate/conflicting-label issue. A Google Groups search of",
        "`physionet-challenges` returned no specific thread on CPSC/Georgia duplicate",
        "signals. Absence of public discussion is **not** evidence that the duplicates",
        "are harmless.",
        "",
        "CPSC 2018 primary source: Liu et al., *An open access database for evaluating",
        "the algorithms of electrocardiogram rhythm and morphology abnormality",
        "detection* (CPSC 2018), 6,877 12-lead recordings from 11 hospitals, 9 classes,",
        "500 Hz. CPSC-Extra is the unused CPSC 2018 data, per the Challenge page.",
        "",
        "## 2. Audit of the 357 conflict groups",
        "",
        f"- Groups: **{summary['total_conflict_groups']}**",
        "- Sources: " + "; ".join(source_parts),
        "",
        "| Classification | Groups |",
        "|---|---:|",
    ]
    for key in [
        "equivalent_only",
        "compatible_complementary",
        "hierarchical_or_granularity",
        "unclear_or_alternative",
        "potentially_contradictory",
        "unclear_unknown_code",
    ]:
        lines.append(f"| {key} | {summary['classification_counts'].get(key, 0)} |")

    lines += [
        "",
        f"- PTB-XL conflict groups: **{summary['ptbxl_groups_total']}**",
        f"- PTB-XL groups with an official changelog resolution: "
        f"**{summary['ptbxl_official_consensus_groups']}**",
        f"- Non-PTB-XL groups: **{summary['non_ptbxl_groups']}**",
        "",
        "Non-PTB-XL triage:",
        "",
        f"- compatible/complementary: **{summary['union_candidate_groups']}**",
        f"- hierarchical/granularity: **{summary['hierarchical_review_groups']}**",
        f"- alternative: **{summary['alternative_groups']}**",
        f"- strongly contradictory: **{summary['contradictory_groups']}**",
        f"- unknown code: **{summary['unknown_groups']}**",
        "",
        f"- Groups containing an official-equivalence pair: "
        f"**{summary['contains_equivalent_pair_groups']}**",
        "",
        "The classifications are a **rule-based triage**, not a cardiologist",
        "adjudication. They use only the curated relations in",
        "`label_relations.csv`; all non-official groups still require review.",
        "",
        "### 2.1 PTB-XL official consensus",
        "",
        f"- PTB-XL conflict groups with an official changelog resolution: "
        f"**{summary['ptbxl_official_consensus_groups']} of "
        f"{summary['ptbxl_groups_total']}**",
        "",
        "Thirteen have an explicit consensus line in the v1.0.3 changelog. The",
        "fourteenth is the triplicate change 35; the changelog has no consensus",
        "line, so the retained record's labels are the official labels. The",
        "Challenge SNOMED labels still need mapping from the official SCP labels.",
        "",
        "### 2.2 Main label differences",
        "",
        "The most frequent differing pairs are:",
        "",
        "- `RBBB` + `CRBBB` (official equivalent)",
        "- `RBBB` + `IRBBB` (severity/hierarchy)",
        "- `OldMI` + `NSSTTA` (compatible families)",
        "- `OldMI` + `RBBB` (compatible families)",
        "- `VEB` + `PVC` (ventricular ectopy family)",
        "- `LBBB` + `ILBBB` (severity/hierarchy)",
        "- `AF` + `AFAFL` (combined atrial label)",
        "",
        "The full pair list and per-group audit are in `conflict_audit.csv`.",
        "",
        "## 3. Composite-annotation feasibility",
        "",
        "### 3.1 Equivalent-only",
        "",
        "The official Challenge equivalence pairs are:",
        "",
        "- `CRBBB` ↔ `RBBB`",
        "- `PVC` ↔ `VPB`",
        "- `PAC` ↔ `SVPB`",
        "",
        "These can be normalized to the representative code without clinical",
        "ambiguity. No group is equivalent-only, but 44 groups contain an",
        "equivalent pair that can be normalized even when the group also has",
        "other differences. Equivalent normalization is the only reconciliation",
        "that does not require expert review.",
        "",
        "### 3.2 Compatible/complementary",
        "",
        "When one record adds an independent diagnosis (e.g. `OldMI` + `NSSTTA`,",
        "`OldMI` + `RBBB`), a union is biologically plausible. There are 184",
        "such non-PTB-XL groups. A union changes the label set and must be",
        "reviewed; it is not automatically accepted.",
        "",
        "### 3.3 Hierarchical/granularity",
        "",
        "Differences such as `Brady`/`SB`, `TAb`/`TInv`, `LBBB`/`ILBBB`,",
        "`RBBB`/`IRBBB`, `MI`/`OldMI`, and `NSR`/`SB`/`STach` reflect severity,",
        "subtype, or coding granularity. There are 158 such non-PTB-XL groups.",
        "A union may be acceptable, but the most specific or a consensus label",
        "should be chosen after review.",
        "",
        "### 3.4 Alternative/contradictory",
        "",
        "Differences such as `AF`/`AFL`, `NSR`/`AF`, `LBBB`/`RBBB`,",
        "`LAD`/`RAD`, and `Brady`/`STach` are alternative or mutually exclusive",
        "interpretations. They must not be unioned. The curated triage found one",
        "AF/AFL alternative group and zero strong mutual-exclusion groups; this",
        "does not prove the remaining groups are contradiction-free, because the",
        "relation table is not exhaustive. All 343 non-official groups still",
        "require review.",
        "",
        "## 4. Recommended policy",
        "",
        "1. **PTB-XL:** use the official v1.0.3 consensus labels for the retained",
        "   record, not a union of the Challenge labels. Preserve the original labels",
        "   in provenance. Map the SCP consensus to SNOMED before updating the",
        "   inventory.",
        "2. **Official equivalence only:** normalize `CRBBB`/`RBBB`,",
        "   `PVC`/`VPB`, and `PAC`/`SVPB` to their representative codes.",
        "3. **Compatible/complementary:** propose unions with provenance, but require",
        "   a documented review checklist before training.",
        "4. **Hierarchical/granularity:** expert review; choose the most specific",
        "   label or an approved union.",
        "5. **Alternative/contradictory/unknown:** keep original annotations; exclude",
        "   from training until cardiologist review.",
        "6. **Splitting:** every canonical group must remain on one side of the split",
        "   (`split_group_id`); datasets without patient IDs must be kept whole.",
        "",
        "### 4.1 Counts",
        "",
        f"- High-confidence groups (official PTB-XL resolution or equivalent-only): "
        f"**{summary['high_confidence_groups']}**",
        f"- Union candidates after review (non-PTB-XL compatible/complementary): "
        f"**{summary['union_candidate_groups']}**",
        f"- Hierarchical/granularity requiring review: "
        f"**{summary['hierarchical_review_groups']}**",
        f"- Alternative/contradictory/unresolved: "
        f"**{summary['genuinely_contradictory_or_unresolved']}**",
        f"- Requiring expert review: **{summary['requires_expert_review']}**",
        f"- Groups containing an official-equivalence pair: "
        f"**{summary['contains_equivalent_pair_groups']}**",
        "",
        "## 5. Proposed changes to the canonical inventory",
        "",
        "Not implemented.  Proposed additions:",
        "",
        "- `reconciliation_status` (official_consensus / equivalent / union_review /",
        "  hierarchical_review / contradictory_review / unresolved)",
        "- `reconciliation_policy` and `candidate_composite`",
        "- `candidate_label_system` (SNOMED-CT or SCP-ECG)",
        "- `manual_review_required` and `reviewer` fields",
        "- `evidence_refs` (PTB-XL changelog, Challenge paper, this audit)",
        "",
        "Until approved, keep the current conservative modelling inventory",
        "(41,947 records) unchanged and keep all 357 conflict groups excluded.",
        "",
        "## 6. Audit files",
        "",
        "- `conflict_audit.csv` / `.parquet` — all 357 groups with classifications,",
        "  evidence, candidate composites and actions",
        "- `label_relations.csv` — curated equivalence/hierarchy/alternative/",
        "  mutually-exclusive relations and rationale",
        "- `ptbxl_official_duplicates.csv` — official PTB-XL drop/keep/consensus rows",
        "- `reconciliation_summary.json` — counts",
        "",
        "## 7. Limitations",
        "",
        "- The classification is rule-based, not a cardiologist adjudication.",
        "- The curated relations are incomplete; same-family but unlisted pairs are",
        "  treated as compatible and still require review.",
        "- PTB-XL official consensus is in SCP-ECG codes; the SNOMED mapping is pending.",
        "- No official duplicate/consensus policy was found for CPSC/CPSC-Extra/Georgia.",
        "- The independent repeated-ECG analysis is not peer-reviewed and uses a",
        "  slightly different fingerprint (first 10 s, 10 µV rounding).",
        "- Absence of GitHub/forum discussion does not imply the duplicates are benign.",
        "- No original data, annotation, canonical inventory or modelling inventory",
        "  was modified.",
    ]
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(main())
