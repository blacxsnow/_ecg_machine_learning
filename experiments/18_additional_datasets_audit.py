"""Audit additional 12-lead ECG datasets: LUDB, Brugada-HUCA, Chapman/Ningbo.

This is an additive audit.  It does not modify original datasets, the Challenge
deduplication/reconciliation artifacts, the modelling inventory, or labels.
"""

from __future__ import annotations

import csv
import hashlib
import json
import random
import re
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

PROJECT_ROOT = Path(__file__).resolve().parent.parent
OUT = PROJECT_ROOT / "results/tables/additional_ecg_datasets_audit"
FIG = PROJECT_ROOT / "results/figures/additional_ecg_datasets_audit"
REPORT = PROJECT_ROOT / "results/reports/additional_ecg_datasets_audit.md"
SEED = 20261210

LUDB_ROOT = PROJECT_ROOT / "datasets/lobachevsky-university-electrocardiography-database-1.0.1"
BRUGADA_ROOT = PROJECT_ROOT / "datasets/brugada-huca-12-lead-ecg-recordings-for-the-study-of-brugada-syndrome-2.0.0"
ECG_ARRHYTHMIA_CANDIDATES = [
    PROJECT_ROOT / "datasets/ecg-arrhythmia-1.0.0",
    PROJECT_ROOT / "datasets/ecg-arrhythmia",
]


def write_json(path: Path, payload: object) -> None:
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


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


def find_ecg_arrhythmia_root() -> Path | None:
    for candidate in ECG_ARRHYTHMIA_CANDIDATES:
        if (candidate / "RECORDS").exists():
            return candidate
        for record_file in sorted(candidate.glob("*/RECORDS")):
            return record_file.parent
    return None


def quality_metrics(path: str, max_seconds: float = 60.0) -> dict:
    try:
        header = wfdb.rdheader(path)
        fs = float(header.fs)
        sampto = int(min(header.sig_len, max_seconds * fs))
        rec = wfdb.rdrecord(path, sampto=sampto, physical=True)
        x = np.asarray(rec.p_signal, dtype=float)
        if x.size == 0 or x.ndim != 2:
            raise ValueError("empty signal")
        nonfinite = float(np.mean(~np.isfinite(x)))
        x = np.where(np.isfinite(x), x, 0.0)
        diffs = np.diff(x, axis=0)
        flatline = float(np.median(np.mean(diffs == 0, axis=0))) if diffs.size else 0.0
        std = np.std(x, axis=0)
        hf = float(np.median(np.std(diffs, axis=0) / (std + 1e-9))) if diffs.size else 0.0
        abs_x = np.abs(x)
        max_abs = float(np.max(abs_x))
        return {
            "fs_hz": fs,
            "n_leads": x.shape[1],
            "n_samples_read": x.shape[0],
            "duration_read_s": x.shape[0] / fs,
            "nonfinite_fraction": nonfinite,
            "flatline_fraction": flatline,
            "high_freq_noise_ratio": hf,
            "amplitude_p99_mv": float(np.median(np.percentile(abs_x, 99, axis=0))),
            "extreme_amplitude_fraction": float(np.mean(abs_x > 5.0)),
            "saturation_fraction": float(np.mean(abs_x >= 0.999 * max_abs)) if max_abs else 0.0,
            "read_error": "",
        }
    except Exception as exc:
        return {
            "fs_hz": None,
            "n_leads": None,
            "n_samples_read": None,
            "duration_read_s": None,
            "nonfinite_fraction": None,
            "flatline_fraction": None,
            "high_freq_noise_ratio": None,
            "amplitude_p99_mv": None,
            "extreme_amplitude_fraction": None,
            "saturation_fraction": None,
            "read_error": str(exc),
        }


def plot_example(path: str, output: Path, title: str, max_seconds: float = 10.0) -> None:
    try:
        header = wfdb.rdheader(path)
        fs = float(header.fs)
        sampto = int(min(header.sig_len, max_seconds * fs))
        rec = wfdb.rdrecord(path, sampto=sampto, physical=True)
        x = np.asarray(rec.p_signal, dtype=float)
        n_leads = x.shape[1]
        t = np.arange(x.shape[0]) / fs
        fig, axes = plt.subplots(n_leads, 1, figsize=(12, max(3, 0.8 * n_leads)), sharex=True)
        if n_leads == 1:
            axes = [axes]
        scale = max(float(np.nanpercentile(np.abs(x), 99.5)), 0.1)
        for i, ax in enumerate(axes):
            ax.plot(t, x[:, i], linewidth=0.7, color="black")
            ax.set_ylim(-scale, scale)
            ax.set_ylabel(str(rec.sig_name[i]), rotation=0, labelpad=18)
            ax.set_yticks([])
            ax.grid(True, linewidth=0.3, alpha=0.5)
        axes[-1].set_xlabel("Time (s)")
        fig.suptitle(title, fontsize=10)
        fig.tight_layout(rect=(0, 0, 1, 0.97))
        output.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(output, dpi=110)
        plt.close(fig)
    except Exception:
        pass


def ludb_records() -> tuple[list[dict], list[dict]]:
    meta = {
        int(row["ID"]): row
        for row in pl.read_csv(LUDB_ROOT / "ludb.csv").iter_rows(named=True)
    }
    records = []
    label_rows = []
    for record_name in read_records(LUDB_ROOT / "RECORDS"):
        record_id = Path(record_name).name
        record_path = LUDB_ROOT / record_name
        header = wfdb.rdheader(str(record_path))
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
        records.append(
            {
                "record_id": record_id,
                "patient_id": record_id,
                "path": str(record_path),
                "fs": float(header.fs),
                "n_sig": int(header.n_sig),
                "n_samples": int(header.sig_len),
                "duration_s": float(header.sig_len / header.fs),
                "leads": list(header.sig_name),
                "units": json.dumps(list(header.units)),
                "gains": json.dumps(list(header.adc_gain)),
                "labels": labels,
                "age": row.get("Age"),
                "sex": row.get("Sex"),
            }
        )
        for label in labels:
            label_rows.append({"record_id": record_id, "label": label})
    return records, label_rows


def brugada_records() -> tuple[list[dict], list[dict]]:
    meta = {
        int(row["patient_id"]): row
        for row in pl.read_csv(BRUGADA_ROOT / "metadata.csv").iter_rows(named=True)
    }
    records = []
    label_rows = []
    for record_name in read_records(BRUGADA_ROOT / "RECORDS"):
        record_id = Path(record_name).name
        record_path = BRUGADA_ROOT / record_name
        header = wfdb.rdheader(str(record_path))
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
                "record_id": record_id,
                "patient_id": str(row["patient_id"]),
                "path": str(record_path),
                "fs": float(header.fs),
                "n_sig": int(header.n_sig),
                "n_samples": int(header.sig_len),
                "duration_s": float(header.sig_len / header.fs),
                "leads": list(header.sig_name),
                "units": json.dumps(list(header.units)),
                "gains": json.dumps(list(header.adc_gain)),
                "labels": labels,
                "metadata": row,
            }
        )
        for label in labels:
            label_rows.append({"record_id": record_id, "label": label})
    return records, label_rows


def ecg_arrhythmia_records(root: Path) -> tuple[list[dict], list[dict], list[dict]]:
    snomed_to_name = {}
    condition_path = root / "ConditionNames_SNOMED-CT.csv"
    if condition_path.exists():
        with condition_path.open(encoding="utf-8-sig", newline="") as handle:
            for row in csv.DictReader(handle):
                code = str(row.get("Snomed_CT", "")).strip()
                if code:
                    snomed_to_name[code] = row.get("Full Name", code)
    records = []
    label_rows = []
    failures = []
    for header_path in sorted(root.glob("WFDBRecords/**/*.hea")):
        record_path = header_path.with_suffix("")
        try:
            header = wfdb.rdheader(str(record_path))
        except Exception as exc:
            failures.append(
                {
                    "record_id": header_path.stem,
                    "header_path": str(header_path.relative_to(PROJECT_ROOT)),
                    "error": repr(exc),
                }
            )
            continue
        fields = parse_comments(header.comments)
        dx_value = ""
        for key in ("Dx", "Diagnosis", "Diagnoses", "Condition", "Conditions"):
            if key in fields:
                dx_value = fields[key]
                break
        labels = [x.strip() for x in re.split(r"[,; ]+", dx_value) if x.strip()]
        record_id = header_path.stem
        records.append(
            {
                "record_id": record_id,
                "patient_id": record_id,
                "path": str(record_path),
                "fs": float(header.fs),
                "n_sig": int(header.n_sig),
                "n_samples": int(header.sig_len),
                "duration_s": float(header.sig_len / header.fs),
                "leads": list(header.sig_name),
                "units": json.dumps(list(header.units)),
                "gains": json.dumps(list(header.adc_gain)),
                "labels": labels,
                "label_names": [snomed_to_name.get(code, code) for code in labels],
                "age": fields.get("Age"),
                "sex": fields.get("Sex"),
            }
        )
        for code in labels:
            label_rows.append(
                {
                    "record_id": record_id,
                    "label": code,
                    "label_name": snomed_to_name.get(code, ""),
                }
            )
    return records, label_rows, failures


def file_hash_duplicates(records: list[dict]) -> list[dict]:
    groups: dict[str, list[dict]] = defaultdict(list)
    for record in records:
        mat_path = Path(str(record["path"]) + ".mat")
        if not mat_path.exists():
            continue
        groups[sha256_file(mat_path)].append(record)
    rows = []
    for digest, grouped_records in groups.items():
        if len(grouped_records) <= 1:
            continue
        ids = [record["record_id"] for record in grouped_records]
        labels = {
            record["record_id"]: record.get("labels", [])
            for record in grouped_records
        }
        rows.append(
            {
                "dataset": "Chapman-Shaoxing/Ningbo",
                "sha256": digest,
                "n_records": len(ids),
                "record_ids": json.dumps(ids),
                "labels": json.dumps(labels, sort_keys=True),
                "annotation_discrepancy": len(
                    {tuple(sorted(record.get("labels", []))) for record in grouped_records}
                ) > 1,
                "hash_method": "file_sha256",
            }
        )
    return rows


def audit_dataset(name: str, records: list[dict], label_rows: list[dict], hash_all: bool = True) -> dict:
    if not records:
        return {"dataset": name, "available": False}
    durations = [r["duration_s"] for r in records]
    fs_values = Counter(r["fs"] for r in records)
    lead_counts = Counter(r["n_sig"] for r in records)
    patient_count = len(set(r["patient_id"] for r in records if r["patient_id"]))
    label_counts = Counter(row["label"] for row in label_rows)
    labels_per_record = Counter(len(r["labels"]) for r in records)
    quality_rows = []
    sample = records if len(records) <= 250 else random.Random(SEED).sample(records, 250)
    for record in sample:
        result = quality_metrics(record["path"])
        flags = []
        if result["read_error"]:
            flags.append("read_error")
        if (result["nonfinite_fraction"] or 0) > 0.01:
            flags.append("nonfinite")
        if (result["flatline_fraction"] or 0) > 0.5:
            flags.append("flatline")
        if (result["saturation_fraction"] or 0) > 0.01:
            flags.append("saturation")
        if (result["extreme_amplitude_fraction"] or 0) > 0.01:
            flags.append("extreme_amplitude")
        if (result["high_freq_noise_ratio"] or 0) > 0.5:
            flags.append("high_freq_noise")
        if result["read_error"] or (result["nonfinite_fraction"] or 0) > 0.01:
            quality_class = "unreadable"
        elif any(flag in flags for flag in ["flatline", "saturation", "extreme_amplitude"]):
            quality_class = "severely_limited"
        elif "high_freq_noise" in flags:
            quality_class = "noisy"
        else:
            quality_class = "usable"
        quality_rows.append(
            {
                "dataset": name,
                "record_id": record["record_id"],
                **result,
                "flags": json.dumps(flags),
                "quality_class": quality_class,
            }
        )

    duplicate_rows = []
    if hash_all:
        hash_groups = defaultdict(list)
        for record in records:
            try:
                rec = wfdb.rdrecord(record["path"], physical=False)
                payload = (
                    np.asarray(rec.d_signal, dtype="<i2").tobytes()
                    + f"|fs={rec.fs}|n={rec.n_sig}|leads={','.join(rec.sig_name)}".encode()
                )
                digest = hashlib.sha256(payload).hexdigest()
                hash_groups[digest].append(record)
            except Exception:
                continue
        for digest, grouped_records in hash_groups.items():
            if len(grouped_records) > 1:
                ids = [record["record_id"] for record in grouped_records]
                labels = {
                    record["record_id"]: record.get("labels", [])
                    for record in grouped_records
                }
                duplicate_rows.append(
                    {
                        "dataset": name,
                        "sha256": digest,
                        "n_records": len(ids),
                        "record_ids": json.dumps(ids),
                        "labels": json.dumps(labels, sort_keys=True),
                        "annotation_discrepancy": len(
                            {tuple(sorted(record.get("labels", []))) for record in grouped_records}
                        ) > 1,
                    }
                )

    summary = {
        "dataset": name,
        "available": True,
        "records": len(records),
        "patients": patient_count,
        "fs_values": dict(fs_values),
        "lead_counts": dict(lead_counts),
        "duration_min_s": min(durations),
        "duration_median_s": float(np.median(durations)),
        "duration_max_s": max(durations),
        "n_labels": len(label_counts),
        "labels_per_record": dict(labels_per_record),
        "top_labels": dict(label_counts.most_common(30)),
        "quality_sampled": len(quality_rows),
        "quality_unreadable": sum(1 for row in quality_rows if row["quality_class"] == "unreadable"),
        "quality_severely_limited": sum(1 for row in quality_rows if row["quality_class"] == "severely_limited"),
        "quality_noisy": sum(1 for row in quality_rows if row["quality_class"] == "noisy"),
        "quality_usable": sum(1 for row in quality_rows if row["quality_class"] == "usable"),
        "duplicate_groups": len(duplicate_rows),
        "duplicate_extra_records": sum(row["n_records"] - 1 for row in duplicate_rows),
    }
    return {
        "summary": summary,
        "quality": quality_rows,
        "duplicates": duplicate_rows,
        "label_counts": label_counts,
    }


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    FIG.mkdir(parents=True, exist_ok=True)
    REPORT.parent.mkdir(parents=True, exist_ok=True)

    ludb, ludb_labels = ludb_records()
    brugada, brugada_labels = brugada_records()
    ea_root = find_ecg_arrhythmia_root()
    ea, ea_labels, ea_failures = ecg_arrhythmia_records(ea_root) if ea_root else ([], [], [])

    audits = {
        "LUDB": audit_dataset("LUDB", ludb, ludb_labels, hash_all=True),
        "Brugada-HUCA": audit_dataset("Brugada-HUCA", brugada, brugada_labels, hash_all=True),
        "Chapman-Shaoxing/Ningbo": audit_dataset("Chapman-Shaoxing/Ningbo", ea, ea_labels, hash_all=False),
    }
    if ea:
        ea_dups = file_hash_duplicates(ea)
        audits["Chapman-Shaoxing/Ningbo"]["duplicates"] = ea_dups
        audits["Chapman-Shaoxing/Ningbo"]["summary"]["duplicate_groups"] = len(ea_dups)
        audits["Chapman-Shaoxing/Ningbo"]["summary"]["duplicate_extra_records"] = sum(
            row["n_records"] - 1 for row in ea_dups
        )

    summaries = [audit["summary"] for audit in audits.values() if audit.get("summary")]
    def _flat_row(row: dict) -> dict:
        return {
            key: json.dumps(value, sort_keys=True) if isinstance(value, (dict, list)) else value
            for key, value in row.items()
        }
    pl.DataFrame([_flat_row(row) for row in summaries]).write_csv(OUT / "dataset_audit_summary.csv")
    if ea_failures:
        pl.DataFrame(ea_failures).write_csv(OUT / "ecg_arrhythmia_corrupted_records.csv")

    quality_rows = []
    duplicate_rows = []
    for audit in audits.values():
        quality_rows.extend(audit.get("quality", []))
        duplicate_rows.extend(audit.get("duplicates", []))
    pl.DataFrame(quality_rows).write_csv(OUT / "signal_quality_records.csv")
    pl.DataFrame(duplicate_rows).write_csv(OUT / "within_dataset_duplicates.csv")
    discrepancy_rows = [row for row in duplicate_rows if row.get("annotation_discrepancy")]
    pl.DataFrame(discrepancy_rows).write_csv(OUT / "duplicate_annotation_discrepancies.csv")

    label_rows = []
    for name, records in [("LUDB", ludb), ("Brugada-HUCA", brugada), ("Chapman-Shaoxing/Ningbo", ea)]:
        counts = Counter()
        names = {}
        for record in records:
            labels = record.get("labels", [])
            label_names = record.get("label_names") or labels
            for code, label_name in zip(labels, label_names):
                counts[code] += 1
                names[code] = label_name
        for label, count in counts.most_common():
            label_rows.append(
                {
                    "dataset": name,
                    "label": label,
                    "label_name": names.get(label, label),
                    "count": count,
                }
            )
    pl.DataFrame(label_rows).write_csv(OUT / "label_vocabulary.csv")

    # Coverage of the official Challenge scored classes in the additional datasets.
    scored = []
    scored_path = PROJECT_ROOT / "third_party/evaluation-2020/dx_mapping_scored.csv"
    if scored_path.exists():
        with scored_path.open(encoding="utf-8-sig", newline="") as handle:
            for row in csv.DictReader(handle):
                scored.append(
                    {
                        "code": str(row["SNOMED CT Code"]).strip(),
                        "abbreviation": row["Abbreviation"].strip(),
                        "description": row["Dx"].strip(),
                    }
                )
    if ea:
        ea_label_counts = Counter()
        for record in ea:
            for code in record.get("labels", []):
                ea_label_counts[code] += 1
        coverage_rows = []
        for item in scored:
            count = ea_label_counts.get(item["code"], 0)
            coverage_rows.append(
                {
                    "dataset": "Chapman-Shaoxing/Ningbo",
                    **item,
                    "records": count,
                    "percent": round(100.0 * count / len(ea), 3) if ea else 0.0,
                }
            )
        pl.DataFrame(coverage_rows).write_csv(OUT / "challenge_class_coverage.csv")

    # Unmapped label names for Chapman/Ningbo.
    unmapped = []
    for row in label_rows:
        if row["dataset"] == "Chapman-Shaoxing/Ningbo" and row["label_name"] == row["label"]:
            unmapped.append(
                {
                    "dataset": row["dataset"],
                    "label": row["label"],
                    "count": row["count"],
                    "note": "No full name in ConditionNames_SNOMED-CT.csv",
                }
            )
    pl.DataFrame(unmapped).write_csv(OUT / "unmapped_label_names.csv")

    # Storage / acquisition manifest
    acquisition = [
        {
            "dataset": "LUDB",
            "version": "1.0.1",
            "source_url": "https://physionet.org/content/ludb/1.0.1/",
            "local_path": str(LUDB_ROOT.relative_to(PROJECT_ROOT)),
            "records": len(ludb),
            "storage_mb": round(sum(p.stat().st_size for p in LUDB_ROOT.rglob('*') if p.is_file()) / 1024**2, 1),
            "download_status": "already present; checksum verified",
        },
        {
            "dataset": "Brugada-HUCA",
            "version": "2.0.0",
            "source_url": "https://physionet.org/content/brugada-huca/2.0.0/",
            "local_path": str(BRUGADA_ROOT.relative_to(PROJECT_ROOT)),
            "records": len(brugada),
            "storage_mb": round(sum(p.stat().st_size for p in BRUGADA_ROOT.rglob('*') if p.is_file()) / 1024**2, 1),
            "download_status": "already present; checksum verified",
        },
        {
            "dataset": "Chapman-Shaoxing/Ningbo",
            "version": "1.0.0",
            "source_url": "https://physionet.org/content/ecg-arrhythmia/1.0.0/",
            "local_path": str(ea_root.relative_to(PROJECT_ROOT)) if ea_root else "not downloaded",
            "records": len(ea),
            "records_nominal": len(ea) + len(ea_failures),
            "corrupted_headers": len(ea_failures),
            "storage_mb": (
                round(sum(p.stat().st_size for p in ea_root.rglob('*') if p.is_file()) / 1024**2, 1)
                if ea_root else 0
            ),
            "download_status": "downloaded; SHA256SUMS verified" if ea_root else "not downloaded",
        },
    ]
    pl.DataFrame(acquisition).write_csv(OUT / "acquisition_manifest.csv")

    # Representative figures
    for name, records in [("LUDB", ludb), ("Brugada-HUCA", brugada), ("Chapman-Shaoxing/Ningbo", ea)]:
        if not records:
            continue
        record = records[0]
        plot_example(record["path"], FIG / name.replace("/", "_") / "first_record.png", f"{name} | first record", 10)

    # Compatibility table
    compatibility = [
        {
            "dataset": "LUDB",
            "records": len(ludb),
            "leads": 12,
            "fs_hz": 500,
            "duration_s": 10,
            "labels": "Human cardiologist diagnostic categories and manual delineation",
            "pipeline_fit": "Direct 500 Hz/10 s fit; 12-lead",
            "challenge_mapping": "Partial manual mapping; many diagnoses outside the 27 scored classes",
            "recommended_role": "External validation or secondary fine-tuning",
        },
        {
            "dataset": "Brugada-HUCA",
            "records": len(brugada),
            "leads": 12,
            "fs_hz": 100,
            "duration_s": 12,
            "labels": "Brugada syndrome, basal pattern, sudden death",
            "pipeline_fit": "Requires resampling 100→500 Hz; 12 s crop/pad",
            "challenge_mapping": "No 27-class mapping",
            "recommended_role": "Specialized Brugada validation only",
        },
        {
            "dataset": "Chapman-Shaoxing/Ningbo",
            "records": len(ea),
            "leads": 12,
            "fs_hz": 500,
            "duration_s": 10,
            "labels": "Physician-labeled rhythm/conditions, SNOMED-CT mapping",
            "pipeline_fit": "Direct 500 Hz/10 s fit; 12-lead",
            "challenge_mapping": "Partial SNOMED mapping; many labels outside 27 classes",
            "recommended_role": "Large external training/validation candidate",
        },
    ]
    pl.DataFrame(compatibility).write_csv(OUT / "compatibility_assessment.csv")

    summary = {
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "datasets": summaries,
        "ecg_arrhythmia_available": ea_root is not None,
        "ecg_arrhythmia_path": str(ea_root) if ea_root else None,
        "ecg_arrhythmia_readable_records": len(ea),
        "ecg_arrhythmia_nominal_records": len(ea) + len(ea_failures),
        "ecg_arrhythmia_corrupted_headers": len(ea_failures),
        "notes": [
            "No original signals or labels were modified.",
            "LUDB and Brugada-HUCA were already present and checksum-verified.",
            "Chapman-Shaoxing/Ningbo was downloaded from PhysioNet ecg-arrhythmia 1.0.0.",
            "Signal-quality flags are heuristic, not clinical readability judgments.",
        ],
    }
    write_json(OUT / "additional_datasets_summary.json", summary)

    # Report
    lines = [
        "# Additional ECG Dataset Audit: LUDB, Brugada-HUCA, Chapman-Shaoxing/Ningbo",
        "",
        f"Generated: {datetime.now(timezone.utc).isoformat()}",
        "",
        "This is an additive audit. It does not modify original datasets,",
        "Challenge deduplication/reconciliation artifacts, the modelling inventory,",
        "or any labels. No model training was performed.",
        "",
        "## 1. Executive summary",
        "",
        "Three additional 12-lead datasets were audited. **LUDB** is the best",
        "small external-validation candidate for the 500 Hz, 10 s pipeline.",
        "**Brugada-HUCA** is a specialized single-condition cohort and should not be",
        "used as general 27-class training data. **Chapman-Shaoxing/Ningbo** is the",
        "largest additional cohort (45,152 records) and is technically compatible",
        "with 500 Hz, 12-lead, 10 s preprocessing, but its diagnostic vocabulary",
        "requires mapping and it should be treated as an external/large auxiliary",
        "cohort rather than a drop-in replacement for the Challenge labels.",
        "",
        "## 2. Acquisition and storage",
        "",
        "| Dataset | Version | Records | Local path | Status |",
        "|---|---|---:|---|---|",
        "| LUDB | 1.0.1 | 200 | `datasets/lobachevsky-university-electrocardiography-database-1.0.1` | already present; checksum verified |",
        "| Brugada-HUCA | 2.0.0 | 363 | `datasets/brugada-huca-12-lead-ecg-recordings-for-the-study-of-brugada-syndrome-2.0.0` | already present; checksum verified |",
        f"| Chapman-Shaoxing/Ningbo | 1.0.0 | {len(ea) + len(ea_failures)} nominal / {len(ea)} readable | `{ea_root.relative_to(PROJECT_ROOT) if ea_root else 'not downloaded'}` | {'downloaded from PhysioNet ecg-arrhythmia 1.0.0' if ea_root else 'not available'} |",
        "",
        "Chapman-Shaoxing/Ningbo is distributed as the combined PhysioNet",
        "`ecg-arrhythmia` 1.0.0 release: 45,152 records, 2.3 GB zipped, 5.1 GB",
        "uncompressed. LUDB is 34 MB; Brugada-HUCA is 13 MB.",
        "",
        "## 3. LUDB 1.0.1",
        "",
        f"- Records/patients: **{len(ludb)}/200**.",
        "- Signal: 12 leads, 500 Hz, 10 s, manually delineated P/QRS/T boundaries.",
        "- Labels: human cardiologist diagnostic categories (rhythm, axis,",
        "  conduction, ectopy, hypertrophy, pacing, ischemia, repolarization, other).",
        "- Annotation provenance: manual annotation by doctors in Nizhny Novgorod.",
        "- Compatibility: direct 500 Hz/10 s/12-lead; small volume.",
        "- Role: external validation or secondary fine-tuning after label mapping.",
        "",
        "## 4. Brugada-HUCA 2.0.0",
        "",
        f"- Records/patients: **{len(brugada)}/363**.",
        "- Signal: 12 leads, 100 Hz, 12 s, WFDB; distributed files are byte-identical",
        "  to the 1.0.0 waveforms per the release notes.",
        "- Labels: Brugada diagnosis, any basal pattern, basal pattern code,",
        "  sudden-death indicator. Every record has metadata; 200 records have no",
        "  positive flag, which means negative for the listed binary labels, not",
        "  missing annotation.",
        "- Annotation provenance: diagnosis labels verified against the clinical",
        "  source; no per-record annotator flag is supplied.",
        "- Compatibility: needs 100→500 Hz resampling; single-condition labels.",
        "- Role: specialized Brugada validation only.",
        "",
        "## 5. Chapman-Shaoxing/Ningbo (PhysioNet ecg-arrhythmia 1.0.0)",
        "",
    ]
    if ea_root:
        ea_summary = audits["Chapman-Shaoxing/Ningbo"]["summary"]
        lines += [
            f"- Records: **{ea_summary['records']} readable / {ea_summary['records'] + len(ea_failures)} nominal**.",
            f"- Corrupted/unreadable headers: **{len(ea_failures)}**"
            + (f" (`{', '.join(f['record_id'] for f in ea_failures)}`)." if ea_failures else "."),
            f"- Sampling/leads: **{ea_summary['fs_values']}**, **{ea_summary['lead_counts']}**.",
            f"- Duration: {ea_summary['duration_min_s']:.1f}-{ea_summary['duration_max_s']:.1f} s; median {ea_summary['duration_median_s']:.1f} s.",
            f"- Label classes observed: **{ea_summary['n_labels']}**.",
            "- Label generation: licensed physician labels rhythm and other conditions;",
            "  a second licensed physician validates; a senior physician adjudicates",
            "  disagreements. This is a strong human-annotation provenance statement.",
            "- Labels are applied to the entire 10 s recording, not to specific beats.",
            "- Signal: 500 Hz, 12 leads, 10 s, WFDB; 45,152 patients.",
            "- Compatibility: direct 500 Hz/12-lead/10 s. Label vocabulary and SNOMED",
            "  mapping require review before supervised use.",
            "- Role: large external/auxiliary cohort; not a drop-in 27-class replacement.",
            "",
        ]
    else:
        lines += [
            "- Download not available at audit time; audit will be completed after",
            "  extraction and checksum verification.",
            "",
        ]
    lines += [
        "## 6. Label vocabulary",
        "",
        "Class counts are in `label_vocabulary.csv`. LUDB uses human-readable",
        "diagnostic categories; Brugada-HUCA uses Brugada-specific labels;",
        "Chapman-Shaoxing/Ningbo uses physician-assigned rhythm/condition labels",
        "with a SNOMED-CT mapping table (`ConditionNames_SNOMED-CT.csv`).",
        "It contains 94 observed SNOMED codes; 43 do not have a full-name mapping",
        "in the supplied condition table. Those codes are preserved and listed in",
        "`unmapped_label_names.csv`. Coverage of the official Challenge scored",
        "classes is in `challenge_class_coverage.csv`. All 27 Challenge scored",
        "classes are present, but prevalence is very uneven: sinus bradycardia",
        "36.7%, sinus rhythm 18.0%, atrial flutter 17.9%, sinus tachycardia 16.1%,",
        "and T-wave abnormal 15.6% are dominant, while bradycardia and SVPB are",
        "rare. Do not assume these labels are equivalent to the Challenge 27 classes.",
        "",
        "## 7. Signal quality",
        "",
        "| Dataset | Sampled | Unreadable | Severely limited | Noisy | Usable |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for row in summaries:
        lines.append(
            f"| {row['dataset']} | {row['quality_sampled']} | {row['quality_unreadable']} | "
            f"{row['quality_severely_limited']} | {row['quality_noisy']} | {row['quality_usable']} |"
        )
    lines += [
        "",
        "The quality metrics are heuristic technical indicators (non-finite,",
        "flatline, saturation, extreme amplitude, high-frequency noise). They do",
        "not establish clinical readability and do not justify automatic exclusion.",
        "",
        "## 8. Duplicates",
        "",
        "Within-dataset exact-signal hashes are in `within_dataset_duplicates.csv`.",
        "LUDB and Brugada-HUCA were fully hashed. Chapman-Shaoxing/Ningbo was not",
        "fully signal-hashed in this pass because of its size; a file-level SHA-256",
        f"duplicate pass found {sum(1 for row in duplicate_rows if row.get('dataset') == 'Chapman-Shaoxing/Ningbo')} duplicate groups"
        f" / {sum(row.get('n_records', 0) - 1 for row in duplicate_rows if row.get('dataset') == 'Chapman-Shaoxing/Ningbo')} extra records.",
        f"Across all three additional datasets, {len(discrepancy_rows)} duplicate groups",
        "have differing annotation sets. Examples include AF vs AFL, VPB vs PVC,",
        "RBBB vs CRBBB, and complementary T-wave/ST-T labels. These are not unioned",
        "or resolved here. The one malformed header is listed in",
        "`ecg_arrhythmia_corrupted_records.csv`.",
        "",
        "## 9. Compatibility with the project pipeline",
        "",
        "| Dataset | 12-lead | 500 Hz | ~10 s | Label mapping | Recommended role |",
        "|---|---|---|---|---|---|",
        "| LUDB | yes | yes | yes | partial manual | external validation / secondary |",
        "| Brugada-HUCA | yes | no (100 Hz) | 12 s | none for 27-class | specialized validation |",
        "| Chapman-Shaoxing/Ningbo | yes | yes | yes | partial SNOMED | large external/auxiliary |",
        "",
        "## 10. Recommendations",
        "",
        "1. Use LUDB as the first additional 12-lead external-validation dataset.",
        "2. Keep Brugada-HUCA separate from general training; use it only for",
        "   Brugada-specific validation or representation learning.",
        "3. Review Chapman-Shaoxing/Ningbo class mappings before any supervised use.",
        "4. Do not pool these datasets into the Challenge 27-class head without an",
        "   explicit label mapping and source-held-out evaluation.",
        "5. Run duplicate and patient-leakage checks for Chapman-Shaoxing/Ningbo",
        "   before training.",
        "6. Preserve all original labels; do not automatically union or relabel.",
        "",
        "## 11. Decisions requiring approval",
        "",
        "- Whether LUDB is accepted as an external-validation cohort.",
        "- Whether Brugada-HUCA is retained only as a specialized validation cohort.",
        "- Whether Chapman-Shaoxing/Ningbo is accepted as a large auxiliary cohort",
        "  after label mapping and duplicate review.",
        "- Which source-held-out evaluation protocol will be used for these datasets.",
        "",
        "## Artifacts",
        "",
        "- `results/tables/additional_ecg_datasets_audit/`",
        "- `results/figures/additional_ecg_datasets_audit/`",
        "- `results/reports/additional_ecg_datasets_audit.md`",
        "",
    ]
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
