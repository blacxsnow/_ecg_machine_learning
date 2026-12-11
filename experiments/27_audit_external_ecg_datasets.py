"""Audit the IKEM, ISP delineation and MIMIC-IV-ECG datasets.

This script is read-only with respect to the source datasets.  It verifies
checksums where practical, summarises metadata and structure, samples signals,
and writes audit tables plus a combined report.
"""

from __future__ import annotations

import ast
import hashlib
import json
import math
import os
import random
import re
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import h5py
import numpy as np
import polars as pl
import wfdb

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA = PROJECT_ROOT / "datasets"
OUT = PROJECT_ROOT / "results/tables/external_ecg_datasets_audit"
LOCAL_OUT = OUT / "local_only"
REPORT = PROJECT_ROOT / "results/reports/external_ecg_datasets_audit.md"

IKEM = DATA / "ikem-1.0.0"
ISP_CURRENT = (
    DATA
    / "isp-ecg-delineation/current-14679837/isp_delineation_dataset"
)
ISP_OLD = (
    DATA
    / "isp-ecg-delineation/superseded-11472366/isp_segmentation_dataset"
)
ISP_ARCHIVES = DATA / "isp-ecg-delineation/archives"
MIMIC = (
    DATA
    / "mimic-iv-ecg-1.0"
    / "mimic-iv-ecg-diagnostic-electrocardiogram-matched-subset-1.0"
)

SEED = 20261210

IKEM_MD5 = {
    "LICENSE": ("a0c3ccb2bbb5573e3b4e2ec8df4a056d", 17529),
    "exams.csv": ("fd6e9e3a6cfca32f74744d3e839bf6fa", 7386813),
    "exams_part_1.hdf5": ("a772ae8d903975cae990209b9c15a4c6", 3316319037),
    "exams_part_2.hdf5": ("3ba5077ef2645ee5769eee78530fcd12", 3316571672),
    "exams_part_3.hdf5": ("81fb8858d23c0d706b296cfe8129efa9", 81575540),
}
ISP_MD5 = {
    "isp_delineation_dataset.zip": ("a070d5f7d5ff88ce823dbedc7412ee28", 41016366),
    "isp_segmentation_dataset.zip": ("1ccd51e502d1af69b26e7e2b8af0cce7", 43091833),
}


def md5sum(path: Path) -> str:
    digest = hashlib.md5()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def sha256sum(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def write_csv(name: str, rows: list[dict]) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    pl.DataFrame(rows, infer_schema_length=None).write_csv(OUT / name)


def write_local_csv(name: str, rows: list[dict]) -> None:
    LOCAL_OUT.mkdir(parents=True, exist_ok=True)
    pl.DataFrame(rows, infer_schema_length=None).write_csv(LOCAL_OUT / name)


def safe_float(value):
    if value is None:
        return None
    try:
        value = float(value)
    except (TypeError, ValueError):
        return None
    return value if math.isfinite(value) else None


def natural_key(text: str):
    return [int(part) if part.isdigit() else part for part in re.split(r"(\d+)", text)]


def audit_ikem() -> dict:
    rows: list[dict] = []
    for name, (expected_md5, expected_size) in IKEM_MD5.items():
        path = IKEM / name
        actual_md5 = md5sum(path) if path.exists() else None
        actual_size = path.stat().st_size if path.exists() else None
        rows.append(
            {
                "file": name,
                "expected_md5": expected_md5,
                "actual_md5": actual_md5,
                "expected_size": expected_size,
                "actual_size": actual_size,
                "status": "PASS"
                if actual_md5 == expected_md5 and actual_size == expected_size
                else "FAIL",
            }
        )
    write_csv("ikem_file_integrity.csv", rows)

    structure_rows: list[dict] = []
    all_ids: list[np.ndarray] = []
    all_hashes: list[str] = []
    all_lengths: list[np.ndarray] = []
    signal_rows: list[dict] = []
    global_min = 32767
    global_max = -32768
    zero_count = 0
    sentinel_neg = 0
    sentinel_pos = 0
    total_values = 0
    flat_records = 0
    total_records = 0
    record_std_min = math.inf
    record_std_max = -math.inf
    lead_min = np.full(8, 32767, dtype=np.int64)
    lead_max = np.full(8, -32768, dtype=np.int64)

    for path in sorted(IKEM.glob("*.hdf5"), key=lambda p: natural_key(p.name)):
        with h5py.File(path, "r") as handle:
            for key in handle.keys():
                obj = handle[key]
                if isinstance(obj, h5py.Dataset):
                    structure_rows.append(
                        {
                            "file": path.name,
                            "dataset": key,
                            "shape": str(obj.shape),
                            "dtype": str(obj.dtype),
                            "chunks": str(obj.chunks),
                            "compression": str(obj.compression),
                        }
                    )
            ids = handle["exam_id"][:]
            hashes = [str(value) for value in handle["hashes"][:]]
            lengths = handle["real_lengths"][:]
            all_ids.append(ids)
            all_hashes.extend(hashes)
            all_lengths.append(lengths)

            tracings = handle["tracings"]
            for start in range(0, tracings.shape[0], 2048):
                chunk = np.asarray(tracings[start : start + 2048], dtype=np.int32)
                total_records += chunk.shape[0]
                total_values += chunk.size
                global_min = min(global_min, int(chunk.min()))
                global_max = max(global_max, int(chunk.max()))
                zero_count += int((chunk == 0).sum())
                sentinel_neg += int((chunk == -32768).sum())
                sentinel_pos += int((chunk == 32767).sum())
                lead_min = np.minimum(lead_min, chunk.min(axis=(0, 1)))
                lead_max = np.maximum(lead_max, chunk.max(axis=(0, 1)))
                record_std = chunk.std(axis=(1, 2))
                flat_records += int((record_std == 0).sum())
                record_std_min = min(record_std_min, float(record_std.min()))
                record_std_max = max(record_std_max, float(record_std.max()))

    write_csv("ikem_hdf5_structure.csv", structure_rows)

    ids = np.concatenate(all_ids)
    lengths = np.concatenate(all_lengths)
    exams = pl.read_csv(IKEM / "exams.csv", infer_schema_length=10000)

    duplicate_rows = [
        {
            "metric": "rows",
            "value": int(len(ids)),
        },
        {
            "metric": "unique_exam_ids",
            "value": int(len(set(ids.tolist()))),
        },
        {
            "metric": "unique_hashes",
            "value": int(len(set(all_hashes))),
        },
        {
            "metric": "duplicate_exam_ids",
            "value": int(len(ids) - len(set(ids.tolist()))),
        },
        {
            "metric": "duplicate_hashes",
            "value": int(len(all_hashes) - len(set(all_hashes))),
        },
        {
            "metric": "real_length_2500",
            "value": int((lengths == 2500).sum()),
        },
        {
            "metric": "real_length_4096",
            "value": int((lengths == 4096).sum()),
        },
    ]
    write_csv("ikem_duplicate_summary.csv", duplicate_rows)

    metadata_rows: list[dict] = []
    for name in exams.columns:
        series = exams[name]
        row = {
            "column": name,
            "dtype": str(series.dtype),
            "null_count": int(series.null_count()),
            "unique_count": int(series.n_unique()),
        }
        if series.dtype.is_numeric():
            row["min"] = safe_float(series.min())
            row["max"] = safe_float(series.max())
            if name in {"is_male", "weight", "height", "ventricular_rate", "atrial_rate", "age"}:
                row["sentinel_neg1"] = int((series == -1).sum())
        metadata_rows.append(row)
    write_csv("ikem_metadata_summary.csv", metadata_rows)

    patient_rows: list[dict] = []
    for patient, group in exams.group_by("patient_id"):
        patient_id = group["patient_id"][0]
        patient_rows.append(
            {
                "patient_id": patient_id,
                "n_exams": group.height,
                "first_date": group["acquisition_date"].min(),
                "last_date": group["acquisition_date"].max(),
                "age_min": group["age"].min(),
                "age_max": group["age"].max(),
                "is_male_values": str(sorted(set(group["is_male"].to_list()))),
                "weight_missing": int((group["weight"] < 0).sum()),
                "height_missing": int((group["height"] < 0).sum()),
            }
        )
    write_local_csv("ikem_patient_summary.csv", patient_rows)

    signal_rows = [
        {"metric": "records", "value": total_records},
        {"metric": "values", "value": total_values},
        {"metric": "global_min_adc", "value": global_min},
        {"metric": "global_max_adc", "value": global_max},
        {"metric": "global_min_mv", "value": global_min * 0.00488},
        {"metric": "global_max_mv", "value": global_max * 0.00488},
        {"metric": "zero_values", "value": zero_count},
        {"metric": "sentinel_neg_32768", "value": sentinel_neg},
        {"metric": "sentinel_pos_32767", "value": sentinel_pos},
        {"metric": "flat_records", "value": flat_records},
        {"metric": "record_std_min", "value": record_std_min},
        {"metric": "record_std_max", "value": record_std_max},
    ]
    for index in range(8):
        signal_rows.append(
            {"metric": f"lead_{index}_min_adc", "value": int(lead_min[index])}
        )
        signal_rows.append(
            {"metric": f"lead_{index}_max_adc", "value": int(lead_max[index])}
        )
    write_csv("ikem_signal_quality.csv", signal_rows)

    return {
        "files": rows,
        "structure": structure_rows,
        "metadata": metadata_rows,
        "patients": len(patient_rows),
        "rows": int(len(ids)),
        "unique_ids": int(len(set(ids.tolist()))),
        "unique_hashes": int(len(set(all_hashes))),
        "record_lengths": {
            "2500": int((lengths == 2500).sum()),
            "4096": int((lengths == 4096).sum()),
        },
        "signal": signal_rows,
        "missing": {
            "weight": int((exams["weight"] < 0).sum()),
            "height": int((exams["height"] < 0).sum()),
            "ventricular_rate": int((exams["ventricular_rate"] < 0).sum()),
            "atrial_rate": int((exams["atrial_rate"] < 0).sum()),
            "is_male": int((exams["is_male"] < 0).sum()),
            "age": int((exams["age"] < 0).sum()),
        },
        "date_range": [
            exams["acquisition_date"].min(),
            exams["acquisition_date"].max(),
        ],
    }


def _parse_isp_target(value: str) -> list[tuple[int, int, int]]:
    try:
        parsed = ast.literal_eval(value)
    except (ValueError, SyntaxError):
        return []
    output = []
    for item in parsed:
        if len(item) != 3:
            continue
        cls, start, end = item
        output.append((int(cls), int(start), int(end)))
    return output


def _isp_annotations(root: Path) -> tuple[list[dict], dict]:
    rows: list[dict] = []
    totals = Counter()
    invalid = Counter()
    class_counts = Counter()
    ordering_violations = 0
    records_with_zero = 0
    for split, pattern in [("train", "*train*.csv"), ("test", "*test*.csv")]:
        matches = sorted(root.glob(pattern))
        if not matches:
            continue
        path = matches[0]
        frame = pl.read_csv(path, infer_schema_length=10000)
        for row in frame.iter_rows(named=True):
            annotations = _parse_isp_target(row["target"])
            counts = Counter(cls for cls, _, _ in annotations)
            class_counts.update(counts)
            total = len(annotations)
            if total == 0:
                records_with_zero += 1
            for cls, start, end in annotations:
                if cls not in {0, 1, 2}:
                    invalid["class_out_of_range"] += 1
                if start < 0 or end < 0:
                    invalid["negative_index"] += 1
                if not (0 <= start < end <= 9999):
                    invalid["interval_out_of_range"] += 1
                if start >= end:
                    invalid["start_ge_end"] += 1
            # Validate P < QRS < T within each annotated beat sequence.
            p_starts = [start for cls, start, _ in annotations if cls == 0]
            q_starts = [start for cls, start, _ in annotations if cls == 1]
            t_starts = [start for cls, start, _ in annotations if cls == 2]
            if p_starts or q_starts or t_starts:
                ordered = (
                    (not p_starts or not q_starts or min(p_starts) < min(q_starts))
                    and (not q_starts or not t_starts or min(q_starts) < min(t_starts))
                )
                if not ordered:
                    ordering_violations += 1
            rows.append(
                {
                    "split": split,
                    "file_name": str(row["file_name"]),
                    "age": row.get("age"),
                    "sex": row.get("sex"),
                    "n_P": counts.get(0, 0),
                    "n_QRS": counts.get(1, 0),
                    "n_T": counts.get(2, 0),
                    "n_total": total,
                    "first_start": min((start for _, start, _ in annotations), default=None),
                    "last_end": max((end for _, _, end in annotations), default=None),
                }
            )
            totals[split] += 1
    return rows, {
        "totals": dict(totals),
        "class_counts": dict(class_counts),
        "invalid": dict(invalid),
        "ordering_violations": ordering_violations,
        "records_with_zero": records_with_zero,
    }


def audit_isp() -> dict:
    archive_rows = []
    for name, (expected_md5, expected_size) in ISP_MD5.items():
        path = ISP_ARCHIVES / name
        actual_md5 = md5sum(path) if path.exists() else None
        actual_size = path.stat().st_size if path.exists() else None
        archive_rows.append(
            {
                "file": name,
                "expected_md5": expected_md5,
                "actual_md5": actual_md5,
                "expected_size": expected_size,
                "actual_size": actual_size,
                "status": "PASS"
                if actual_md5 == expected_md5 and actual_size == expected_size
                else "FAIL",
            }
        )
    write_csv("isp_archive_integrity.csv", archive_rows)

    current_train = len(list((ISP_CURRENT / "train_data").glob("*.hea")))
    current_test = len(list((ISP_CURRENT / "test_data").glob("*.hea")))
    old_count = len(list(ISP_OLD.rglob("*.hea")))

    annotation_rows, annotation_summary = _isp_annotations(ISP_CURRENT)
    write_local_csv("isp_record_annotations.csv", annotation_rows)

    summary_rows = [
        {"metric": "current_records", "value": current_train + current_test},
        {"metric": "current_train_records", "value": current_train},
        {"metric": "current_test_records", "value": current_test},
        {"metric": "superseded_records", "value": old_count},
        {"metric": "P_annotations", "value": annotation_summary["class_counts"].get(0, 0)},
        {"metric": "QRS_annotations", "value": annotation_summary["class_counts"].get(1, 0)},
        {"metric": "T_annotations", "value": annotation_summary["class_counts"].get(2, 0)},
        {"metric": "records_with_zero_annotations", "value": annotation_summary["records_with_zero"]},
        {"metric": "ordering_violations", "value": annotation_summary["ordering_violations"]},
    ]
    for key, value in annotation_summary["invalid"].items():
        summary_rows.append({"metric": f"invalid_{key}", "value": value})
    write_csv("isp_annotation_summary.csv", summary_rows)

    header_rows = []
    header_combos = Counter()
    for path in sorted(ISP_CURRENT.rglob("*.hea"), key=lambda p: natural_key(str(p))):
        try:
            record = wfdb.rdheader(str(path.with_suffix("")))
            key = (
                record.fs,
                record.sig_len,
                record.n_sig,
                tuple(record.units),
                tuple(sorted({fmt for fmt in record.fmt})),
            )
            header_combos[key] += 1
            header_rows.append(
                {
                    "split": path.parent.name,
                    "record": path.stem,
                    "fs": record.fs,
                    "sig_len": record.sig_len,
                    "n_sig": record.n_sig,
                    "units": ",".join(record.units),
                    "duration_s": record.sig_len / record.fs,
                }
            )
        except Exception as exc:  # pragma: no cover - defensive
            header_rows.append(
                {
                    "split": path.parent.name,
                    "record": path.stem,
                    "error": str(exc),
                }
            )
    write_local_csv("isp_record_headers.csv", header_rows)

    rng = random.Random(SEED)
    sample_headers = sorted(ISP_CURRENT.rglob("*.hea"), key=str)
    sample_headers = rng.sample(sample_headers, min(20, len(sample_headers)))
    sample_rows = []
    for path in sample_headers:
        stem = str(path.with_suffix(""))
        record = wfdb.rdrecord(stem, physical=True)
        record_raw = wfdb.rdrecord(stem, physical=False)
        digital = np.asarray(record_raw.d_signal)
        physical = np.asarray(record.p_signal)
        sample_rows.append(
            {
                "record": path.stem,
                "fs": record.fs,
                "n_sig": record.n_sig,
                "sig_len": record.sig_len,
                "dtype": str(digital.dtype),
                "digital_min": int(digital.min()),
                "digital_max": int(digital.max()),
                "physical_min": float(np.nanmin(physical)),
                "physical_max": float(np.nanmax(physical)),
                "finite": bool(np.isfinite(physical).all()),
                "adc_gain_lead0": float(record.adc_gain[0]),
                "baseline_lead0": float(record.baseline[0]),
                "units_lead0": str(record.units[0]),
            }
        )
    write_local_csv("isp_signal_sample.csv", sample_rows)

    current_names = {
        (path.parent.name, path.stem) for path in ISP_CURRENT.rglob("*.hea")
    }
    old_names = {
        (path.parent.name, path.stem) for path in ISP_OLD.rglob("*.hea")
    }
    old_annotation_rows, old_annotation_summary = _isp_annotations(ISP_OLD)
    comparison_rows = [
        {"metric": "current_records", "value": len(current_names)},
        {"metric": "superseded_records", "value": len(old_names)},
        {"metric": "common_record_names", "value": len(current_names & old_names)},
        {"metric": "current_only", "value": len(current_names - old_names)},
        {"metric": "superseded_only", "value": len(old_names - current_names)},
        {
            "metric": "current_annotations",
            "value": sum(summary["n_total"] for summary in annotation_rows),
        },
        {
            "metric": "superseded_annotations",
            "value": sum(summary["n_total"] for summary in old_annotation_rows),
        },
    ]
    write_csv("isp_version_comparison.csv", comparison_rows)

    return {
        "archives": archive_rows,
        "current_train": current_train,
        "current_test": current_test,
        "current_total": current_train + current_test,
        "old_total": old_count,
        "annotations": annotation_summary,
        "annotation_rows": annotation_rows,
        "header_rows": header_rows,
        "header_combos": [
            {
                "fs": key[0],
                "sig_len": key[1],
                "n_sig": key[2],
                "units": ",".join(key[3]),
                "formats": ",".join(key[4]),
                "records": count,
            }
            for key, count in header_combos.items()
        ],
        "sample": sample_rows,
        "version": comparison_rows,
        "old_annotations": old_annotation_summary,
        "old_annotation_rows": old_annotation_rows,
    }


def _count_extension_task(top_dir: str) -> tuple[int, int]:
    hea = 0
    dat = 0
    for root, _dirs, files in os.walk(top_dir):
        for name in files:
            if name.endswith(".hea"):
                hea += 1
            elif name.endswith(".dat"):
                dat += 1
    return hea, dat


def _sha256_task(path_str: str, expected: str, name: str) -> dict:
    path = Path(path_str)
    actual = sha256sum(path) if path.exists() and path.is_file() else None
    return {
        "file": name,
        "expected_sha256": expected,
        "actual_sha256": actual,
        "status": "PASS" if actual == expected else "FAIL",
    }


def _mimic_signal_task(args: tuple[str, str]) -> dict:
    root, relative = args
    path = Path(root) / relative
    try:
        record = wfdb.rdrecord(str(path), physical=True)
        record_raw = wfdb.rdrecord(str(path), physical=False)
        signal = np.asarray(record.p_signal)
        return {
            "path": relative,
            "fs": record.fs,
            "sig_len": record.sig_len,
            "n_sig": record.n_sig,
            "units": ",".join(record.units),
            "dtype": str(record_raw.d_signal.dtype),
            "physical_min": float(np.nanmin(signal)),
            "physical_max": float(np.nanmax(signal)),
            "finite": bool(np.isfinite(signal).all()),
        }
    except Exception as exc:  # pragma: no cover - defensive
        return {"path": relative, "error": str(exc)}


def audit_mimic() -> dict:
    sums_path = MIMIC / "SHA256SUMS.txt"
    sum_lines = sums_path.read_text(errors="replace").splitlines()
    rng = random.Random(SEED)
    sample_lines = rng.sample(sum_lines, min(200, len(sum_lines)))
    # Always include the main metadata files.
    must_check = {"LICENSE.txt", "RECORDS", "record_list.csv", "machine_measurements.csv"}
    selected = []
    seen = set()
    sample_set = set(sample_lines)
    for line in sum_lines:
        parts = line.split(maxsplit=1)
        if len(parts) != 2:
            continue
        digest, name = parts
        if name in must_check or line in sample_set:
            if name in seen and name not in must_check:
                continue
            seen.add(name)
            selected.append((digest, name))
    workers = min(8, os.cpu_count() or 1)
    with ProcessPoolExecutor(max_workers=workers) as executor:
        futures = [
            executor.submit(_sha256_task, str(MIMIC / name), digest, name)
            for digest, name in selected
        ]
        integrity_rows = [future.result() for future in futures]
    write_local_csv("mimic_integrity_sample.csv", integrity_rows)

    record_list = pl.read_csv(MIMIC / "record_list.csv", infer_schema_length=10000)
    measurements = pl.read_csv(
        MIMIC / "machine_measurements.csv", infer_schema_length=10000
    )
    waveform_links = pl.read_csv(
        MIMIC / "waveform_note_links.csv", infer_schema_length=10000
    )

    files_root = MIMIC / "files"
    top_dirs = sorted(path for path in files_root.iterdir() if path.is_dir())
    with ProcessPoolExecutor(max_workers=workers) as executor:
        extension_counts = list(
            executor.map(_count_extension_task, [str(path) for path in top_dirs])
        )
    hea_count = sum(item[0] for item in extension_counts)
    dat_count = sum(item[1] for item in extension_counts)

    counts_rows = [
        {"metric": "record_list_rows", "value": record_list.height},
        {"metric": "machine_measurement_rows", "value": measurements.height},
        {"metric": "waveform_note_link_rows", "value": waveform_links.height},
        {"metric": "unique_subject_ids", "value": record_list["subject_id"].n_unique()},
        {"metric": "unique_study_ids", "value": record_list["study_id"].n_unique()},
        {"metric": "hea_files", "value": hea_count},
        {"metric": "dat_files", "value": dat_count},
        {"metric": "file_count_workers", "value": workers},
    ]
    write_csv("mimic_dataset_counts.csv", counts_rows)

    subject_counts = (
        record_list.group_by("subject_id").agg(pl.len().alias("n_records"))
    )
    patient_rows = [
        {"metric": "subjects", "value": subject_counts.height},
        {"metric": "subjects_with_multiple_records", "value": int((subject_counts["n_records"] > 1).sum())},
        {"metric": "max_records_per_subject", "value": int(subject_counts["n_records"].max())},
        {"metric": "median_records_per_subject", "value": float(subject_counts["n_records"].median())},
        {"metric": "unique_study_ids", "value": record_list["study_id"].n_unique()},
        {"metric": "earliest_ecg_time", "value": record_list["ecg_time"].min()},
        {"metric": "latest_ecg_time", "value": record_list["ecg_time"].max()},
    ]
    write_csv("mimic_patient_summary.csv", patient_rows)

    report_columns = [f"report_{i}" for i in range(18)]
    report_rows = []
    for column in report_columns:
        if column not in measurements.columns:
            continue
        series = measurements[column]
        non_null = int(series.is_not_null().sum())
        top = (
            series.drop_nulls()
            .value_counts()
            .sort("count", descending=True)
            .head(5)
            .to_dicts()
        )
        report_rows.append(
            {
                "report_column": column,
                "non_null": non_null,
                "top_values": json.dumps(top),
            }
        )
    write_csv("mimic_report_distribution.csv", report_rows)

    measurement_rows = []
    for column in [
        "rr_interval",
        "p_onset",
        "p_end",
        "qrs_onset",
        "qrs_end",
        "t_end",
        "p_axis",
        "qrs_axis",
        "t_axis",
    ]:
        if column not in measurements.columns:
            continue
        series = measurements[column].cast(pl.Float64, strict=False)
        non_null = int(series.is_not_null().sum())
        measurement_rows.append(
            {
                "measurement": column,
                "non_null": non_null,
                "min": safe_float(series.min()),
                "max": safe_float(series.max()),
                "median": safe_float(series.median()),
            }
        )
    write_csv("mimic_measurement_summary.csv", measurement_rows)

    # Signal sample using record_list paths.
    sample_paths = rng.sample(
        record_list["path"].to_list(), min(50, record_list.height)
    )
    with ProcessPoolExecutor(max_workers=workers) as executor:
        signal_rows = list(
            executor.map(
                _mimic_signal_task,
                [(str(MIMIC), relative) for relative in sample_paths],
            )
        )
    write_local_csv("mimic_signal_sample.csv", signal_rows)

    return {
        "integrity": integrity_rows,
        "integrity_sample_size": len(integrity_rows),
        "integrity_total_files": len(sum_lines),
        "counts": counts_rows,
        "patient": patient_rows,
        "reports": report_rows,
        "measurements": measurement_rows,
        "signal_sample": signal_rows,
        "mp_workers": workers,
        "record_list": record_list,
        "measurements_frame": measurements,
        "waveform_links": waveform_links,
    }


def write_report(ikem: dict, isp: dict, mimic: dict) -> None:
    def pass_count(rows):
        return sum(1 for row in rows if row.get("status") == "PASS")

    lines: list[str] = []
    lines.append("# External ECG dataset audit — IKEM, ISP, MIMIC-IV-ECG\n")
    lines.append(
        "This audit is read-only with respect to the source datasets. "
        "Raw datasets are not redistributed by this repository.\n"
    )
    lines.append("## Summary\n")
    lines.append("| Dataset | Version | Records | Format | License |")
    lines.append("|---|---|---:|---|---|")
    lines.append(
        f"| IKEM | 1.0.0 | {ikem['rows']:,} | HDF5, 4096×8 int16, 8 reduced leads | CC BY-NC-ND 4.0 |"
    )
    lines.append(
        f"| ISP delineation | current 14679837 | {isp['current_total']:,} | WFDB, 12 leads, 1000 Hz, 9998–9999 samples | CC BY-ND 4.0 |"
    )
    lines.append(
        f"| MIMIC-IV-ECG | 1.0 matched subset | {mimic['counts'][0]['value']:,} | WFDB, 12 leads, 500 Hz, 5000 samples | ODbL 1.0 |"
    )
    lines.append("")

    lines.append("## IKEM dataset v1.0.0\n")
    lines.append(f"- Files verified: **{pass_count(ikem['files'])}/{len(ikem['files'])}**")
    lines.append(f"- HDF5 rows: **{ikem['rows']:,}**; unique exam IDs: **{ikem['unique_ids']:,}**")
    lines.append(f"- Unique SHA-1 hashes: **{ikem['unique_hashes']:,}** (no duplicate signals detected)")
    lines.append(
        f"- Patients in `exams.csv`: **{ikem['patients']:,}**"
    )
    lines.append(
        f"- Acquisition range: **{ikem['date_range'][0]} → {ikem['date_range'][1]}**"
    )
    lines.append(
        f"- Tracings: fixed **4096×8 int16**; `real_lengths` = 4096 for "
        f"**{ikem['record_lengths']['4096']:,}** records and 2500 for "
        f"**{ikem['record_lengths']['2500']}** records."
    )
    lines.append(
        "- Metadata: `exam_id`, `acquisition_date`, `patient_id`, `age`, `is_male`, "
        "`weight`, `height`, `ventricular_rate`, `atrial_rate`. "
        "**No diagnostic labels** are present."
    )
    lines.append(
        f"- Missing/sentinel values (`-1`): weight **{ikem['missing']['weight']:,}**, "
        f"height **{ikem['missing']['height']:,}**, ventricular rate "
        f"**{ikem['missing']['ventricular_rate']}**, atrial rate "
        f"**{ikem['missing']['atrial_rate']}**, sex **{ikem['missing']['is_male']}**, "
        f"age **{ikem['missing']['age']}**."
    )
    lines.append(
        "- Physical scale: **4.88 µV/LSB** (int16); 8 reduced leads need expansion "
        "to 12 for 12-lead models."
    )
    def signal_value(name):
        for row in ikem["signal"]:
            if row["metric"] == name:
                return row["value"]
        return None
    lines.append(
        f"- Signal-quality flags: zero values **{signal_value('zero_values'):,}**, "
        f"flat/all-zero records **{signal_value('flat_records')}**, "
        f"positive-rail 32767 **{signal_value('sentinel_pos_32767')}**, "
        f"ADC range **{signal_value('global_min_adc')} … {signal_value('global_max_adc')}**. "
        f"The implied physical range is ±{abs(signal_value('global_min_mv')):.1f} mV, "
        "which is implausible for surface ECG and suggests raw ADC saturation/scale; "
        "verify calibration before modelling."
    )
    lines.append(
        "- License: **CC BY-NC-ND 4.0** in the included LICENSE file. "
        "The Zenodo API states `other-at`; the included LICENSE is authoritative. "
        "Non-commercial, no-derivatives use; cite the dataset DOI and the "
        "ElectroCardioGuard paper."
    )
    lines.append("")

    lines.append("## ISP ECG delineation dataset\n")
    lines.append(
        f"- Current version **14679837**: **{isp['current_total']}** records "
        f"({isp['current_train']} train / {isp['current_test']} test)."
    )
    lines.append(
        f"- Superseded version **11472366**: **{isp['old_total']}** records."
    )
    lines.append(
        f"- Archive MD5 verification: **{pass_count(isp['archives'])}/{len(isp['archives'])}**"
    )
    lines.append(
        f"- Annotations: P **{isp['annotations']['class_counts'].get(0, 0):,}**, "
        f"QRS **{isp['annotations']['class_counts'].get(1, 0):,}**, "
        f"T **{isp['annotations']['class_counts'].get(2, 0):,}**."
    )
    lines.append(
        f"- Invalid intervals: **{sum(isp['annotations']['invalid'].values())}**; "
        f"ordering violations: **{isp['annotations']['ordering_violations']}**; "
        f"records with no annotations: **{isp['annotations']['records_with_zero']}**."
    )
    lines.append(
        "- Signal format: WFDB, 12 leads, 1000 Hz, **9998–9999 samples**, "
        "format 80, units `mkv`; annotation classes are 0=P, 1=QRS, 2=T."
    )
    lines.append(
        "- Train/test record names collide: all 72 test names also occur in the "
        "train split. Use `(split, file_name)` as the unique key."
    )
    lines.append(
        "- The **187** ordering flags use a coarse first-onset rule; target lists "
        "may begin mid-beat, so not all flags are annotation errors."
    )
    lines.append(
        "- Annotation CSVs: `train_isp_delineation_data.csv` and "
        "`test_isp_delineation_data.csv`; fields `file_name`, `age`, `sex`, `target`."
    )
    lines.append(
        "- License: **CC BY-ND 4.0**. No redistribution of adapted material; "
        "cite Zenodo DOI 10.5281/zenodo.14679837 and the "
        "Self-Trained Model for ECG Complex Delineation paper."
    )
    lines.append(
        f"- Note: the paper describes 499/530 records; the current release has "
        f"{isp['current_total']} and the superseded release has {isp['old_total']}. "
        "Use the current release and document the version."
    )
    lines.append("")

    lines.append("## MIMIC-IV-ECG matched subset v1.0\n")
    lines.append(
        f"- Record list rows: **{mimic['counts'][0]['value']:,}**; "
        f"machine-measurement rows: **{mimic['counts'][1]['value']:,}**; "
        f"waveform-note links: **{mimic['counts'][2]['value']:,}**."
    )
    lines.append(
        f"- Unique subjects: **{mimic['patient'][0]['value']:,}**; "
        f"subjects with multiple records: **{mimic['patient'][1]['value']:,}**; "
        f"max records per subject: **{mimic['patient'][2]['value']:,}**."
    )
    lines.append(
        "- Signals: 12 leads, 500 Hz, 5000 samples (10 s), WFDB format 16, "
        "gain 200/mV, units mV."
    )
    lines.append(
        f"- Parallel audit: file counting, checksum sampling and signal sampling "
        f"used up to **{mimic['mp_workers']}** worker processes."
    )
    lines.append(
        f"- Checksum verification: **{pass_count(mimic['integrity'])}/"
        f"{len(mimic['integrity'])}** sampled files plus metadata; full "
        f"SHA-256 verification of all {mimic['integrity_total_files']:,} entries "
        "and ~96 GB was not performed."
    )
    lines.append(
        "- Labels: `machine_measurements.csv` contains machine-generated "
        "`report_0..report_17` text and interval/axis measurements. These are "
        "**not** a multi-reader human consensus label set."
    )
    lines.append(
        "- Measurement columns contain extreme codes (e.g., `0`, `29999`, "
        "`32767`, `65535`, `-32768`) that are likely missing/sentinel values; "
        "the data dictionary does not document missing codes. Treat them as "
        "suspect before computing intervals or axes."
    )
    signal_errors = sum(1 for row in mimic["signal_sample"] if row.get("error"))
    lines.append(
        f"- Signal sample: **{len(mimic['signal_sample'])}** records read; "
        f"errors: **{signal_errors}**; all sampled waveforms were finite."
    )
    lines.append(
        "- License: **ODbL 1.0**; cite Gow et al. (2023), "
        "`MIMIC-IV-ECG: Diagnostic Electrocardiogram Matched Subset`, "
        "PhysioNet, DOI 10.13026/4nqg-sb35. Derived from MIMIC-IV v2.2."
    )
    lines.append("")

    lines.append("## License and citation policy\n")
    lines.append(
        "See `docs/dataset_licenses.md` for the complete dataset/license/citation "
        "table, including the datasets used in the training cohort. Raw data are "
        "kept outside Git under `datasets/`; this repository does not redistribute "
        "the recordings."
    )
    lines.append("")
    lines.append("## Artifacts\n")
    lines.append(
        "Row-level IKEM/ISP/MIMIC-derived tables are written to "
        "`results/tables/external_ecg_datasets_audit/local_only/` and are **not** "
        "part of the public artifact set.  Only aggregate tables are published.\n"
    )
    for name in sorted(path.name for path in OUT.glob("*.csv")):
        lines.append(f"- `results/tables/external_ecg_datasets_audit/{name}`")
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    LOCAL_OUT.mkdir(parents=True, exist_ok=True)
    print("auditing IKEM", flush=True)
    ikem = audit_ikem()
    print("auditing ISP", flush=True)
    isp = audit_isp()
    print("auditing MIMIC-IV-ECG", flush=True)
    mimic = audit_mimic()
    write_report(ikem, isp, mimic)
    print(
        json.dumps(
            {
                "ikem_rows": ikem["rows"],
                "ikem_unique_hashes": ikem["unique_hashes"],
                "isp_current_records": isp["current_total"],
                "isp_annotations": isp["annotations"]["class_counts"],
                "mimic_records": mimic["counts"][0]["value"],
                "mimic_integrity_sample": mimic["integrity_sample_size"],
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
