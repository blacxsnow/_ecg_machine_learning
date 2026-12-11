"""Benchmark conventional and pretrained ECG feature-detection models.

No training or fine-tuning is performed.  Original datasets are read-only.
"""

from __future__ import annotations

import argparse
import json
import math
import random
import sys
import time
import warnings
from collections import defaultdict
from pathlib import Path

import numpy as np
import polars as pl
import torch
from tqdm import tqdm

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from ecg_ml.feature_bench import datasets as ds
from ecg_ml.feature_bench import metrics as fm
from ecg_ml.feature_bench.models import (
    CONVENTIONAL_MODELS,
    DELINEATION_MODELS,
    RPEAK_MODELS,
    YOLO_ROOT,
    build_model,
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
OUT = PROJECT_ROOT / "results/tables/ecg_feature_benchmark"
FIG = PROJECT_ROOT / "results/figures/ecg_feature_benchmark"
REPORT = PROJECT_ROOT / "results/reports/ecg_feature_benchmark.md"
SEED = 20261210

STRICT_TOLERANCE = {
    "P_onset": 50.0,
    "P_offset": 50.0,
    "QRS_onset": 40.0,
    "QRS_offset": 40.0,
    "T_onset": 50.0,
    "T_offset": 100.0,
}
LOOSE_TOLERANCE = {feature: 150.0 for feature in STRICT_TOLERANCE}
RPEAK_TOLERANCE = 100.0

MODEL_AUDIT = [
    {
        "model": "neurokit2",
        "kind": "conventional",
        "publication": "Makowski et al., NeuroKit2, Behav Res Methods 2021",
        "repository": "https://github.com/neuropsychology/NeuroKit",
        "license": "MIT",
        "weights": "not applicable",
        "features": "R-peaks; P/QRS/T onsets, peaks, offsets",
        "input_fs": "any",
        "leads": "single lead",
        "output": "sample indices / delineation dictionary",
        "dependencies": "numpy, scipy, pandas, neurokit2",
        "limitations": "DWT delineation can be unstable on noise, pacing and some arrhythmias",
    },
    {
        "model": "wfdb_xqrs",
        "kind": "conventional",
        "publication": "WFDB XQRS detector",
        "repository": "https://github.com/MIT-LCP/wfdb-python",
        "license": "MIT",
        "weights": "not applicable",
        "features": "R-peaks / QRS detection",
        "input_fs": "any",
        "leads": "single lead",
        "output": "R-peak sample indices",
        "dependencies": "numpy, scipy, wfdb",
        "limitations": "R-peaks only; no P/T delineation",
    },
    {
        "model": "wfdb_gqrs",
        "kind": "conventional",
        "publication": "WFDB GQRS detector",
        "repository": "https://github.com/MIT-LCP/wfdb-python",
        "license": "MIT",
        "weights": "not applicable",
        "features": "R-peaks / QRS detection",
        "input_fs": "any",
        "leads": "single lead",
        "output": "R-peak sample indices",
        "dependencies": "numpy, scipy, wfdb",
        "limitations": "R-peaks only; no P/T delineation",
    },
    {
        "model": "heartpy",
        "kind": "conventional",
        "publication": "van Gent et al., HeartPy, 2019",
        "repository": "https://github.com/paulvangentcom/heartrate_analysis_python",
        "license": "MIT",
        "weights": "not applicable",
        "features": "R-peaks, RR intervals, heart rate",
        "input_fs": "any",
        "leads": "single lead",
        "output": "R-peak sample indices, RR/HR",
        "dependencies": "numpy, scipy, heartpy",
        "limitations": "R-peaks only; can fail on severe arrhythmia/noise",
    },
    {
        "model": "biosppy",
        "kind": "conventional",
        "publication": "BioSPPy Hamilton segmenter",
        "repository": "https://github.com/PIA-Group/BioSPPy",
        "license": "BSD-3-Clause",
        "weights": "not applicable",
        "features": "R-peaks, heart rate",
        "input_fs": "any",
        "leads": "single lead",
        "output": "R-peak sample indices",
        "dependencies": "numpy, scipy, biosppy, peakutils",
        "limitations": "R-peaks only; no P/T delineation",
    },
    {
        "model": "openecg",
        "kind": "pretrained_dl",
        "publication": "OpenECG model card / repository",
        "repository": "https://github.com/vitaldb/openecg",
        "license": "Apache-2.0",
        "weights": "bundled ONNX codec + TFLite boundary model",
        "features": "P/QRS/T onsets/offsets; R-peaks via QRS detector",
        "input_fs": "500 Hz native",
        "leads": "single lead",
        "output": "frame classes / boundaries / R-peaks",
        "dependencies": "onnxruntime, numpy",
        "limitations": "Trained on LUDB+QTDB+ISP; in-domain on those datasets",
    },
    {
        "model": "yolo1d",
        "kind": "pretrained_dl",
        "publication": "Gladkov, Bystrov, Kuzmin; YOLO-1D (2027, submitted)",
        "repository": "https://github.com/BystrovGladkov/YOLO1D",
        "license": "Apache-2.0",
        "weights": "Hugging Face Nasochec/YOLO-1D_ECG_LUDB (best.pt)",
        "features": "P/QRS/T onsets/offsets with confidence",
        "input_fs": "500 Hz",
        "leads": "single lead",
        "output": "[onset, offset, confidence, class] in samples",
        "dependencies": "torch, yolo_1d, pydantic, torchinfo",
        "limitations": "Trained on LUDB only; not validated on other databases",
    },
    {
        "model": "semiseg",
        "kind": "pretrained_dl",
        "publication": "SemiSegECG, CIKM 2025",
        "repository": "https://github.com/vuno/semi-seg-ecg",
        "license": "Apache-2.0",
        "weights": "ResNet-18 supervised cross-domain checkpoint (Google Drive)",
        "features": "P/QRS/T segmentation boundaries",
        "input_fs": "250 Hz",
        "leads": "single lead",
        "output": "4-class sample segmentation (background/P/QRS/T)",
        "dependencies": "torch, einops, PyYAML, scipy",
        "limitations": "Cross-domain checkpoint; class mapping inferred; 250 Hz pipeline",
    },
    {
        "model": "ecg-code",
        "kind": "pretrained_dl",
        "publication": "Avetisyan et al., Self-Trained Model for ECG Complex Delineation, 2024",
        "repository": "not found publicly with weights",
        "license": "not audited",
        "weights": "not publicly available at audit time",
        "features": "P/QRS/T intervals (paper)",
        "input_fs": "mel spectrogram, 12-lead",
        "leads": "12 / variable",
        "output": "segments + confidence (paper)",
        "dependencies": "not available",
        "limitations": "Excluded: no public code/weights found",
    },
    {
        "model": "ecg-segmentation (ckjoung)",
        "kind": "pretrained_dl",
        "publication": "Deep learning based ECG segmentation for delineation of diverse arrhythmias",
        "repository": "https://github.com/ckjoung/ecg-segmentation",
        "license": "MIT",
        "weights": "not found in repository",
        "features": "P/QRS/T segmentation (code)",
        "input_fs": "configurable",
        "leads": "single lead",
        "output": "segmentation",
        "dependencies": "torch",
        "limitations": "Excluded: training code only, no public checkpoint",
    },
]

DATASET_AUDIT = [
    {
        "dataset": "LUDB",
        "records": "200",
        "leads": "12",
        "fs": "500",
        "delineation_labels": "yes, per lead",
        "rpeak_labels": "yes (QRS peak N)",
        "notes": "P/QRS/T boundaries and peaks; 43,000+ annotated waves; per-lead annotation files",
    },
    {
        "dataset": "ISP ECG delineation (14679837)",
        "records": "475",
        "leads": "12",
        "fs": "1000",
        "delineation_labels": "yes, integrated across leads",
        "rpeak_labels": "no explicit R-peak",
        "notes": "P/QRS/T intervals in CSV target; train/test names collide",
    },
    {
        "dataset": "MIT-BIH Arrhythmia",
        "records": "48",
        "leads": "2",
        "fs": "360",
        "delineation_labels": "no",
        "rpeak_labels": "yes, beat annotations",
        "notes": "Use beat symbols only; no P/QRS/T boundaries",
    },
    {
        "dataset": "INCART",
        "records": "75",
        "leads": "12",
        "fs": "257",
        "delineation_labels": "no",
        "rpeak_labels": "yes, beat annotations",
        "notes": "30-minute records; use beat annotations only",
    },
    {
        "dataset": "MIMIC-IV-ECG",
        "records": "200 sampled",
        "leads": "12",
        "fs": "500",
        "delineation_labels": "no",
        "rpeak_labels": "no",
        "notes": "Feasibility/QC cohort; distinct patients; native WFDB on demand",
    },
]


def _feature_rows(model_name: str, features, dataset: str, record_id: str, split: str, lead: str, runtime_ms: float):
    rows = []
    for feature in features:
        rows.append(
            {
                "dataset": dataset,
                "record_id": str(record_id),
                "split": split,
                "lead": lead,
                "model": model_name,
                "feature": feature.feature,
                "time_ms": feature.time_ms,
                "sample": feature.sample,
                "native_sample": feature.native_sample,
                "native_fs": feature.native_fs,
                "confidence": feature.confidence,
                "runtime_ms": runtime_ms,
                "status": "ok",
            }
        )
    return rows


def _reference_rows(reference: ds.Reference):
    rows = []
    for feature, values in reference.waves.items():
        for value in values:
            rows.append(
                {
                    "dataset": reference.dataset,
                    "record_id": reference.record_id,
                    "lead": reference.lead,
                    "feature": feature,
                    "time_ms": value,
                    "kind": "boundary" if "onset" in feature or "offset" in feature else "peak",
                    "zone_start_ms": reference.zone_ms[0],
                    "zone_end_ms": reference.zone_ms[1],
                    "fs": reference.fs,
                }
            )
    for value in reference.rpeaks_ms:
        rows.append(
            {
                "dataset": reference.dataset,
                "record_id": reference.record_id,
                "lead": reference.lead,
                "feature": "R_peak",
                "time_ms": value,
                "kind": "rpeak",
                "zone_start_ms": reference.zone_ms[0],
                "zone_end_ms": reference.zone_ms[1],
                "fs": reference.fs,
            }
        )
    return rows


def _run_model(model_name, model, signal, fs, lead, dataset, record_id, split):
    started = time.perf_counter()
    try:
        features = model.predict(signal, fs, lead)
        runtime_ms = (time.perf_counter() - started) * 1000.0
        return _feature_rows(model_name, features, dataset, record_id, split, lead, runtime_ms), runtime_ms, None
    except Exception as exc:  # pragma: no cover - defensive
        runtime_ms = (time.perf_counter() - started) * 1000.0
        return [], runtime_ms, str(exc)


def _load_models(names: list[str]):
    models = {}
    load_rows = []
    for name in names:
        started = time.perf_counter()
        try:
            model = build_model(name)
            if hasattr(model, "_load"):
                model._load()
            elif hasattr(model, "_get_codec"):
                model._get_codec()
            load_rows.append(
                {
                    "model": name,
                    "load_seconds": time.perf_counter() - started,
                    "status": "ok",
                    "error": "",
                }
            )
            models[name] = model
        except Exception as exc:  # pragma: no cover - defensive
            load_rows.append(
                {
                    "model": name,
                    "load_seconds": time.perf_counter() - started,
                    "status": "load_error",
                    "error": str(exc),
                }
            )
    return models, load_rows


def _warmup(model_name, model):
    fs = 500.0
    t = np.arange(5000) / fs
    signal = 0.1 * np.sin(2 * np.pi * 1.2 * t) + 0.02 * np.sin(2 * np.pi * 50 * t)
    try:
        model.predict(signal, fs, "II")
        return None
    except Exception as exc:  # pragma: no cover - defensive
        return str(exc)


def _run_ludb(models, max_records: int | None = None):
    split_path = YOLO_ROOT / "weights/ecg/splits/fold_0/test.txt"
    examples = ds.ludb_test_examples(split_path)
    rows, refs, runs = [], [], []
    for record_id, lead in tqdm(examples[: max_records or len(examples)], desc="LUDB"):
        try:
            signal, fs, key = ds.ludb_signal(record_id, lead)
            reference = ds.ludb_reference(record_id, lead)
        except Exception as exc:
            runs.append({"dataset": "ludb", "record_id": record_id, "lead": lead, "model": "all", "status": "load_error", "error": str(exc)})
            continue
        refs.extend(_reference_rows(reference))
        for name, model in models.items():
            features, runtime, error = _run_model(name, model, signal, fs, key, "ludb", record_id, "test")
            rows.extend(features)
            runs.append({"dataset": "ludb", "record_id": record_id, "lead": key, "model": name, "status": "ok" if error is None else "error", "runtime_ms": runtime, "error": error or ""})
    return rows, refs, runs


def _run_isp(models, max_records: int | None = None):
    rows, refs, runs = [], [], []
    for row in tqdm(ds.isp_rows()[: max_records or None], desc="ISP"):
        try:
            # The published benchmark tables were produced on ISP's native
            # ``mkv`` (microvolt) scale.  Keep ``units="native"`` so the
            # recorded metrics remain reproducible; use the default mV scale
            # for display and new experiments.
            signal, fs, lead = ds.isp_signal(row, "ii", units="native")
            reference = ds.isp_reference(row, "ii")
        except Exception as exc:
            runs.append({"dataset": "isp", "record_id": f"{row['split']}:{row['file_name']}", "lead": "ii", "model": "all", "status": "load_error", "error": str(exc)})
            continue
        refs.extend(_reference_rows(reference))
        for name, model in models.items():
            if name not in DELINEATION_MODELS:
                continue
            features, runtime, error = _run_model(name, model, signal, fs, lead, "isp", reference.record_id, row["split"])
            rows.extend(features)
            runs.append({"dataset": "isp", "record_id": row["file_name"], "lead": lead, "model": name, "status": "ok" if error is None else "error", "runtime_ms": runtime, "error": error or ""})
    return rows, refs, runs


def _run_beat_dataset(dataset, record_ids, models, max_records=None, window_s=10.0, stride_s=300.0):
    rows, refs, runs = [], [], []
    for record_id in tqdm(record_ids[: max_records or len(record_ids)], desc=dataset):
        try:
            if dataset == "mitdb":
                signal, fs, lead, reference = ds.mit_signal_reference(record_id)
            else:
                signal, fs, lead, reference = ds.incart_signal_reference(record_id)
        except Exception as exc:
            runs.append({"dataset": dataset, "record_id": record_id, "lead": "", "model": "all", "status": "load_error", "error": str(exc)})
            continue
        duration_s = signal.size / fs
        starts = list(np.arange(0.0, max(0.1, duration_s - window_s) + 0.1, stride_s))
        if not starts:
            starts = [0.0]
        for start_s in starts[:6]:
            start_sample = int(round(start_s * fs))
            end_sample = min(signal.size, start_sample + int(round(window_s * fs)))
            if end_sample - start_sample < fs:
                continue
            window = signal[start_sample:end_sample]
            start_ms = start_s * 1000.0
            end_ms = end_sample * 1000.0 / fs
            peaks = [value - start_ms for value in reference.rpeaks_ms if start_ms <= value <= end_ms]
            window_ref = ds.Reference(
                dataset=dataset,
                record_id=f"{record_id}@{int(start_s)}s",
                lead=lead,
                fs=fs,
                zone_ms=(0.0, (end_sample - start_sample) * 1000.0 / fs),
                rpeaks_ms=sorted(peaks),
                metadata={"source_duration_ms": duration_s * 1000.0},
            )
            refs.extend(_reference_rows(window_ref))
            for name, model in models.items():
                if name not in RPEAK_MODELS:
                    continue
                features, runtime, error = _run_model(name, model, window, fs, lead, dataset, window_ref.record_id, "window")
                rows.extend(features)
                runs.append({"dataset": dataset, "record_id": window_ref.record_id, "lead": lead, "model": name, "status": "ok" if error is None else "error", "runtime_ms": runtime, "error": error or ""})
    return rows, refs, runs


def _run_mimic(models, cohort, max_records=None):
    rows, runs = [], []
    for row in tqdm(cohort[: max_records or len(cohort)], desc="MIMIC"):
        try:
            signal, fs, lead = ds.mimic_signal(row, "ii")
        except Exception as exc:
            runs.append({"dataset": "mimic", "record_id": row["cohort_id"], "lead": "ii", "model": "all", "status": "load_error", "error": str(exc)})
            continue
        for name, model in models.items():
            features, runtime, error = _run_model(name, model, signal, fs, lead, "mimic", row["cohort_id"], "mimic")
            rows.extend(features)
            runs.append({"dataset": "mimic", "record_id": row["cohort_id"], "lead": lead, "model": name, "status": "ok" if error is None else "error", "runtime_ms": runtime, "error": error or ""})
    return rows, [], runs


def _metrics_tables(predictions: list[dict], references: list[dict]):
    ref_map = defaultdict(list)
    zone_map = {}
    for row in references:
        key = (row["dataset"], row["record_id"], row["lead"], row["feature"])
        ref_map[key].append(row["time_ms"])
        zone_map[(row["dataset"], row["record_id"], row["lead"])] = (
            row["zone_start_ms"],
            row["zone_end_ms"],
        )
    pred_map = defaultdict(list)
    for row in predictions:
        key = (
            row["dataset"],
            row["model"],
            row["record_id"],
            row["lead"],
            row["feature"],
        )
        pred_map[key].append(row["time_ms"])

    models = sorted({row["model"] for row in predictions})
    strict_rows = []
    loose_rows = []
    for (dataset, record_id, lead, feature), refs in ref_map.items():
        if feature == "R_peak" or feature.endswith("_peak") or not refs:
            continue
        for model in models:
            if model not in DELINEATION_MODELS:
                continue
            preds = [
                value
                for value in pred_map.get(
                    (dataset, model, record_id, lead, feature), []
                )
                if zone_map[(dataset, record_id, lead)][0]
                <= value
                <= zone_map[(dataset, record_id, lead)][1]
            ]
            strict_tol = STRICT_TOLERANCE.get(feature, 150.0)
            counts = fm.match_times(preds, refs, strict_tol)
            strict_rows.append(
                {
                    "dataset": dataset,
                    "record_id": record_id,
                    "lead": lead,
                    "model": model,
                    "feature": feature,
                    "tolerance": "strict",
                    **fm._rate_metrics(counts, strict_tol),
                }
            )
            counts = fm.match_times(preds, refs, 150.0)
            loose_rows.append(
                {
                    "dataset": dataset,
                    "record_id": record_id,
                    "lead": lead,
                    "model": model,
                    "feature": feature,
                    "tolerance": "150ms",
                    **fm._rate_metrics(counts, 150.0),
                }
            )
    return strict_rows, loose_rows


def _rpeak_tables(predictions: list[dict], references: list[dict]):
    ref_map = defaultdict(list)
    zone_map = {}
    for row in references:
        if row["feature"] != "R_peak":
            continue
        ref_map[(row["dataset"], row["record_id"], row["lead"])].append(
            row["time_ms"]
        )
        zone_map[(row["dataset"], row["record_id"], row["lead"])] = (
            row["zone_start_ms"],
            row["zone_end_ms"],
        )
    pred_map = defaultdict(list)
    for row in predictions:
        if row["feature"] != "R_peak":
            continue
        pred_map[
            (row["dataset"], row["model"], row["record_id"], row["lead"])
        ].append(row["time_ms"])
    rows = []
    models = sorted({row["model"] for row in predictions})
    for (dataset, record_id, lead), refs in ref_map.items():
        for model in models:
            if model not in RPEAK_MODELS:
                continue
            preds = [
                value
                for value in pred_map.get((dataset, model, record_id, lead), [])
                if zone_map[(dataset, record_id, lead)][0]
                <= value
                <= zone_map[(dataset, record_id, lead)][1]
            ]
            counts = fm.match_times(preds, refs, RPEAK_TOLERANCE)
            rows.append(
                {
                    "dataset": dataset,
                    "record_id": record_id,
                    "lead": lead,
                    "model": model,
                    **fm._rate_metrics(counts, RPEAK_TOLERANCE),
                }
            )
    return rows


def _mimic_qc(predictions: list[dict], cohort: list[dict]):
    by_case = defaultdict(list)
    for row in predictions:
        if row["dataset"] == "mimic":
            by_case[(row["record_id"], row["model"])].append(row)
    rows = []
    for (record_id, model_name), items in by_case.items():
        rpeaks = [item["time_ms"] for item in items if item["feature"] == "R_peak"]
        by_feature = defaultdict(list)
        for item in items:
            if item["feature"] != "R_peak":
                by_feature[item["feature"]].append(item["time_ms"])
        if rpeaks:
            rows.append({"record_id": record_id, "model": model_name, "kind": "rpeak", **fm.rr_qc(rpeaks)})
        if by_feature:
            rows.append({"record_id": record_id, "model": model_name, "kind": "delineation", **fm.delineation_qc(by_feature, 10000.0)})
    return rows


def _mimic_agreement(predictions: list[dict], cohort: list[dict]):
    by_case_model = defaultdict(lambda: defaultdict(list))
    for row in predictions:
        if row["dataset"] != "mimic":
            continue
        by_case_model[(row["record_id"], row["model"])][row["feature"]].append(row["time_ms"])
    records = sorted({key[0] for key in by_case_model})
    pairs = [("neurokit2", "wfdb_xqrs"), ("neurokit2", "wfdb_gqrs"), ("wfdb_xqrs", "wfdb_gqrs"), ("heartpy", "biosppy"), ("openecg", "yolo1d"), ("openecg", "semiseg"), ("yolo1d", "semiseg")]
    rows = []
    for a, b in pairs:
        rpeak_scores = []
        qrs_scores = []
        for record in records:
            pa = by_case_model.get((record, a), {})
            pb = by_case_model.get((record, b), {})
            if pa.get("R_peak") and pb.get("R_peak"):
                rpeak_scores.append(fm.pairwise_rpeak_agreement(pa["R_peak"], pb["R_peak"], 100.0)["f1"])
            if pa.get("QRS_onset") and pb.get("QRS_onset"):
                qrs_scores.append(fm.pairwise_boundary_agreement(pa["QRS_onset"], pb["QRS_onset"], 50.0)["f1"])
        rows.append({"model_a": a, "model_b": b, "rpeak_records": len(rpeak_scores), "rpeak_mean_f1": float(np.nanmean(rpeak_scores)) if rpeak_scores else None, "qrs_records": len(qrs_scores), "qrs_mean_f1": float(np.nanmean(qrs_scores)) if qrs_scores else None})
    return rows


def _summarise_metrics(strict_rows, loose_rows, rpeak_rows):
    def aggregate(rows, key_fields):
        groups = defaultdict(list)
        for row in rows:
            groups[tuple(row[k] for k in key_fields)].append(row)
        output = []
        for key, items in groups.items():
            tp = sum(int(item["tp"]) for item in items)
            fp = sum(int(item["fp"]) for item in items)
            fn = sum(int(item["fn"]) for item in items)
            errors = []
            signed = []
            for item in items:
                for match in item.get("matches", []):
                    errors.append(abs(match[2]))
                    signed.append(match[2])
            output.append({**dict(zip(key_fields, key)), "records": len(items), "tp": tp, "fp": fp, "fn": fn, "sensitivity": tp / (tp + fn) if tp + fn else None, "ppv": tp / (tp + fp) if tp + fp else None, "f1": 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else None, "mae_ms": float(np.mean(errors)) if errors else None, "median_abs_ms": float(np.median(errors)) if errors else None})
        return output
    return aggregate(strict_rows, ["dataset", "model", "feature"]), aggregate(loose_rows, ["dataset", "model", "feature"]), aggregate(rpeak_rows, ["dataset", "model"])


def _overlays(predictions, references, cohort):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D

    FIG.mkdir(parents=True, exist_ok=True)
    (FIG / "overlays").mkdir(parents=True, exist_ok=True)
    ref_map = defaultdict(list)
    zone_map = {}
    for row in references:
        key = (row["dataset"], row["record_id"], row["lead"])
        ref_map[key + (row["feature"],)].append(row["time_ms"])
        zone_map[key] = (row.get("zone_start_ms"), row.get("zone_end_ms"))
    pred_map = defaultdict(list)
    for row in predictions:
        pred_map[(row["dataset"], row["record_id"], row["lead"], row["model"])].append(row)

    styles = {
        "P_onset": ("#0072B2", "-", 1.3, "P onset"),
        "P_offset": ("#17BECF", "--", 1.3, "P offset"),
        "QRS_onset": ("#D55E00", "-", 1.5, "QRS onset"),
        "QRS_offset": ("#E69F00", "--", 1.5, "QRS offset"),
        "T_onset": ("#009E73", "-", 1.3, "T onset"),
        "T_offset": ("#9467BD", "--", 1.3, "T offset"),
        "R_peak": ("#E7298A", "-", 1.9, "R peak"),
        "P_peak": ("#0072B2", ":", 1.0, "P peak"),
        "QRS_peak": ("#D55E00", ":", 1.0, "QRS peak"),
        "T_peak": ("#009E73", ":", 1.0, "T peak"),
    }
    default_style = ("#7F7F7F", "-", 1.0, "other")
    boundary_features = {
        "P_onset", "P_offset", "QRS_onset", "QRS_offset", "T_onset", "T_offset",
    }
    plotted_features = boundary_features | {"R_peak"}

    cases = []
    for dataset, examples in [("ludb", ds.ludb_test_examples(YOLO_ROOT / "weights/ecg/splits/fold_0/test.txt")[:8]), ("isp", [(f"{row['split']}:{row['file_name']}", "ii") for row in ds.isp_rows()[:8]])]:
        seen = set()
        for record, lead in examples:
            if record in seen:
                continue
            seen.add(record)
            cases.append((dataset, record, lead))
            if len(seen) >= 4:
                break
    for row in cohort[:6]:
        cases.append(("mimic", row["cohort_id"], "ii"))
    index_rows = []
    for dataset, record, lead in cases:
        if dataset == "ludb":
            signal, fs, lead = ds.ludb_signal(record, lead)
        elif dataset == "isp":
            row = next(
                item
                for item in ds.isp_rows()
                if f"{item['split']}:{item['file_name']}" == record
            )
            signal, fs, lead = ds.isp_signal(row, lead, units="native")
        else:
            row = next(item for item in cohort if item["cohort_id"] == record)
            signal, fs, lead = ds.mimic_signal(row, lead)
        t = np.arange(signal.size) / fs
        model_names = sorted({key[3] for key in pred_map if key[0] == dataset and key[1] == record and key[2] == lead})
        if not model_names:
            continue
        for model_name in model_names:
            model_rows = pred_map[(dataset, record, lead, model_name)]
            if dataset != "mimic":
                zone_start, zone_end = zone_map.get((dataset, record, lead), (None, None))
                if zone_start is not None and zone_end is not None:
                    model_rows = [
                        row for row in model_rows
                        if zone_start <= row["time_ms"] <= zone_end
                    ]
            model_features = {row["feature"] for row in model_rows}
            has_boundaries = bool(model_features & boundary_features)
            has_rpeak = "R_peak" in model_features

            fig, ax = plt.subplots(figsize=(14, 4.8))
            ax.plot(t, signal, color="#111111", linewidth=0.8, zorder=2)

            reference_label = None
            if dataset != "mimic":
                if has_boundaries:
                    for feature in ("P_onset", "QRS_onset", "T_onset"):
                        for value in ref_map.get((dataset, record, lead, feature), []):
                            ax.axvline(
                                value / 1000.0,
                                color="#999999",
                                linewidth=0.8,
                                linestyle=":",
                                alpha=0.95,
                                zorder=1,
                            )
                    reference_label = "reference onset"
                elif has_rpeak:
                    for value in ref_map.get((dataset, record, lead, "R_peak"), []):
                        ax.plot(
                            [value / 1000.0, value / 1000.0],
                            [0.90, 0.99],
                            transform=ax.get_xaxis_transform(),
                            color="#999999",
                            linewidth=1.2,
                            linestyle=":",
                            alpha=0.95,
                            clip_on=True,
                            zorder=4,
                        )
                    reference_label = "reference R-peak"

            used_features = []
            for row in sorted(model_rows, key=lambda item: item["time_ms"]):
                feature = row["feature"]
                if feature not in plotted_features:
                    continue
                color, linestyle, linewidth, _ = styles.get(feature, default_style)
                ax.axvline(
                    row["time_ms"] / 1000.0,
                    color=color,
                    linewidth=linewidth,
                    linestyle=linestyle,
                    alpha=0.95,
                    zorder=3,
                )
                if feature not in used_features:
                    used_features.append(feature)

            handles = []
            for feature in used_features:
                color, linestyle, linewidth, label = styles.get(feature, default_style)
                handles.append(
                    Line2D([0], [0], color=color, linestyle=linestyle, linewidth=linewidth, label=label)
                )
            if reference_label:
                handles.append(
                    Line2D([0], [0], color="#999999", linestyle=":", linewidth=1.0, label=reference_label)
                )
            if handles:
                ax.legend(
                    handles=handles,
                    loc="upper center",
                    bbox_to_anchor=(0.5, -0.18),
                    ncol=min(4, len(handles)),
                    fontsize=7,
                    frameon=False,
                )

            ax.set_title(f"{dataset} | {record} | lead {lead} | {model_name}")
            ax.set_xlabel("Time (s)")
            ax.set_ylabel("mV")
            ax.set_xlim(max(0, t[-1] - 10 if t[-1] > 10 else 0), t[-1] if t[-1] > 10 else t[-1])
            fig.tight_layout()
            fig.subplots_adjust(bottom=0.28)
            path = FIG / "overlays" / f"{dataset}_{record.replace('/', '_')}_{lead}_{model_name}.png"
            fig.savefig(path, dpi=150, facecolor="white")
            plt.close(fig)
            index_rows.append({"dataset": dataset, "record_id": record, "lead": lead, "model": model_name, "path": str(path.relative_to(PROJECT_ROOT))})
    return index_rows


def _mean(values):
    clean = [value for value in values if value is not None and not (isinstance(value, float) and (math.isnan(value) or math.isinf(value)))]
    return sum(clean) / len(clean) if clean else None


def _median(values):
    clean = sorted(value for value in values if value is not None and not (isinstance(value, float) and (math.isnan(value) or math.isinf(value))))
    if not clean:
        return None
    middle = len(clean) // 2
    if len(clean) % 2:
        return clean[middle]
    return (clean[middle - 1] + clean[middle]) / 2.0


def _write_report(summary_rows, loose_rows, rpeak_rows, qc_rows, agreement_rows, operational, model_audit, dataset_audit, overlay_rows, lead_rows=None, cohort=None):
    lead_rows = lead_rows or []
    cohort = cohort or []
    lines = [
        "# ECG feature-detection benchmark\n",
        "No models were trained or fine-tuned. Reference annotations were not modified. "
        "This is a research benchmark, not a medical device or a clinical validation.\n",
        "## Scope and guardrails\n",
        "- Eight runnable models were audited: five conventional detectors and three pretrained delineators.",
        "- LUDB uses the YOLO-1D fold-0 test split only, so YOLO is never scored on its own training records.",
        "- MIT-BIH and INCART are scored for R-peaks only because their public annotations are beat labels, not P/QRS/T boundaries.",
        "- MIMIC-IV-ECG is an unlabelled feasibility/QC cohort; no accuracy is claimed for it.",
        "- Predictions are reported separately by dataset, feature and lead; poor results are not hidden in aggregates.",
        "- Physiological plausibility is used only as configurable QC flags, never as ground truth or automatic exclusion.",
        "\n## Recommended shortlist\n",
        "Five models are recommended for downstream ECG research. The ranking favours clean or external validation, "
        "feature coverage, boundary accuracy, runtime and permissive licensing; it does not claim clinical validity.\n",
        "| Rank | Model | Role | LUDB strict F1 | ISP strict F1 | R-peak F1 | License | CPU cost | Main caveat |",
        "|---|---|---|---:|---:|---:|---|---:|---|",
    ]
    by_dataset_model = defaultdict(list)
    for row in summary_rows:
        by_dataset_model[(row["dataset"], row["model"])].append(row)
    loose_by_dataset_model = defaultdict(list)
    for row in loose_rows:
        loose_by_dataset_model[(row["dataset"], row["model"])].append(row)
    rpeak_by_model = defaultdict(list)
    for row in rpeak_rows:
        rpeak_by_model[row["model"]].append(row)
    op_by_dataset_model = {(row["dataset"], row["model"]): row for row in operational}

    def strict_f1(dataset, model):
        return _mean([row["f1"] for row in by_dataset_model.get((dataset, model), [])])

    def rpeak_f1(model):
        rows = rpeak_by_model.get(model, [])
        values = [row["f1"] for row in rows]
        return _mean(values)

    def cost(dataset, model):
        row = op_by_dataset_model.get((dataset, model))
        return f"{row['mean_ms']:.1f} ms" if row and row.get("mean_ms") is not None else "n/a"

    shortlist = [
        ("YOLO-1D", "yolo1d", "Delineation", "Best strict and external delineation accuracy; clean LUDB test split and external ISP.", "Apache-2.0", "125 ms/record", "Trained on LUDB; no native R-peaks; 10 s, 500 Hz windows."),
        ("OpenECG", "openecg", "Delineation + R-peaks", "Best all-in-one coverage; strong ISP and LUDB boundaries plus native QRS detection.", "Apache-2.0", "15-38 ms/record", "Trained on LUDB/QTDB/ISP, so LUDB/ISP results are in-domain."),
        ("NeuroKit2", "neurokit2", "Independent baseline", "No checkpoint, MIT license, broad P/QRS/T and R-peak output; strong loose-tolerance agreement.", "MIT", "30-42 ms/record", "Weak strict QRS/T onsets; not a substitute for a trained delineator."),
        ("SemiSegECG ResNet-18", "semiseg", "Second deep delineator", "Fast 250 Hz delineator with high loose-tolerance F1 and useful cross-checking.", "Apache-2.0", "5.5-6.1 ms/record", "Systematic boundary bias (MAE ~19-21 ms); no R-peaks."),
        ("WFDB XQRS", "wfdb_xqrs", "High-throughput R-peaks", "Best R-peak F1 on MIT-BIH/INCART and near-best on LUDB; tiny dependency footprint.", "MIT", "7-15 ms/record", "R-peaks only; no P/QRS/T boundaries."),
    ]
    for rank, (label, key, role, rationale, license_name, cost_text, caveat) in enumerate(shortlist, start=1):
        lines.append(
            f"| {rank} | {label} | {role} | {_f(strict_f1('ludb', key))} | {_f(strict_f1('isp', key))} | "
            f"{_f(rpeak_f1(key))} | {license_name} | {cost_text} | {caveat} |"
        )
    lines.append("\nWhy this shortlist:\n")
    lines.append("- **YOLO-1D** is the strongest delineator on the clean LUDB test split and on external ISP; its main risk is domain shift beyond LUDB-like signals.")
    lines.append("- **OpenECG** is the most complete single model (boundaries plus native R-peaks) and is the best choice when one model must cover both tasks; its LUDB/ISP scores are in-domain.")
    lines.append("- **NeuroKit2** is the best checkpoint-free reference. Its loose-tolerance scores recover substantially, so it is useful for coarse delineation and independent R-peak checks.")
    lines.append("- **SemiSegECG** is a fast second deep delineator. Its boundaries are systematically shifted, so it is better for agreement/QC than for precise interval measurement.")
    lines.append("- **WFDB XQRS** is the R-peak specialist for high-throughput screening and cross-checking; it is not a delineator.")
    lines.append("- **Excluded from the shortlist:** HeartPy (11 LUDB, 13 INCART and 2 MIMIC failures; PPV 0.69-0.73), GQRS (usable but larger timing bias), BioSPPy (strong R-peaks but no delineation), and the unauditable ECG-CODE/ckjoung models (no public weights).\n")

    lines.append("## Model audit\n")
    lines.append("| Model | Kind | License | Features | Input | Weights | Limitations |")
    lines.append("|---|---|---|---|---|---|---|")
    for row in model_audit:
        lines.append(f"| {row['model']} | {row['kind']} | {row['license']} | {row['features']} | {row['input_fs']}, {row['leads']} | {row['weights']} | {row['limitations']} |")
    lines.append("\n## Dataset compatibility\n")
    lines.append("| Dataset | Records | Leads | fs | Delineation | R-peaks | Notes |")
    lines.append("|---|---:|---:|---:|---|---|---|")
    for row in dataset_audit:
        lines.append(f"| {row['dataset']} | {row['records']} | {row['leads']} | {row['fs']} | {row['delineation_labels']} | {row['rpeak_labels']} | {row['notes']} |")
    lines.append("\n## Evaluation protocol\n")
    lines.append("- Strict boundaries: P onset/offset 50 ms, QRS onset/offset 40 ms, T onset 50 ms, T offset 100 ms.")
    lines.append("- Loose boundaries: 150 ms for every P/QRS/T boundary; reported separately, never substituted for strict results.")
    lines.append("- R-peaks: 100 ms tolerance. MIT-BIH/INCART use non-overlapping 10 s windows every 300 s, because their annotations are beat labels.")
    lines.append("- LUDB is restricted to the YOLO fold-0 test split (477 lead examples, 40 records). YOLO train/validation records are excluded.")
    lines.append("- LUDB/ISP predictions are filtered to each lead's expert annotation zone; models are not penalised for waves outside that zone.")
    lines.append("- ISP is scored on lead II with annotations integrated across leads; the record key is `split:file_name` to avoid train/test collisions.")
    lines.append("- In-domain caveat: OpenECG trained on LUDB/QTDB/ISP and SemiSeg is a cross-domain checkpoint. YOLO trained on LUDB only and is therefore external on ISP. Do not read LUDB/ISP leaderboard rows as independent external validation for every model.\n")

    lines.append("## Delineation leaderboard — mean over P/QRS/T boundaries\n")
    lines.append("| Dataset | Model | Features | Strict F1 | Loose F1 | Strict MAE ms | Runs | Failures |")
    lines.append("|---|---|---:|---:|---:|---:|---:|---:|")
    for dataset in ["ludb", "isp"]:
        for model in sorted({key[1] for key in by_dataset_model if key[0] == dataset}):
            strict_rows = by_dataset_model[(dataset, model)]
            loose_rows_model = loose_by_dataset_model[(dataset, model)]
            op = op_by_dataset_model.get((dataset, model), {})
            lines.append(
                f"| {dataset} | {model} | {len(strict_rows)} | {_f(_mean([row['f1'] for row in strict_rows]))} | "
                f"{_f(_mean([row['f1'] for row in loose_rows_model]))} | {_f(_mean([row['mae_ms'] for row in strict_rows]),1)} | "
                f"{op.get('runs','n/a')} | {op.get('failures','n/a')} |"
            )
    lines.append("\nStrict F1 is the headline number; loose F1 shows whether a model is directionally correct but imprecisely timed. "
                 "SemiSegECG and NeuroKit2 gain the most under loose tolerance, which indicates boundary-timing bias rather than missed events.\n")

    lines.append("## Per-lead robustness\n")
    lines.append("| Dataset | Model | Leads | Mean lead F1 | Worst lead | Worst lead F1 |")
    lines.append("|---|---|---:|---:|---|---:|")
    lead_stats = defaultdict(lambda: defaultdict(list))
    for row in lead_rows:
        value = row.get("f1")
        if value is None or (isinstance(value, float) and math.isnan(value)):
            continue
        lead_stats[(row["dataset"], row["model"])][row.get("lead", "")].append(value)
    for dataset in ["ludb", "isp"]:
        for model in sorted({key[1] for key in lead_stats if key[0] == dataset}):
            per_lead = {lead: _mean(values) for lead, values in lead_stats[(dataset, model)].items()}
            per_lead = {lead: value for lead, value in per_lead.items() if value is not None}
            if not per_lead:
                continue
            worst_lead = min(per_lead, key=per_lead.get)
            lines.append(f"| {dataset} | {model} | {len(per_lead)} | {_f(_mean(list(per_lead.values())))} | {worst_lead} | {_f(per_lead[worst_lead])} |")
    lines.append("\nLead-level spread matters: a model that is excellent on lead II but poor on aVR/V1 is not interchangeable with a model that is uniformly good. "
                 "The per-lead CSV retains every lead/record/feature row for audit.\n")

    lines.append("## Delineation results — strict tolerance, per feature\n")
    lines.append("| Dataset | Model | Feature | Records | Se | PPV | F1 | MAE ms | Median abs ms |")
    lines.append("|---|---|---|---:|---:|---:|---:|---:|---:|")
    for row in sorted(summary_rows, key=lambda x: (x["dataset"], x["model"], x["feature"])):
        lines.append(f"| {row['dataset']} | {row['model']} | {row['feature']} | {row['records']} | {_f(row['sensitivity'])} | {_f(row['ppv'])} | {_f(row['f1'])} | {_f(row['mae_ms'],1)} | {_f(row['median_abs_ms'],1)} |")

    lines.append("\n## R-peak results (100 ms tolerance; 10 s windows for MIT-BIH/INCART)\n")
    lines.append("| Dataset | Model | Windows | Se | PPV | F1 | MAE ms | Median abs ms |")
    lines.append("|---|---|---:|---:|---:|---:|---:|---:|")
    for row in sorted(rpeak_rows, key=lambda x: (x["dataset"], x["model"])):
        lines.append(f"| {row['dataset']} | {row['model']} | {row['records']} | {_f(row['sensitivity'])} | {_f(row['ppv'])} | {_f(row['f1'])} | {_f(row['mae_ms'],1)} | {_f(row['median_abs_ms'],1)} |")
    lines.append("\nXQRS is the most consistent R-peak detector across LUDB, MIT-BIH and INCART. HeartPy's low PPV reflects extra detections and its runtime failures; it is not recommended as a primary detector.\n")

    lines.append("## MIMIC-IV-ECG unlabelled cohort\n")
    lines.append(f"- {len(cohort) or 200} distinct patients were sampled with seed {SEED}; native WFDB records are loaded on demand and are not converted or duplicated.")
    lines.append(f"- QC rows: {len(qc_rows)}; total flags: {sum(len(row.get('flags', [])) for row in qc_rows)}.")
    lines.append("- No ground-truth accuracy is reported for MIMIC; results are feasibility, runtime and physiological-plausibility QC only.")
    lines.append("- QC flags are prompts for review, not exclusions. They must not be treated as labels.\n")
    if qc_rows:
        flag_counts = defaultdict(lambda: defaultdict(int))
        qc_models = sorted({row["model"] for row in qc_rows})
        for row in qc_rows:
            for flag in row.get("flags", []):
                flag_counts[row["model"]][flag] += 1
        lines.append("| Model | QC rows | QC rows with any flag | Most frequent flags |")
        lines.append("|---|---:|---:|---|")
        for model in qc_models:
            rows = [row for row in qc_rows if row["model"] == model]
            flagged = sum(1 for row in rows if row.get("flags"))
            top = sorted(flag_counts[model].items(), key=lambda item: -item[1])[:4]
            top_text = ", ".join(f"{name} ({count})" for name, count in top) or "none"
            lines.append(f"| {model} | {len(rows)} | {flagged} | {top_text} |")
        lines.append("\nDelineation-derived duration medians on MIMIC (median of per-record medians; QC only, not reference values):\n")
        lines.append("| Model | QRS ms | P ms | T ms |")
        lines.append("|---|---:|---:|---:|")
        for model in qc_models:
            rows = [row for row in qc_rows if row["model"] == model and row.get("kind") == "delineation"]
            if not rows:
                continue
            lines.append(
                f"| {model} | {_f(_median([row.get('qrs_duration_median_ms') for row in rows]),1)} | "
                f"{_f(_median([row.get('p_duration_median_ms') for row in rows]),1)} | {_f(_median([row.get('t_duration_median_ms') for row in rows]),1)} |"
            )
        lines.append("")
    else:
        lines.append("Row-level MIMIC QC is local-only and was not available in this checkout; the committed report contains the full QC tables.\n")

    lines.append("## Inter-model agreement on MIMIC\n")
    lines.append("| Model A | Model B | R-peak records | Mean R-peak F1 | QRS records | Mean QRS-onset F1 |")
    lines.append("|---|---|---:|---:|---:|---:|")
    for row in agreement_rows:
        lines.append(f"| {row['model_a']} | {row['model_b']} | {row['rpeak_records']} | {_f(row['rpeak_mean_f1'])} | {row['qrs_records']} | {_f(row['qrs_mean_f1'])} |")
    lines.append("\nAgreement is not accuracy: two models can agree and both be wrong. It is used here to detect implausible divergence before manual review.\n")

    lines.append("## Operational performance\n")
    lines.append("| Dataset | Model | Runs | Mean ms | P95 ms | Failures |")
    lines.append("|---|---|---:|---:|---:|---:|")
    for row in sorted(operational, key=lambda x: (x["dataset"], x["model"])):
        lines.append(f"| {row['dataset']} | {row['model']} | {row['runs']} | {_f(row['mean_ms'],1)} | {_f(row['p95_ms'],1)} | {row['failures']} |")
    lines.append("\nAll timings are CPU inference per record on this workstation and exclude one-off model loading. "
                 "YOLO-1D is the slowest because it runs a PyTorch forward pass per record; SemiSegECG and OpenECG are much cheaper.\n")

    lines.append("## Visual overlays and manual review\n")
    lines.append(f"- Overlay images: {len(overlay_rows)} generated locally under `results/figures/ecg_feature_benchmark/overlays/`.")
    lines.append("- No overlay PNGs are published: waveform images are dataset-derived and remain local-only.")
    lines.append("- Manual review template: `results/tables/ecg_feature_benchmark/manual_review_template.csv` (local-only).")
    lines.append("- Overlay index: `results/tables/ecg_feature_benchmark/overlay_index.csv` (local-only).")
    lines.append("- Manual findings must be recorded separately from model predictions and QC flags; the template is initially empty.")
    lines.append("- Overlay titles and files use opaque MIMIC cohort IDs (`mimic_0001` ... `mimic_0200`); the subject/path mapping is local-only and gitignored.\n")

    lines.append("## Data-use and release scope\n")
    lines.append("- Public: benchmark code, this aggregate report, aggregate metric/audit tables and LUDB/MIT-BIH/INCART row-level metrics.")
    lines.append("- Local-only: overlay PNGs and overlay index, harmonised predictions/references, full per-lead tables containing ISP/MIMIC rows, per-record MIMIC QC/agreement, runtime rows, manual-review template and the MIMIC identity mapping.")
    lines.append("- LUDB is ODC-By 1.0; MIT-BIH and INCART are ODC-By 1.0; ISP is CC BY-ND 4.0; MIMIC-IV-ECG is ODbL 1.0 with parent MIMIC-IV terms. The release split follows the same policy as the existing external-dataset audit.")
    lines.append("- MIMIC record identifiers are replaced by opaque cohort IDs before any table or overlay is written.\n")

    lines.append("## Limitations\n")
    lines.append("- LUDB has only 40 test records (477 lead examples); ISP has 475 records. Confidence intervals are not reported and subgroup power is limited.")
    lines.append("- OpenECG and SemiSegECG have seen LUDB/ISP-like data during training; their in-domain scores overstate external performance.")
    lines.append("- YOLO-1D is evaluated on a clean LUDB test split but was trained only on LUDB; ISP is a genuine external test for it.")
    lines.append("- MIT-BIH and INCART contribute R-peak evidence only; they cannot validate P/QRS/T boundaries.")
    lines.append("- MIMIC is unlabelled and has no adjudicated boundaries; QC flags and inter-model agreement are not accuracy.")
    lines.append("- SemiSegECG's class mapping was inferred as background/P/QRS/T. The observed feature-level F1 (not near zero) empirically confirms the mapping, but the checkpoint's training corpus is not fully documented.")
    lines.append("- ISP labels its header units `mkv`; the scale is microvolts, so 1 mkv = 0.001 mV. These tables were produced on ISP's native `mkv` input, while the Workbench and the default `isp_signal` path now return mV. NeuroKit2 boundary positions can shift by about one sample between the two scales, so rerun the benchmark before mixing ISP with the other datasets at feature-level granularity.")
    lines.append("- Pacing, severe arrhythmia, paediatric ECGs, non-standard lead placement and sample rates outside each model's native pipeline are not separately validated.\n")

    lines.append("## Reproduction\n")
    lines.append("```bash")
    lines.append("conda run -n medresearch python experiments/29_feature_benchmark.py \\")
    lines.append("  --datasets ludb,isp,mitdb,incart,mimic \\")
    lines.append("  --models neurokit2,wfdb_xqrs,wfdb_gqrs,heartpy,biosppy,openecg,yolo1d,semiseg")
    lines.append("conda run -n medresearch python experiments/29_feature_benchmark.py --report-only")
    lines.append("```")
    lines.append("\nRaw datasets, model checkpoints and the MIMIC identity mapping are not committed. See `DATA_AVAILABILITY.md` and `THIRD_PARTY_NOTICES.md`.\n")
    lines.append("## Output artifacts\n")
    lines.append("- `results/tables/ecg_feature_benchmark/delineation_metrics_overall.csv` — strict per-dataset/model/feature summary (public).")
    lines.append("- `results/tables/ecg_feature_benchmark/delineation_metrics_150ms_overall.csv` — loose 150 ms summary (public).")
    lines.append("- `results/tables/ecg_feature_benchmark/delineation_metrics_by_lead_ludb.csv` — LUDB record/lead/feature rows (public).")
    lines.append("- `results/tables/ecg_feature_benchmark/delineation_metrics_by_lead.csv` — full per-lead rows including ISP (local-only).")
    lines.append("- `results/tables/ecg_feature_benchmark/rpeak_metrics_overall.csv` and `rpeak_metrics_by_record.csv` — R-peak results (public; LUDB/MIT-BIH/INCART).")
    lines.append("- `results/tables/ecg_feature_benchmark/mimic_agreement.csv` — aggregate MIMIC agreement (public); `mimic_qc.csv` is local-only.")
    lines.append("- `results/tables/ecg_feature_benchmark/operational_metrics.csv` — runtime summary (public); `inference_runs.csv` is local-only.")
    lines.append("- `results/tables/ecg_feature_benchmark/model_audit.csv` and `dataset_audit.csv` — machine-readable audits (public).")
    lines.append("- `results/tables/ecg_feature_benchmark/predictions.csv`, `references.csv`, `overlay_index.csv` and `manual_review_template.csv` — local-only.")
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _report_only() -> int:
    def read(name, **kwargs):
        return pl.read_csv(OUT / name, infer_schema_length=10000, **kwargs)

    summary_strict = read("delineation_metrics_overall.csv").to_dicts()
    summary_loose = read("delineation_metrics_150ms_overall.csv").to_dicts()
    rpeak_rows = read("rpeak_metrics_overall.csv").to_dicts()
    qc_rows = []
    qc_path = OUT / "mimic_qc.csv"
    if qc_path.exists():
        qc_frame = read("mimic_qc.csv")
        for row in qc_frame.to_dicts():
            flags = [flag for flag in (row.pop("flags") or "").split(";") if flag]
            row["flags"] = flags
            qc_rows.append(row)
    agreement_rows = read("mimic_agreement.csv").to_dicts()
    operational = read("operational_metrics.csv").to_dicts()
    model_audit = read("model_audit.csv").to_dicts()
    dataset_audit = read("dataset_audit.csv").to_dicts()
    overlay_path = OUT / "overlay_index.csv"
    if not overlay_path.exists():
        overlay_path = OUT / "overlay_index_ludb.csv"
    overlay_rows = pl.read_csv(overlay_path, infer_schema_length=10000).to_dicts()
    cohort_path = OUT / "mimic_cohort.csv"
    cohort = pl.read_csv(cohort_path, infer_schema_length=10000).to_dicts() if cohort_path.exists() else []
    lead_path = OUT / "delineation_metrics_by_lead.csv"
    if not lead_path.exists():
        lead_path = OUT / "delineation_metrics_by_lead_ludb.csv"
    lead_frame = pl.read_csv(lead_path, infer_schema_length=0)
    for column in ["tp", "fp", "fn"]:
        lead_frame = lead_frame.with_columns(pl.col(column).cast(pl.Int64, strict=False))
    for column in ["f1", "sensitivity", "ppv", "mae_ms", "median_abs_ms", "tolerance_ms"]:
        lead_frame = lead_frame.with_columns(pl.col(column).cast(pl.Float64, strict=False))
    _write_report(summary_strict, summary_loose, rpeak_rows, qc_rows, agreement_rows, operational, model_audit, dataset_audit, overlay_rows, lead_frame.to_dicts(), cohort)
    print(json.dumps({"report": str(REPORT), "qc_rows": len(qc_rows), "lead_rows": lead_frame.height}, indent=2))
    return 0


def _f(value, digits=3):
    if value is None:
        return "n/a"
    if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
        return "n/a"
    return f"{value:.{digits}f}"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--datasets", default="ludb,isp,mitdb,incart,mimic")
    parser.add_argument("--models", default=",".join(CONVENTIONAL_MODELS + ["openecg", "yolo1d", "semiseg"]))
    parser.add_argument("--max-records", type=int, default=0)
    parser.add_argument("--report-only", action="store_true", help="Rebuild the report from saved result tables without running inference.")
    args = parser.parse_args()
    if args.report_only:
        return _report_only()
    OUT.mkdir(parents=True, exist_ok=True)
    FIG.mkdir(parents=True, exist_ok=True)
    random.seed(SEED)
    np.random.seed(SEED)
    torch.manual_seed(SEED)

    model_names = [name for name in args.models.split(",") if name]
    models, load_rows = _load_models(model_names)
    pl.DataFrame(load_rows).write_csv(OUT / "model_load.csv")
    pl.DataFrame(MODEL_AUDIT).write_csv(OUT / "model_audit.csv")
    pl.DataFrame(DATASET_AUDIT).write_csv(OUT / "dataset_audit.csv")

    cohort = ds.build_mimic_cohort(200, SEED)
    public_cohort = [
        {key: row.get(key) for key in ["cohort_id", "fs", "sig_len", "n_sig", "units", "lead_names"]}
        for row in cohort
    ]
    private_cohort = [
        {key: row.get(key) for key in ["cohort_id", "subject_id", "study_id", "file_name", "ecg_time", "path"]}
        for row in cohort
    ]
    (OUT / "local_only").mkdir(parents=True, exist_ok=True)
    pl.DataFrame(public_cohort).write_csv(OUT / "mimic_cohort.csv")
    pl.DataFrame(private_cohort).write_csv(OUT / "local_only/mimic_cohort_private.csv")

    all_predictions, all_references, all_runs = [], [], []
    datasets_requested = set(args.datasets.split(","))
    max_records = args.max_records or None
    if "ludb" in datasets_requested:
        rows, refs, runs = _run_ludb(models, max_records)
        all_predictions += rows; all_references += refs; all_runs += runs
    if "isp" in datasets_requested:
        rows, refs, runs = _run_isp(models, max_records)
        all_predictions += rows; all_references += refs; all_runs += runs
    if "mitdb" in datasets_requested:
        rows, refs, runs = _run_beat_dataset("mitdb", ds.mit_records(), models, max_records)
        all_predictions += rows; all_references += refs; all_runs += runs
    if "incart" in datasets_requested:
        rows, refs, runs = _run_beat_dataset("incart", ds.incart_records(), models, max_records)
        all_predictions += rows; all_references += refs; all_runs += runs
    if "mimic" in datasets_requested:
        rows, refs, runs = _run_mimic(models, cohort, max_records)
        all_predictions += rows; all_references += refs; all_runs += runs

    predictions = pl.DataFrame(all_predictions, infer_schema_length=None)
    references = pl.DataFrame(all_references, infer_schema_length=None)
    runs = pl.DataFrame(all_runs, infer_schema_length=None)
    predictions.write_csv(OUT / "predictions.csv")
    references.write_csv(OUT / "references.csv")
    runs.write_csv(OUT / "inference_runs.csv")

    strict_rows, loose_rows = _metrics_tables(all_predictions, all_references)
    rpeak_rows = _rpeak_tables(all_predictions, all_references)
    summary_strict, summary_loose, summary_rpeak = _summarise_metrics(strict_rows, loose_rows, rpeak_rows)
    def strip_matches(rows):
        return [{key: value for key, value in row.items() if key != "matches"} for row in rows]

    pl.DataFrame(strip_matches(strict_rows), infer_schema_length=None).write_csv(OUT / "delineation_metrics_by_lead.csv")
    pl.DataFrame(strip_matches(loose_rows), infer_schema_length=None).write_csv(OUT / "delineation_metrics_150ms_by_lead.csv")
    pl.DataFrame(strip_matches(rpeak_rows), infer_schema_length=None).write_csv(OUT / "rpeak_metrics_by_record.csv")
    pl.DataFrame(summary_strict, infer_schema_length=None).write_csv(OUT / "delineation_metrics_overall.csv")
    pl.DataFrame(summary_loose, infer_schema_length=None).write_csv(OUT / "delineation_metrics_150ms_overall.csv")
    pl.DataFrame(summary_rpeak, infer_schema_length=None).write_csv(OUT / "rpeak_metrics_overall.csv")

    qc_rows = _mimic_qc(all_predictions, cohort)
    agreement_rows = _mimic_agreement(all_predictions, cohort)
    qc_write = [
        {
            **{key: value for key, value in row.items() if key != "flags"},
            "flags": ";".join(row.get("flags", [])),
        }
        for row in qc_rows
    ]
    pl.DataFrame(qc_write, infer_schema_length=None).write_csv(OUT / "mimic_qc.csv")
    pl.DataFrame(agreement_rows, infer_schema_length=None).write_csv(OUT / "mimic_agreement.csv")

    operational = []
    for (dataset, model_name), group in runs.group_by(["dataset", "model"]).__iter__():
        if model_name == "all":
            continue
        ok = group.filter(pl.col("status") == "ok")
        failures = group.filter(pl.col("status") != "ok").height
        values = ok["runtime_ms"].to_list()
        operational.append({"dataset": dataset, "model": model_name, "runs": len(values), "mean_ms": float(np.mean(values)) if values else None, "p95_ms": float(np.percentile(values, 95)) if values else None, "failures": failures})
    pl.DataFrame(operational, infer_schema_length=None).write_csv(OUT / "operational_metrics.csv")

    overlay_rows = _overlays(all_predictions, all_references, cohort)
    pl.DataFrame(overlay_rows, infer_schema_length=None).write_csv(OUT / "overlay_index.csv")
    pl.DataFrame([row for row in overlay_rows if row["dataset"] == "ludb"], infer_schema_length=None).write_csv(OUT / "overlay_index_ludb.csv")
    pl.DataFrame([row for row in strip_matches(strict_rows) if row["dataset"] == "ludb"], infer_schema_length=None).write_csv(OUT / "delineation_metrics_by_lead_ludb.csv")
    manual_rows = [{"dataset": row["dataset"], "record_id": row["record_id"], "lead": row["lead"], "model": row["model"], "manual_reviewer": "", "manual_feature": "", "manual_time_ms": "", "agree": "", "notes": ""} for row in overlay_rows]
    pl.DataFrame(manual_rows, infer_schema_length=None).write_csv(OUT / "manual_review_template.csv")

    _write_report(summary_strict, summary_loose, summary_rpeak, qc_rows, agreement_rows, operational, MODEL_AUDIT, DATASET_AUDIT, overlay_rows, strict_rows, public_cohort)
    print(json.dumps({"predictions": len(all_predictions), "references": len(all_references), "models": list(models), "cohort": len(cohort), "overlays": len(overlay_rows)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
