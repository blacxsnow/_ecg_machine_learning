"""Nine-source label-distribution analysis.

Sources:
- Training/auxiliary: CPSC 2018, CPSC-Extra, Georgia, PTB, PTB-XL, INCART, Chapman/Ningbo.
- External validation: LUDB, Brugada-HUCA.

The analysis reports raw source prevalence separately from a deduplicated
combined cohort.  It does not train models, modify datasets/labels, union
Chapman duplicate annotations, or force Brugada categories into the Challenge
ontology.
"""

from __future__ import annotations

import ast
import csv
import json
import re
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import polars as pl
import wfdb

PROJECT_ROOT = Path(__file__).resolve().parent.parent
OUT = PROJECT_ROOT / "results/tables/label_distribution_analysis"
REPORT = PROJECT_ROOT / "results/reports/label_distribution_analysis.md"

AUDIT_DIR = PROJECT_ROOT / "results/tables/challenge_2020_audit"
DEDUP_DIR = PROJECT_ROOT / "results/tables/challenge2020_dedup"
ADDITIONAL_DIR = PROJECT_ROOT / "results/tables/additional_ecg_datasets_audit"
DATASET_ROOT = PROJECT_ROOT / "datasets/challenge-2020-1.0.2"
PTBXL_ROOT = PROJECT_ROOT / "datasets/ptb-xl-a-large-publicly-available-electrocardiography-dataset-1.0.3"
PTB_ROOT = PROJECT_ROOT / "datasets/ptb-diagnostic-ecg-database-1.0.0"
INCART_ROOT = PROJECT_ROOT / "datasets/incartdb-1.0.0/files"
CHAPMAN_ROOT = PROJECT_ROOT / "datasets/ecg-arrhythmia-1.0.0/a-large-scale-12-lead-electrocardiogram-database-for-arrhythmia-study-1.0.0"
LUDB_ROOT = PROJECT_ROOT / "datasets/lobachevsky-university-electrocardiography-database-1.0.1"
BRUGADA_ROOT = PROJECT_ROOT / "datasets/brugada-huca-12-lead-ecg-recordings-for-the-study-of-brugada-syndrome-2.0.0"

ROLE_TRAIN = "training_auxiliary"
ROLE_VALID = "external_validation"
RARE_THRESHOLD = 100


def safe_df(rows: list[dict]) -> pl.DataFrame:
    if not rows:
        return pl.DataFrame()
    return pl.DataFrame(
        rows, infer_schema_length=max(len(rows), 1), strict=False
    )


def read_records(path: Path) -> list[str]:
    if not path.exists():
        return []
    return [
        line.strip()
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines()
        if line.strip() and not line.startswith("#")
    ]


def parse_comments(comments: list[str]) -> dict[str, str]:
    fields: dict[str, str] = {}
    for comment in comments:
        text = comment.lstrip("#").strip()
        if ":" in text:
            key, value = text.split(":", 1)
            fields[key.strip()] = value.strip()
        elif text:
            fields.setdefault("_free_text", "")
            fields["_free_text"] += text + " "
    return fields


def load_snomed_maps() -> tuple[dict[str, dict], dict[str, str]]:
    official = {}
    for filename in ["dx_mapping_scored.csv", "dx_mapping_unscored.csv"]:
        path = PROJECT_ROOT / "third_party/evaluation-2020" / filename
        with path.open(encoding="utf-8-sig", newline="") as handle:
            for row in csv.DictReader(handle):
                code = str(row["SNOMED CT Code"]).strip()
                official[code] = {
                    "description": row.get("Dx", ""),
                    "abbreviation": row.get("Abbreviation", ""),
                    "scored": "scored" if "scored" in filename and "unscored" not in filename else "unscored",
                }
    return official, {}


def load_condition_names_chapman() -> dict[str, str]:
    mapping = {}
    path = CHAPMAN_ROOT / "ConditionNames_SNOMED-CT.csv"
    if path.exists():
        with path.open(encoding="utf-8-sig", newline="") as handle:
            for row in csv.DictReader(handle):
                code = str(row.get("Snomed_CT", "")).strip()
                if code:
                    mapping[code] = row.get("Full Name", code)
    return mapping


def load_scp_descriptions() -> dict[str, str]:
    path = PTBXL_ROOT / "scp_statements.csv"
    descriptions = {}
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.reader(handle)
        next(reader)
        for row in reader:
            if row:
                descriptions[row[0]] = row[1] if len(row) > 1 else ""
    return descriptions


def load_scp_to_snomed() -> dict[str, str]:
    path = PROJECT_ROOT / "results/tables/challenge2020_reconciliation_v1/ptbxl_scp_to_snomed.csv"
    mapping = {}
    if path.exists():
        for row in pl.read_csv(path).iter_rows(named=True):
            if row.get("snomed_code"):
                mapping[str(row["scp_code"])] = str(row["snomed_code"])
    return mapping


def snomed_harmonised(code: str) -> str:
    # Official scored abbreviations are the default harmonised classes.
    scored = {
        "270492004": "IAVB",
        "164889003": "AF",
        "164890007": "AFL",
        "426627000": "Brady",
        "713427006": "CRBBB",
        "713426002": "IRBBB",
        "445118002": "LAnFB",
        "39732003": "LAD",
        "164909002": "LBBB",
        "251146004": "LQRSV",
        "698252002": "NSIVCB",
        "10370003": "PR",
        "284470004": "PAC",
        "63593006": "PAC",  # SVPB -> PAC broad class
        "427172004": "PVC",
        "17338001": "PVC",  # VPB -> PVC broad class
        "164947007": "LPR",
        "111975006": "LQT",
        "164917005": "QAb",
        "47665007": "RAD",
        "59118001": "RBBB",
        "427393009": "SA",
        "426177001": "SB",
        "426783006": "NSR",
        "427084000": "STach",
        "164934002": "TAb",
        "59931005": "TInv",
        "429622005": "STD",
        "164931005": "STE",
    }
    if code in scored:
        return scored[code]
    unscored = {
        "164865005": "MI",
        "164861001": "MI",
        "164867002": "MI",
        "54329005": "MI",
        "413844008": "MI",
        "164873001": "LVH",
        "428750005": "ST/T other",
        "55930002": "ST/T other",
        "164930006": "ST/T other",
        "164951009": "Other",
        "67741000119109": "Other",
        "446813000": "Other",
        "89792004": "Other",
        "426761007": "Other",
        "67198005": "Other",
        "164884008": "PVC",
        "195080001": "AFL",
        "233897008": "Other",
        "55827005": "Other",
        "61721007": "Other",
        "365413008": "Other",
        "6374002": "BBB",
        "251120003": "ILBBB",
        "164896001": "Other",
        "164912004": "Other",
        "251205003": "Other",
        "10370003": "PR",
        "425419005": "Ischemia",
        "425623009": "Ischemia",
        "426434006": "Ischemia",
        "445211001": "Other",
        "446358003": "Other",
        "11157007": "Other",
        "74390002": "Other",
        "266249003": "LVH",
        "251180001": "Other",
        "27885002": "Other",
        "195042002": "Other",
        "233917008": "Other",
        "713422000": "Other",
        "428417006": "Other",
        "733534002": "LBBB",
        "164937009": "Other",
        "251223006": "Other",
        "106068003": "Other",
        "251199005": "Other",
        "29320008": "Other",
        "13640000": "Other",
        "425856008": "Other",
        "195126007": "Other",
        "253352002": "Other",
        "251268003": "Other",
        "251266004": "Other",
        "426995002": "Other",
        "251164006": "Other",
        "195060002": "Other",
        "413444003": "Other",
        "370365005": "Other",
        "74615001": "Other",
        "704997005": "Other",
        "164895002": "Other",
        "82226007": "Other",
        "111288001": "Other",
        "251259000": "Other",
        "164921003": "Other",
        "81898007": "Other",
        "55827005": "Other",
        "61721007": "Other",
        "233897008": "Other",
        "365413008": "Other",
        "6374002": "BBB",
        "195080001": "AFL",
        "446813000": "Other",
        "67741000119109": "Other",
        "89792004": "Other",
        "164951009": "Other",
        "428750005": "ST/T other",
        "55930002": "ST/T other",
        "164930006": "ST/T other",
        "10370003": "PR",
    }
    return unscored.get(code, "UNMAPPED")


def scp_harmonised(scp_code: str, scp_to_snomed: dict[str, str]) -> str:
    snomed = scp_to_snomed.get(scp_code)
    if snomed:
        return snomed_harmonised(snomed)
    direct = {
        "SR": "NSR",
        "NORM": "NSR",
        "PACE": "PR",
        "PVC": "PVC",
        "PAC": "PAC",
        "STD_": "STD",
        "STE_": "STE",
        "TAB_": "TAb",
        "INVT": "TInv",
        "LNGQT": "LQT",
        "LPR": "LPR",
        "LAFB": "LAnFB",
        "IRBBB": "IRBBB",
        "CRBBB": "CRBBB",
        "CLBBB": "LBBB",
        "ILBBB": "ILBBB",
        "IVCD": "NSIVCB",
        "AFIB": "AF",
        "AFLT": "AFL",
        "SBRAD": "SB",
        "STACH": "STach",
        "SARRH": "SA",
    }
    return direct.get(scp_code, "Other")


def text_harmonised(text: str, dataset: str) -> set[str]:
    text = text.lower()
    classes = set()
    if dataset == "ptb":
        if "healthy control" in text or "normal" in text:
            classes.add("NSR")
        if "myocardial infarction" in text or "infarct" in text:
            classes.add("MI")
        if "coronary artery disease" in text or "ischemia" in text:
            classes.add("Ischemia")
        if "right bundle" in text:
            classes.add("RBBB")
        if "left bundle" in text:
            classes.add("LBBB")
        if "bundle branch" in text and "right" not in text and "left" not in text:
            classes.add("BBB")
        if "hypertrophy" in text:
            classes.add("LVH")
        if "cardiomyopathy" in text or "heart failure" in text:
            classes.add("Cardiomyopathy/HF")
        if "valvular" in text or "valve" in text:
            classes.add("Valve disease")
        if "myocarditis" in text:
            classes.add("Myocarditis")
        if "arrhythmia" in text or "dysrhythmia" in text:
            classes.add("Other")
    elif dataset == "incart":
        if "acute mi" in text:
            classes.add("MI")
        if "coronary artery disease" in text:
            classes.add("Ischemia")
        if "hypertension" in text:
            classes.add("Other")
        if "left ventricular hypertrophy" in text:
            classes.add("LVH")
        if "atrial fibrillation" in text:
            classes.add("AF")
        if "supraventricular tachycardia" in text:
            classes.add("Other")
        if "wpw" in text:
            classes.add("Other")
        if "av block" in text:
            classes.add("IAVB")
        if "bundle branch block" in text:
            classes.add("RBBB")
        if "pvc" in text or "ventricular" in text:
            classes.add("PVC")
        if "st elevation" in text:
            classes.add("STE")
        if "bradycardia" in text:
            classes.add("Brady")
        if "tachycardia" in text and "supraventricular" not in text:
            classes.add("STach")
        if "sinus" in text and not classes:
            classes.add("NSR")
    return classes or {"Other"}


def ludb_harmonised(label: str) -> str:
    text = label.lower()
    if "sinus rhythm" in text:
        return "NSR"
    if "sinus bradycardia" in text:
        return "SB"
    if "sinus tachycardia" in text:
        return "STach"
    if "sinus arrhythmia" in text:
        return "SA"
    if "atrial fibrillation" in text:
        return "AF"
    if "atrial flutter" in text:
        return "AFL"
    if "i degree av block" in text:
        return "IAVB"
    if "iii degree av" in text:
        return "Other"
    if "incomplete right bundle" in text:
        return "IRBBB"
    if "complete right bundle" in text:
        return "CRBBB"
    if "incomplete left bundle" in text:
        return "ILBBB"
    if "left anterior hemiblock" in text:
        return "LAnFB"
    if "left ventricular hypertrophy" in text or "left ventricular overload" in text:
        return "LVH"
    if "left atrial" in text or "right atrial" in text:
        return "Other"
    if "ischemia" in text or "scar" in text or "stemi" in text:
        return "MI" if "stemi" in text or "scar" in text else "Ischemia"
    if "non-specific repolarization" in text:
        return "TAb"
    if "pacemaker" in text:
        return "PR"
    if "early repolarization" in text:
        return "Other"
    if "electric axis" in text:
        if "left axis" in text:
            return "LAD"
        if "right axis" in text:
            return "RAD"
        return "Other"
    return "Other"


def load_cpsc_like(source: str, role: str) -> list[dict]:
    official, _ = load_snomed_maps()
    inventory = pl.read_csv(AUDIT_DIR / "record_inventory.csv", infer_schema_length=10000)
    inventory = inventory.filter(pl.col("source") == source)
    records = []
    for row in inventory.iter_rows(named=True):
        labels = [x for x in str(row["dx"]).split(",") if x] if row["dx"] else []
        records.append(
            {
                "dataset": source,
                "role": role,
                "record_id": row["record_id"],
                "patient_id": None,
                "native_labels": [
                    {
                        "code": code,
                        "label": official.get(code, {}).get("description", code),
                        "system": "SNOMED-CT",
                    }
                    for code in sorted(set(labels))
                ],
                "native_system": "SNOMED-CT",
                "harmonised_labels": {snomed_harmonised(code) for code in labels},
            }
        )
    return records


def load_ptb() -> list[dict]:
    records = []
    for record_name in read_records(PTB_ROOT / "RECORDS"):
        path = PTB_ROOT / record_name
        try:
            header = wfdb.rdheader(str(path))
        except Exception:
            continue
        fields = parse_comments(header.comments)
        texts = []
        for key in [
            "Reason for admission",
            "Acute infarction (localization)",
            "Former infarction (localization)",
            "Additional diagnoses",
            "Diagnose",
        ]:
            value = fields.get(key, "").strip()
            if value and value.lower() not in {"no", "n/a", "none"}:
                texts.append(value)
        native_labels = [
            {"code": "TEXT", "label": text, "system": "clinical free text"}
            for text in sorted(set(texts))
        ]
        harmonised = set()
        for text in texts:
            harmonised |= text_harmonised(text, "ptb")
        records.append(
            {
                "dataset": "ptb",
                "role": ROLE_TRAIN,
                "record_id": Path(record_name).name,
                "patient_id": Path(record_name).parts[0],
                "native_labels": native_labels,
                "native_system": "clinical free text",
                "harmonised_labels": harmonised or {"Other"},
                "clinical_fields": fields,
            }
        )
    return records


def load_ptbxl() -> list[dict]:
    meta = pl.read_csv(PTBXL_ROOT / "ptbxl_database.csv")
    scp_to_snomed = load_scp_to_snomed()
    descriptions = load_scp_descriptions()
    records = []
    for row in meta.iter_rows(named=True):
        try:
            scp = ast.literal_eval(row["scp_codes"])
        except (ValueError, SyntaxError):
            scp = {}
        codes = sorted(scp)
        records.append(
            {
                "dataset": "ptb-xl",
                "role": ROLE_TRAIN,
                "record_id": str(row["ecg_id"]),
                "patient_id": str(row["patient_id"]),
                "native_labels": [
                    {
                        "code": code,
                        "label": descriptions.get(code, code),
                        "system": "SCP-ECG",
                    }
                    for code in codes
                ],
                "native_system": "SCP-ECG",
                "harmonised_labels": {scp_harmonised(code, scp_to_snomed) for code in codes}
                or {"UNMAPPED"},
            }
        )
    return records


def load_incart() -> list[dict]:
    records = []
    for record_name in read_records(INCART_ROOT / "RECORDS"):
        path = INCART_ROOT / record_name
        try:
            header = wfdb.rdheader(str(path))
        except Exception:
            continue
        diagnosis = ""
        patient_id = None
        for comment in header.comments:
            low = comment.lower()
            if "diagnoses" in low:
                diagnosis = comment.split("diagnoses", 1)[1].lstrip(">:").strip()
            match = re.search(r"patient\s+(\d+)", comment, re.IGNORECASE)
            if match:
                patient_id = match.group(1)
        native = [{"code": "TEXT", "label": diagnosis, "system": "clinical diagnosis text"}] if diagnosis else []
        records.append(
            {
                "dataset": "incart",
                "role": ROLE_TRAIN,
                "record_id": record_name,
                "patient_id": patient_id,
                "native_labels": native,
                "native_system": "clinical diagnosis text",
                "harmonised_labels": text_harmonised(diagnosis, "incart") if diagnosis else {"UNMAPPED"},
            }
        )
    return records


def load_chapman() -> list[dict]:
    names = load_condition_names_chapman()
    official, _ = load_snomed_maps()
    records = []
    for header_path in sorted(CHAPMAN_ROOT.glob("WFDBRecords/**/*.hea")):
        record_path = header_path.with_suffix("")
        try:
            header = wfdb.rdheader(str(record_path))
        except Exception:
            continue
        fields = parse_comments(header.comments)
        dx = fields.get("Dx", "")
        codes = [x.strip() for x in re.split(r"[,; ]+", dx) if x.strip()]
        records.append(
            {
                "dataset": "chapman_ningbo",
                "role": ROLE_TRAIN,
                "record_id": header_path.stem,
                "patient_id": header_path.stem,
                "native_labels": [
                    {
                        "code": code,
                        "label": names.get(code) or official.get(code, {}).get("description", code),
                        "system": "SNOMED-CT",
                    }
                    for code in sorted(set(codes))
                ],
                "native_system": "SNOMED-CT",
                "harmonised_labels": {snomed_harmonised(code) for code in codes},
            }
        )
    return records


def load_ludb() -> list[dict]:
    meta = {
        int(row["ID"]): row
        for row in pl.read_csv(LUDB_ROOT / "ludb.csv").iter_rows(named=True)
    }
    records = []
    for record_name in read_records(LUDB_ROOT / "RECORDS"):
        record_id = Path(record_name).name
        row = meta.get(int(record_id))
        if row is None:
            continue
        labels = []
        for column in [
            "Rhythms",
            "Electric axis of the heart",
            "Conduction abnormalities",
            "Extrasystolies",
            "Hypertrophies",
            "Cardiac pacing",
            "Ischemia",
            "Non-specific repolarization abnormalities",
            "Other states",
        ]:
            value = row.get(column)
            if value:
                labels.extend(
                    [x.strip() for x in str(value).replace("\r", "").split("\n") if x.strip()]
                )
        labels = sorted(set(labels))
        records.append(
            {
                "dataset": "ludb",
                "role": ROLE_VALID,
                "record_id": record_id,
                "patient_id": record_id,
                "native_labels": [
                    {"code": label, "label": label, "system": "human-readable category"}
                    for label in labels
                ],
                "native_system": "human-readable category",
                "harmonised_labels": {ludb_harmonised(label) for label in labels},
            }
        )
    return records


def load_brugada() -> list[dict]:
    meta = {
        int(row["patient_id"]): row
        for row in pl.read_csv(BRUGADA_ROOT / "metadata.csv").iter_rows(named=True)
    }
    records = []
    for record_name in read_records(BRUGADA_ROOT / "RECORDS"):
        record_id = Path(record_name).name
        row = meta.get(int(record_id))
        if row is None:
            continue
        labels = []
        if int(row["brugada"]) == 1:
            labels.append("brugada")
        if int(row["any_basal_pattern"]) == 1:
            labels.append("any_basal_pattern")
        if int(row["basal_pattern"]) == 1:
            labels.append("basal_pattern_1")
        elif int(row["basal_pattern"]) == 2:
            labels.append("basal_pattern_2")
        if int(row["sudden_death"]) == 1:
            labels.append("sudden_death")
        records.append(
            {
                "dataset": "brugada_huca",
                "role": ROLE_VALID,
                "record_id": record_id,
                "patient_id": str(row["patient_id"]),
                "native_labels": [
                    {"code": label, "label": label, "system": "Brugada category"}
                    for label in labels
                ],
                "native_system": "Brugada category",
                "harmonised_labels": {f"Brugada::{label}" for label in labels},
            }
        )
    return records


def load_duplicate_representatives() -> dict[str, str]:
    path = ADDITIONAL_DIR / "within_dataset_duplicates.csv"
    mapping = {}
    if not path.exists():
        return mapping
    aliases = {
        "LUDB": "ludb",
        "Brugada-HUCA": "brugada_huca",
        "Chapman-Shaoxing/Ningbo": "chapman_ningbo",
    }
    df = pl.read_csv(path)
    for row in df.iter_rows(named=True):
        try:
            ids = json.loads(row["record_ids"])
        except (TypeError, ValueError):
            continue
        dataset = aliases.get(row["dataset"], row["dataset"])
        if len(ids) > 1:
            rep = sorted(ids)[0]
            for record_id in ids:
                mapping[f"{dataset}::{record_id}"] = rep
    return mapping


def dedup_records(records: list[dict], duplicate_map: dict[str, str]) -> list[dict]:
    unique = []
    seen = set()
    for record in records:
        key = f"{record['dataset']}::{record['record_id']}"
        rep = duplicate_map.get(key, record["record_id"])
        if rep in seen:
            continue
        seen.add(rep)
        unique.append(record)
    return unique


def cpsc_canonical_records() -> list[dict]:
    canonical = pl.read_parquet(DEDUP_DIR / "canonical_inventory.parquet")
    canonical = canonical.filter(
        pl.col("source").is_in(["cpsc_2018", "cpsc_2018_extra", "georgia"])
        & pl.col("dx_resolved").is_not_null()
    )
    records = []
    for row in canonical.iter_rows(named=True):
        labels = json.loads(row["dx_resolved"]) if row["dx_resolved"] else []
        records.append(
            {
                "dataset": row["source"] + "_canonical",
                "role": ROLE_TRAIN,
                "record_id": row["canonical_id"],
                "patient_id": None,
                "native_labels": [
                    {"code": code, "label": code, "system": "SNOMED-CT"}
                    for code in labels
                ],
                "native_system": "SNOMED-CT",
                "harmonised_labels": {snomed_harmonised(code) for code in labels},
            }
        )
    return records


def distribution_rows(records: list[dict], all_records: list[dict]) -> tuple[list[dict], list[dict]]:
    native_counts = Counter()
    native_patients = defaultdict(set)
    class_counts = Counter()
    class_patients = defaultdict(set)
    total_records = len(all_records)
    total_patients = len({r["patient_id"] for r in all_records if r["patient_id"]})

    for record in records:
        seen_native = set()
        for item in record["native_labels"]:
            key = (item["code"], item["label"], item["system"])
            if key not in seen_native:
                seen_native.add(key)
                native_counts[key] += 1
                if record["patient_id"]:
                    native_patients[key].add(record["patient_id"])
        for cls in record["harmonised_labels"]:
            class_counts[cls] += 1
            if record["patient_id"]:
                class_patients[cls].add(record["patient_id"])

    native_rows = []
    for (code, label, system), count in native_counts.most_common():
        native_rows.append(
            {
                "native_code": code,
                "native_label": label,
                "native_system": system,
                "records": count,
                "pct_records": 100.0 * count / total_records if total_records else 0.0,
                "patients": len(native_patients[(code, label, system)]) if total_patients else None,
                "pct_patients": (
                    100.0 * len(native_patients[(code, label, system)]) / total_patients
                    if total_patients else None
                ),
            }
        )
    class_rows = []
    for cls, count in class_counts.most_common():
        class_rows.append(
            {
                "harmonised_class": cls,
                "records": count,
                "pct_records": 100.0 * count / total_records if total_records else 0.0,
                "patients": len(class_patients[cls]) if total_patients else None,
                "pct_patients": (
                    100.0 * len(class_patients[cls]) / total_patients if total_patients else None
                ),
            }
        )
    return native_rows, class_rows


def combined_support(records: list[dict], analysis: str) -> list[dict]:
    total = len(records)
    class_counts = Counter()
    dataset_contrib = defaultdict(Counter)
    for record in records:
        for cls in record["harmonised_labels"]:
            if cls == "UNMAPPED":
                continue
            class_counts[cls] += 1
            dataset_contrib[cls][record["dataset"]] += 1
    rows = []
    for cls, count in class_counts.most_common():
        rows.append(
            {
                "analysis": analysis,
                "harmonised_class": cls,
                "records": count,
                "pct_records": 100.0 * count / total if total else 0.0,
                "n_datasets_supporting": len(dataset_contrib[cls]),
                "dataset_contributions": json.dumps(dict(dataset_contrib[cls]), sort_keys=True),
                "total_records_in_analysis": total,
            }
        )
    return rows


def cooccurrence_rows(records: list[dict], analysis: str, top_n: int = 100) -> list[dict]:
    pair_counts = Counter()
    total = len(records)
    for record in records:
        classes = sorted(c for c in record["harmonised_labels"] if c != "UNMAPPED")
        for i, first in enumerate(classes):
            for second in classes[i + 1 :]:
                pair_counts[(first, second)] += 1
    rows = []
    for (first, second), count in pair_counts.most_common(top_n):
        rows.append(
            {
                "analysis": analysis,
                "class_a": first,
                "class_b": second,
                "records": count,
                "pct_records": 100.0 * count / total if total else 0.0,
            }
        )
    return rows


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    REPORT.parent.mkdir(parents=True, exist_ok=True)

    sources = {
        "cpsc_2018": load_cpsc_like("cpsc_2018", ROLE_TRAIN),
        "cpsc_2018_extra": load_cpsc_like("cpsc_2018_extra", ROLE_TRAIN),
        "georgia": load_cpsc_like("georgia", ROLE_TRAIN),
        "ptb": load_ptb(),
        "ptb-xl": load_ptbxl(),
        "incart": load_incart(),
        "chapman_ningbo": load_chapman(),
        "ludb": load_ludb(),
        "brugada_huca": load_brugada(),
    }

    # Raw native and harmonised distributions per dataset.
    native_rows = []
    class_rows = []
    role_inventory = []
    for dataset, records in sources.items():
        native, classes = distribution_rows(records, records)
        for row in native:
            native_rows.append({"dataset": dataset, "role": records[0]["role"] if records else "", **row})
        for row in classes:
            class_rows.append({"dataset": dataset, "role": records[0]["role"] if records else "", **row})
        role_inventory.append(
            {
                "dataset": dataset,
                "role": records[0]["role"] if records else "",
                "records": len(records),
                "patients": len({r["patient_id"] for r in records if r["patient_id"]}) or None,
                "native_system": records[0]["native_system"] if records else "",
                "native_labels": len({(item["code"], item["label"]) for r in records for item in r["native_labels"]}),
                "harmonised_classes": len({c for r in records for c in r["harmonised_labels"]}),
            }
        )
    safe_df(native_rows).write_csv(OUT / "native_label_distribution.csv")
    safe_df(class_rows).write_csv(OUT / "harmonised_class_distribution.csv")
    safe_df(role_inventory).write_csv(OUT / "dataset_role_inventory.csv")

    # Raw combined training/auxiliary support.
    train_records = [r for r in sources.values() for r in r if r["role"] == ROLE_TRAIN]
    valid_records = [r for r in sources.values() for r in r if r["role"] == ROLE_VALID]
    raw_support = combined_support(train_records, "raw_training_auxiliary")

    # Deduplicated training/auxiliary support:
    # - CPSC/CPSC-Extra/Georgia: Challenge canonical records with resolved labels.
    # - PTB/PTB-XL/INCART: no official duplicates (PTB-XL 1.0.3 is deduplicated).
    # - Chapman: one representative per exact file-duplicate group.
    duplicate_map = load_duplicate_representatives()
    cpsc_canonical = cpsc_canonical_records()
    ptb_records = [r for r in sources["ptb"]]
    ptbxl_records = [r for r in sources["ptb-xl"]]
    incart_records = [r for r in sources["incart"]]
    chapman_records = [r for r in sources["chapman_ningbo"]]
    chapman_unique = dedup_records(chapman_records, duplicate_map)
    dedup_train = cpsc_canonical + ptb_records + ptbxl_records + incart_records + chapman_unique
    dedup_support = combined_support(dedup_train, "deduplicated_training_auxiliary")

    # External validation separately.
    ludb_records = [r for r in sources["ludb"]]
    brugada_records = [r for r in sources["brugada_huca"]]
    brugada_unique = dedup_records(brugada_records, duplicate_map)
    valid_support = combined_support(valid_records, "raw_external_validation")
    valid_dedup_support = combined_support(ludb_records + brugada_unique, "deduplicated_external_validation")

    support_rows = raw_support + dedup_support + valid_support + valid_dedup_support
    safe_df(support_rows).write_csv(OUT / "combined_class_support.csv")

    # Dataset-by-class presence matrix for training/auxiliary sources.
    train_datasets = ["cpsc_2018", "cpsc_2018_extra", "georgia", "ptb", "ptb-xl", "incart", "chapman_ningbo"]
    all_classes = sorted({row["harmonised_class"] for row in class_rows if row["dataset"] in train_datasets})
    presence_rows = []
    for cls in all_classes:
        for dataset in train_datasets:
            count = sum(1 for r in sources[dataset] if cls in r["harmonised_labels"])
            presence_rows.append(
                {
                    "harmonised_class": cls,
                    "dataset": dataset,
                    "records": count,
                    "present": count > 0,
                }
            )
    presence = pl.DataFrame(presence_rows)
    presence.write_csv(OUT / "dataset_class_presence.csv")

    # Rare/absent classes.
    dedup_lookup = {row["harmonised_class"]: row for row in dedup_support}
    rare_rows = []
    for cls in all_classes:
        dedup_row = dedup_lookup.get(cls)
        support_count = dedup_row["records"] if dedup_row else 0
        n_datasets = sum(
            1 for dataset in train_datasets
            if any(cls in r["harmonised_labels"] for r in sources[dataset])
        )
        if support_count == 0:
            status = "absent_from_deduplicated_cohort"
        elif support_count < RARE_THRESHOLD:
            status = "rare"
        else:
            status = "supported"
        rare_rows.append(
            {
                "harmonised_class": cls,
                "deduplicated_support": support_count,
                "n_datasets_supporting": n_datasets,
                "status": status,
                "threshold": RARE_THRESHOLD,
            }
        )
    safe_df(rare_rows).sort(["status", "deduplicated_support"]).write_csv(OUT / "rare_absent_classes.csv")

    # Co-occurrence.
    cooc_raw = cooccurrence_rows(train_records, "raw_training_auxiliary")
    cooc_dedup = cooccurrence_rows(dedup_train, "deduplicated_training_auxiliary")
    safe_df(cooc_raw + cooc_dedup).write_csv(OUT / "cooccurrence_top_pairs.csv")

    # Unmapped terminology.
    unmapped_rows = []
    for dataset, records in sources.items():
        counter = Counter()
        for record in records:
            if "UNMAPPED" in record["harmonised_labels"]:
                for item in record["native_labels"]:
                    if snomed_harmonised(item["code"]) == "UNMAPPED" if item["system"] == "SNOMED-CT" else False:
                        counter[(item["code"], item["label"])] += 1
                if not record["native_labels"]:
                    counter[("", "no native label")] += 1
        for (code, label), count in counter.most_common():
            unmapped_rows.append(
                {
                    "dataset": dataset,
                    "native_code": code,
                    "native_label": label,
                    "records": count,
                    "reason": "No harmonised mapping in current rule set",
                }
            )
    safe_df(unmapped_rows).write_csv(OUT / "unmapped_terminology.csv")

    # Chapman conflicting duplicate groups (separate, no union).
    chapman_conflicts = []
    conflict_path = ADDITIONAL_DIR / "duplicate_annotation_discrepancies.csv"
    if conflict_path.exists():
        df = pl.read_csv(conflict_path)
        for row in df.filter(pl.col("dataset") == "Chapman-Shaoxing/Ningbo").iter_rows(named=True):
            chapman_conflicts.append(
                {
                    "record_ids": row["record_ids"],
                    "labels": row["labels"],
                    "n_records": row["n_records"],
                    "sha256": row["sha256"],
                    "policy": "keep separate; no automatic union",
                }
            )
    safe_df(chapman_conflicts).write_csv(OUT / "chapman_duplicate_conflict_groups.csv")

    # Brugada categories separately.
    brugada_rows = []
    for label in ["brugada", "any_basal_pattern", "basal_pattern_1", "basal_pattern_2", "sudden_death"]:
        count = sum(1 for record in brugada_records if f"Brugada::{label}" in record["harmonised_labels"])
        brugada_rows.append(
            {
                "category": label,
                "records": count,
                "pct_records": 100.0 * count / len(brugada_records) if brugada_records else 0.0,
                "patients": count,
                "pct_patients": 100.0 * count / len(brugada_records) if brugada_records else 0.0,
                "policy": "Brugada-specific category; not mapped to Challenge ontology",
            }
        )
    safe_df(brugada_rows).write_csv(OUT / "brugada_label_distribution.csv")

    # Summary JSON.
    summary = {
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "roles": {
            "training_auxiliary": train_datasets,
            "external_validation": ["ludb", "brugada_huca"],
        },
        "raw_training_auxiliary_records": len(train_records),
        "deduplicated_training_auxiliary_records": len(dedup_train),
        "raw_external_validation_records": len(valid_records),
        "deduplicated_external_validation_records": len(ludb_records) + len(brugada_unique),
        "cpsc_canonical_records_with_resolved_labels": len(cpsc_canonical),
        "chapman_unique_records": len(chapman_unique),
        "brugada_unique_records": len(brugada_unique),
        "chapman_conflict_groups": len(chapman_conflicts),
        "unmapped_terminology_rows": len(unmapped_rows),
        "rare_absent_rows": len(rare_rows),
        "notes": [
            "Raw prevalence includes all records in each source.",
            "Deduplicated prevalence uses canonical/resolved records where available and one representative per exact duplicate group.",
            "Chapman duplicate-conflict groups are not unioned.",
            "Brugada categories are reported separately and are not forced into the Challenge ontology.",
        ],
    }
    (OUT / "label_distribution_summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )

    # Report
    lines = [
        "# Nine-Source Label-Distribution Baseline",
        "",
        f"Generated: {datetime.now(timezone.utc).isoformat()}",
        "",
        "This is a label-distribution audit. It does not train models, modify",
        "datasets or labels, union Chapman conflict groups, or force Brugada",
        "categories into the Challenge ontology.",
        "",
        "## 1. Role-separated inventories",
        "",
        "### A. Training and auxiliary diagnostic inventory",
        "",
        "| Dataset | Records | Patients | Native system |",
        "|---|---:|---:|---|",
    ]
    for row in role_inventory:
        if row["role"] == ROLE_TRAIN:
            lines.append(
                f"| {row['dataset']} | {row['records']} | {row['patients'] or 'unknown'} | {row['native_system']} |"
            )
    lines += [
        "",
        "### B. External validation inventory",
        "",
        "| Dataset | Records | Patients | Native system |",
        "|---|---:|---:|---|",
    ]
    for row in role_inventory:
        if row["role"] == ROLE_VALID:
            lines.append(
                f"| {row['dataset']} | {row['records']} | {row['patients'] or 'unknown'} | {row['native_system']} |"
            )
    lines += [
        "",
        "The inventories are kept separate. Records in the external-validation",
        "inventory are not included in combined training prevalence.",
        "",
        "PTB has 290 patient directories; official documentation lists 294",
        "subjects because four subject numbers are unused. CPSC, CPSC-Extra, and",
        "Georgia do not expose patient identifiers at record level.",
        "",
        "## 2. Raw versus deduplicated cohort",
        "",
        f"- Raw training/auxiliary records: **{len(train_records)}**.",
        f"- Deduplicated training/auxiliary records: **{len(dedup_train)}**.",
        f"- Raw external-validation records: **{len(valid_records)}**.",
        f"- Deduplicated external-validation records: **{len(ludb_records) + len(brugada_unique)}**.",
        f"- CPSC/CPSC-Extra/Georgia canonical records with resolved labels: **{len(cpsc_canonical)}**.",
        f"- Chapman unique records after exact file-duplicate collapse: **{len(chapman_unique)}**.",
        "",
        "The raw figures describe each source as released. The deduplicated",
        "figures estimate the unique available ECG cohort; they are not a",
        "patient-level global count because patient identifiers are not shared",
        "across datasets. CPSC/CPSC-Extra/Georgia deduplication uses canonical",
        "records with resolved labels and excludes the unresolved conflict groups.",
        "PTB-XL uses the deduplicated 1.0.3 release; Chapman collapses 87 exact",
        "file-duplicate groups; Brugada-HUCA collapses 4 duplicate groups.",
        "",
        "## 3. Native label distributions",
        "",
        "Every observed native code or category, with record and patient counts,",
        "is in `native_label_distribution.csv`. Per-dataset harmonised class",
        "distributions are in `harmonised_class_distribution.csv`.",
        "",
        "Key native systems:",
        "- CPSC/CPSC-Extra/Georgia/Chapman: SNOMED-CT.",
        "- PTB-XL: SCP-ECG statements.",
        "- PTB/INCART: clinical free text.",
        "- LUDB: human-readable cardiologist categories.",
        "- Brugada-HUCA: five Brugada-specific categories.",
        "",
        "## 4. Harmonised classes",
        "",
        "The current rule-based harmonisation keeps CRBBB, RBBB, and IRBBB separate;",
        "maps VPB/ventricular ectopy to a broad PVC class and SVPB to a broad PAC",
        "class; maps MI subtypes to a broad MI class; and keeps ST/T classes",
        "separate where possible. This is a proposed analysis ontology, not a",
        "clinical adjudication.",
        "",
        "## 5. Combined support and dataset contribution",
        "",
        "`combined_class_support.csv` contains raw and deduplicated support for",
        "training/auxiliary and external-validation inventories, including the",
        "number of datasets supporting each class and the per-dataset contribution.",
        "",
        "## 6. Rare and absent classes",
        "",
    ]
    for row in sorted(rare_rows, key=lambda r: (r["status"], r["deduplicated_support"]))[:20]:
        lines.append(
            f"- `{row['harmonised_class']}`: deduplicated support {row['deduplicated_support']}, "
            f"{row['n_datasets_supporting']} datasets, status `{row['status']}`."
        )
    lines += [
        "",
        f"Rare is defined as fewer than **{RARE_THRESHOLD}** deduplicated records.",
        "Absence from a dataset means the class was not observed, not that it was",
        "clinically excluded. `UNMAPPED` is a terminology bucket, not a diagnostic",
        "class, and is shown only to make the residual explicit.",
        "",
        "## 7. Co-occurrence",
        "",
        "Top harmonised-class co-occurrence pairs are in",
        "`cooccurrence_top_pairs.csv`, separately for raw and deduplicated",
        "training/auxiliary records. Co-occurrence is descriptive and does not",
        "imply a causal or hierarchical relationship.",
        "",
        "## 8. Unmapped and uncertain terminology",
        "",
        f"- Unmapped terminology rows: **{len(unmapped_rows)}**.",
        "- Chapman/Ningbo has 43 SNOMED codes without a full-name mapping in",
        "  `ConditionNames_SNOMED-CT.csv`; those codes are preserved in",
        "  `unmapped_terminology.csv` and in the additional-dataset audit.",
        "- PTB and INCART are free-text sources; their mappings are inference",
        "  rules and should be reviewed before supervised use.",
        "",
        "## 9. Chapman duplicate-conflict groups",
        "",
        f"**{len(chapman_conflicts)}** Chapman/Ningbo exact file-duplicate groups",
        "have differing annotation sets. They are listed in",
        "`chapman_duplicate_conflict_groups.csv` and are not unioned or resolved.",
        "Examples include AF vs AFL, VPB vs PVC, and RBBB vs CRBBB.",
        "",
        "## 10. Brugada-HUCA categories",
        "",
        "| Category | Records | % |",
        "|---|---:|---:|",
    ]
    for row in brugada_rows:
        lines.append(f"| {row['category']} | {row['records']} | {row['pct_records']:.1f}% |")
    lines += [
        "",
        "Brugada categories are reported separately and are not part of the",
        "Challenge 27-class ontology.",
        "",
        "## 11. Practical implications",
        "",
        "1. Use raw prevalence to describe each source; use deduplicated prevalence",
        "   for estimates of the unique available cohort.",
        "2. Do not sum patient counts across datasets; patient identifiers are not",
        "   shared globally.",
        "3. Treat PTB/INCART mappings as provisional and review them before training.",
        "4. Keep Chapman duplicate-conflict groups out of any automatic label union.",
        "5. Keep Brugada-HUCA in a separate Brugada-specific validation stream.",
        "6. Establish the final supervised cohort only after this label baseline is",
        "   accepted and the manual annotation review is complete.",
        "",
        "## 12. Decisions requiring approval",
        "",
        "- Accept the proposed harmonised analysis ontology.",
        "- Accept the raw/deduplicated reporting split as the cohort baseline.",
        "- Decide whether PTB/INCART free-text mappings are sufficiently reliable.",
        "- Decide how to handle the 43 Chapman duplicate-conflict groups.",
        "- Decide whether LUDB and Brugada-HUCA remain external-only.",
        "",
        "## Artifacts",
        "",
        "- `results/tables/label_distribution_analysis/`",
        "- `results/reports/label_distribution_analysis.md`",
        "",
    ]
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
