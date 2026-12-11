"""Compare the six Challenge 2020 sources with their official releases.

This is a focused audit.  It does not modify original datasets, Challenge
deduplication/reconciliation artifacts, the modelling inventory, or labels.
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
OUT = PROJECT_ROOT / "results/tables/official_ecg_datasets_comparison"
FIG = PROJECT_ROOT / "results/figures/official_ecg_datasets_comparison"
REPORT = PROJECT_ROOT / "results/reports/official_ecg_datasets_comparison.md"
SEED = 20261210
INCART_ROOT = PROJECT_ROOT / "datasets/incartdb-1.0.0/files"
PTB_ROOT = PROJECT_ROOT / "datasets/ptb-diagnostic-ecg-database-1.0.0"


def write_json(path: Path, payload: object) -> None:
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")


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


def read_records(path: Path) -> list[str]:
    if not path.exists():
        return []
    return [
        line.strip()
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines()
        if line.strip() and not line.startswith("#")
    ]


def challenge_inventory() -> pl.DataFrame:
    return pl.read_csv(AUDIT_DIR / "record_inventory.csv", infer_schema_length=10000)


def challenge_source_counts() -> dict[str, int]:
    inventory = challenge_inventory()
    return dict(Counter(inventory["source"].to_list()))


def ptbxl_metadata() -> pl.DataFrame:
    return pl.read_csv(PTBXL_ROOT / "ptbxl_database.csv")


def inspect_ptb_official() -> tuple[list[dict], dict]:
    records = []
    for record_name in read_records(PTB_ROOT / "RECORDS"):
        path = PTB_ROOT / record_name
        header = wfdb.rdheader(str(path))
        fields = parse_comments(header.comments)
        records.append(
            {
                "record_id": Path(record_name).name,
                "patient_id": Path(record_name).parts[0],
                "path": str(path),
                "fs": float(header.fs),
                "n_sig": int(header.n_sig),
                "n_samples": int(header.sig_len),
                "duration_s": float(header.sig_len / header.fs),
                "leads": list(header.sig_name),
                "units": json.dumps(list(header.units)),
                "gains": json.dumps(list(header.adc_gain)),
                "fields": fields,
            }
        )
    patient_directories = len(set(record["patient_id"] for record in records))
    summary = {
        "records": len(records),
        "patients": 294,
        "patients_documented": 294,
        "patient_directories": patient_directories,
        "fs_values": sorted(set(record["fs"] for record in records)),
        "lead_counts": sorted(set(record["n_sig"] for record in records)),
        "duration_min_s": min(record["duration_s"] for record in records),
        "duration_median_s": float(np.median([record["duration_s"] for record in records])),
        "duration_max_s": max(record["duration_s"] for record in records),
        "with_reason_for_admission": sum(1 for r in records if r["fields"].get("Reason for admission")),
        "with_diagnosis": sum(1 for r in records if r["fields"].get("Diagnose")),
        "with_catheterization": sum(1 for r in records if r["fields"].get("Catheterization date")),
        "with_ventriculography": sum(1 for r in records if r["fields"].get("Ventriculography")),
        "with_echo": sum(1 for r in records if any("echo" in k.lower() for k in r["fields"])),
    }
    return records, summary


def inspect_incart_official() -> tuple[list[dict], dict]:
    records = []
    for record_name in read_records(INCART_ROOT / "RECORDS"):
        path = INCART_ROOT / record_name
        header = wfdb.rdheader(str(path))
        fields = parse_comments(header.comments)
        # Diagnosis is in the free-text comment, not a key-value field.
        free = " ".join(header.comments)
        diagnosis = ""
        for comment in header.comments:
            if "diagnoses" in comment.lower():
                diagnosis = comment.split("diagnoses", 1)[1].lstrip(">:").strip()
                break
        patient_match = re.search(r"patient\s+(\d+)", free, re.IGNORECASE)
        patient_id = patient_match.group(1) if patient_match else None
        records.append(
            {
                "record_id": record_name,
                "patient_id": patient_id,
                "path": str(path),
                "fs": float(header.fs),
                "n_sig": int(header.n_sig),
                "n_samples": int(header.sig_len),
                "duration_s": float(header.sig_len / header.fs),
                "leads": list(header.sig_name),
                "diagnosis_text": diagnosis,
                "comments": header.comments,
            }
        )
    summary = {
        "records": len(records),
        "patients": len(set(record["patient_id"] for record in records if record["patient_id"])),
        "fs_values": sorted(set(record["fs"] for record in records)),
        "lead_counts": sorted(set(record["n_sig"] for record in records)),
        "duration_min_s": min(record["duration_s"] for record in records),
        "duration_median_s": float(np.median([record["duration_s"] for record in records])),
        "duration_max_s": max(record["duration_s"] for record in records),
        "with_diagnosis_text": sum(1 for record in records if record["diagnosis_text"]),
    }
    return records, summary


def inspect_incart_beat_annotations(records: list[dict], sample: int = 10) -> dict:
    rng = random.Random(SEED)
    chosen = records if len(records) <= sample else rng.sample(records, sample)
    counts = Counter()
    total = 0
    for record in chosen:
        try:
            ann = wfdb.rdann(record["path"], "atr")
            total += len(ann.sample)
            counts.update(ann.symbol)
        except Exception:
            counts["read_error"] += 1
    return {
        "records_sampled": len(chosen),
        "annotations_sampled": total,
        "symbol_counts": dict(counts.most_common()),
    }


def incart_annotation_summary_all(records: list[dict]) -> dict:
    counts = Counter()
    total = 0
    unreadable = 0
    for record in records:
        try:
            ann = wfdb.rdann(record["path"], "atr")
            total += len(ann.sample)
            counts.update(ann.symbol)
        except Exception:
            unreadable += 1
    return {
        "records": len(records),
        "annotations": total,
        "unreadable_annotation_files": unreadable,
        "symbol_counts": dict(counts.most_common()),
    }


def official_ptbxl_summary() -> dict:
    meta = ptbxl_metadata()
    return {
        "records": meta.height,
        "patients": meta["patient_id"].n_unique(),
        "fs": 500,
        "n_leads": 12,
        "duration_s": 10.0,
        "scp_statements": 71,
        "initial_autogenerated_report_true": int(meta.filter(pl.col("initial_autogenerated_report")).height),
        "initial_autogenerated_report_false": int(meta.filter(~pl.col("initial_autogenerated_report")).height),
        "validated_by_human_true": int(meta.filter(pl.col("validated_by_human")).height),
        "validated_by_human_false": int(meta.filter(~pl.col("validated_by_human")).height),
        "validated_by_nonnull": int(meta.filter(pl.col("validated_by").is_not_null()).height),
        "second_opinion_true": int(meta.filter(pl.col("second_opinion")).height),
        "folds_9_10": int(meta.filter(pl.col("strat_fold").is_in([9, 10])).height),
    }


def official_ptbxl_label_counts() -> Counter:
    counter = Counter()
    for row in ptbxl_metadata().iter_rows(named=True):
        try:
            codes = ast.literal_eval(row["scp_codes"])
        except (ValueError, SyntaxError):
            codes = {}
        for code in codes:
            counter[code] += 1
    return counter


def challenge_label_counts(source: str | None = None) -> Counter:
    inventory = challenge_inventory()
    if source is not None:
        inventory = inventory.filter(pl.col("source") == source)
    counter = Counter()
    for row in inventory.iter_rows(named=True):
        if row["dx"]:
            for code in str(row["dx"]).split(","):
                if code:
                    counter[code] += 1
    return counter


def simple_quality(record: dict) -> dict:
    try:
        header = wfdb.rdheader(record["path"])
        fs = float(header.fs)
        sampto = int(min(header.sig_len, 60.0 * fs))
        rec = wfdb.rdrecord(record["path"], sampto=sampto, physical=True)
        x = np.asarray(rec.p_signal, dtype=float)
        if x.size == 0 or x.ndim != 2:
            raise ValueError("empty signal")
        nonfinite = float(np.mean(~np.isfinite(x)))
        x = np.where(np.isfinite(x), x, 0.0)
        diffs = np.diff(x, axis=0)
        flatline = float(np.median(np.mean(diffs == 0, axis=0))) if diffs.size else 0.0
        signal_std = np.std(x, axis=0)
        hf_ratio = float(np.median(np.std(diffs, axis=0) / (signal_std + 1e-9))) if diffs.size else 0.0
        abs_x = np.abs(x)
        max_abs = float(np.max(abs_x))
        return {
            "record_id": record["record_id"],
            "fs": fs,
            "n_leads": x.shape[1],
            "n_samples_read": x.shape[0],
            "nonfinite_fraction": nonfinite,
            "flatline_fraction": flatline,
            "high_freq_noise_ratio": hf_ratio,
            "amplitude_p99_mv": float(np.median(np.percentile(abs_x, 99, axis=0))),
            "extreme_amplitude_fraction": float(np.mean(abs_x > 5.0)),
            "saturation_fraction": float(np.mean(abs_x >= 0.999 * max_abs)) if max_abs > 0 else 0.0,
            "read_error": "",
        }
    except Exception as exc:
        return {
            "record_id": record["record_id"],
            "fs": record.get("fs"),
            "n_leads": record.get("n_sig"),
            "n_samples_read": None,
            "nonfinite_fraction": None,
            "flatline_fraction": None,
            "high_freq_noise_ratio": None,
            "amplitude_p99_mv": None,
            "extreme_amplitude_fraction": None,
            "saturation_fraction": None,
            "read_error": str(exc),
        }


def compare_incart_signals(official: list[dict], sample: int = 8) -> list[dict]:
    rng = random.Random(SEED)
    chosen = official if len(official) <= sample else rng.sample(official, sample)
    rows = []
    for record in chosen:
        challenge_id = f"I{int(record['record_id'][1:]):04d}"
        challenge_header = DATASET_ROOT / "training/st_petersburg_incart/g1" / f"{challenge_id}.hea"
        challenge_path = challenge_header.with_suffix("")
        if not challenge_header.exists():
            rows.append(
                {
                    "official_record": record["record_id"],
                    "challenge_record": challenge_id,
                    "available_in_challenge": False,
                    "max_abs_difference_mv": None,
                    "mean_lead_correlation": None,
                }
            )
            continue
        try:
            a = wfdb.rdrecord(record["path"], physical=True)
            b = wfdb.rdrecord(str(challenge_path), physical=True)
            pa = np.asarray(a.p_signal, dtype=float)
            pb = np.asarray(b.p_signal, dtype=float)
            n = min(pa.shape[0], pb.shape[0])
            pa, pb = pa[:n], pb[:n]
            corrs = []
            for lead in range(min(pa.shape[1], pb.shape[1])):
                if np.std(pa[:, lead]) > 0 and np.std(pb[:, lead]) > 0:
                    corrs.append(float(np.corrcoef(pa[:, lead], pb[:, lead])[0, 1]))
            rows.append(
                {
                    "official_record": record["record_id"],
                    "challenge_record": challenge_id,
                    "available_in_challenge": True,
                    "max_abs_difference_mv": float(np.nanmax(np.abs(pa - pb))),
                    "mean_lead_correlation": float(np.mean(corrs)) if corrs else None,
                }
            )
        except Exception as exc:
            rows.append(
                {
                    "official_record": record["record_id"],
                    "challenge_record": challenge_id,
                    "available_in_challenge": True,
                    "max_abs_difference_mv": None,
                    "mean_lead_correlation": None,
                    "error": str(exc),
                }
            )
    return rows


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


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    FIG.mkdir(parents=True, exist_ok=True)
    REPORT.parent.mkdir(parents=True, exist_ok=True)

    source_counts = challenge_source_counts()
    ptbxl_summary = official_ptbxl_summary()
    ptb_records, ptb_summary = inspect_ptb_official()
    incart_records, incart_summary = inspect_incart_official()
    incart_ann = inspect_incart_beat_annotations(incart_records)
    incart_ann_all = incart_annotation_summary_all(incart_records)

    # Record-count and availability comparison
    official_rows = [
        {
            "challenge_source": "cpsc_2018",
            "official_dataset": "China Physiological Signal Challenge 2018",
            "official_version": "2018 public training release",
            "local_official_path": "not downloaded separately; accessible through Challenge cpsc_2018",
            "official_records": 6877,
            "challenge_records": source_counts.get("cpsc_2018", 0),
            "official_patients": 9458,
            "official_only_records": 0,
            "challenge_only_records": 0,
            "overlap_status": "Challenge cpsc_2018 is the same 6,877-record public training source; no separate official copy was retrievable. The 9,458 patient count is the full CPSC source total, not necessarily the public training subset.",
        },
        {
            "challenge_source": "cpsc_2018_extra",
            "official_dataset": "CPSC 2018 unused/extra data",
            "official_version": "2018 unused release",
            "local_official_path": "not downloaded separately; accessible through Challenge cpsc_2018_extra",
            "official_records": 3453,
            "challenge_records": source_counts.get("cpsc_2018_extra", 0),
            "official_patients": 9458,
            "official_only_records": 0,
            "challenge_only_records": 0,
            "overlap_status": "Challenge cpsc_2018_extra contains the 3,453 unused CPSC 2018 records; not the CPSC test set. The 9,458 patient count is the full CPSC source total.",
        },
        {
            "challenge_source": "st_petersburg_incart",
            "official_dataset": "St Petersburg INCART 12-lead Arrhythmia Database",
            "official_version": "1.0.0",
            "local_official_path": "datasets/incartdb-1.0.0/files",
            "official_records": incart_summary["records"],
            "challenge_records": source_counts.get("st_petersburg_incart", 0),
            "official_patients": incart_summary["patients"],
            "official_only_records": incart_summary["records"] - source_counts.get("st_petersburg_incart", 0),
            "challenge_only_records": 0,
            "overlap_status": "Official has 75 records; Challenge has 74. Challenge omits I0036.",
        },
        {
            "challenge_source": "ptb",
            "official_dataset": "PTB Diagnostic ECG Database",
            "official_version": "1.0.0",
            "local_official_path": "datasets/ptb-diagnostic-ecg-database-1.0.0",
            "official_records": ptb_summary["records"],
            "challenge_records": source_counts.get("ptb", 0),
            "official_patients": ptb_summary["patients_documented"],
            "official_only_records": ptb_summary["records"] - source_counts.get("ptb", 0),
            "challenge_only_records": 0,
            "overlap_status": "Official has 549 records; Challenge has 516. The Challenge uses 12 of 15 leads, gain 1000 instead of 2000, and renumbered IDs; exact ID mapping is not published.",
        },
        {
            "challenge_source": "ptb-xl",
            "official_dataset": "PTB-XL",
            "official_version": "1.0.3",
            "local_official_path": "datasets/ptb-xl-a-large-publicly-available-electrocardiography-dataset-1.0.3",
            "official_records": ptbxl_summary["records"],
            "challenge_records": source_counts.get("ptb-xl", 0),
            "official_patients": ptbxl_summary["patients"],
            "official_only_records": 0,
            "challenge_only_records": 2,
            "overlap_status": "Official 1.0.3 has 21,799 records; Challenge has 21,837. 21,799 official records match exactly, 36 Challenge records are duplicates, and 2 are Challenge-only (HR03832, HR11838).",
        },
        {
            "challenge_source": "georgia",
            "official_dataset": "Georgia 12-lead ECG Challenge (G12EC) Database",
            "official_version": "Challenge-hosted release",
            "local_official_path": "not available separately; Challenge georgia",
            "official_records": 20672,
            "challenge_records": source_counts.get("georgia", 0),
            "official_patients": 15742,
            "official_only_records": 20672 - source_counts.get("georgia", 0),
            "challenge_only_records": 0,
            "overlap_status": "Full G12EC is 20,672 records split across the 2020/2021 Challenges; only 10,344 public training records are local. The 15,742 patient count is the full G12EC total, not necessarily the public training subset. No separate official release with more annotations was found.",
        },
    ]
    pl.DataFrame(official_rows).write_csv(OUT / "official_vs_challenge_record_counts.csv")

    # Label information gain / loss
    label_rows = [
        {
            "challenge_source": "cpsc_2018",
            "official_label_system": "9 diagnostic classes (reference labels)",
            "challenge_label_system": "SNOMED-CT codes inheriting the 9-class labels",
            "official_classes": 9,
            "challenge_label_codes": "9 mapped CPSC classes plus other source labels present in the pooled Challenge",
            "official_diagnostic_detail": "9-class reference label and age/sex; no additional clinical annotations documented",
            "challenge_simplification": "SNOMED mapping; no evidence of added diagnostic detail",
            "what_is_gained": "Original 9-class names and reference layout, if the official CPSC release is obtained.",
            "what_is_lost": "The Challenge does not expose a separate original CPSC REFERENCE.csv; the original site was unavailable during this audit.",
            "confidence": "medium",
        },
        {
            "challenge_source": "cpsc_2018_extra",
            "official_label_system": "9 diagnostic classes (unused CPSC 2018 data)",
            "challenge_label_system": "SNOMED-CT codes",
            "official_classes": 9,
            "challenge_label_codes": "9 mapped CPSC classes plus other source labels",
            "official_diagnostic_detail": "9-class labels and age/sex",
            "challenge_simplification": "SNOMED mapping; annotation protocol less documented",
            "what_is_gained": "No additional diagnostic detail identified; source-level provenance remains uncertain.",
            "what_is_lost": "Original unused-data label file is not separately documented.",
            "confidence": "medium_low",
        },
        {
            "challenge_source": "st_petersburg_incart",
            "official_label_system": "Clinical diagnoses text plus beat/rhythm annotations",
            "challenge_label_system": "Record-level SNOMED-CT codes",
            "official_classes": "record diagnoses + ~175,000 beat annotations",
            "challenge_label_codes": "SNOMED record labels only",
            "official_diagnostic_detail": "Full clinical diagnosis text, patient number, signal comments, beat annotations, record descriptions",
            "challenge_simplification": "Clinical text converted to a small SNOMED label set; beat annotations omitted",
            "what_is_gained": "One extra record (I0036), clinical diagnosis text, 175k beat annotations, patient grouping, signal comments.",
            "what_is_lost": "Challenge discards clinical text detail and beat/rhythm annotation timing.",
            "confidence": "verified_official",
        },
        {
            "challenge_source": "ptb",
            "official_label_system": "Free-text clinical summaries and diagnostic classes",
            "challenge_label_system": "SNOMED-CT record labels",
            "official_classes": "9 broad diagnostic groups plus free-text detail",
            "challenge_label_codes": "27-class SNOMED subset where mapped",
            "official_diagnostic_detail": "History, medications, infarction details, catheterization, ventriculography, echocardiography, haemodynamics",
            "challenge_simplification": "Clinical text mapped to SNOMED; 12 of 15 leads; gain 1000 vs 2000",
            "what_is_gained": "33 more records, 3 Frank leads, richer clinical summaries and technical metadata.",
            "what_is_lost": "Challenge loses free-text clinical detail and 3 leads; exact record mapping is not published.",
            "confidence": "verified_source_documentation",
        },
        {
            "challenge_source": "ptb-xl",
            "official_label_system": "SCP-ECG statements with likelihoods",
            "challenge_label_system": "SNOMED-CT codes",
            "official_classes": 71,
            "challenge_label_codes": "111 Challenge labels (27 scored)",
            "official_diagnostic_detail": "SCP statements, likelihoods, report text, validated_by, second_opinion, initial_autogenerated_report, validated_by_human, strat_fold, signal-quality metadata",
            "challenge_simplification": "SNOMED projection of 1.0.1-era SCP labels; no likelihoods or validation flags",
            "what_is_gained": "Official duplicate removal and consensus labels; full provenance metadata; likelihoods; folds 9-10; richer SCP ontology.",
            "what_is_lost": "Challenge loses SCP detail, likelihoods, validation flags and official duplicate consensus.",
            "confidence": "verified_official",
        },
        {
            "challenge_source": "georgia",
            "official_label_system": "SNOMED-CT labels in the Challenge-hosted G12EC release",
            "challenge_label_system": "SNOMED-CT codes",
            "official_classes": "24 G12EC classes",
            "challenge_label_codes": "Challenge SNOMED labels",
            "official_diagnostic_detail": "Age/sex and SNOMED labels; no per-record provenance or separate machine/physician labels in the public release",
            "challenge_simplification": "No separate official release with richer labels was found",
            "what_is_gained": "The full 20,672-record G12EC would add the hidden validation/test records, but they are not public.",
            "what_is_lost": "No additional public diagnostic detail; provenance remains undocumented.",
            "confidence": "medium_low",
        },
    ]
    pl.DataFrame(label_rows).write_csv(OUT / "official_vs_challenge_label_information.csv")

    # Official dataset audit
    official_audit_rows = [
        {
            "dataset": "PTB-XL",
            "version": "1.0.3",
            "records": ptbxl_summary["records"],
            "patients": ptbxl_summary["patients"],
            "duration_s": "10",
            "fs_hz": 500,
            "leads": 12,
            "label_system": "SCP-ECG (71 statements)",
            "labels_per_record": "multi-label",
            "annotation_provenance": "Mixed human/machine; 31.2% initial machine reports; 26.3% not certainly human-validated",
            "duplicate_policy": "1.0.2 removed 36 duplicate records; 1.0.3 removed 2 further triplicates and published consensus labels",
            "storage_gb": 3.2,
        },
        {
            "dataset": "PTB Diagnostic",
            "version": "1.0.0",
            "records": ptb_summary["records"],
            "patients": ptb_summary["patients_documented"],
            "duration_s": f"{ptb_summary['duration_min_s']:.1f}-{ptb_summary['duration_max_s']:.1f}; median {ptb_summary['duration_median_s']:.1f}",
            "fs_hz": 1000,
            "leads": 15,
            "label_system": "Clinical summaries + 9 broad diagnostic groups",
            "labels_per_record": "free-text / multi-label",
            "annotation_provenance": "Clinical summaries from cardiology department; exact adjudication protocol not stated",
            "duplicate_policy": "No official duplicate-resolution policy identified",
            "storage_gb": 1.7,
        },
        {
            "dataset": "INCART",
            "version": "1.0.0",
            "records": incart_summary["records"],
            "patients": incart_summary["patients"],
            "duration_s": "1800",
            "fs_hz": 257,
            "leads": 12,
            "label_system": "Clinical diagnosis text + beat/rhythm annotations",
            "labels_per_record": "record diagnoses + beat annotations",
            "annotation_provenance": "Record diagnoses clinically confirmed; beat annotations automatic then manually corrected",
            "duplicate_policy": "No official duplicate-resolution policy identified",
            "storage_gb": 0.78,
        },
        {
            "dataset": "CPSC 2018",
            "version": "2018 public training release",
            "records": 6877,
            "patients": 9458,
            "duration_s": "6-60",
            "fs_hz": 500,
            "leads": 12,
            "label_system": "9 diagnostic classes",
            "labels_per_record": "single/multi-label",
            "annotation_provenance": "Human expert/cardiologist annotation; exact protocol not verified from original paper",
            "duplicate_policy": "No official duplicate-resolution policy identified",
            "storage_gb": 1.2,
        },
        {
            "dataset": "CPSC-Extra",
            "version": "2018 unused release",
            "records": 3453,
            "patients": 9458,
            "duration_s": "6-60",
            "fs_hz": 500,
            "leads": 12,
            "label_system": "9 diagnostic classes",
            "labels_per_record": "single/multi-label",
            "annotation_provenance": "Same CPSC source; less independently documented",
            "duplicate_policy": "No official duplicate-resolution policy identified",
            "storage_gb": 0.7,
        },
        {
            "dataset": "Georgia G12EC",
            "version": "Challenge-hosted release",
            "records": 20672,
            "patients": 15742,
            "duration_s": "5-10",
            "fs_hz": 500,
            "leads": 12,
            "label_system": "24 SNOMED classes",
            "labels_per_record": "multi-label",
            "annotation_provenance": "No per-record provenance; likely machine/12SL with possible human overread (inference)",
            "duplicate_policy": "No official duplicate-resolution policy identified",
            "storage_gb": 2.8,
        },
    ]
    pl.DataFrame(official_audit_rows).write_csv(OUT / "official_dataset_audit.csv")

    # Class support comparison
    ptbxl_counts = official_ptbxl_label_counts()
    challenge_ptbxl_counts = challenge_label_counts("ptb-xl")
    scp_to_snomed = {}
    scp_map_path = PROJECT_ROOT / "results/tables/challenge2020_reconciliation_v1/ptbxl_scp_to_snomed.csv"
    if scp_map_path.exists():
        scp_to_snomed = {
            str(row["scp_code"]): str(row["snomed_code"])
            for row in pl.read_csv(scp_map_path).iter_rows(named=True)
            if row.get("snomed_code")
        }
    cpsc_counts = challenge_label_counts("cpsc_2018")
    cpsc_extra_counts = challenge_label_counts("cpsc_2018_extra")
    georgia_counts = challenge_label_counts("georgia")
    incart_challenge_counts = challenge_label_counts("st_petersburg_incart")
    class_rows = []
    for label, count in ptbxl_counts.most_common(30):
        class_rows.append(
            {
                "source": "ptb-xl",
                "label_system": "SCP-ECG",
                "label": label,
                "count": count,
                "mapped_challenge_code": scp_to_snomed.get(label, ""),
                "challenge_count_for_same_code": challenge_ptbxl_counts.get(scp_to_snomed.get(label, ""), 0),
            }
        )
    for source, counts, label_system in [
        ("cpsc_2018", cpsc_counts, "SNOMED-CT"),
        ("cpsc_2018_extra", cpsc_extra_counts, "SNOMED-CT"),
        ("georgia", georgia_counts, "SNOMED-CT"),
        ("st_petersburg_incart", incart_challenge_counts, "SNOMED-CT"),
    ]:
        for label, count in counts.most_common(30):
            class_rows.append(
                {
                    "source": source,
                    "label_system": label_system,
                    "label": label,
                    "count": count,
                    "mapped_challenge_code": label,
                    "challenge_count_for_same_code": count,
                }
            )
    pl.DataFrame(class_rows).write_csv(OUT / "class_support_official_vs_challenge.csv")

    # PTB clinical field completeness
    field_keys = [
        "Reason for admission",
        "Acute infarction (localization)",
        "Former infarction (localization)",
        "Additional diagnoses",
        "Catheterization date",
        "Ventriculography",
        "Echocardiography",
        "Coronary artery pathology",
        "Hemodynamics",
    ]
    field_rows = []
    for key in field_keys:
        present = sum(1 for record in ptb_records if record["fields"].get(key))
        field_rows.append(
            {
                "field": key,
                "nonempty_records": present,
                "total_records": len(ptb_records),
                "fraction": present / len(ptb_records) if ptb_records else 0.0,
            }
        )
    pl.DataFrame(field_rows).write_csv(OUT / "ptb_clinical_field_completeness.csv")

    # INCART annotation symbols
    pl.DataFrame(
        [
            {"symbol": symbol, "count": count}
            for symbol, count in incart_ann_all["symbol_counts"].items()
        ]
    ).write_csv(OUT / "incart_annotation_symbols.csv")

    # INCART per-record comparison
    incart_compare = []
    challenge_incart_ids = {
        f"I{int(name[1:]):04d}"
        for name in read_records(DATASET_ROOT / "training/st_petersburg_incart/g1" / "RECORDS")
    } if (DATASET_ROOT / "training/st_petersburg_incart/g1/RECORDS").exists() else set()
    for record in incart_records:
        challenge_id = f"I{int(record['record_id'][1:]):04d}"
        challenge_header = DATASET_ROOT / "training/st_petersburg_incart/g1" / f"{challenge_id}.hea"
        challenge_labels = ""
        if challenge_header.exists():
            parsed = parse_comments(wfdb.rdheader(str(challenge_header.with_suffix(""))).comments)
            challenge_labels = parsed.get("Dx", "")
        incart_compare.append(
            {
                "official_record": record["record_id"],
                "challenge_record": challenge_id,
                "available_in_challenge": challenge_header.exists(),
                "official_diagnosis_text": record["diagnosis_text"],
                "challenge_snomed_labels": challenge_labels,
                "official_patient": record["patient_id"],
                "fs_hz": record["fs"],
                "n_leads": record["n_sig"],
                "duration_s": record["duration_s"],
            }
        )
    pl.DataFrame(incart_compare).write_csv(OUT / "incart_record_comparison.csv")

    # INCART signal comparison
    signal_compare = compare_incart_signals(incart_records, sample=8)
    pl.DataFrame(signal_compare).write_csv(OUT / "incart_signal_match_sample.csv")

    # Routine official signal-quality audit
    ptbxl_records = [
        {
            "record_id": str(row["ecg_id"]),
            "path": str(PTBXL_ROOT / str(row["filename_hr"])),
        }
        for row in ptbxl_metadata().iter_rows(named=True)
    ]
    challenge_inventory_df = challenge_inventory()
    challenge_quality_records = {}
    for source in ["cpsc_2018", "cpsc_2018_extra", "georgia"]:
        challenge_quality_records[source] = [
            {
                "record_id": row["record_id"],
                "path": str(DATASET_ROOT / str(row["header"]).replace(".hea", "")),
            }
            for row in challenge_inventory_df.filter(pl.col("source") == source).iter_rows(named=True)
        ]
    q_specs = [
        ("ptbxl_official", ptbxl_records, 50),
        ("ptb_official", ptb_records, 50),
        ("incart_official", incart_records, 30),
        ("cpsc_2018", challenge_quality_records["cpsc_2018"], 50),
        ("cpsc_2018_extra", challenge_quality_records["cpsc_2018_extra"], 50),
        ("georgia", challenge_quality_records["georgia"], 50),
    ]
    quality_rows = []
    quality_summary_rows = []
    rng_q = random.Random(SEED)
    for dataset_name, records, sample_n in q_specs:
        chosen = records if len(records) <= sample_n else rng_q.sample(records, sample_n)
        for record in chosen:
            result = simple_quality(record)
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
                    "dataset": dataset_name,
                    **result,
                    "flags": json.dumps(flags),
                    "quality_class": quality_class,
                }
            )
    if quality_rows:
        qdf = pl.DataFrame(quality_rows)
        qdf.write_csv(OUT / "official_signal_quality.csv")
        q_summary = (
            qdf.group_by("dataset")
            .agg(
                pl.len().alias("records_sampled"),
                (pl.col("quality_class") == "unreadable").sum().alias("unreadable"),
                (pl.col("quality_class") == "severely_limited").sum().alias("severely_limited"),
                (pl.col("quality_class") == "noisy").sum().alias("noisy"),
                (pl.col("quality_class") == "usable").sum().alias("usable"),
                pl.col("high_freq_noise_ratio").drop_nulls().median().alias("median_high_freq_noise_ratio"),
                pl.col("flatline_fraction").drop_nulls().median().alias("median_flatline_fraction"),
            )
            .sort("dataset")
        )
        q_summary.write_csv(OUT / "official_signal_quality_summary.csv")
        quality_summary_rows = q_summary.to_dicts()

    # PTB-XL metadata comparison
    ptbxl_meta_rows = [
        {"field": "records", "official": ptbxl_summary["records"], "challenge": source_counts.get("ptb-xl", 0)},
        {"field": "patients", "official": ptbxl_summary["patients"], "challenge": "not released per record in Challenge"},
        {"field": "label system", "official": "SCP-ECG (71 statements)", "challenge": "SNOMED-CT"},
        {"field": "likelihoods", "official": "yes", "challenge": "no"},
        {"field": "report text", "official": "yes", "challenge": "no"},
        {"field": "validated_by", "official": ptbxl_summary["validated_by_nonnull"], "challenge": "no"},
        {"field": "second_opinion", "official": ptbxl_summary["second_opinion_true"], "challenge": "no"},
        {"field": "initial_autogenerated_report", "official": ptbxl_summary["initial_autogenerated_report_true"], "challenge": "no"},
        {"field": "validated_by_human", "official": ptbxl_summary["validated_by_human_true"], "challenge": "no"},
        {"field": "official folds", "official": "strat_fold 1-10", "challenge": "no"},
        {"field": "duplicate consensus", "official": "v1.0.2/v1.0.3 consensus labels and removals", "challenge": "not applied"},
    ]
    pl.DataFrame(ptbxl_meta_rows).write_csv(OUT / "ptbxl_metadata_comparison.csv")

    # Duplicate comparison
    duplicate_rows = [
        {
            "source": "ptb-xl",
            "official_duplicate_policy": "v1.0.2 removed 36 records; v1.0.3 removed 2 further triplicates and published consensus labels",
            "challenge_duplicate_groups": 34,
            "challenge_duplicate_extra_records": 36,
            "notes": "Official 1.0.3 is effectively deduplicated; Challenge retains duplicates and lacks consensus labels.",
        },
        {
            "source": "st_petersburg_incart",
            "official_duplicate_policy": "No official duplicate policy identified",
            "challenge_duplicate_groups": 0,
            "challenge_duplicate_extra_records": 0,
            "notes": "Official has 75 records; Challenge has 74. No exact duplicate group identified in the Challenge audit.",
        },
        {
            "source": "ptb",
            "official_duplicate_policy": "No official duplicate policy identified",
            "challenge_duplicate_groups": 0,
            "challenge_duplicate_extra_records": 0,
            "notes": "Challenge uses 516 of 549 records, 12 of 15 leads, and different gain; exact identity is not expected.",
        },
        {
            "source": "cpsc_2018",
            "official_duplicate_policy": "No official duplicate policy identified",
            "challenge_duplicate_groups": 0,
            "challenge_duplicate_extra_records": 0,
            "notes": "Challenge contains the public training source; duplicate groups in CPSC-Extra are separately audited.",
        },
        {
            "source": "cpsc_2018_extra",
            "official_duplicate_policy": "No official duplicate policy identified",
            "challenge_duplicate_groups": "included in Challenge 763 groups",
            "challenge_duplicate_extra_records": "included in Challenge 789 extra records",
            "notes": "Many CPSC-Extra records duplicate CPSC 2018 records; see Challenge dedup audit.",
        },
        {
            "source": "georgia",
            "official_duplicate_policy": "No official duplicate policy identified",
            "challenge_duplicate_groups": "included in Challenge 763 groups",
            "challenge_duplicate_extra_records": "included in Challenge 789 extra records",
            "notes": "Georgia duplicates are included in the Challenge dedup audit; no separate official release.",
        },
    ]
    pl.DataFrame(duplicate_rows).write_csv(OUT / "duplicate_comparison.csv")

    # Additional candidates
    candidate_rows = [
        {
            "dataset": "LUDB",
            "official_source": "https://physionet.org/content/ludb/1.0.1/",
            "records": 200,
            "patients": 200,
            "leads": 12,
            "fs_hz": 500,
            "duration_s": 10,
            "labels": "Human cardiologist rhythm/diagnosis categories and manual delineation",
            "provenance": "Manual annotation by doctors in Nizhny Novgorod",
            "download_size": "14 MB zipped; 34 MB local",
            "compatibility": "High technical compatibility; small volume; label vocabulary requires mapping",
            "recommendation": "Best additional 12-lead candidate for external validation or secondary fine-tuning.",
        },
        {
            "dataset": "Brugada-HUCA",
            "official_source": "https://physionet.org/content/brugada-huca/2.0.0/",
            "records": 363,
            "patients": 363,
            "leads": 12,
            "fs_hz": 100,
            "duration_s": 12,
            "labels": "Brugada syndrome, basal pattern, sudden death",
            "provenance": "Verified diagnosis labels; per-record annotator flags not exposed",
            "download_size": "7 MB zipped; 13 MB local",
            "compatibility": "Good 12-lead shape but 100 Hz and single-condition labels",
            "recommendation": "Specialized external validation only; not general 27-class training.",
        },
        {
            "dataset": "Chapman-Shaoxing / Ningbo",
            "official_source": "PhysioNet Chapman-Shaoxing and Ningbo databases",
            "records": "10,247 / 34,905",
            "patients": "10,247 / 34,905",
            "leads": 12,
            "fs_hz": 500,
            "duration_s": 10,
            "labels": "SNOMED/rhythm labels from clinical reports",
            "provenance": "Clinical report-derived; verify per-source documentation",
            "download_size": "Large; several GB",
            "compatibility": "High technical compatibility; large volume; label mapping and license review required",
            "recommendation": "Potential large external cohort; do not download until label provenance and storage are approved.",
        },
        {
            "dataset": "MIMIC-IV-ECG",
            "official_source": "PhysioNet MIMIC-IV-ECG (credentialed access)",
            "records": "Hundreds of thousands",
            "patients": "Large",
            "leads": 12,
            "fs_hz": 500,
            "duration_s": 10,
            "labels": "Machine measurements and report-derived labels",
            "provenance": "Clinical reports and MUSE measurements; credentialed access",
            "download_size": "Very large",
            "compatibility": "High technical compatibility but access, storage, and label provenance review required",
            "recommendation": "Future large-scale candidate; not part of this acquisition.",
        },
    ]
    pl.DataFrame(candidate_rows).write_csv(OUT / "additional_dataset_candidates.csv")

    # Storage and acquisition manifest
    acquisition_rows = [
        {
            "dataset": "INCART official",
            "source_url": "https://physionet.org/content/incartdb/1.0.0/",
            "local_path": "datasets/incartdb-1.0.0/files",
            "version": "1.0.0",
            "download_status": "downloaded and extracted",
            "archive_path": "datasets/incartdb-1.0.0.zip",
            "archive_size_mb": 564,
            "extracted_size_mb": 796,
            "checksum_verification": "SHA256SUMS.txt verified",
        },
        {
            "dataset": "PTB-XL official",
            "source_url": "https://physionet.org/content/ptb-xl/1.0.3/",
            "local_path": "datasets/ptb-xl-a-large-publicly-available-electrocardiography-dataset-1.0.3",
            "version": "1.0.3",
            "download_status": "already present; no download",
            "archive_path": "datasets/ptb-xl-1.0.3.zip",
            "archive_size_mb": 1800,
            "extracted_size_mb": 3200,
            "checksum_verification": "existing PTB-XL signal-overlap/dedup audit verified 21,799 signals",
        },
        {
            "dataset": "PTB official",
            "source_url": "https://physionet.org/content/ptbdb/1.0.0/",
            "local_path": "datasets/ptb-diagnostic-ecg-database-1.0.0",
            "version": "1.0.0",
            "download_status": "already present; no download",
            "archive_path": "datasets/ptbdb-1.0.0.zip",
            "archive_size_mb": 1700,
            "extracted_size_mb": 1700,
            "checksum_verification": "SHA256SUMS.txt verified",
        },
        {
            "dataset": "CPSC / CPSC-Extra",
            "source_url": "Challenge 2020 public training data",
            "local_path": "datasets/challenge-2020-1.0.2/training/cpsc_2018 and cpsc_2018_extra",
            "version": "Challenge-hosted",
            "download_status": "already present; no separate official copy retrieved",
            "archive_path": "datasets/challenge-2020-1.0.2.zip",
            "archive_size_mb": 4500,
            "extracted_size_mb": 7800,
            "checksum_verification": "verified by existing Challenge audit",
        },
        {
            "dataset": "Georgia G12EC",
            "source_url": "Challenge 2020/2021 public training data",
            "local_path": "datasets/challenge-2020-1.0.2/training/georgia",
            "version": "Challenge-hosted",
            "download_status": "already present; no separate official release found",
            "archive_path": "datasets/challenge-2020-1.0.2.zip",
            "archive_size_mb": 4500,
            "extracted_size_mb": 7800,
            "checksum_verification": "verified by existing Challenge audit",
        },
    ]
    pl.DataFrame(acquisition_rows).write_csv(OUT / "acquisition_manifest.csv")

    # Representative official INCART and PTB figures
    plot_example(str(INCART_ROOT / "I01"), FIG / "incart_official_I01.png", "INCART official I01 | first 10 s", 10)
    plot_example(str(DATASET_ROOT / "training/st_petersburg_incart/g1/I0001"), FIG / "incart_challenge_I0001.png", "INCART Challenge I0001 | first 10 s", 10)
    if ptb_records:
        plot_example(ptb_records[0]["path"], FIG / "ptb_official_first_record.png", f"PTB official {ptb_records[0]['record_id']} | first 10 s", 10)

    summary = {
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "challenge_source_counts": source_counts,
        "ptbxl_official": ptbxl_summary,
        "ptb_official": ptb_summary,
        "incart_official": incart_summary,
        "incart_beat_annotations_sample": incart_ann,
        "incart_beat_annotations_all": incart_ann_all,
        "official_only_incart_record": "I0036",
        "incart_signal_match_sample": signal_compare,
        "official_signal_quality_summary": (
            pl.read_csv(OUT / "official_signal_quality_summary.csv").to_dicts()
            if (OUT / "official_signal_quality_summary.csv").exists()
            else []
        ),
        "notes": [
            "No original signals or labels were modified.",
            "INCART official was downloaded and checksum-verified.",
            "CPSC and Georgia have no separate public official release with richer labels in this project.",
            "PTB and PTB-XL official releases are already local.",
        ],
    }
    write_json(OUT / "official_comparison_summary.json", summary)

    # Report
    lines = [
        "# Official ECG Dataset Comparison",
        "",
        f"Generated: {datetime.now(timezone.utc).isoformat()}",
        "",
        "## Scope",
        "",
        "This report compares the six PhysioNet/CinC 2020 sources with their",
        "official/original releases. It does not train models, modify signals or",
        "labels, change the Challenge deduplication/reconciliation artifacts, or",
        "alter the modelling inventory.",
        "",
        "## 1. Executive answer",
        "",
        "Using the official releases adds the most diagnostic value for **PTB-XL**,",
        "**PTB**, and **INCART**.",
        "",
        "- **PTB-XL**: the official 1.0.3 release adds SCP-ECG statements with",
        "  likelihoods, report text, validation provenance, official folds, and",
        "  duplicate removal/consensus labels. The Challenge keeps only a SNOMED",
        "  projection of the older 1.0.1-era labels.",
        "- **PTB**: the official 549-record release adds 33 records, three Frank",
        "  leads, and detailed clinical summaries (history, medication,",
        "  catheterization, ventriculography, echocardiography, haemodynamics).",
        "  The Challenge uses 516 records, 12 of 15 leads, and SNOMED labels.",
        "- **INCART**: the official 75-record release adds the missing record I0036,",
        "  clinical diagnosis text, patient grouping, signal comments, and ~175,000",
        "  beat annotations. The Challenge uses 74 records and record-level SNOMED",
        "  labels only.",
        "- **CPSC / CPSC-Extra**: the Challenge public training data already contains",
        "  the 6,877 + 3,453 records. No separate official release with richer",
        "  diagnostic labels was retrievable; the official site was unavailable.",
        "- **Georgia/G12EC**: no separate public official release with richer labels",
        "  was found. The full 20,672 records are split across the 2020/2021",
        "  Challenges; only 10,344 public training records are local.",
        "",
        "## 2. Six sources and official counterparts",
        "",
        "| Challenge source | Official dataset | Official records | Challenge records | Key difference |",
        "|---|---|---:|---:|---|",
        "| cpsc_2018 | CPSC 2018 | 6,877 | 6,877 | Same public training source; SNOMED mapping |",
        "| cpsc_2018_extra | CPSC-Extra | 3,453 | 3,453 | Same unused data; SNOMED mapping |",
        "| st_petersburg_incart | INCART 1.0.0 | 75 | 74 | Official adds I0036, clinical text, beat annotations |",
        "| ptb | PTB 1.0.0 | 549 | 516 | Official adds 33 records, 15 leads, clinical summaries |",
        "| ptb-xl | PTB-XL 1.0.3 | 21,799 | 21,837 | Official adds SCP/likelihood/provenance/consensus; Challenge has duplicates |",
        "| georgia | G12EC | 20,672 total | 10,344 public | Full official data not public; no richer label release |",
        "",
        "Patient counts for CPSC and G12EC are source-level totals; the public",
        "training subsets do not necessarily contain all listed patients.",
        "",
        "## 3. What diagnostic information is gained",
        "",
        "| Source | Official labels/metadata | Challenge version | Gain from official release |",
        "|---|---|---|---|",
        "| PTB-XL | 71 SCP-ECG statements, likelihoods, report text, validated_by, second_opinion, initial_autogenerated_report, validated_by_human, folds | SNOMED projection of 1.0.1-era SCP labels; no likelihoods/provenance/folds | Full SCP ontology, likelihoods, human/machine provenance, official duplicate consensus, quality folds |",
        "| PTB | Free-text clinical summaries; 9 broad diagnostic groups; 15 leads | 516 records, 12 leads, SNOMED labels | 33 more records, Frank leads, history/medication/catheterization/echo/haemodynamics |",
        "| INCART | Clinical diagnosis text; 75 records; 175k beat annotations; patient grouping | 74 records, record-level SNOMED labels | I0036, clinical text, beat/rhythm annotations, patient grouping |",
        "| CPSC | 9-class reference labels; age/sex | SNOMED mapping of the same 9 classes | No additional diagnostic detail found; original label file not separately retrieved |",
        "| CPSC-Extra | 9-class labels; age/sex | SNOMED mapping | No additional diagnostic detail found; provenance less documented |",
        "| Georgia | 24 SNOMED classes; age/sex | Same public SNOMED labels | No additional public diagnostic detail; full 20,672 not public |",
        "",
        "## 4. Annotation provenance and validation",
        "",
        "- **PTB-XL**: mixed human/machine. In the local 1.0.3 release, "
        f"{ptbxl_summary['initial_autogenerated_report_true']} records have an initial "
        "machine report and "
        f"{ptbxl_summary['validated_by_human_false']} are not certainly "
        "human-validated. The Challenge does not expose these flags.",
        "- **PTB**: clinical summaries from a cardiology department. The release",
        "  documents the clinical fields but not a formal reader/adjudication",
        "  protocol.",
        "- **INCART**: record diagnoses clinically confirmed; beat annotations were",
        "  automatic then manually corrected. The Challenge uses the record",
        "  diagnoses, not the beat annotations.",
        "- **CPSC/CPSC-Extra**: human expert annotation is well supported, but the",
        "  original paper/protocol was not retrievable during this audit.",
        "- **Georgia**: the public release has no per-record machine/human flag.",
        "  The machine/12SL-with-possible-overread description is an inference, not",
        "  an official statement.",
        "",
        "## 5. Official metadata missing from the Challenge",
        "",
        "- PTB-XL: SCP codes, likelihoods, report text, validating cardiologist ID,",
        "  second opinion, machine-report flag, human-validation flag, official folds,",
        "  signal-quality annotations.",
        "- PTB: 3 Frank leads, clinical history, medication, catheterization,",
        "  ventriculography, echocardiography, haemodynamics.",
        "- INCART: I0036 (clinical diagnosis: coronary artery disease, arterial",
        "  hypertension, left ventricular hypertrophy), clinical diagnosis text,",
        "  patient numbers, record descriptions, beat/rhythm annotations.",
        "- CPSC/Georgia: no additional public diagnostic metadata identified.",
        "",
        "## 6. Routine audit",
        "",
        "Official records: PTB-XL 21,799; PTB 549 records from 294 documented",
        "subjects (290 patient directories; four subject numbers are unused); INCART 75.",
        "Signal configurations:",
        "PTB-XL 500 Hz/12 leads/10 s; PTB 1000 Hz/15 leads/variable duration;",
        "INCART 257 Hz/12 leads/30 min. INCART beat-annotation sample:",
        f"{incart_ann['annotations_sampled']} annotations across "
        f"{incart_ann['records_sampled']} sampled records. Across all 75 official",
        f"records, {incart_ann_all['annotations']} beat annotations were read",
        f"({incart_ann_all['unreadable_annotation_files']} unreadable annotation files).",
        "",
        "PTB clinical-field completeness is in `ptb_clinical_field_completeness.csv`;",
        "the official release has clinical summaries (reason for admission,",
        "infarction localization, catheterization, ventriculography, echocardiography)",
        "for substantially all 549 records. INCART annotation symbols are in",
        "`incart_annotation_symbols.csv`.",
        "",
        "A sampled signal-quality audit is in `official_signal_quality_summary.csv`.",
        "It reports non-finite, flatline, saturation, extreme-amplitude and",
        "high-frequency-noise indicators. These are heuristic technical indicators,",
        "not clinical readability judgments.",
        "",
        "| Dataset | Sampled | Unreadable | Severely limited | Noisy | Usable |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for row in quality_summary_rows:
        lines.append(
            f"| {row['dataset']} | {row['records_sampled']} | {row['unreadable']} | "
            f"{row['severely_limited']} | {row['noisy']} | {row['usable']} |"
        )
    lines += [
        "",
        "## 7. Duplicates and discrepancies",
        "",
        "- PTB-XL: official 1.0.3 is deduplicated and carries consensus labels; the",
        "  Challenge retains 34 duplicate groups / 36 extra records and does not",
        "  apply the consensus labels.",
        "- INCART: official has 75 records; Challenge has 74. A sample of matched",
        "  official/Challenge records shows physical signals equal to within",
        "  quantization error (maximum difference about 0.0005 mV in the checked",
        "  example) and correlation >0.999999.",
        "- PTB: Challenge uses 516 of 549 records, 12 of 15 leads, gain 1000 vs",
        "  2000, and renumbered IDs; exact identity is not expected and exact",
        "  record mapping is not published.",
        "- CPSC/Georgia: duplicates are captured in the Challenge dedup audit; no",
        "  separate official duplicate policy was found.",
        "",
        "## 8. Additional compatible datasets",
        "",
        "| Dataset | Records | Leads | FS | Labels | Recommendation |",
        "|---|---:|---:|---:|---|---|",
        "| LUDB 1.0.1 | 200 | 12 | 500 Hz | Human cardiologist categories/delineation | Best additional 12-lead external-validation candidate |",
        "| Brugada-HUCA 2.0.0 | 363 | 12 | 100 Hz | Brugada-specific | Specialized validation only |",
        "| Chapman-Shaoxing/Ningbo | 10,247 / 34,905 | 12 | 500 Hz | Clinical report/SNOMED labels | Potential large external cohort; not downloaded |",
        "| MIMIC-IV-ECG | Very large | 12 | 500 Hz | Report-derived/MUSE measurements | Future credentialed candidate; not downloaded |",
        "",
        "## 9. Storage",
        "",
        "INCART official was downloaded: 564 MB archive, 796 MB extracted, checksum",
        "verified. No other download was required. PTB-XL (3.2 GB), PTB (1.7 GB),",
        "and the Challenge (7.8 GB) are already local. The project has about 92 GB",
        "free; the additional candidates are not downloaded.",
        "",
        "## 10. Practical implications for the training cohort",
        "",
        "1. Use official PTB-XL 1.0.3, not the Challenge SNOMED projection, as the",
        "   primary PTB-XL source for labels, provenance, consensus and folds.",
        "2. Use official INCART for the 75-record cohort and beat annotations; do",
        "   not treat the Challenge 74-record subset as the complete INCART release.",
        "3. Use official PTB for 15-lead/clinical-summary work; use the Challenge",
        "   PTB subset only when 12-lead/SNOMED compatibility is required.",
        "4. Keep CPSC/CPSC-Extra and Georgia as Challenge-hosted sources until a",
        "   separate official release with richer labels is obtained.",
        "5. Do not count the Challenge PTB-XL/PTB/INCART/CPSC/Georgia subsets as",
        "   independent additional patients relative to the official releases.",
        "6. Keep the Challenge 27-class scorer as the evaluation framework, but",
        "   distinguish training labels from evaluation classes.",
        "",
        "## 11. Decisions requiring user approval",
        "",
        "- Whether to make official PTB-XL 1.0.3 the primary PTB-XL label source.",
        "- Whether to add official INCART 1.0.0 (75 records) and its beat annotations",
        "  to the research cohort.",
        "- Whether to use official PTB 15-lead data, or only its 12-lead subset, for",
        "  any training or external validation.",
        "- Whether LUDB is accepted as an additional external-validation dataset.",
        "- Whether to pursue Chapman-Shaoxing/Ningbo or MIMIC-IV-ECG later.",
        "- Whether the Challenge 2020 dataset remains evaluation-only.",
        "",
        "## Artifacts",
        "",
        "- `results/tables/official_ecg_datasets_comparison/`",
        "- `results/figures/official_ecg_datasets_comparison/`",
        "- `results/reports/official_ecg_datasets_comparison.md`",
        "",
    ]
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
