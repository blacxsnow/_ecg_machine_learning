"""Build the frozen Experiment A training cohort.

This script does not modify any source dataset or annotation.  It constructs a
single auditable cohort from the approved sources, applies the conservative
exclusion rules, performs an exact-duplicate check on the preprocessed model
inputs, and freezes a deterministic patient-grouped train/validation/test
partition.

Approved sources
----------------
Training:
  * CPSC 2018 (Challenge 2020 projection)
  * CPSC-Extra (Challenge 2020 projection)
  * Georgia / G12EC (Challenge 2020 projection)
  * PTB Diagnostic ECG Database 1.0.0 (official signals, Challenge SNOMED labels)
  * PTB-XL 1.0.3 (official signals, Challenge SNOMED projection)
  * INCART 1.0.0 (official signals, Challenge SNOMED labels)
  * Chapman-Shaoxing/Ningbo 1.0.0 (PhysioNet ecg-arrhythmia)

External / specialised validation sources are intentionally not included.

Outputs
-------
results/tables/experiment_a/
  cohort_manifest.parquet        frozen included records + split
  cohort_manifest.csv            human-readable frozen manifest
  cohort_manifest.sha256         manifest integrity hash
  exclusion_manifest.csv         every excluded source record and reason
  cohort_summary.json            counts, class support, provenance notes
  candidates.parquet             all candidate records before dedup
  cache/signals_f16.npy          (n_candidates, 12, 5000) float16 model inputs
  cache/cache_meta.json          cache description
results/reports/experiment_a_cohort.md
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import polars as pl
from tqdm import tqdm
import wfdb

from ecg_ml.challenge2020 import (
    DATASET_ROOT,
    LEADS,
    load_scored_codes,
    preprocess_signal,
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEDUP = PROJECT_ROOT / "results/tables/challenge2020_dedup"
TABLES = PROJECT_ROOT / "results/tables/experiment_a"
CACHE = TABLES / "cache"
REPORT = PROJECT_ROOT / "results/reports/experiment_a_cohort.md"

PTB_ROOT = PROJECT_ROOT / "datasets/ptb-diagnostic-ecg-database-1.0.0"
PTBXL_ROOT = (
    PROJECT_ROOT
    / "datasets/ptb-xl-a-large-publicly-available-electrocardiography-dataset-1.0.3"
)
INCART_ROOT = PROJECT_ROOT / "datasets/incartdb-1.0.0"
CHAPMAN_ROOT = (
    PROJECT_ROOT
    / "datasets/ecg-arrhythmia-1.0.0"
    / "a-large-scale-12-lead-electrocardiogram-database-for-arrhythmia-study-1.0.0"
)
CHAPMAN_CONFLICTS = (
    PROJECT_ROOT
    / "results/tables/label_distribution_analysis"
    / "chapman_duplicate_conflict_groups.csv"
)

SEED = 20261210
TRAIN_FRACTION = 0.70
VAL_FRACTION = 0.15
# Test receives the remainder.
SPLIT_NAMES = ("train", "val", "test")
TARGET_LENGTH = 5000
N_LEADS = 12

# Representative priority when several sources provide the same preprocessed
# signal with the same label set.  Official provenance wins.
SOURCE_PRIORITY = {
    "ptb-xl": 0,
    "ptb": 1,
    "st_petersburg_incart": 2,
    "cpsc_2018": 3,
    "cpsc_2018_extra": 4,
    "georgia": 5,
    "chapman_ningbo": 6,
}

LEAD_INDEX = {name.upper(): i for i, name in enumerate(LEADS)}


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _json_list(values) -> str:
    return json.dumps(sorted({str(v) for v in values}))


def _parse_chapman_dx(header: Path) -> list[str]:
    codes: list[str] = []
    for line in header.read_text(errors="replace").splitlines():
        match = re.match(r"^#\s*Dx\s*:\s*(.*)$", line.strip(), re.IGNORECASE)
        if match:
            codes = [part.strip() for part in match.group(1).split(",") if part.strip()]
            break
    return codes


def _parse_header_shape(header: Path) -> tuple[float, int, int]:
    first = header.read_text(errors="replace").splitlines()[0].split()
    if len(first) < 4:
        raise ValueError(f"malformed header: {header}")
    return float(first[2]), int(first[3]), int(first[1])


def _parse_incart_patients(path: Path) -> dict[str, str]:
    mapping: dict[str, str] = {}
    current: str | None = None
    record_line = re.compile(r"^(?:I\d+\s*)+$")
    for raw in path.read_text(errors="replace").splitlines():
        line = raw.strip()
        match = re.match(r"patient\s+(\d+)", line, re.IGNORECASE)
        if match:
            current = match.group(1)
            continue
        if current and line and record_line.fullmatch(line):
            for record in line.split():
                mapping[record] = current
    return mapping


def _official_ptb_records() -> list[dict]:
    records: list[dict] = []
    for header in PTB_ROOT.rglob("*.hea"):
        match = re.search(r"patient(\d+)", header.parent.name)
        if not match:
            continue
        records.append(
            {
                "patient": match.group(1),
                "stem": header.stem,
                "header": header,
                "signal": header.with_suffix(".dat"),
            }
        )
    records.sort(key=lambda row: (int(row["patient"]), row["stem"]))
    return records


def _ptb_label_metadata(header: Path) -> tuple[str | None, str | None]:
    age = None
    sex = None
    for line in header.read_text(errors="replace").splitlines():
        stripped = line.strip()
        if stripped.startswith("# age:"):
            age = stripped.split(":", 1)[1].strip()
        elif stripped.startswith("# sex:"):
            sex = stripped.split(":", 1)[1].strip()
        if age is not None and sex is not None:
            break
    return age, sex


def _candidate(
    *,
    record_uid: str,
    source: str,
    source_record_id: str,
    provenance: str,
    label_provenance: str,
    signal_path: Path,
    header_path: Path,
    fs: float,
    n_samples: int,
    labels_all: list[str],
    scored_codes: list[str],
    patient_id: str | None,
    split_group_id: str,
) -> dict:
    scored_set = set(scored_codes)
    labels_all = sorted({str(code) for code in labels_all})
    labels_scored = sorted(code for code in labels_all if code in scored_set)
    unscored = sorted(code for code in labels_all if code not in scored_set)
    return {
        "record_uid": record_uid,
        "source": source,
        "source_record_id": source_record_id,
        "provenance": provenance,
        "label_provenance": label_provenance,
        "signal_path": str(signal_path.relative_to(PROJECT_ROOT)),
        "header_path": str(header_path.relative_to(PROJECT_ROOT)),
        "fs": float(fs),
        "n_samples": int(n_samples),
        "duration_s": float(n_samples) / float(fs),
        "patient_id": patient_id,
        "split_group_id": split_group_id,
        "labels_all": _json_list(labels_all),
        "labels_scored": _json_list(labels_scored),
        "unscored_codes": _json_list(unscored),
        "scored_label_count": len(labels_scored),
        "mapping_note": "",
    }


def _exclusion(
    *,
    record_uid: str,
    source: str,
    source_record_id: str,
    provenance: str,
    reason_code: str,
    reason: str,
    labels_all: list[str] | None = None,
    patient_id: str | None = None,
    detail: str | None = None,
) -> dict:
    return {
        "record_uid": record_uid,
        "source": source,
        "source_record_id": source_record_id,
        "provenance": provenance,
        "reason_code": reason_code,
        "reason": reason,
        "labels_all": _json_list(labels_all or []),
        "patient_id": patient_id,
        "detail": detail or "",
    }


def build_candidates(scored_codes: list[str]):
    candidates: list[dict] = []
    exclusions: list[dict] = []

    canonical = pl.read_parquet(DEDUP / "canonical_inventory.parquet")
    audit_inventory = pl.read_csv(
        PROJECT_ROOT / "results/tables/challenge_2020_audit/record_inventory.csv",
        infer_schema_length=10000,
    )
    ptb_age = {
        str(row["record_id"]): row["age"]
        for row in audit_inventory.filter(pl.col("source") == "ptb").iter_rows(
            named=True
        )
    }

    # ------------------------------------------------------------------
    # CPSC 2018 / CPSC-Extra / Georgia: Challenge canonical inventory.
    # ------------------------------------------------------------------
    challenge_sources = ["cpsc_2018", "cpsc_2018_extra", "georgia"]
    for row in canonical.filter(pl.col("source").is_in(challenge_sources)).iter_rows(
        named=True
    ):
        uid = row["canonical_id"]
        status = row["modelling_status"]
        labels_all = json.loads(row["dx_resolved"]) if row["dx_resolved"] else []
        provenance = (
            "PhysioNet Challenge 2020 1.0.2 training split "
            f"({row['source']} source)"
        )
        label_provenance = "Challenge 2020 reference labels (SNOMED-CT)"
        if status != "included":
            exclusions.append(
                _exclusion(
                    record_uid=uid,
                    source=row["source"],
                    source_record_id=row["canonical_challenge_record_id"],
                    provenance=provenance,
                    reason_code=status,
                    reason=row["exclusion_reason"]
                    or "excluded by Challenge canonical inventory",
                    labels_all=labels_all,
                )
            )
            continue
        if int(row["scored_label_count"]) == 0:
            exclusions.append(
                _exclusion(
                    record_uid=uid,
                    source=row["source"],
                    source_record_id=row["canonical_challenge_record_id"],
                    provenance=provenance,
                    reason_code="no_scored_label",
                    reason=(
                        "no label in the 27-class Challenge target space; "
                        "unscored labels preserved for future ontology expansion"
                    ),
                    labels_all=labels_all,
                )
            )
            continue
        candidates.append(
            _candidate(
                record_uid=uid,
                source=row["source"],
                source_record_id=row["canonical_challenge_record_id"],
                provenance=provenance,
                label_provenance=label_provenance,
                signal_path=DATASET_ROOT / row["signal_path"],
                header_path=DATASET_ROOT / row["header_path"],
                fs=float(row["fs"]),
                n_samples=int(row["n_samples"]),
                labels_all=labels_all,
                scored_codes=scored_codes,
                patient_id=None,
                split_group_id=uid,
            )
        )

    # ------------------------------------------------------------------
    # PTB Diagnostic ECG Database 1.0.0 (official).
    #
    # The Challenge record ID S#### is the 1-based ordinal into the official
    # PTB record list sorted by (patient directory, record stem).  This was
    # validated against age/sex for the 516 Challenge PTB records.
    # ------------------------------------------------------------------
    official_ptb = _official_ptb_records()
    ptb_by_index = {i + 1: row for i, row in enumerate(official_ptb)}
    ptb_consumed: set[str] = set()
    ptb_rows = canonical.filter(pl.col("source") == "ptb")
    for row in ptb_rows.iter_rows(named=True):
        uid = row["canonical_id"]
        challenge_id = row["canonical_challenge_record_id"]
        labels_all = json.loads(row["dx_resolved"]) if row["dx_resolved"] else []
        provenance = "PTB Diagnostic ECG Database 1.0.0 (official release)"
        label_provenance = (
            "Challenge 2020 SNOMED-CT mapping of the official PTB diagnosis"
        )
        index = int(challenge_id[1:])
        official = ptb_by_index.get(index)
        if official is None:
            exclusions.append(
                _exclusion(
                    record_uid=uid,
                    source="ptb",
                    source_record_id=challenge_id,
                    provenance=provenance,
                    reason_code="official_record_not_found",
                    reason="Challenge PTB ordinal did not resolve to an official record",
                    labels_all=labels_all,
                    detail=f"index={index}",
                )
            )
            continue
        ptb_consumed.add(official["stem"])
        status = row["modelling_status"]
        if status != "included":
            exclusions.append(
                _exclusion(
                    record_uid=f"ptb:patient{official['patient']}/{official['stem']}",
                    source="ptb",
                    source_record_id=official["stem"],
                    provenance=provenance,
                    reason_code=status,
                    reason=row["exclusion_reason"]
                    or "excluded by Challenge canonical inventory",
                    labels_all=labels_all,
                    patient_id=f"ptb:patient{official['patient']}",
                )
            )
            continue
        if int(row["scored_label_count"]) == 0:
            exclusions.append(
                _exclusion(
                    record_uid=f"ptb:patient{official['patient']}/{official['stem']}",
                    source="ptb",
                    source_record_id=official["stem"],
                    provenance=provenance,
                    reason_code="no_scored_label",
                    reason=(
                        "no label in the 27-class Challenge target space; "
                        "official PTB diagnosis preserved for future mapping"
                    ),
                    labels_all=labels_all,
                    patient_id=f"ptb:patient{official['patient']}",
                )
            )
            continue
        # Validate the ordinal mapping where metadata is present.
        age, sex = _ptb_label_metadata(official["header"])
        challenge_age = ptb_age.get(str(challenge_id))
        detail = ""
        if challenge_age is not None:
            try:
                challenge_age_value = float(challenge_age)
            except (TypeError, ValueError):
                challenge_age_value = None
            if (
                challenge_age_value is not None
                and not math.isnan(challenge_age_value)
                and age is not None
                and str(int(challenge_age_value)) != str(age)
            ):
                detail = (
                    f"age_mismatch challenge={challenge_age} official={age}"
                )
        candidates.append(
            _candidate(
                record_uid=f"ptb:patient{official['patient']}/{official['stem']}",
                source="ptb",
                source_record_id=official["stem"],
                provenance=provenance,
                label_provenance=label_provenance,
                signal_path=official["signal"],
                header_path=official["header"],
                fs=float(row["fs"]),
                n_samples=int(row["n_samples"]),
                labels_all=labels_all,
                scored_codes=scored_codes,
                patient_id=f"ptb:patient{official['patient']}",
                split_group_id=f"ptb:patient{official['patient']}",
            )
        )
        candidates[-1]["mapping_note"] = detail

    for official in official_ptb:
        if official["stem"] in ptb_consumed:
            continue
        exclusions.append(
            _exclusion(
                record_uid=f"ptb:patient{official['patient']}/{official['stem']}",
                source="ptb",
                source_record_id=official["stem"],
                provenance="PTB Diagnostic ECG Database 1.0.0 (official release)",
                reason_code="not_in_challenge_projection",
                reason=(
                    "official PTB record has no verified SNOMED target mapping; "
                    "preserved for future manual terminology review"
                ),
                patient_id=f"ptb:patient{official['patient']}",
            )
        )

    # ------------------------------------------------------------------
    # PTB-XL 1.0.3 (official).
    # ------------------------------------------------------------------
    ptbxl_rows = canonical.filter(pl.col("source") == "ptb-xl")
    ptbxl_consumed: set[int] = set()
    for row in ptbxl_rows.iter_rows(named=True):
        uid = row["canonical_id"]
        labels_all = json.loads(row["dx_resolved"]) if row["dx_resolved"] else []
        provenance = (
            "PTB-XL 1.0.3 official records500; labels are the Challenge 2020 "
            "SNOMED projection"
        )
        label_provenance = "PTB-XL 1.0.3 via Challenge 2020 SNOMED projection"
        if row["canonical_origin"] != "ptb-xl-1.0.3":
            exclusions.append(
                _exclusion(
                    record_uid=uid,
                    source="ptb-xl",
                    source_record_id=row["canonical_challenge_record_id"],
                    provenance=provenance,
                    reason_code="not_in_official_v103",
                    reason=(
                        "record is present only in the Challenge PTB-XL projection "
                        "and absent from official PTB-XL 1.0.3"
                    ),
                    labels_all=labels_all,
                )
            )
            continue
        ecg_id = int(uid.split(":", 1)[1].split("_", 1)[0])
        ptbxl_consumed.add(ecg_id)
        status = row["modelling_status"]
        if status != "included":
            exclusions.append(
                _exclusion(
                    record_uid=f"ptbxl:{ecg_id:05d}_hr",
                    source="ptb-xl",
                    source_record_id=f"{ecg_id:05d}_hr",
                    provenance=provenance,
                    reason_code=status,
                    reason=row["exclusion_reason"]
                    or "excluded by Challenge canonical inventory",
                    labels_all=labels_all,
                    patient_id=f"ptbxl:patient:{row['patient_id']}",
                )
            )
            continue
        if int(row["scored_label_count"]) == 0:
            exclusions.append(
                _exclusion(
                    record_uid=f"ptbxl:{ecg_id:05d}_hr",
                    source="ptb-xl",
                    source_record_id=f"{ecg_id:05d}_hr",
                    provenance=provenance,
                    reason_code="no_scored_label",
                    reason=(
                        "no label in the 27-class Challenge target space; "
                        "official PTB-XL annotations preserved for future expansion"
                    ),
                    labels_all=labels_all,
                    patient_id=f"ptbxl:patient:{row['patient_id']}",
                )
            )
            continue
        directory = PTBXL_ROOT / "records500" / f"{(ecg_id // 1000) * 1000:05d}"
        stem = directory / f"{ecg_id:05d}_hr"
        header = stem.with_suffix(".hea")
        signal = stem.with_suffix(".dat")
        if not header.exists():
            exclusions.append(
                _exclusion(
                    record_uid=f"ptbxl:{ecg_id:05d}_hr",
                    source="ptb-xl",
                    source_record_id=f"{ecg_id:05d}_hr",
                    provenance=provenance,
                    reason_code="official_file_missing",
                    reason="official PTB-XL records500 file is missing",
                    labels_all=labels_all,
                )
            )
            continue
        patient_id = row["patient_id"]
        patient_key = f"ptbxl:patient:{patient_id}"
        candidates.append(
            _candidate(
                record_uid=f"ptbxl:{ecg_id:05d}_hr",
                source="ptb-xl",
                source_record_id=f"{ecg_id:05d}_hr",
                provenance=provenance,
                label_provenance=label_provenance,
                signal_path=signal,
                header_path=header,
                fs=500.0,
                n_samples=5000,
                labels_all=labels_all,
                scored_codes=scored_codes,
                patient_id=patient_key,
                split_group_id=patient_key,
            )
        )

    # Any official PTB-XL record not referenced by the Challenge projection.
    for header in PTBXL_ROOT.glob("records500/*/*_hr.hea"):
        ecg_id = int(header.stem.split("_")[0])
        if ecg_id in ptbxl_consumed:
            continue
        exclusions.append(
            _exclusion(
                record_uid=f"ptbxl:{ecg_id:05d}_hr",
                source="ptb-xl",
                source_record_id=f"{ecg_id:05d}_hr",
                provenance="PTB-XL 1.0.3 official records500",
                reason_code="not_in_challenge_projection",
                reason=(
                    "official PTB-XL record has no verified Challenge SNOMED "
                    "projection; preserved for future mapping review"
                ),
            )
        )

    # ------------------------------------------------------------------
    # INCART 1.0.0 (official).
    # ------------------------------------------------------------------
    incart_patients = _parse_incart_patients(
        INCART_ROOT / "files/files-patients-diagnoses.txt"
    )
    incart_rows = canonical.filter(pl.col("source") == "st_petersburg_incart")
    incart_consumed: set[str] = set()
    for row in incart_rows.iter_rows(named=True):
        uid = row["canonical_id"]
        challenge_id = row["canonical_challenge_record_id"]
        labels_all = json.loads(row["dx_resolved"]) if row["dx_resolved"] else []
        provenance = "INCART 1.0.0 (official release)"
        label_provenance = (
            "Challenge 2020 SNOMED-CT mapping of the official INCART diagnosis"
        )
        official_id = f"I{int(challenge_id[1:]):02d}"
        patient = incart_patients.get(official_id)
        if patient is None:
            exclusions.append(
                _exclusion(
                    record_uid=uid,
                    source="st_petersburg_incart",
                    source_record_id=challenge_id,
                    provenance=provenance,
                    reason_code="official_record_not_found",
                    reason="Challenge INCART record did not resolve to an official record",
                    labels_all=labels_all,
                    detail=f"official_id={official_id}",
                )
            )
            continue
        incart_consumed.add(official_id)
        status = row["modelling_status"]
        patient_key = f"incart:patient{patient}"
        if status != "included":
            exclusions.append(
                _exclusion(
                    record_uid=f"incart:{official_id}",
                    source="st_petersburg_incart",
                    source_record_id=official_id,
                    provenance=provenance,
                    reason_code=status,
                    reason=row["exclusion_reason"]
                    or "excluded by Challenge canonical inventory",
                    labels_all=labels_all,
                    patient_id=patient_key,
                )
            )
            continue
        if int(row["scored_label_count"]) == 0:
            exclusions.append(
                _exclusion(
                    record_uid=f"incart:{official_id}",
                    source="st_petersburg_incart",
                    source_record_id=official_id,
                    provenance=provenance,
                    reason_code="no_scored_label",
                    reason=(
                        "no label in the 27-class Challenge target space; "
                        "official INCART diagnosis preserved for future mapping"
                    ),
                    labels_all=labels_all,
                    patient_id=patient_key,
                )
            )
            continue
        header = INCART_ROOT / "files" / f"{official_id}.hea"
        signal = INCART_ROOT / "files" / f"{official_id}.dat"
        if not header.exists():
            exclusions.append(
                _exclusion(
                    record_uid=f"incart:{official_id}",
                    source="st_petersburg_incart",
                    source_record_id=official_id,
                    provenance=provenance,
                    reason_code="official_file_missing",
                    reason="official INCART file is missing",
                    labels_all=labels_all,
                    patient_id=patient_key,
                )
            )
            continue
        candidates.append(
            _candidate(
                record_uid=f"incart:{official_id}",
                source="st_petersburg_incart",
                source_record_id=official_id,
                provenance=provenance,
                label_provenance=label_provenance,
                signal_path=signal,
                header_path=header,
                fs=float(row["fs"]),
                n_samples=int(row["n_samples"]),
                labels_all=labels_all,
                scored_codes=scored_codes,
                patient_id=patient_key,
                split_group_id=patient_key,
            )
        )

    for official_id in sorted(set(incart_patients) - incart_consumed):
        exclusions.append(
            _exclusion(
                record_uid=f"incart:{official_id}",
                source="st_petersburg_incart",
                source_record_id=official_id,
                provenance="INCART 1.0.0 (official release)",
                reason_code="not_in_challenge_projection",
                reason=(
                    "official INCART record is absent from the Challenge projection "
                    "and has no verified SNOMED target mapping"
                ),
                patient_id=f"incart:patient{incart_patients[official_id]}",
            )
        )

    # ------------------------------------------------------------------
    # Chapman-Shaoxing/Ningbo 1.0.0.
    # ------------------------------------------------------------------
    chapman_conflicts = pl.read_csv(CHAPMAN_CONFLICTS)
    conflict_ids: set[str] = set()
    for row in chapman_conflicts.iter_rows(named=True):
        conflict_ids.update(json.loads(row["record_ids"]))

    for header in sorted(CHAPMAN_ROOT.rglob("*.hea")):
        record_id = header.stem
        signal = header.with_suffix(".mat")
        provenance = "Chapman-Shaoxing/Ningbo 1.0.0 (PhysioNet ecg-arrhythmia)"
        label_provenance = "Chapman header #Dx (SNOMED-CT)"
        if record_id == "JS01052":
            exclusions.append(
                _exclusion(
                    record_uid=f"chapman:{record_id}",
                    source="chapman_ningbo",
                    source_record_id=record_id,
                    provenance=provenance,
                    reason_code="malformed_header",
                    reason="JS01052 header is malformed and cannot be parsed",
                )
            )
            continue
        labels_all = _parse_chapman_dx(header)
        if record_id in conflict_ids:
            exclusions.append(
                _exclusion(
                    record_uid=f"chapman:{record_id}",
                    source="chapman_ningbo",
                    source_record_id=record_id,
                    provenance=provenance,
                    reason_code="chapman_duplicate_conflict",
                    reason=(
                        "member of a Chapman exact-duplicate group with "
                        "annotation discrepancies; unresolved pending review"
                    ),
                    labels_all=labels_all,
                )
            )
            continue
        scored = [code for code in labels_all if code in set(scored_codes)]
        if not scored:
            exclusions.append(
                _exclusion(
                    record_uid=f"chapman:{record_id}",
                    source="chapman_ningbo",
                    source_record_id=record_id,
                    provenance=provenance,
                    reason_code="no_scored_label",
                    reason=(
                        "no label in the 27-class Challenge target space; "
                        "unscored Chapman labels preserved for future expansion"
                    ),
                    labels_all=labels_all,
                )
            )
            continue
        try:
            fs, n_samples, _ = _parse_header_shape(header)
        except Exception as exc:  # pragma: no cover - defensive
            exclusions.append(
                _exclusion(
                    record_uid=f"chapman:{record_id}",
                    source="chapman_ningbo",
                    source_record_id=record_id,
                    provenance=provenance,
                    reason_code="malformed_header",
                    reason=f"header shape could not be parsed: {exc}",
                    labels_all=labels_all,
                )
            )
            continue
        candidates.append(
            _candidate(
                record_uid=f"chapman:{record_id}",
                source="chapman_ningbo",
                source_record_id=record_id,
                provenance=provenance,
                label_provenance=label_provenance,
                signal_path=signal,
                header_path=header,
                fs=fs,
                n_samples=n_samples,
                labels_all=labels_all,
                scored_codes=scored_codes,
                patient_id=None,
                split_group_id=f"chapman:{record_id}",
            )
        )

    return candidates, exclusions


def _select_leads(record: wfdb.Record) -> tuple[np.ndarray, list[str]]:
    names = [str(name).strip().upper() for name in record.sig_name]
    indices = []
    for lead in LEADS:
        key = lead.upper()
        if key not in names:
            raise ValueError(f"missing lead {lead}; available={names}")
        indices.append(names.index(key))
    signal = np.asarray(record.p_signal, dtype=float)[:, indices]
    return signal, [names[i] for i in indices]


def build_cache(candidates: list[dict], cache_path: Path) -> None:
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    cache = np.lib.format.open_memmap(
        cache_path,
        mode="w+",
        dtype="float16",
        shape=(len(candidates), N_LEADS, TARGET_LENGTH),
    )
    failures: list[str] = []
    for index, row in enumerate(
        tqdm(candidates, desc="preprocess + hash candidates", unit="rec")
    ):
        try:
            record = wfdb.rdrecord(str(PROJECT_ROOT / row["header_path"]).removesuffix(".hea"))
            signal, _ = _select_leads(record)
            processed = preprocess_signal(signal, float(record.fs))
            if processed.shape != (N_LEADS, TARGET_LENGTH):
                raise ValueError(f"unexpected shape {processed.shape}")
        except Exception as exc:  # pragma: no cover - defensive
            failures.append(f"{row['record_uid']}: {exc}")
            cache[index] = 0
            row["cache_index"] = index
            row["signal_hash"] = None
            row["qc_status"] = "load_error"
            row["qc_detail"] = str(exc)
            row["max_abs_mv"] = None
            continue

        finite = bool(np.isfinite(processed).all())
        max_abs = float(np.max(np.abs(processed))) if finite else float("nan")
        if not finite:
            qc_status = "nonfinite"
            signal_hash = None
        elif max_abs > 20.0:
            qc_status = "implausible_amplitude"
            signal_hash = None
        else:
            qc_status = "ok"
            # Hash the model input at 0.1 microvolt resolution.  This makes
            # duplicates independent of WFDB container details and of the
            # source release while remaining exact for identical signals.
            quantized = np.round(processed, 4).astype("<f4")
            signal_hash = hashlib.sha256(quantized.tobytes()).hexdigest()

        cache[index] = processed.astype(np.float16)
        row["cache_index"] = index
        row["signal_hash"] = signal_hash
        row["qc_status"] = qc_status
        row["qc_detail"] = ""
        row["max_abs_mv"] = max_abs
        if index % 2000 == 0:
            cache.flush()

    cache.flush()
    del cache
    if failures:
        (TABLES / "cache_failures.txt").write_text("\n".join(failures) + "\n")


def deduplicate_and_split(candidates: list[dict], exclusions: list[dict]):
    included: list[dict] = []
    qc_ok: list[dict] = []
    for row in candidates:
        if row["qc_status"] != "ok" or not row["signal_hash"]:
            exclusions.append(
                _exclusion(
                    record_uid=row["record_uid"],
                    source=row["source"],
                    source_record_id=row["source_record_id"],
                    provenance=row["provenance"],
                    reason_code=f"excluded_{row['qc_status']}",
                    reason=(
                        f"signal failed quality control: {row['qc_status']}"
                        + (f" ({row['qc_detail']})" if row.get("qc_detail") else "")
                    ),
                    labels_all=json.loads(row["labels_all"]),
                    patient_id=row["patient_id"],
                )
            )
            continue
        qc_ok.append(row)

    groups: dict[str, list[dict]] = defaultdict(list)
    for row in qc_ok:
        groups[row["signal_hash"]].append(row)

    duplicate_groups = 0
    duplicate_redundant = 0
    duplicate_conflicts = 0
    for signal_hash, members in groups.items():
        members.sort(
            key=lambda row: (
                SOURCE_PRIORITY.get(row["source"], 99),
                row["record_uid"],
            )
        )
        label_sets = {
            frozenset(json.loads(row["labels_scored"])) for row in members
        }
        if len(label_sets) > 1:
            duplicate_conflicts += 1
            for row in members:
                exclusions.append(
                    _exclusion(
                        record_uid=row["record_uid"],
                        source=row["source"],
                        source_record_id=row["source_record_id"],
                        provenance=row["provenance"],
                        reason_code="duplicate_signal_label_conflict",
                        reason=(
                            "exact duplicate model input carries conflicting "
                            "27-class labels; unresolved pending review"
                        ),
                        labels_all=json.loads(row["labels_all"]),
                        patient_id=row["patient_id"],
                        detail=f"duplicate_group={signal_hash[:16]} "
                        f"members={[m['record_uid'] for m in members]}",
                    )
                )
            continue
        if len(members) > 1:
            duplicate_groups += 1
            duplicate_redundant += len(members) - 1
        representative = dict(members[0])
        representative["duplicate_group_size"] = len(members)
        representative["duplicate_aliases"] = _json_list(
            [m["record_uid"] for m in members]
        )
        representative["duplicate_group_hash"] = signal_hash
        for row in members[1:]:
            exclusions.append(
                _exclusion(
                    record_uid=row["record_uid"],
                    source=row["source"],
                    source_record_id=row["source_record_id"],
                    provenance=row["provenance"],
                    reason_code="duplicate_signal_redundant",
                    reason=(
                        "exact duplicate model input already represented by a "
                        "higher-priority source with identical labels"
                    ),
                    labels_all=json.loads(row["labels_all"]),
                    patient_id=row["patient_id"],
                    detail=f"represented_by={representative['record_uid']}",
                )
            )
        included.append(representative)

    # Deterministic, source-aware, patient-grouped split.
    for row in included:
        key = f"{SEED}|{row['source']}|{row['split_group_id']}"
        bucket = int(hashlib.sha256(key.encode()).hexdigest()[:16], 16) % 100
        if bucket < int(TRAIN_FRACTION * 100):
            row["split"] = "train"
        elif bucket < int((TRAIN_FRACTION + VAL_FRACTION) * 100):
            row["split"] = "val"
        else:
            row["split"] = "test"

    # Assertions: no split-group or signal-hash leakage across partitions.
    group_splits: dict[str, set[str]] = defaultdict(set)
    hash_splits: dict[str, set[str]] = defaultdict(set)
    for row in included:
        group_splits[row["split_group_id"]].add(row["split"])
        hash_splits[row["signal_hash"]].add(row["split"])
    bad_groups = {key: val for key, val in group_splits.items() if len(val) > 1}
    bad_hashes = {key: val for key, val in hash_splits.items() if len(val) > 1}
    if bad_groups:
        raise AssertionError(f"split-group leakage: {list(bad_groups)[:5]}")
    if bad_hashes:
        raise AssertionError(f"signal-hash leakage: {list(bad_hashes)[:5]}")

    return included, exclusions, {
        "duplicate_groups": duplicate_groups,
        "duplicate_redundant_records": duplicate_redundant,
        "duplicate_conflict_groups": duplicate_conflicts,
    }


def class_support(rows: list[dict], scored_codes: list[str]) -> dict[str, int]:
    counts = Counter()
    for row in rows:
        for code in json.loads(row["labels_scored"]):
            counts[code] += 1
    return {code: int(counts.get(code, 0)) for code in scored_codes}


def summarise(
    candidates: list[dict],
    included: list[dict],
    exclusions: list[dict],
    dedup_summary: dict,
    scored_codes: list[str],
) -> dict:
    by_source = Counter(row["source"] for row in included)
    by_split = Counter(row["split"] for row in included)
    by_split_source = Counter((row["split"], row["source"]) for row in included)
    exclusions_by_reason = Counter(row["reason_code"] for row in exclusions)
    exclusions_by_source = Counter(row["source"] for row in exclusions)

    overall_support = class_support(included, scored_codes)
    split_support = {
        split: class_support(
            [row for row in included if row["split"] == split], scored_codes
        )
        for split in SPLIT_NAMES
    }

    return {
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "seed": SEED,
        "target_classes": len(scored_codes),
        "class_order": scored_codes,
        "candidate_records_before_dedup": len(candidates),
        "included_records": len(included),
        "excluded_records": len(exclusions),
        "included_by_source": dict(sorted(by_source.items())),
        "included_by_split": dict(sorted(by_split.items())),
        "included_by_split_source": {
            f"{split}|{source}": count
            for (split, source), count in sorted(by_split_source.items())
        },
        "excluded_by_reason": dict(sorted(exclusions_by_reason.items())),
        "excluded_by_source": dict(sorted(exclusions_by_source.items())),
        "class_support_overall": overall_support,
        "class_support_by_split": split_support,
        "duplicate_audit": dedup_summary,
        "provenance_notes": {
            "cpsc_2018": "Challenge 2020 reference labels",
            "cpsc_2018_extra": "Challenge 2020 reference labels",
            "georgia": "Challenge 2020 reference labels",
            "ptb": "official PTB 1.0.0 signals; Challenge 2020 SNOMED mapping",
            "ptb-xl": "official PTB-XL 1.0.3 signals; Challenge 2020 SNOMED projection",
            "st_petersburg_incart": "official INCART 1.0.0 signals; Challenge 2020 SNOMED mapping",
            "chapman_ningbo": "Chapman-Shaoxing/Ningbo 1.0.0 header #Dx",
        },
        "label_policy": [
            "27 Challenge scored SNOMED outputs are the training targets.",
            "Unscored source labels are preserved in labels_all but are not targets.",
            "Records with no scored target are excluded from this experiment.",
            "No conflicting labels are unioned or resolved automatically.",
            "CRBBB and RBBB remain separate training targets.",
        ],
        "split_policy": {
            "method": "sha256(seed|source|split_group_id) mod 100",
            "train": TRAIN_FRACTION,
            "val": VAL_FRACTION,
            "test": 1.0 - TRAIN_FRACTION - VAL_FRACTION,
            "grouping": (
                "patient-level where a patient identifier exists "
                "(PTB, PTB-XL, INCART); record-level otherwise. "
                "Patient-level leakage cannot be ruled out for CPSC, "
                "CPSC-Extra, Georgia and Chapman because no public patient "
                "identifier is available."
            ),
            "test_use": "held out; not used for model selection or threshold tuning",
        },
    }


def write_report(summary: dict, included: list[dict], exclusions: list[dict]) -> None:
    lines: list[str] = []
    lines.append("# Experiment A cohort\n")
    lines.append(f"Created: {summary['created_utc']}\n")
    lines.append("This cohort is frozen. Source datasets and annotations were not modified.\n")
    lines.append("## Included records by source\n")
    lines.append("| Source | Included |")
    lines.append("|---|---:|")
    for source, count in summary["included_by_source"].items():
        lines.append(f"| {source} | {count} |")
    lines.append(f"| **Total** | **{summary['included_records']}** |\n")
    lines.append("## Included records by split\n")
    lines.append("| Split | Records |")
    lines.append("|---|---:|")
    for split in SPLIT_NAMES:
        lines.append(
            f"| {split} | {summary['included_by_split'].get(split, 0)} |"
        )
    lines.append("")
    lines.append("## Exclusion reasons\n")
    lines.append("| Reason | Records |")
    lines.append("|---|---:|")
    for reason, count in summary["excluded_by_reason"].items():
        lines.append(f"| {reason} | {count} |")
    lines.append(f"| **Total excluded** | **{summary['excluded_records']}** |\n")
    lines.append("## Label support (27 scored classes)\n")
    lines.append("| Code | Overall | Train | Val | Test |")
    lines.append("|---|---:|---:|---:|---:|")
    for code in summary["class_order"]:
        support = summary["class_support_by_split"]
        lines.append(
            f"| {code} | {summary['class_support_overall'][code]} | "
            f"{support['train'][code]} | {support['val'][code]} | "
            f"{support['test'][code]} |"
        )
    lines.append("")
    lines.append("## Duplicate audit\n")
    for key, value in summary["duplicate_audit"].items():
        lines.append(f"- {key}: {value}")
    lines.append("")
    lines.append("## Policy\n")
    for note in summary["label_policy"]:
        lines.append(f"- {note}")
    lines.append("")
    lines.append("## Split policy\n")
    policy = summary["split_policy"]
    lines.append(f"- Method: `{policy['method']}`")
    lines.append(f"- Train {policy['train']:.0%}, validation {policy['val']:.0%}, test {policy['test']:.0%}")
    lines.append(f"- Grouping: {policy['grouping']}")
    lines.append(f"- Test use: {policy['test_use']}")
    lines.append("")
    lines.append("## Files\n")
    lines.append("- `results/tables/experiment_a/cohort_manifest.parquet`")
    lines.append("- `results/tables/experiment_a/cohort_manifest.csv`")
    lines.append("- `results/tables/experiment_a/cohort_manifest.sha256`")
    lines.append("- `results/tables/experiment_a/exclusion_manifest.csv`")
    lines.append("- `results/tables/experiment_a/cohort_summary.json`")
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--skip-cache",
        action="store_true",
        help="reuse an existing cache/signals_f16.npy and candidates.parquet",
    )
    args = parser.parse_args()

    TABLES.mkdir(parents=True, exist_ok=True)
    CACHE.mkdir(parents=True, exist_ok=True)
    scored_codes = load_scored_codes()

    if args.skip_cache:
        candidates = pl.read_parquet(TABLES / "candidates.parquet").to_dicts()
        exclusions = pl.read_csv(
            TABLES / "exclusions_pre_cache.csv"
        ).to_dicts()
        # Recompute QC/dedup/split from cached hash metadata.
        # Force QC columns to Python-native values.
        for row in candidates:
            row["signal_hash"] = row["signal_hash"] or None
        included, exclusions, dedup_summary = deduplicate_and_split(
            candidates, exclusions
        )
    else:
        candidates, exclusions = build_candidates(scored_codes)
        candidates_path = TABLES / "candidates.parquet"
        pl.DataFrame(candidates, infer_schema_length=None).write_parquet(candidates_path)
        pl.DataFrame(exclusions, infer_schema_length=None).write_csv(TABLES / "exclusions_pre_cache.csv")
        build_cache(candidates, CACHE / "signals_f16.npy")
        pl.DataFrame(candidates, infer_schema_length=None).write_parquet(candidates_path)
        included, exclusions, dedup_summary = deduplicate_and_split(
            candidates, exclusions
        )

    summary = summarise(
        candidates, included, exclusions, dedup_summary, scored_codes
    )

    manifest = pl.DataFrame(included, infer_schema_length=None)
    manifest = manifest.sort(["split", "source", "record_uid"])
    manifest.write_parquet(TABLES / "cohort_manifest.parquet")
    manifest.write_csv(TABLES / "cohort_manifest.csv")
    manifest_hash = _sha256_file(TABLES / "cohort_manifest.csv")
    (TABLES / "cohort_manifest.sha256").write_text(
        manifest_hash + "\n", encoding="utf-8"
    )
    summary["manifest_sha256"] = manifest_hash

    pl.DataFrame(exclusions, infer_schema_length=None).sort(
        ["reason_code", "source", "record_uid"]
    ).write_csv(TABLES / "exclusion_manifest.csv")
    (TABLES / "cohort_summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    (CACHE / "cache_meta.json").write_text(
        json.dumps(
            {
                "shape": [len(candidates), N_LEADS, TARGET_LENGTH],
                "dtype": "float16",
                "description": (
                    "Preprocessed model inputs: 12 leads, 500 Hz, 10 s, "
                    "centre-mean removed. Row index is cache_index in "
                    "candidates.parquet."
                ),
                "signal_path_sha256": _sha256_file(CACHE / "signals_f16.npy"),
            },
            indent=2,
            sort_keys=True,
        )
        + "\n",
        encoding="utf-8",
    )
    write_report(summary, included, exclusions)

    print(json.dumps(
        {
            "included": summary["included_records"],
            "excluded": summary["excluded_records"],
            "by_source": summary["included_by_source"],
            "by_split": summary["included_by_split"],
            "duplicates": dedup_summary,
            "manifest_sha256": manifest_hash,
        },
        indent=2,
    ))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
