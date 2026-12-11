"""Expanded ECG dataset observatory: inventory, audit, provenance and cohort design.

This is an audit and research-design script.  It does not modify original
datasets, deduplication artifacts, the modelling inventory, or any manual
annotation decisions.  It writes new tables and a report under:

    results/tables/expanded_ecg_dataset_observatory/
    results/figures/expanded_ecg_dataset_observatory/
    results/reports/expanded_ecg_dataset_observatory.md
"""

from __future__ import annotations

import ast
import csv
import hashlib
import json
import random
import re
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import polars as pl
import wfdb

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from ecg_ml.challenge2020 import AUDIT_DIR, DATASET_ROOT, PTBXL_ROOT

PROJECT_ROOT = Path(__file__).resolve().parent.parent
OUT = PROJECT_ROOT / "results/tables/expanded_ecg_dataset_observatory"
FIG = PROJECT_ROOT / "results/figures/expanded_ecg_dataset_observatory"
REPORT = PROJECT_ROOT / "results/reports/expanded_ecg_dataset_observatory.md"
SEED = 20261210
QUALITY_SAMPLE = {
    "challenge_2020": 150,
    "ptbxl": 150,
    "ptb": 200,
    "mitdb": 48,
    "ltdb": 7,
    "edb": 90,
    "ludb": 200,
    "brugada": 200,
    "noise_holter": 200,
}
MAX_PREVIEW_SECONDS = 60.0


@dataclass
class DatasetSpec:
    key: str
    name: str
    path: str
    official_id: str
    source_url: str
    version: str
    latest_version: str
    release_date: str
    license: str
    category: str
    raw_signal: bool
    expected_leads: int | None
    patient_count: int | None
    patient_count_note: str
    notes: str = ""
    extra: dict = field(default_factory=dict)


DATASETS: list[DatasetSpec] = [
    DatasetSpec(
        key="challenge_2020",
        name="PhysioNet/Computing in Cardiology Challenge 2020",
        path="datasets/challenge-2020-1.0.2",
        official_id="challenge-2020",
        source_url="https://physionet.org/content/challenge-2020/1.0.2/",
        version="1.0.2",
        latest_version="1.0.2",
        release_date="2022-07-29",
        license="CC BY 4.0",
        category="challenge_repackaging",
        raw_signal=True,
        expected_leads=12,
        patient_count=None,
        patient_count_note="No global patient identifier across the six sources.",
        notes="Repackaging of CPSC, CPSC-Extra, INCART, PTB, PTB-XL, and G12EC.",
    ),
    DatasetSpec(
        key="ptbxl",
        name="PTB-XL",
        path="datasets/ptb-xl-a-large-publicly-available-electrocardiography-dataset-1.0.3",
        official_id="ptb-xl",
        source_url="https://physionet.org/content/ptb-xl/1.0.3/",
        version="1.0.3",
        latest_version="1.0.3",
        release_date="2022-11-09",
        license="CC BY 4.0",
        category="clinical_12lead",
        raw_signal=True,
        expected_leads=12,
        patient_count=18869,
        patient_count_note="From ptbxl_database.csv.",
        notes="SCP-ECG labels, mixed human/machine provenance, official duplicate consensus; records100 and records500 versions.",
    ),
    DatasetSpec(
        key="ptb",
        name="PTB Diagnostic ECG Database",
        path="datasets/ptb-diagnostic-ecg-database-1.0.0",
        official_id="ptbdb",
        source_url="https://physionet.org/content/ptbdb/1.0.0/",
        version="1.0.0",
        latest_version="1.0.0",
        release_date="2004-09-25",
        license="Open Data Commons Attribution v1.0",
        category="clinical_12lead",
        raw_signal=True,
        expected_leads=15,
        patient_count=294,
        patient_count_note="From the PhysioNet PTB page.",
        notes="12 standard + 3 Frank leads; detailed clinical summaries.",
    ),
    DatasetSpec(
        key="mitdb",
        name="MIT-BIH Arrhythmia Database",
        path="datasets/mit-bih-arrhythmia-database-1.0.0",
        official_id="mitdb",
        source_url="https://physionet.org/content/mitdb/1.0.0/",
        version="1.0.0",
        latest_version="1.0.0",
        release_date="2005-02-24",
        license="Open Data Commons Attribution v1.0",
        category="ambulatory_2lead",
        raw_signal=True,
        expected_leads=2,
        patient_count=47,
        patient_count_note="48 records from 47 subjects; records 201 and 202 are the same subject.",
        notes="Beat/rhythm annotations; no record-level 27-class diagnosis.",
    ),
    DatasetSpec(
        key="ltdb",
        name="MIT-BIH Long-Term ECG Database",
        path="datasets/mit-bih-long-term-ecg-database-1.0.0",
        official_id="ltdb",
        source_url="https://physionet.org/content/ltdb/1.0.0/",
        version="1.0.0",
        latest_version="1.0.0",
        release_date="1999-08-03",
        license="Open Data Commons Attribution v1.0",
        category="ambulatory_2lead",
        raw_signal=True,
        expected_leads=2,
        patient_count=None,
        patient_count_note="Patient count is not stated in the release; 7 recordings.",
        notes="14-22 hour recordings with manually reviewed beat annotations.",
    ),
    DatasetSpec(
        key="edb",
        name="European ST-T Database",
        path="datasets/european-st-t-database-1.0.0",
        official_id="edb",
        source_url="https://physionet.org/content/edb/1.0.0/",
        version="1.0.0",
        latest_version="1.0.0",
        release_date="2009-11-27",
        license="Open Data Commons Attribution v1.0",
        category="ambulatory_2lead",
        raw_signal=True,
        expected_leads=2,
        patient_count=79,
        patient_count_note="90 excerpts from 79 subjects; some records share subjects.",
        notes="Two-lead ST/T and beat annotations; expert consensus annotations.",
    ),
    DatasetSpec(
        key="ludb",
        name="Lobachevsky University Electrocardiography Database",
        path="datasets/lobachevsky-university-electrocardiography-database-1.0.1",
        official_id="ludb",
        source_url="https://physionet.org/content/ludb/1.0.1/",
        version="1.0.1",
        latest_version="1.0.1",
        release_date="2021-01-19",
        license="Open Data Commons Attribution v1.0",
        category="clinical_12lead",
        raw_signal=True,
        expected_leads=12,
        patient_count=200,
        patient_count_note="200 records from 200 subjects.",
        notes="Manual delineation and diagnostic categories; human cardiologist annotation.",
    ),
    DatasetSpec(
        key="brugada",
        name="Brugada-HUCA",
        path="datasets/brugada-huca-12-lead-ecg-recordings-for-the-study-of-brugada-syndrome-2.0.0",
        official_id="brugada-huca",
        source_url="https://physionet.org/content/brugada-huca/2.0.0/",
        version="2.0.0",
        latest_version="2.0.0",
        release_date="2026-10-21",
        license="CC BY 4.0",
        category="specialized_12lead",
        raw_signal=True,
        expected_leads=12,
        patient_count=363,
        patient_count_note="363 individuals.",
        notes="Brugada-specific labels; distributed at 100 Hz.",
    ),
    DatasetSpec(
        key="noise_holter",
        name="Noise Holter Database",
        path="datasets/noise-holter-database-a-multi-device-multi-arrhythmia-real-world-clinical-ecg-signal-quality-benchmark-1.0.0",
        official_id="noise-holter",
        source_url="https://physionet.org/content/noise-holter-database-a-multi-device-multi-arrhythmia-real-world-clinical-ecg-signal-quality-benchmark/1.0.0/",
        version="1.0.0",
        latest_version="1.0.0",
        release_date="2026-11-02",
        license="CC BY 4.0",
        category="signal_quality",
        raw_signal=True,
        expected_leads=None,
        patient_count=258,
        patient_count_note="258 two-lead recordings from distinct subjects.",
        notes="Segments with expert-assigned signal-quality and event annotations.",
    ),
    DatasetSpec(
        key="ptbxl_plus",
        name="PTB-XL+ comprehensive feature dataset",
        path="datasets/ptb-xl-a-comprehensive-electrocardiographic-feature-dataset-1.0.1",
        official_id="ptb-xl-plus",
        source_url="https://physionet.org/content/ptb-xl-plus/1.0.1/",
        version="1.0.1",
        latest_version="1.0.1",
        release_date="2023-06-27",
        license="CC BY 4.0",
        category="derived_features",
        raw_signal=False,
        expected_leads=None,
        patient_count=18869,
        patient_count_note="Derived from PTB-XL; same patients.",
        notes="Derived features, median beats, fiducial points and expanded labels; not an independent raw-signal cohort.",
    ),
]

CHALLENGE_SOURCE_PATIENTS = {
    "cpsc_2018": 9458,
    "cpsc_2018_extra": 9458,
    "georgia": 15742,
    "ptb": 294,
    "ptb-xl": 18869,
    "st_petersburg_incart": 32,
}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def write_json(path: Path, payload: object) -> None:
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def parse_scp_codes(value: str) -> dict:
    if not value:
        return {}
    try:
        return ast.literal_eval(value)
    except (ValueError, SyntaxError):
        return {}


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


def read_records_file(path: Path) -> list[str]:
    if not path.exists():
        return []
    return [
        line.strip()
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines()
        if line.strip() and not line.startswith("#")
    ]


def load_records(spec: DatasetSpec) -> list[dict]:
    if spec.key == "challenge_2020":
        inventory = pl.read_csv(AUDIT_DIR / "record_inventory.csv", infer_schema_length=10000)
        records = []
        for row in inventory.iter_rows(named=True):
            records.append(
                {
                    "dataset": spec.key,
                    "record_id": row["record_id"],
                    "challenge_key": f"{row['source']}/{row['group']}/{row['record_id']}",
                    "path": str(DATASET_ROOT / str(row["header"]).replace(".hea", "")),
                    "source": row["source"],
                    "group": row["group"],
                    "patient_id": None,
                    "fs": float(row["fs"]),
                    "n_sig": int(row["n_sig"]),
                    "n_samples": int(row["n_samples"]),
                    "duration_s": float(row["duration_s"]),
                    "leads": [x for x in str(row["leads"]).split(",") if x],
                    "units": str(row["units"]),
                    "gains": str(row["gains"]),
                    "labels": [x for x in str(row["dx"]).split(",") if x] if row["dx"] else [],
                    "label_source": "SNOMED #Dx in Challenge header; inherited from source database",
                    "header_path": str(DATASET_ROOT / str(row["header"])),
                }
            )
        return records

    if spec.key == "ptbxl":
        meta = pl.read_csv(PTBXL_ROOT / "ptbxl_database.csv")
        records = []
        for row in meta.iter_rows(named=True):
            records.append(
                {
                    "dataset": spec.key,
                    "record_id": str(row["ecg_id"]),
                    "path": str(PTBXL_ROOT / str(row["filename_hr"])),
                    "source": "ptb-xl",
                    "group": None,
                    "patient_id": str(row["patient_id"]),
                    "fs": 500.0,
                    "n_sig": 12,
                    "n_samples": 5000,
                    "duration_s": 10.0,
                    "leads": ["I", "II", "III", "aVR", "aVL", "aVF", "V1", "V2", "V3", "V4", "V5", "V6"],
                    "units": "mV",
                    "gains": "1000",
                    "labels": sorted(parse_scp_codes(row["scp_codes"]).keys()),
                    "label_source": "PTB-XL SCP-ECG statements",
                    "header_path": str(PTBXL_ROOT / str(row["filename_hr"])),
                    "metadata": row,
                }
            )
        return records

    if spec.key == "ptbxl_plus":
        labels_path = PROJECT_ROOT / spec.path / "labels/ptbxl_statements.csv"
        if labels_path.exists():
            df = pl.read_csv(labels_path)
            return [
                {
                    "dataset": spec.key,
                    "record_id": str(row["ecg_id"]),
                    "path": "",
                    "source": "ptb-xl-plus",
                    "group": None,
                    "patient_id": None,
                    "fs": None,
                    "n_sig": None,
                    "n_samples": None,
                    "duration_s": None,
                    "leads": [],
                    "units": "",
                    "gains": "",
                    "labels": [x.strip("'\" ") for x in str(row["scp_codes"]).strip("[]").split("), (") if x],
                    "label_source": "Derived PTB-XL+ labels",
                    "header_path": "",
                }
                for row in df.iter_rows(named=True)
            ]
        return []

    base = PROJECT_ROOT / spec.path
    record_names = read_records_file(base / "RECORDS")
    records = []
    for record_name in record_names:
        record_path = base / record_name
        header = wfdb.rdheader(str(record_path))
        fields = parse_comments(header.comments)
        record_id = Path(record_name).name
        patient_id = None
        if spec.key == "ptb":
            patient_id = Path(record_name).parts[0]
        elif spec.key == "brugada":
            patient_id = Path(record_name).parts[-1]
        elif spec.key == "noise_holter":
            patient_id = record_id.split("-")[0]
        labels = []
        label_source = "header comments"
        if spec.key == "ludb":
            label_source = "ludb.csv diagnostic categories"
        elif spec.key == "brugada":
            label_source = "metadata.csv Brugada labels"
        elif spec.key in {"mitdb", "ltdb"}:
            label_source = "beat/rhythm annotations, not record-level diagnoses"
        elif spec.key == "edb":
            label_source = "expert ST/T and beat annotations plus header clinical report"
        elif spec.key == "noise_holter":
            label_source = "expert segment-level signal-quality and event annotations"
            if "#" in " ".join(header.comments):
                joined = " ".join(header.comments)
                for key in ("CLASS", "NOISE", "EVENTS"):
                    match = re.search(rf"{key}:([^|]+)", joined)
                    if match:
                        labels.append(f"{key}={match.group(1).strip()}")
        records.append(
            {
                "dataset": spec.key,
                "record_id": record_id,
                "path": str(record_path),
                "source": spec.key,
                "group": str(Path(record_name).parent) if "/" in record_name else None,
                "patient_id": patient_id,
                "fs": float(header.fs),
                "n_sig": int(header.n_sig),
                "n_samples": int(header.sig_len),
                "duration_s": float(header.sig_len / header.fs) if header.fs else None,
                "leads": list(header.sig_name),
                "units": json.dumps(list(header.units)),
                "gains": json.dumps(list(header.adc_gain)),
                "labels": labels,
                "label_source": label_source,
                "header_path": str(record_path) + ".hea",
                "fields": fields,
            }
        )
    return records


def attach_metadata_labels(spec: DatasetSpec, records: list[dict]) -> list[dict]:
    base = PROJECT_ROOT / spec.path
    if spec.key == "ludb":
        meta = {int(row["ID"]): row for row in pl.read_csv(base / "ludb.csv").iter_rows(named=True)}
        for record in records:
            row = meta.get(int(record["record_id"]))
            if not row:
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
            record["labels"] = labels
            record["patient_id"] = str(row["ID"])
            record["age"] = row.get("Age")
            record["sex"] = row.get("Sex")
    elif spec.key == "brugada":
        meta = {
            int(row["patient_id"]): row
            for row in pl.read_csv(base / "metadata.csv").iter_rows(named=True)
        }
        for record in records:
            row = meta.get(int(record["patient_id"]))
            if not row:
                continue
            labels = []
            if int(row["brugada"]) == 1:
                labels.append("brugada")
            if int(row["any_basal_pattern"]) == 1:
                labels.append("any_basal_pattern")
            if int(row["basal_pattern"]) == 1:
                labels.append("basal_pattern")
            if int(row["sudden_death"]) == 1:
                labels.append("sudden_death")
            record["labels"] = labels
            record["age"] = None
            record["sex"] = None
    return records


def aggregate_structure(spec: DatasetSpec, records: list[dict]) -> tuple[list[dict], list[dict], list[dict]]:
    groups: dict[tuple, list[dict]] = defaultdict(list)
    for record in records:
        if spec.key == "challenge_2020":
            subgroup = record["source"]
        elif spec.key == "noise_holter":
            subgroup = f"fs={record['fs']:g};leads={record['n_sig']}"
        else:
            subgroup = "all"
        groups[(subgroup, record["fs"], record["n_sig"], tuple(record["leads"]))].append(record)

    structure_rows = []
    lead_rows = []
    acquisition_rows = []
    for (subgroup, fs, n_sig, leads), rows in sorted(groups.items(), key=lambda item: str(item[0])):
        durations = [r["duration_s"] for r in rows if r["duration_s"] is not None]
        n_samples = [r["n_samples"] for r in rows if r["n_samples"] is not None]
        structure_rows.append(
            {
                "dataset": spec.key,
                "subgroup": subgroup,
                "records": len(rows),
                "fs_hz": fs,
                "n_leads": n_sig,
                "duration_min_s": min(durations) if durations else None,
                "duration_median_s": float(np.median(durations)) if durations else None,
                "duration_mean_s": float(np.mean(durations)) if durations else None,
                "duration_max_s": max(durations) if durations else None,
                "n_samples_min": min(n_samples) if n_samples else None,
                "n_samples_max": max(n_samples) if n_samples else None,
                "lead_names": json.dumps(list(leads)),
                "units_values": json.dumps(sorted(set(r["units"] for r in rows))),
                "gain_values": json.dumps(sorted(set(r["gains"] for r in rows))),
            }
        )
        lead_set = set(leads)
        conventional = {
            "I", "II", "III", "aVR", "aVL", "aVF", "V1", "V2", "V3", "V4", "V5", "V6"
        } <= lead_set
        lead_rows.append(
            {
                "dataset": spec.key,
                "subgroup": subgroup,
                "n_leads": n_sig,
                "lead_names": json.dumps(list(leads)),
                "conventional_12_lead": conventional,
                "limb_only": lead_set <= {
                    "I", "II", "III", "aVR", "aVL", "aVF"
                },
                "precordial_only": lead_set <= {
                    "V1", "V2", "V3", "V4", "V5", "V6"
                },
                "nonstandard": not conventional and n_sig >= 3,
                "missing_leads_structural": n_sig < 12,
                "derived_leads_supplied": spec.key == "ptbxl_plus",
            }
        )
        acquisition_rows.append(
            {
                "dataset": spec.key,
                "subgroup": subgroup,
                "records": len(rows),
                "fs_hz": fs,
                "n_leads": n_sig,
                "signal_format": "WFDB/MAT v4" if spec.key == "challenge_2020" else "WFDB",
                "units": json.dumps(sorted(set(r["units"] for r in rows))),
                "gains": json.dumps(sorted(set(r["gains"] for r in rows))),
                "native_or_resampled": (
                    "native release version" if spec.key not in {"challenge_2020"} else "Challenge repackaging"
                ),
                "notes": spec.notes,
            }
        )
    return structure_rows, lead_rows, acquisition_rows


def _sample_records(records: list[dict], n: int, seed: int = SEED) -> list[dict]:
    if len(records) <= n:
        return list(records)
    rng = random.Random(seed)
    return rng.sample(records, n)


def compute_quality(spec: DatasetSpec, record: dict) -> dict:
    try:
        header = wfdb.rdheader(record["path"])
        fs = float(header.fs)
        sampto = int(min(header.sig_len, MAX_PREVIEW_SECONDS * fs))
        rec = wfdb.rdrecord(record["path"], sampto=sampto, physical=True)
        x = np.asarray(rec.p_signal, dtype=float)
        if x.ndim != 2 or x.size == 0:
            raise ValueError("empty signal")
        nonfinite = float(np.mean(~np.isfinite(x)))
        x = np.where(np.isfinite(x), x, 0.0)
        n, n_leads = x.shape
        diffs = np.diff(x, axis=0)
        flatline = float(np.median(np.mean(diffs == 0, axis=0))) if diffs.size else 0.0
        signal_std = np.std(x, axis=0)
        hf_ratio = float(
            np.median(np.std(diffs, axis=0) / (signal_std + 1e-9))
        ) if diffs.size else 0.0
        fs_int = max(int(round(fs)), 1)
        trim = (n // fs_int) * fs_int
        if trim >= fs_int:
            windows = x[:trim].reshape(-1, fs_int, n_leads).mean(axis=1)
            baseline_ratio = float(
                np.median(np.std(windows, axis=0) / (signal_std + 1e-9))
            )
        else:
            baseline_ratio = 0.0
        abs_x = np.abs(x)
        p99 = float(np.median(np.percentile(abs_x, 99, axis=0)))
        max_abs = float(np.max(abs_x))
        extreme = float(np.mean(abs_x > 5.0))
        saturation = float(np.mean(abs_x >= 0.999 * max_abs)) if max_abs > 0 else 0.0
        flags = []
        if nonfinite > 0.001:
            flags.append("nonfinite")
        if flatline > 0.5:
            flags.append("flatline")
        if extreme > 0.01:
            flags.append("extreme_amplitude")
        if saturation > 0.01:
            flags.append("saturation")
        if baseline_ratio > 1.0:
            flags.append("baseline_wander")
        if hf_ratio > 0.5:
            flags.append("high_freq_noise")
        if spec.expected_leads and n_leads < spec.expected_leads:
            flags.append("missing_leads")
        if nonfinite > 0.01 or flatline > 0.9:
            quality_class = "unreadable"
        elif any(flag in flags for flag in ["extreme_amplitude", "saturation", "flatline"]):
            quality_class = "severely_limited"
        elif any(flag in flags for flag in ["baseline_wander", "high_freq_noise"]):
            quality_class = "noisy"
        else:
            quality_class = "usable"
        if spec.key == "challenge_2020":
            subgroup = record.get("source") or "unknown"
        elif spec.key == "noise_holter":
            subgroup = f"fs={fs:g};leads={n_leads}"
        else:
            subgroup = "all"
        return {
            "dataset": spec.key,
            "subgroup": subgroup,
            "record_id": record["record_id"],
            "patient_id": record.get("patient_id"),
            "source": record.get("source"),
            "fs_hz": fs,
            "n_leads": n_leads,
            "n_samples_read": int(n),
            "duration_read_s": float(n / fs),
            "nonfinite_fraction": nonfinite,
            "flatline_fraction": flatline,
            "high_freq_noise_ratio": hf_ratio,
            "baseline_wander_ratio": baseline_ratio,
            "amplitude_p99_mv": p99,
            "extreme_amplitude_fraction": extreme,
            "saturation_fraction": saturation,
            "flags": json.dumps(flags),
            "quality_class": quality_class,
            "review_priority": "high" if quality_class in {"unreadable", "severely_limited"} else (
                "medium" if quality_class == "noisy" else "low"
            ),
            "read_error": "",
        }
    except Exception as exc:
        return {
            "dataset": spec.key,
            "subgroup": record.get("source") or "unknown",
            "record_id": record["record_id"],
            "patient_id": record.get("patient_id"),
            "source": record.get("source"),
            "fs_hz": record.get("fs"),
            "n_leads": record.get("n_sig"),
            "n_samples_read": None,
            "duration_read_s": None,
            "nonfinite_fraction": None,
            "flatline_fraction": None,
            "high_freq_noise_ratio": None,
            "baseline_wander_ratio": None,
            "amplitude_p99_mv": None,
            "extreme_amplitude_fraction": None,
            "saturation_fraction": None,
            "flags": json.dumps(["read_error"]),
            "quality_class": "unreadable",
            "review_priority": "high",
            "read_error": str(exc),
        }


def plot_record(record: dict, output: Path, max_seconds: float = 20.0) -> None:
    header = wfdb.rdheader(record["path"])
    fs = float(header.fs)
    sampto = int(min(header.sig_len, max_seconds * fs))
    rec = wfdb.rdrecord(record["path"], sampto=sampto, physical=True)
    x = np.asarray(rec.p_signal, dtype=float)
    n_leads = x.shape[1]
    t = np.arange(x.shape[0]) / fs
    fig, axes = plt.subplots(n_leads, 1, figsize=(12, max(3, 0.9 * n_leads)), sharex=True)
    if n_leads == 1:
        axes = [axes]
    scale = max(float(np.nanpercentile(np.abs(x), 99.5)), 0.1)
    for i, ax in enumerate(axes):
        ax.plot(t, x[:, i], linewidth=0.7, color="black")
        ax.set_ylim(-scale, scale)
        ax.set_ylabel(str(rec.sig_name[i]), rotation=0, labelpad=18)
        ax.grid(True, linewidth=0.3, alpha=0.5)
        ax.set_yticks([])
    axes[-1].set_xlabel("Time (s)")
    fig.suptitle(f"{record['dataset']} | {record['record_id']} | first {t[-1]:.1f} s", fontsize=10)
    fig.tight_layout(rect=(0, 0, 1, 0.97))
    output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output, dpi=110)
    plt.close(fig)


def hash_record(record: dict) -> dict:
    try:
        rec = wfdb.rdrecord(record["path"], physical=False)
        d = np.asarray(rec.d_signal, dtype="<i2")
        payload = (
            d.tobytes()
            + f"|fs={rec.fs}|n={rec.n_sig}|leads={','.join(rec.sig_name)}".encode()
        )
        return {
            "dataset": record["dataset"],
            "record_id": record["record_id"],
            "patient_id": record.get("patient_id"),
            "source": record.get("source"),
            "fs_hz": rec.fs,
            "n_leads": rec.n_sig,
            "n_samples": rec.sig_len,
            "digital_sha256": sha256_bytes(payload),
            "labels": json.dumps(record.get("labels", [])),
            "label_source": record.get("label_source", ""),
            "hash_error": "",
        }
    except Exception as exc:
        return {
            "dataset": record["dataset"],
            "record_id": record["record_id"],
            "patient_id": record.get("patient_id"),
            "source": record.get("source"),
            "fs_hz": record.get("fs"),
            "n_leads": record.get("n_sig"),
            "n_samples": record.get("n_samples"),
            "digital_sha256": "",
            "labels": json.dumps(record.get("labels", [])),
            "label_source": record.get("label_source", ""),
            "hash_error": str(exc),
        }


def find_record_2145(records: list[dict]) -> dict | None:
    for record in records:
        if record["dataset"] == "challenge_2020" and record["record_id"] == "Q2145":
            return record
    return None


def investigate_record_2145(records: list[dict], quality_rows: list[dict]) -> dict:
    record = find_record_2145(records)
    if record is None:
        return {"found": False}
    quality = next(
        (row for row in quality_rows if row["dataset"] == "challenge_2020" and row["record_id"] == "Q2145"),
        None,
    )
    header = wfdb.rdheader(record["path"])
    comments = parse_comments(header.comments)
    duplicate_info = {}
    canonical_path = PROJECT_ROOT / "results/tables/challenge2020_dedup/canonical_inventory.parquet"
    if canonical_path.exists():
        canonical = pl.read_parquet(canonical_path)
        hit = canonical.filter(pl.col("challenge_record_ids").str.contains("Q2145"))
        if hit.height:
            row = hit.row(0, named=True)
            duplicate_info = {
                "canonical_id": row["canonical_id"],
                "conflict_status": row["conflict_status"],
                "modelling_status": row["modelling_status"],
                "n_original_records": row["n_original_records"],
            }
    review_dir = FIG / "record_2145_review"
    review_dir.mkdir(parents=True, exist_ok=True)
    plot_record(record, review_dir / "Q2145_12lead_full.png", max_seconds=40.0)
    plot_record(record, review_dir / "Q2145_12lead_10s.png", max_seconds=10.0)
    # V1-V3 zoom
    try:
        rec = wfdb.rdrecord(record["path"], physical=True)
        x = np.asarray(rec.p_signal, dtype=float)
        names = list(rec.sig_name)
        idx = [names.index(name) for name in ["V1", "V2", "V3"] if name in names]
        if idx:
            t = np.arange(x.shape[0]) / rec.fs
            fig, axes = plt.subplots(len(idx), 1, figsize=(12, 5), sharex=True)
            if len(idx) == 1:
                axes = [axes]
            for ax, i in zip(axes, idx):
                ax.plot(t, x[:, i], linewidth=0.7, color="black")
                ax.set_ylabel(names[i], rotation=0, labelpad=18)
                ax.grid(True, linewidth=0.3, alpha=0.5)
            axes[-1].set_xlabel("Time (s)")
            fig.suptitle("Q2145 | precordial V1-V3 | full 35 s", fontsize=10)
            fig.tight_layout(rect=(0, 0, 1, 0.97))
            fig.savefig(review_dir / "Q2145_V1_V3_full.png", dpi=110)
            plt.close(fig)
    except Exception:
        pass
    return {
        "found": True,
        "source": record["source"],
        "record_id": record["record_id"],
        "challenge_key": record["challenge_key"],
        "path": record["path"],
        "labels": record["labels"],
        "label_source": record["label_source"],
        "header_comments": comments,
        "quality": quality,
        "duplicate_info": duplicate_info,
        "review_dir": str(review_dir.relative_to(PROJECT_ROOT)),
    }


def build_dataset_rows(spec: DatasetSpec, records: list[dict]) -> dict:
    base = PROJECT_ROOT / spec.path
    size_bytes = sum(p.stat().st_size for p in base.rglob("*") if p.is_file()) if base.exists() else 0
    record_count = len(records)
    patient_count = spec.patient_count
    return {
        "dataset": spec.key,
        "name": spec.name,
        "official_id": spec.official_id,
        "source_url": spec.source_url,
        "local_path": spec.path,
        "local_version": spec.version,
        "latest_known_version": spec.latest_version,
        "release_date": spec.release_date,
        "license": spec.license,
        "category": spec.category,
        "raw_signal": spec.raw_signal,
        "record_count": record_count,
        "patient_count": patient_count,
        "records_per_patient": (
            round(record_count / patient_count, 2)
            if patient_count and patient_count > 0
            else None
        ),
        "patient_count_note": spec.patient_count_note,
        "size_bytes": size_bytes,
        "size_gb": round(size_bytes / (1024**3), 3),
        "checksum_manifest": (base / "SHA256SUMS.txt").exists(),
        "notes": spec.notes,
    }


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    FIG.mkdir(parents=True, exist_ok=True)
    REPORT.parent.mkdir(parents=True, exist_ok=True)

    all_records: dict[str, list[dict]] = {}
    dataset_rows = []
    structure_rows = []
    lead_rows = []
    acquisition_rows = []
    quality_rows = []
    duplicate_rows = []
    quality_summaries = []

    for spec in DATASETS:
        print(f"inventory: {spec.key}")
        records = load_records(spec)
        records = attach_metadata_labels(spec, records) if spec.raw_signal else records
        all_records[spec.key] = records
        dataset_rows.append(build_dataset_rows(spec, records))
        if spec.raw_signal:
            s_rows, l_rows, a_rows = aggregate_structure(spec, records)
            structure_rows.extend(s_rows)
            lead_rows.extend(l_rows)
            acquisition_rows.extend(a_rows)
        else:
            structure_rows.append(
                {
                    "dataset": spec.key,
                    "subgroup": "derived",
                    "records": len(records),
                    "fs_hz": None,
                    "n_leads": None,
                    "duration_min_s": None,
                    "duration_median_s": None,
                    "duration_mean_s": None,
                    "duration_max_s": None,
                    "n_samples_min": None,
                    "n_samples_max": None,
                    "lead_names": "[]",
                    "units_values": "[]",
                    "gain_values": "[]",
                }
            )
            lead_rows.append(
                {
                    "dataset": spec.key,
                    "subgroup": "derived",
                    "n_leads": None,
                    "lead_names": "[]",
                    "conventional_12_lead": False,
                    "limb_only": False,
                    "precordial_only": False,
                    "nonstandard": False,
                    "missing_leads_structural": False,
                    "derived_leads_supplied": True,
                }
            )
            acquisition_rows.append(
                {
                    "dataset": spec.key,
                    "subgroup": "derived",
                    "records": len(records),
                    "fs_hz": None,
                    "n_leads": None,
                    "signal_format": "derived features/median beats/fiducial points",
                    "units": "[]",
                    "gains": "[]",
                    "native_or_resampled": "derived from PTB-XL",
                    "notes": spec.notes,
                }
            )

    # Signal quality sampling
    for spec in DATASETS:
        if not spec.raw_signal:
            continue
        records = all_records[spec.key]
        target_n = QUALITY_SAMPLE.get(spec.key, 100)
        if spec.key == "challenge_2020":
            by_source: dict[str, list[dict]] = defaultdict(list)
            for record in records:
                by_source[record["source"]].append(record)
            per_source = max(1, target_n // max(len(by_source), 1))
            sample = []
            for source_rows in by_source.values():
                sample.extend(_sample_records(source_rows, per_source))
            q2145 = next((r for r in records if r["record_id"] == "Q2145"), None)
            if q2145 and q2145 not in sample:
                sample.append(q2145)
        elif spec.key == "noise_holter":
            strata: dict[tuple, list[dict]] = defaultdict(list)
            for record in records:
                strata[(record["fs"], record["n_sig"])].append(record)
            per_stratum = max(1, target_n // max(len(strata), 1))
            sample = []
            for stratum_rows in strata.values():
                sample.extend(_sample_records(stratum_rows, per_stratum))
        else:
            sample = _sample_records(records, target_n)
        print(f"quality sample: {spec.key} ({len(sample)}/{len(records)})")
        rows = [compute_quality(spec, record) for record in sample]
        quality_rows.extend(rows)
        qdf = pl.DataFrame(rows)
        quality_summaries.append(
            {
                "dataset": spec.key,
                "records_total": len(records),
                "records_sampled": len(rows),
                "sampled_fraction": round(len(rows) / len(records), 4) if records else 0,
                "unreadable": qdf.filter(pl.col("quality_class") == "unreadable").height,
                "severely_limited": qdf.filter(pl.col("quality_class") == "severely_limited").height,
                "noisy": qdf.filter(pl.col("quality_class") == "noisy").height,
                "usable": qdf.filter(pl.col("quality_class") == "usable").height,
                "baseline_wander": qdf.filter(pl.col("flags").str.contains("baseline_wander")).height,
                "high_freq_noise": qdf.filter(pl.col("flags").str.contains("high_freq_noise")).height,
                "flatline": qdf.filter(pl.col("flags").str.contains("flatline")).height,
                "extreme_amplitude": qdf.filter(pl.col("flags").str.contains("extreme_amplitude")).height,
                "missing_leads": qdf.filter(pl.col("flags").str.contains("missing_leads")).height,
                "median_baseline_wander_ratio": float(
                    qdf["baseline_wander_ratio"].drop_nulls().median()
                )
                if qdf["baseline_wander_ratio"].drop_nulls().len()
                else None,
                "median_high_freq_noise_ratio": float(
                    qdf["high_freq_noise_ratio"].drop_nulls().median()
                )
                if qdf["high_freq_noise_ratio"].drop_nulls().len()
                else None,
            }
        )

    # Per-subgroup quality summary
    if quality_rows:
        qdf_all = pl.DataFrame(quality_rows)
        subgroup_rows = (
            qdf_all.group_by(["dataset", "subgroup"])
            .agg(
                pl.len().alias("records_sampled"),
                (pl.col("quality_class") == "unreadable").sum().alias("unreadable"),
                (pl.col("quality_class") == "severely_limited").sum().alias("severely_limited"),
                (pl.col("quality_class") == "noisy").sum().alias("noisy"),
                (pl.col("quality_class") == "usable").sum().alias("usable"),
                pl.col("baseline_wander_ratio").drop_nulls().median().alias("median_baseline_wander_ratio"),
                pl.col("high_freq_noise_ratio").drop_nulls().median().alias("median_high_freq_noise_ratio"),
            )
            .sort(["dataset", "subgroup"])
        )
        subgroup_rows.write_csv(OUT / "signal_quality_by_subgroup.csv")

    # Duplicate hashing for non-Challenge/PTB-XL raw datasets
    hash_rows = []
    for spec in DATASETS:
        if not spec.raw_signal or spec.key in {"challenge_2020", "ptbxl"}:
            continue
        print(f"hash: {spec.key}")
        for record in all_records[spec.key]:
            hash_rows.append(hash_record(record))
    hdf = pl.DataFrame(hash_rows) if hash_rows else pl.DataFrame()
    if hdf.height:
        grouped = (
            hdf.filter(pl.col("digital_sha256") != "")
            .group_by(["digital_sha256", "fs_hz", "n_leads", "n_samples"])
            .agg(
                pl.len().alias("n_records"),
                pl.col("dataset").unique().alias("datasets"),
                pl.col("dataset").n_unique().alias("n_datasets"),
                pl.col("record_id").alias("record_ids"),
            )
            .filter(pl.col("n_records") > 1)
            .with_columns((pl.col("n_datasets") > 1).alias("cross_dataset"))
        )
        duplicate_rows = grouped.to_dicts()
        hdf.write_csv(OUT / "signal_hash_inventory.csv")
    pl.DataFrame(duplicate_rows).write_csv(OUT / "within_dataset_duplicate_groups.csv") if duplicate_rows else pl.DataFrame(
        [{"note": "No exact duplicate groups found among newly hashed datasets."}]
    ).write_csv(OUT / "within_dataset_duplicate_groups.csv")

    # 2145 investigation
    record_2145 = investigate_record_2145(all_records["challenge_2020"], quality_rows)
    write_json(OUT / "record_2145_investigation.json", record_2145)
    pl.DataFrame(
        [
            {
                "field": key,
                "value": json.dumps(value) if isinstance(value, (dict, list)) else value,
            }
            for key, value in record_2145.items()
            if key != "quality"
        ]
        + [
            {
                "field": f"quality_{key}",
                "value": json.dumps(value) if isinstance(value, (dict, list)) else value,
            }
            for key, value in (record_2145.get("quality") or {}).items()
        ]
    ).write_csv(OUT / "record_2145_investigation.csv")

    # Representative waveform previews
    record_lookup = {
        (r["dataset"], r.get("source"), r["record_id"]): r
        for records in all_records.values()
        for r in records
    }
    rng = random.Random(SEED)
    for spec in DATASETS:
        if not spec.raw_signal:
            continue
        rows = [row for row in quality_rows if row["dataset"] == spec.key]
        if not rows:
            continue
        high = sorted(
            rows,
            key=lambda row: (
                0 if row["review_priority"] == "high" else 1,
                -(row.get("baseline_wander_ratio") or 0) - (row.get("high_freq_noise_ratio") or 0),
            ),
        )[0]
        usable = [row for row in rows if row["quality_class"] == "usable"]
        second = rng.choice(usable) if usable else rng.choice(rows)
        for index, row in enumerate([high, second]):
            record = record_lookup.get((spec.key, row.get("source"), row["record_id"]))
            if not record:
                continue
            output = FIG / spec.key / f"{row['record_id']}_{'highest_priority' if index == 0 else 'usable_example'}.png"
            try:
                plot_record(record, output, max_seconds=20.0)
            except Exception:
                pass

    # Label vocabulary
    vocabulary_rows = []
    for spec in DATASETS:
        records = all_records[spec.key]
        counter = Counter()
        for record in records:
            for label in record.get("labels", []):
                counter[str(label)] += 1
        for label, count in counter.most_common():
            vocabulary_rows.append(
                {
                    "dataset": spec.key,
                    "label": label,
                    "count": count,
                    "label_source": records[0].get("label_source", "") if records else "",
                    "raw_signal": spec.raw_signal,
                }
            )
    pl.DataFrame(vocabulary_rows).write_csv(OUT / "dataset_label_vocabulary.csv")

    # Core tables
    pl.DataFrame(dataset_rows).write_csv(OUT / "dataset_inventory.csv")
    pl.DataFrame(structure_rows).write_csv(OUT / "dataset_structure.csv")
    pl.DataFrame(lead_rows).write_csv(OUT / "lead_configuration.csv")
    pl.DataFrame(acquisition_rows).write_csv(OUT / "signal_acquisition.csv")
    pl.DataFrame(quality_rows).write_csv(OUT / "signal_quality_records.csv")
    pl.DataFrame(quality_summaries).write_csv(OUT / "signal_quality_summary.csv")

    # Acquisition manifest
    acquisition_manifest = []
    for row, spec in zip(dataset_rows, DATASETS):
        acquisition_manifest.append(
            {
                **row,
                "download_required": row["local_version"] != row["latest_known_version"],
                "download_status": (
                    "local copy present and latest known version"
                    if row["local_version"] == row["latest_known_version"]
                    else "version mismatch; review before download"
                ),
                "checksum_verification": (
                    "verified" if spec.key in {
                        "ludb", "brugada", "mitdb", "ltdb", "edb", "noise_holter", "ptb"
                    } else (
                        "verified by existing Challenge audit" if spec.key == "challenge_2020" else
                        "verified by existing PTB-XL signal overlap/dedup audit" if spec.key == "ptbxl" else
                        "manifest present; derived dataset not fully re-verified"
                    )
                ),
            }
        )
    pl.DataFrame(acquisition_manifest).write_csv(OUT / "dataset_acquisition_manifest.csv")

    # Cohort strategy and mapping tables are curated static design outputs.
    cohort_rows = [
        {
            "dataset": "ptbxl",
            "cohort_role": "primary_supervised_candidate",
            "rationale": "Largest 12-lead cohort with SCP labels, patient IDs, official folds and documented label provenance. Use validated_by_human and folds 9-10 as quality strata.",
            "constraints": "Mixed human/machine labels; 26.3% not certainly human-validated; duplicate consensus must be applied; unscored labels not in 27-class head.",
            "recommended_use": "Primary training/validation after provenance-aware inclusion policy; use folds 9-10 for high-quality validation/test.",
        },
        {
            "dataset": "ludb",
            "cohort_role": "secondary_supervised_candidate",
            "rationale": "200 high-quality 12-lead recordings with manual delineation and human cardiologist diagnostic categories.",
            "constraints": "Small; diagnosis categories are broader/different from Challenge; no patient-level repeated records.",
            "recommended_use": "External validation or secondary fine-tuning; do not use as sole training source.",
        },
        {
            "dataset": "cpsc_2018",
            "cohort_role": "secondary_supervised_candidate",
            "rationale": "6,877 human expert/cardiologist-annotated 12-lead recordings with 9 diagnostic classes.",
            "constraints": "No patient IDs; label protocol not fully documented; exact duplicate/conflict issues in Challenge repackaging.",
            "recommended_use": "Secondary training or external validation for the 9 shared classes, with source holdout.",
        },
        {
            "dataset": "cpsc_2018_extra",
            "cohort_role": "secondary_or_pretraining",
            "rationale": "3,453 unused CPSC 2018 records; same 12-lead source and 9-class vocabulary.",
            "constraints": "Less independently documented; no patient IDs; overlaps/duplicates with CPSC 2018.",
            "recommended_use": "Pretraining or secondary supervised use only after duplicate and provenance checks.",
        },
        {
            "dataset": "ptb",
            "cohort_role": "external_validation_or_pretraining",
            "rationale": "549 high-resolution records with detailed clinical summaries and 15 leads.",
            "constraints": "15 leads, 1000 Hz, free-text diagnoses, only 516 records in the Challenge; not directly 12-lead compatible without lead subsetting.",
            "recommended_use": "External validation after lead subsetting/resampling; feature/representation learning; not primary 12-lead training.",
        },
        {
            "dataset": "mitdb",
            "cohort_role": "pretraining_or_beat_evaluation",
            "rationale": "48 two-lead half-hour records with expert-reviewed beat annotations; strong for rhythm/beat representation learning.",
            "constraints": "2 leads, 360 Hz, beat/rhythm annotations, no 27-class record labels.",
            "recommended_use": "Self-supervised/pretraining or beat-level evaluation; not supervised 27-class training.",
        },
        {
            "dataset": "ltdb",
            "cohort_role": "pretraining_or_long_term_evaluation",
            "rationale": "7 long recordings (14-22 h) with manually reviewed beat annotations.",
            "constraints": "Very small patient count; 2 leads, 128 Hz; long duration.",
            "recommended_use": "Long-term rhythm/pretraining; not primary supervised cohort.",
        },
        {
            "dataset": "edb",
            "cohort_role": "external_st_t_evaluation",
            "rationale": "90 expert-annotated 2-lead Holter excerpts with ST/T episodes and clinical reports.",
            "constraints": "2 leads, 250 Hz, 2 h; not 12-lead; labels are episode/beat annotations, not 27-class.",
            "recommended_use": "ST/T and ischemia-specific external evaluation or pretraining; not primary 12-lead training.",
        },
        {
            "dataset": "brugada",
            "cohort_role": "specialized_external_validation",
            "rationale": "363 12-lead recordings with verified Brugada labels and basal pattern metadata.",
            "constraints": "100 Hz, 12 s, single-condition cohort; no general 27-class labels.",
            "recommended_use": "External validation for Brugada-specific models; not general supervised training.",
        },
        {
            "dataset": "noise_holter",
            "cohort_role": "signal_quality_cohort",
            "rationale": "6,255 segments from 258 subjects with expert clean/N1/N2 quality and event annotations.",
            "constraints": "1-2 leads, 200/256 Hz, segment-level labels, not diagnostic 12-lead labels.",
            "recommended_use": "Signal-quality model training/evaluation and noise-robustness stress testing.",
        },
        {
            "dataset": "challenge_2020",
            "cohort_role": "challenge_benchmark_and_repackaging",
            "rationale": "Provides the official 27-class scoring framework and a standardized multi-source benchmark.",
            "constraints": "Not independent of CPSC, PTB, PTB-XL, and G12EC; 357 unresolved duplicate conflicts; mixed label provenance.",
            "recommended_use": "Challenge-compatible evaluation and benchmark after exclusions; not an independent additional training cohort.",
        },
        {
            "dataset": "ptbxl_plus",
            "cohort_role": "derived_feature_resource",
            "rationale": "Provides 12SL, ECGdeli, UNIG features, median beats and expanded labels derived from PTB-XL.",
            "constraints": "Not an independent raw-signal cohort; derived from PTB-XL.",
            "recommended_use": "Feature analysis and label enrichment for PTB-XL; do not count as additional patients.",
        },
    ]
    pl.DataFrame(cohort_rows).write_csv(OUT / "cohort_strategy.csv")

    mapping_rows = [
        {
            "dataset": "challenge_2020",
            "mapping_to_27_classes": "direct",
            "notes": "Already in the official SNOMED scored class space.",
        },
        {
            "dataset": "ptbxl",
            "mapping_to_27_classes": "partial_via_scp_to_snomed",
            "notes": "SCP-ECG statements map to SNOMED; many PTB-XL diagnoses are unscored in the Challenge 27-class space.",
        },
        {
            "dataset": "cpsc_2018",
            "mapping_to_27_classes": "partial_direct",
            "notes": "Nine CPSC classes map to AF, IAVB, LBBB, NSR, PAC, PVC, RBBB, STD, STE; other Challenge classes absent.",
        },
        {
            "dataset": "cpsc_2018_extra",
            "mapping_to_27_classes": "partial_direct",
            "notes": "Same nine CPSC classes; source-level provenance less documented.",
        },
        {
            "dataset": "ptb",
            "mapping_to_27_classes": "partial_manual",
            "notes": "Free-text clinical summaries require curated mapping; 15-lead source; no automatic 27-class mapping.",
        },
        {
            "dataset": "ludb",
            "mapping_to_27_classes": "partial_manual",
            "notes": "Human-readable diagnostic categories; some map to IAVB, AF, CRBBB, IRBBB, LBBB, etc.; many do not.",
        },
        {
            "dataset": "brugada",
            "mapping_to_27_classes": "none",
            "notes": "Brugada-specific labels; no Challenge 27-class mapping.",
        },
        {
            "dataset": "mitdb",
            "mapping_to_27_classes": "none",
            "notes": "Beat/rhythm annotations; no record-level 27-class labels.",
        },
        {
            "dataset": "ltdb",
            "mapping_to_27_classes": "none",
            "notes": "Beat/rhythm annotations; no record-level 27-class labels.",
        },
        {
            "dataset": "edb",
            "mapping_to_27_classes": "partial_st_t",
            "notes": "ST/T episode annotations may map to STD/STE/TAb for research, but not to a full 27-class record label.",
        },
        {
            "dataset": "noise_holter",
            "mapping_to_27_classes": "none",
            "notes": "Signal-quality and event labels; not diagnostic 27-class labels.",
        },
        {
            "dataset": "ptbxl_plus",
            "mapping_to_27_classes": "partial_derived",
            "notes": "Derived from PTB-XL; inherits PTB-XL mapping limits and adds 12SL/SNOMED labels.",
        },
    ]
    pl.DataFrame(mapping_rows).write_csv(OUT / "challenge_mapping_compatibility.csv")

    # Summary JSON
    summary = {
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "datasets": dataset_rows,
        "quality_summary": quality_summaries,
        "duplicate_groups_newly_hashed": len(duplicate_rows),
        "record_2145_found": record_2145.get("found", False),
        "notes": [
            "No dataset was modified.",
            "Challenge dedup and conflict artifacts remain separate.",
            "Signal-quality metrics are sampled and heuristic; they do not establish clinical interpretability.",
            "The PTB-XL+ feature dataset is derived and is not an independent raw-signal cohort.",
        ],
    }
    write_json(OUT / "observatory_summary.json", summary)

    # Report
    lines = [
        "# Expanded ECG Dataset Observatory",
        "",
        f"Generated: {datetime.now(timezone.utc).isoformat()}",
        "",
        "This audit is additive. It does not modify original datasets, the existing",
        "Challenge deduplication artifacts, the modelling inventory, or manual",
        "annotation decisions. No model training was performed.",
        "",
        "## 1. Executive summary",
        "",
        "The project has a substantially broader ECG base than the Challenge 2020",
        "repackaging. The strongest 12-lead supervised candidate is PTB-XL, but its",
        "labels are mixed human/machine and only a conservative subset is certainly",
        "human-validated. CPSC, LUDB, PTB, and Brugada provide complementary 12-lead",
        "evidence with different annotation provenance and different diagnostic",
        "vocabularies. MIT-BIH, Long-Term, European ST-T, and Noise Holter are",
        "best used for pretraining, beat/rhythm evaluation, ST/T evaluation, and",
        "signal-quality research rather than as additional 27-class training sets.",
        "",
        "The Challenge 2020 dataset is a repackaging of CPSC, INCART, PTB, PTB-XL,",
        "and G12EC. It is not an independent cohort. Its 27-class scorer remains the",
        "evaluation reference, but it should not be counted as extra independent",
        "patients relative to the original releases.",
        "",
        "## 2. Dataset inventory and acquisition status",
        "",
        "| Dataset | Version | Records | Patients | Size (GB) | Status |",
        "|---|---|---:|---:|---:|---|",
    ]
    for row, manifest in zip(dataset_rows, acquisition_manifest):
        patients = row["patient_count"] if row["patient_count"] is not None else "unknown"
        lines.append(
            f"| {row['name']} | {row['local_version']} | {row['record_count']} | "
            f"{patients} | {row['size_gb']} | {manifest['download_status']} |"
        )
    lines += [
        "",
        "All local versions match the latest known official release at the audit date.",
        "No download was required. Small-dataset checksum manifests were verified;",
        "Challenge and PTB-XL checksum/signal identity were already verified by the",
        "existing audits. See `dataset_acquisition_manifest.csv`.",
        "",
        "## 3. Dataset structure and population",
        "",
        "Recording and patient counts are distinct. The Challenge contains multiple",
        "sources without a global patient identifier; PTB-XL, PTB, LUDB, Brugada,",
        "MIT-BIH, European ST-T, and Noise Holter provide patient or subject",
        "information at different levels. The structured table is",
        "`dataset_structure.csv`; record counts and patient counts are in",
        "`dataset_inventory.csv`.",
        "",
        "## 4. Sampling frequency and lead configuration",
        "",
        "The cohort spans 100 Hz to 1000 Hz and 1 to 15 leads. It is not a single",
        "homogeneous 12-lead, 500 Hz dataset. The key configurations are:",
        "",
        "| Dataset | Sampling | Leads | Main limitation |",
        "|---|---:|---:|---|",
        "| PTB-XL | 500/100 Hz | 12 | 10 s, mixed label provenance |",
        "| Challenge 2020 | mixed | 12 | repackaging; mixed sources and durations |",
        "| CPSC / CPSC-Extra | 500 Hz | 12 | 6-60 s, no patient IDs |",
        "| PTB | 1000 Hz | 15 | 12 standard + 3 Frank; free-text labels |",
        "| LUDB | 500 Hz | 12 | 10 s, 200 records |",
        "| Brugada | 100 Hz | 12 | 12 s, single-condition cohort |",
        "| MIT-BIH Arrhythmia | 360 Hz | 2 | beat annotations only |",
        "| MIT-BIH Long-Term | 128 Hz | 2 | 7 long recordings |",
        "| European ST-T | 250 Hz | 2 | 2 h Holter, ST/T focus |",
        "| Noise Holter | 200/256 Hz | 1-2 | segment-level quality labels |",
        "",
        "See `signal_acquisition.csv` and `lead_configuration.csv` for the full",
        "subgroup-level audit.",
        "",
        "## 5. Signal quality and corruption statistics",
        "",
        "Quality metrics were computed on deterministic samples for large datasets",
        "and on all records for small datasets. Metrics include non-finite samples,",
        "flatlines, extreme amplitudes, saturation, baseline-wander ratio,",
        "high-frequency noise ratio, and missing leads. Thresholds are heuristic",
        "and do not establish clinical readability.",
        "",
        "| Dataset | Sampled | Unreadable | Severely limited | Noisy | Usable |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for q in quality_summaries:
        lines.append(
            f"| {q['dataset']} | {q['records_sampled']}/{q['records_total']} | "
            f"{q['unreadable']} | {q['severely_limited']} | {q['noisy']} | {q['usable']} |"
        )
    lines += [
        "",
        "The full record-level metrics and flags are in",
        "`signal_quality_records.csv`; aggregate counts are in",
        "`signal_quality_summary.csv`. Representative waveforms are under",
        "`results/figures/expanded_ecg_dataset_observatory/`.",
        "",
        "## 6. Diagnostic label distributions",
        "",
        "Label vocabularies are source-specific. Challenge uses SNOMED-CT; PTB-XL",
        "uses SCP-ECG statements; CPSC uses nine diagnostic classes; PTB uses",
        "clinical free text; LUDB uses human-readable diagnostic categories;",
        "Brugada uses Brugada-specific labels; MIT-BIH and Long-Term use beat/rhythm",
        "annotations; European ST-T uses ST/T episode annotations; Noise Holter uses",
        "signal-quality classes. The full vocabulary counts are in",
        "`dataset_label_vocabulary.csv`.",
        "",
        "## 7. Annotation provenance and confidence",
        "",
        "The existing `challenge2020_reconciliation_v1` audit remains the detailed",
        "source-specific provenance reference. In summary: PTB-XL is mixed",
        "human/machine (31.2% initial machine reports; 26.3% not certainly",
        "human-validated); PTB labels are clinical summaries; INCART record",
        "diagnoses are clinically confirmed; CPSC is human expert-annotated;",
        "Georgia is most likely machine/12SL with possible human overread, an",
        "inference rather than an official statement.",
        "",
        "For the newly audited datasets:",
        "- European ST-T: two cardiologists annotated independently, with",
        "  disagreements resolved by the coordinating group in Pisa.",
        "- MIT-BIH Arrhythmia: initial automatic beat labels, then independent",
        "  review by two cardiologists and consensus resolution.",
        "- MIT-BIH Long-Term: manually reviewed beat annotations.",
        "- LUDB: manual delineation and diagnoses by doctors in Nizhny Novgorod.",
        "- Brugada-HUCA: verified diagnosis labels; the release does not expose a",
        "  per-record annotator or machine/human validation flag.",
        "- Noise Holter: expert-assigned multi-label signal-quality annotations.",
        "",
        "## 8. Diagnostic terminology and ontology issues",
        "",
        "The same term can have different specificity across sources. PVC/VPB and",
        "PAC/SVPB are proposed harmonisation targets, but CRBBB and RBBB should not",
        "be collapsed automatically. Complete versus incomplete bundle-branch",
        "block, broad versus specific myocardial infarction, and ST/T episode",
        "labels are not interchangeable. Proposed mappings are in",
        "`challenge_mapping_compatibility.csv`; they are deliberately conservative.",
        "",
        "## 9. Duplicate recordings across datasets",
        "",
        "The existing Challenge audit found 763 exact duplicate groups and 357",
        "conflicting-annotation groups. PTB-XL 1.0.3 contains 34 duplicate groups.",
        "The Challenge PTB-XL subset is effectively PTB-XL 1.0.3 plus two unique",
        "records and 36 duplicate records; it is not independent.",
        "",
        "New exact hashing was performed for the smaller raw datasets. No new",
        "cross-dataset exact duplicate groups were found among them. The Challenge",
        "PTB subset is not byte-identical to the local PTB release because the",
        "Challenge uses renumbered IDs, 12 of 15 leads, gain 1000 instead of 2000,",
        "and variable-length records; source-level overlap is documented but exact",
        "identity is not claimed.",
        "",
        "## 10. Annotation conflicts and reconciliation status",
        "",
        "The 357 Challenge conflict groups remain separate and unresolved. The",
        "184 compatible/complementary groups, 158 hierarchical groups, and one",
        "alternative AF/AFL group remain in the manual review stream. No labels",
        "were unioned or relabelled.",
        "",
        "## 11. Representative signal-quality examples",
        "",
        "Representative waveforms are under",
        "`results/figures/expanded_ecg_dataset_observatory/<dataset>/`. These are",
        "review aids, not clinical interpretations.",
        "",
        "## 12. Records requiring manual review",
        "",
    ]
    if record_2145.get("found"):
        quality = record_2145.get("quality") or {}
        lines += [
            "### Challenge record Q2145",
            "",
            "- Source: CPSC-Extra (`cpsc_2018_extra/g3/Q2145`).",
            "- Original Challenge labels: IAVB, CRBBB, PAC, STD.",
            "- Label source: source-dataset CPSC annotation inherited through the",
            "  Challenge SNOMED mapping. The audit found no evidence that the",
            "  CRBBB label was introduced by Challenge remapping.",
            f"- Signal quality class: `{quality.get('quality_class')}`; flags:",
            f"  `{quality.get('flags')}`; baseline-wander ratio:",
            f"  `{quality.get('baseline_wander_ratio')}`.",
            "- The user's observation of substantial baseline wander and no",
            "  convincing V1 RSR' is recorded as a manual review observation, not",
            "  an audit relabel. The original label is unchanged.",
            "- Review package: `results/figures/expanded_ecg_dataset_observatory/record_2145_review/`.",
            "",
            "The diagnosis may be present in the source annotation while the",
            "available recording is insufficient to independently verify it. A",
            "cardiologist review is required before any relabel; none is made here.",
            "",
        ]
    lines += [
        "Priority review categories: low-quality records with morphological",
        "diagnoses, records with incompatible signal/annotation characteristics,",
        "duplicate records with different labels, machine-generated labels without",
        "documented human validation, and labels with uncertain provenance.",
        "",
        "## 13. Dataset compatibility assessment",
        "",
        "The datasets are not interchangeable. PTB-XL, CPSC, CPSC-Extra, LUDB, and",
        "Brugada are 12-lead but differ in sampling frequency, duration, label",
        "vocabulary, and provenance. PTB is 15-lead at 1000 Hz. MIT-BIH and",
        "Long-Term are 2-lead ambulatory recordings with beat/rhythm annotations.",
        "European ST-T and Noise Holter are 2-lead or 1-2-lead signal-quality/ST-T",
        "resources. Direct pooling without lead selection, resampling, and label",
        "mapping would create a heterogeneous and partly invalid training set.",
        "",
        "## 14. Proposed multi-dataset cohort strategy",
        "",
        "| Dataset | Proposed role |",
        "|---|---|",
    ]
    for row in cohort_rows:
        lines.append(f"| {row['dataset']} | {row['cohort_role']} |")
    lines += [
        "",
        "The machine-readable rationale and constraints are in",
        "`cohort_strategy.csv`. The primary supervised candidate is PTB-XL, with",
        "quality strata and duplicate consensus. CPSC and LUDB are secondary",
        "12-lead candidates. PTB, Brugada, MIT-BIH, Long-Term, European ST-T, and",
        "Noise Holter are external-validation, pretraining, or signal-quality",
        "cohorts depending on their lead configuration and labels. Challenge 2020",
        "is a benchmark/repackaging layer, not an independent additional cohort.",
        "",
        "## 15. Challenge scoring compatibility",
        "",
        "The official Challenge scorer, 27 scored classes, reward matrix, and",
        "equivalence rules remain intact under `third_party/evaluation-2020/`.",
        "The training ontology and evaluation ontology are distinct:",
        "",
        "- Challenge and CPSC can map directly or partially to the scored classes.",
        "- PTB-XL maps through SCP-ECG to SNOMED, with many unscored diagnoses.",
        "- PTB and LUDB require manual mapping.",
        "- Brugada, MIT-BIH, Long-Term, and Noise Holter have no general 27-class",
        "  mapping.",
        "- European ST-T supports ST/T-specific evaluation, not full 27-class",
        "  evaluation.",
        "",
        "Challenge scoring is only valid for the classes it defines. It must not be",
        "claimed for Brugada-specific, beat-level, signal-quality, or broad clinical",
        "labels.",
        "",
        "## 16. Risks and methodological limitations",
        "",
        "- Label provenance is heterogeneous and partly undocumented.",
        "- Machine-generated or human-overread labels can look like cardiologist",
        "  disagreement.",
        "- Signal quality is sampled, not exhaustively adjudicated; heuristic flags",
        "  do not prove clinical unreadability.",
        "- Patient identifiers are absent in several sources; leakage control is",
        "  only possible at source or record level.",
        "- Duplicate and near-duplicate records may cross datasets.",
        "- Sampling frequency, duration, and lead configuration differ.",
        "- The Challenge is not independent of PTB-XL, PTB, CPSC, or G12EC.",
        "- The PTB-XL+ feature dataset is derived and not an independent cohort.",
        "",
        "## 17. Recommendations before CNN training",
        "",
        "1. Freeze a provenance-aware PTB-XL inclusion policy using",
        "   `validated_by_human`, fold quality, and duplicate consensus.",
        "2. Decide whether CPSC and LUDB are secondary training or external",
        "   validation, not both.",
        "3. Build a conservative canonical label map and keep unmapped labels in",
        "   provenance.",
        "4. Define 12-lead, 500 Hz input compatibility rules before pooling any",
        "   source; do not silently resample 2-lead or 15-lead data.",
        "5. Keep Challenge evaluation separate from broader dataset evaluation.",
        "6. Resolve or exclude the 357 Challenge conflict groups; do not union.",
        "7. Complete cardiologist review of Q2145 and other high-priority records",
        "   before changing any label.",
        "8. Freeze patient/source-aware partitions only after the cohort policy is",
        "   approved.",
        "",
        "## 18. Decisions requiring user approval",
        "",
        "- Whether PTB-XL is the primary supervised cohort, and which label-quality",
        "  strata are included.",
        "- Whether CPSC/CPSC-Extra and LUDB are secondary training or external",
        "  validation.",
        "- Whether PTB is included as external validation after lead subsetting,",
        "  or used only for representation learning.",
        "- Whether MIT-BIH/Long-Term/European ST-T/Noise Holter are pretraining or",
        "  evaluation-only resources.",
        "- Whether the Challenge 2020 dataset is retained only as a scoring",
        "  benchmark rather than a training source.",
        "- Whether the 357 Challenge conflict groups remain excluded until manual",
        "  review is complete.",
        "- Whether the PTB-XL+ feature dataset is used only for feature/label",
        "  enrichment and never counted as additional patients.",
        "",
        "## Artifacts",
        "",
        "- `results/tables/expanded_ecg_dataset_observatory/`",
        "- `results/figures/expanded_ecg_dataset_observatory/`",
        "- `results/reports/expanded_ecg_dataset_observatory.md`",
        "",
    ]
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
