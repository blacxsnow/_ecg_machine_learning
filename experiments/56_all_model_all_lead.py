#!/usr/bin/env python3
"""All-model, all-lead ECG benchmark: data generation stage.

Runs the five core models (XQRS, NeuroKit2, OpenECG, YOLO-1D, SemiSeg) and the
three baselines (GQRS, HeartPy, BioSPPy) on every available lead of:

  ludb    40 YOLO fold-0 test records, 12 leads, 10 s
  isp     475 records, 12 leads, 10 s (annotations integrated; R peak derived
          from QRS onset/offset with the project pooled alpha)
  mitdb   48 records x 6 windows, 2 leads per record
  incart  75 records x 6 windows, 12 leads
  mimic   5,000 records with a valid machine RR, 12 leads (HR reference only)

Two outputs per chunk:
  events_<dataset>_<i>.parquet  one row per detected event
  calls_<dataset>_<i>.parquet   exactly one row per model call, including
                                zero-detection and failed calls

Beat scoring is reported both ways:
  primary   reference-zone clipped (the established benchmark protocol)
  full      entire 10 s window (sensitivity analysis)

HR definitions per unit, from event RR intervals:
    hr_median = 60 / median(RR)
    hr_trace  = mean(60 / RR_i)
    hr_low    = 60 / max(RR)      (slowest beat)
    hr_high   = 60 / min(RR)      (fastest beat)

MIMIC has no beat reference; only `machine_hr` is used, as a separate
validation category. It is never duplicated into four reference quantities.

No optimisation is performed here.

Usage:
    python experiments/56_all_model_all_lead.py run --datasets ludb,mitdb,incart,isp
    python experiments/56_all_model_all_lead.py run --datasets mimic
    python experiments/56_all_model_all_lead.py analyze --datasets ludb,mitdb,incart,isp,mimic
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import random
import sys
import time
from collections import defaultdict
from pathlib import Path

import numpy as np
import polars as pl
import wfdb

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from ecg_ml.feature_bench import datasets as ds  # noqa: E402
from ecg_ml.feature_bench.models import build_model, YOLO_ROOT, SEMISEG_ROOT  # noqa: E402
from ecg_ml.feature_bench.metrics import match_times  # noqa: E402

OUT = PROJECT_ROOT / "results/tables/all_model_all_lead"
CACHE = OUT / "cache"
LOCAL = OUT / "local_only"
ALPHA_FIT = PROJECT_ROOT / "results/tables/qrs_rpeak_position/alpha_fit_excluding_benchmark_test.json"
MIT = PROJECT_ROOT / "datasets/mit-bih-arrhythmia-database-1.0.0"
INC = PROJECT_ROOT / "datasets/incartdb-1.0.0/files"
MIMIC = PROJECT_ROOT / "datasets/mimic-iv-ecg-1.0/mimic-iv-ecg-diagnostic-electrocardiogram-matched-subset-1.0"
PTBXL = PROJECT_ROOT / "datasets/ptb-xl-a-large-publicly-available-electrocardiography-dataset-1.0.3"
PTBXL_FEATURES = PROJECT_ROOT / "datasets/ptb-xl-a-comprehensive-electrocardiographic-feature-dataset-1.0.1/features/12sl_features.csv"

SEED = 20261213
N_MIMIC = 5_000
OFFSETS_S = (0, 300, 600, 900, 1200, 1500)
WINDOW_MS = 10_000.0
MATCH_MS = 100.0
MODELS = ("wfdb_xqrs", "neurokit2", "openecg", "yolo1d", "semiseg",
          "wfdb_gqrs", "heartpy", "biosppy")
RPEAK_MODELS = {"wfdb_xqrs", "neurokit2", "wfdb_gqrs", "heartpy", "biosppy"}
CHUNK = {"ludb": 10, "mitdb": 10, "incart": 5, "isp": 25, "mimic": 25,
         "mimic_eval": 25, "ptbxl": 25}
LUDB_SPLIT = YOLO_ROOT / "weights/ecg/splits/fold_0/test.txt"


# ------------------------------------------------------------------ helpers

def load_alpha() -> dict:
    return json.loads(ALPHA_FIT.read_text())


def _package_version(name: str) -> str:
    try:
        from importlib.metadata import version
        return version(name)
    except Exception:
        return ""


def build_provenance(datasets: list[str]) -> dict:
    """Structured model, preprocessing and environment provenance."""
    import torch

    import numpy
    import polars

    try:
        import heartpy
    except Exception:
        heartpy = None
    try:
        import biosppy
    except Exception:
        biosppy = None

    device = "cuda" if torch.cuda.is_available() else "cpu"
    yolo_dir = YOLO_ROOT / "weights/ecg"
    provenance = {
        "window_ms": WINDOW_MS,
        "match_ms": MATCH_MS,
        "datasets": datasets,
        "device": device,
        "python": sys.version.split()[0],
        "packages": {
            "numpy": numpy.__version__,
            "polars": polars.__version__,
            "torch": torch.__version__,
            "wfdb": _package_version("wfdb"),
            "neurokit2": _package_version("neurokit2"),
            "openecg": _package_version("openecg"),
            "heartpy": _package_version("heartpy"),
            "biosppy": _package_version("biosppy"),
            "scipy": _package_version("scipy"),
        },
        "models": {
            "wfdb_xqrs": {"checkpoint": "wfdb builtin", "preprocessing": "raw signal, native fs"},
            "wfdb_gqrs": {"checkpoint": "wfdb builtin", "preprocessing": "raw signal, native fs"},
            "neurokit2": {"checkpoint": "neurokit2 builtin", "preprocessing": "ecg_clean(neurokit)"},
            "heartpy": {"checkpoint": "heartpy builtin", "preprocessing": "raw signal, native fs"},
            "biosppy": {"checkpoint": "biosppy builtin", "preprocessing": "biosppy ecg internal"},
            "openecg": {"checkpoint": "bundled ONNX codec", "preprocessing": "resample 500 Hz"},
            "yolo1d": {"checkpoint": str(yolo_dir / "best.pt"),
                       "thresholds": str(yolo_dir / "thresholds.json"),
                       "preprocessing": "resample 500 Hz, fixed 5000 samples, z-score"},
            "semiseg": {"checkpoint": str(SEMISEG_ROOT / "checkpoints/resnet18_supervised.pth"),
                        "preprocessing": "resample 250 Hz, 0.67-40 Hz, fixed 2500 samples, z-score"},
        },
    }
    digest = hashlib.sha256(json.dumps(provenance, sort_keys=True).encode()).hexdigest()
    provenance["config_id"] = digest[:16]
    return provenance


def hr_metric_pairs(dataset: str):
    """Reference pairs for HR validation.

    MIMIC has one machine scalar, compared only with the central median-RR
    estimate. Labelled datasets compare each estimator with its own reference.
    """
    if dataset == "mimic":
        return [("median", "machine_hr")], "machine_hr"
    return ([("median", "ref_median"), ("trace", "ref_trace"),
             ("low", "ref_low"), ("high", "ref_high")], "reference_beats")


def classify_call(model_name: str, n_events: int, rpeak_n: int, qrs_n: int,
                  audit: dict, diagnostics: dict, failed: bool) -> dict:
    """Task-level status for one model call."""
    if failed:
        return {"inference_status": "failed", "detection_status": "failed",
                "delineation_status": "failed"}
    if model_name in RPEAK_MODELS:
        detection = "events" if n_events > 0 else "zero_detection"
        return {"inference_status": "complete", "detection_status": detection,
                "delineation_status": "not_applicable"}
    if model_name == "openecg":
        detection = "failed" if diagnostics.get("rpeak_error") else (
            "events" if rpeak_n > 0 else "zero_detection")
    else:
        detection = "events" if qrs_n > 0 else "zero_detection"
    pairs = audit.get("n_pairs") or 0
    unpaired = (audit.get("skipped_onsets") or 0) + (audit.get("unused_offsets") or 0)
    if pairs == 0:
        delineation = "zero_detection"
    elif unpaired:
        delineation = "partial"
    else:
        delineation = "complete"
    return {"inference_status": "complete", "detection_status": detection,
            "delineation_status": delineation}


def alpha_for(lead: str, fit: dict) -> float:
    key = {"mlii": "ii", "ml ii": "ii"}.get(str(lead).strip().lower(), str(lead).strip().lower())
    return float(fit["lead_median"].get(key, fit["pooled_median"]))


def pair_qrs_audit(onsets, offsets, min_ms: float = 30.0, max_ms: float = 300.0):
    """Pair QRS onsets/offsets one-to-one, bounded by the next onset.

    Returns (pairs, audit) where audit counts unmatched boundaries.
    """
    onsets = sorted(float(v) for v in onsets)
    offsets = sorted(float(v) for v in offsets)
    used = set()
    pairs = []
    skipped = 0
    for index, onset in enumerate(onsets):
        next_onset = onsets[index + 1] if index + 1 < len(onsets) else float("inf")
        candidates = [
            (i, off) for i, off in enumerate(offsets)
            if i not in used and off > onset
            and off - onset >= min_ms and off - onset <= max_ms
            and off < next_onset
        ]
        if candidates:
            i, off = candidates[0]
            used.add(i)
            pairs.append((onset, off))
        else:
            skipped += 1
    audit = {"n_onsets": len(onsets), "n_offsets": len(offsets),
             "n_pairs": len(pairs), "skipped_onsets": skipped,
             "unused_offsets": len(offsets) - len(used)}
    return pairs, audit


def flatline_run_fraction(values, fs: float, min_ms: float = 50.0) -> float:
    """Fraction of samples inside constant runs of at least ``min_ms``."""
    data = np.asarray(values, dtype=float)
    data = data[np.isfinite(data)]
    if data.size < 2:
        return 1.0
    changes = np.flatnonzero(np.diff(data) != 0)
    edges = np.concatenate(([-1], changes, [data.size - 1]))
    runs = np.diff(edges)
    minimum = max(2, int(round(min_ms * fs / 1000.0)))
    return float(runs[runs >= minimum].sum() / data.size)


def hr_values(times_ms) -> dict:
    values = np.sort(np.asarray(times_ms, dtype=float))
    out = {"n": int(values.size)}
    if values.size >= 2:
        rr = np.diff(values) / 1000.0
        rr = rr[(rr > 0.2) & (rr < 4.0)]
        if rr.size:
            out["median"] = float(60.0 / np.median(rr))
            out["trace"] = float(np.mean(60.0 / rr))
            out["low"] = float(60.0 / np.max(rr))
            out["high"] = float(60.0 / np.min(rr))
    return out


def match_events(predicted, reference, tolerance: float = MATCH_MS) -> dict:
    counts = match_times(predicted, reference, tolerance)
    errors = np.asarray([item[2] for item in counts["matches"]], dtype=float)
    return {"tp": counts["tp"], "fp": counts["fp"], "fn": counts["fn"],
            "mae": float(np.abs(errors).mean()) if errors.size else None,
            "bias": float(errors.mean()) if errors.size else None}


# ------------------------------------------------------------------ dataset units

def ludb_records() -> list[str]:
    return sorted({record for record, _ in ds.ludb_test_examples(LUDB_SPLIT)})


def select_mimic_rows(records: pl.DataFrame, measurements: pl.DataFrame,
                      n: int = N_MIMIC, seed: int = SEED) -> pl.DataFrame:
    """Deterministic one-ECG-per-subject selection.

    Rule: earliest ecg_time per subject, tie-broken by lowest study_id.
    Rows are sorted before sampling so the seed always yields the same cohort.
    """
    joined = records.join(measurements, on="study_id", how="inner")
    joined = joined.sort(["subject_id", "ecg_time", "study_id"])
    joined = joined.unique(subset=["subject_id"], keep="first")
    joined = joined.sort(["subject_id", "study_id"])
    sample = joined.sample(n=min(n, joined.height), seed=seed)
    return sample.sort(["subject_id", "study_id"])


def mimic_manifest() -> list[dict]:
    path = LOCAL / "mimic_5k_manifest.csv"
    hash_path = LOCAL / "mimic_5k_manifest.sha256"
    if path.exists() and hash_path.exists():
        return list(csv.DictReader(path.open()))
    records = pl.read_csv(MIMIC / "record_list.csv", infer_schema_length=10000,
                          columns=["subject_id", "study_id", "file_name", "ecg_time", "path"])
    mm = pl.read_csv(MIMIC / "machine_measurements.csv", infer_schema_length=10000)
    mm = mm.select([pl.col("study_id"),
                    pl.col("rr_interval").cast(pl.Float64, strict=False)])
    mm = mm.filter(pl.col("rr_interval").is_between(200.0, 3000.0))
    frame = select_mimic_rows(records, mm)
    rows = []
    for index, row in enumerate(frame.iter_rows(named=True), 1):
        rows.append({"cohort_id": f"mimic_{index:05d}", "subject_id": row["subject_id"],
                     "study_id": row["study_id"], "path": row["path"],
                     "file_name": row["file_name"], "ecg_time": str(row["ecg_time"]),
                     "rr_ms": float(row["rr_interval"]),
                     "ref_hr": 60000.0 / float(row["rr_interval"])})
    LOCAL.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    digest = hashlib.sha256(
        "\n".join(str(row["study_id"]) for row in rows).encode()).hexdigest()
    hash_path.write_text(digest + "\n")
    return rows


def mimic_eval_manifest() -> list[dict]:
    """Fresh 1,000 MIMIC records outside the existing 5,000 sample."""
    path = LOCAL / "mimic_eval_1k_manifest.csv"
    if path.exists():
        return list(csv.DictReader(path.open()))
    existing = {int(row["subject_id"]) for row in mimic_manifest()}
    records = pl.read_csv(MIMIC / "record_list.csv", infer_schema_length=10000,
                          columns=["subject_id", "study_id", "file_name", "ecg_time", "path"])
    mm = pl.read_csv(MIMIC / "machine_measurements.csv", infer_schema_length=10000)
    mm = mm.select([pl.col("study_id"), pl.col("rr_interval").cast(pl.Float64, strict=False)])
    mm = mm.filter(pl.col("rr_interval").is_between(200.0, 3000.0))
    frame = records.join(mm, on="study_id", how="inner")
    frame = frame.filter(~pl.col("subject_id").is_in(list(existing)))
    frame = frame.sort(["subject_id", "ecg_time", "study_id"]).unique(
        subset=["subject_id"], keep="first")
    frame = frame.sort(["subject_id", "study_id"]).sample(
        n=min(1000, frame.height), seed=SEED + 7).sort(["subject_id", "study_id"])
    rows = []
    for index, row in enumerate(frame.iter_rows(named=True), 1):
        rows.append({"cohort_id": f"mimic_eval_{index:04d}", "subject_id": row["subject_id"],
                     "study_id": row["study_id"], "path": row["path"],
                     "file_name": row["file_name"], "ecg_time": str(row["ecg_time"]),
                     "rr_ms": float(row["rr_interval"]),
                     "ref_hr": 60000.0 / float(row["rr_interval"])})
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    return rows


def ptbxl_manifest() -> list[dict]:
    """1,000 PTB-XL records, one per patient, stratified by 12SL HR band."""
    path = LOCAL / "ptbxl_eval_1k_manifest.csv"
    if path.exists():
        return list(csv.DictReader(path.open()))
    meta = pl.read_csv(PTBXL / "ptbxl_database.csv", infer_schema_length=10000,
                       columns=["ecg_id", "patient_id", "filename_hr", "scp_codes", "strat_fold"])
    feats = pl.read_csv(PTBXL_FEATURES, infer_schema_length=1000,
                        columns=["ecg_id", "HR__Global", "HR_Ventr_Global", "HR_Atrial_Global"])
    frame = meta.join(feats, on="ecg_id", how="inner")
    frame = frame.filter(pl.col("HR__Global").is_between(27.0, 214.0))
    frame = frame.with_columns(
        pl.when(pl.col("HR__Global") < 60).then(pl.lit("lt60"))
        .when(pl.col("HR__Global") < 100).then(pl.lit("60_100"))
        .when(pl.col("HR__Global") < 140).then(pl.lit("100_140"))
        .otherwise(pl.lit("ge140")).alias("hr_band"))
    frame = frame.sort(["patient_id", "ecg_id"]).unique(subset=["patient_id"], keep="first")
    bands = frame.group_by("hr_band").len().sort("hr_band")
    total = frame.height
    quotas = {row["hr_band"]: int(round(1000 * row["len"] / total))
              for row in bands.iter_rows(named=True)}
    chosen = []
    for band, quota in quotas.items():
        pool = frame.filter(pl.col("hr_band") == band).sort("ecg_id")
        take = min(quota, pool.height)
        chosen.append(pool.sample(n=take, seed=SEED + 11).sort("ecg_id"))
    selected = pl.concat(chosen)
    if selected.height < 1000:
        remaining = frame.join(selected, on="ecg_id", how="anti").sort("ecg_id")
        selected = pl.concat([selected, remaining.sample(
            n=min(1000 - selected.height, remaining.height), seed=SEED + 13)])
    selected = selected.head(1000).sort("ecg_id")
    rows = []
    for index, row in enumerate(selected.iter_rows(named=True), 1):
        rows.append({"cohort_id": f"ptbxl_{index:04d}", "ecg_id": row["ecg_id"],
                     "patient_id": row["patient_id"], "filename_hr": row["filename_hr"],
                     "scp_codes": row["scp_codes"], "strat_fold": row["strat_fold"],
                     "hr_global": float(row["HR__Global"]),
                     "hr_ventr": float(row["HR_Ventr_Global"]) if row["HR_Ventr_Global"] is not None else "",
                     "hr_atrial": float(row["HR_Atrial_Global"]) if row["HR_Atrial_Global"] is not None else "",
                     "ref_hr": float(row["HR__Global"]), "hr_band": row["hr_band"]})
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    return rows


def lead_items(names, max_leads: int | None = None):
    items = list(enumerate(names))
    return items[:max_leads] if max_leads else items


def iter_record_units(dataset: str, max_leads: int | None = None):
    """Yield (record, offset_s, lead, window_signal, fs, reference_ms, zone, ref_hr)."""
    if dataset == "ludb":
        for record in ludb_records():
            handle = wfdb.rdrecord(
                str(PROJECT_ROOT / "datasets/lobachevsky-university-electrocardiography-database-1.0.1/data"
                    / record))
            names = [str(n).strip().lower() for n in handle.sig_name]
            units = [str(u).strip() for u in (handle.units or [])]
            for index, lead in lead_items(names, max_leads):
                reference = ds.ludb_reference(record, lead)
                unit = units[index] if index < len(units) else ""
                yield record, 0, lead, handle.p_signal[:, index].astype(np.float64), float(handle.fs), \
                    list(reference.rpeaks_ms), reference.zone_ms, None, \
                    {"lead_units": unit, "unit_scale": 1.0, "source_split": "test",
                     "repair": "none"}
    elif dataset == "isp":
        for row in ds.isp_rows():
            path = (ds.ISP_ROOT / ("train_data" if row["split"] == "train" else "test_data")
                    / str(row["file_name"]))
            handle = wfdb.rdrecord(str(path))
            units = [str(u).strip() for u in (handle.units or [])]
            reference = ds.isp_reference(row, "ii")
            onsets = reference.waves.get("QRS_onset", [])
            offsets = reference.waves.get("QRS_offset", [])
            if len(onsets) != len(offsets):
                raise ValueError(f"ISP {row['file_name']}: unmatched QRS boundaries")
            pooled_alpha = float(load_alpha()["pooled_median"])
            peaks = [onset + pooled_alpha * (offset - onset)
                     for onset, offset in zip(onsets, offsets)]
            key = f"{row['split']}:{row['file_name']}"
            names = [str(n).strip().lower() for n in handle.sig_name]
            for index, lead in lead_items(names, max_leads):
                scale = ds.isp_lead_scale(units, index)
                signal = handle.p_signal[:, index].astype(np.float64) * scale
                yield key, 0, lead, signal, float(handle.fs), peaks, \
                    (0.0, float(signal.size * 1000.0 / handle.fs)), None, \
                    {"lead_units": units[index] if index < len(units) else "",
                     "unit_scale": scale, "source_split": row["split"],
                     "repair": "unit_scale" if scale != 1.0 else "none"}
    elif dataset in {"mitdb", "incart"}:
        ids = ds.mit_records() if dataset == "mitdb" else ds.incart_records()
        for record in ids:
            path = (MIT / record) if dataset == "mitdb" else (INC / record)
            handle = wfdb.rdrecord(str(path))
            fs = float(handle.fs)
            ann = wfdb.rdann(str(path), "atr")
            beats = np.array([s * 1000.0 / fs for s, sym in zip(ann.sample, ann.symbol)
                              if sym in ds.BEAT_SYMBOLS])
            duration = handle.p_signal.shape[0] * 1000.0 / fs
            for offset in OFFSETS_S:
                start = offset * 1000.0
                if start + WINDOW_MS > duration + 1e-6:
                    continue
                refs = beats[(beats >= start) & (beats < start + WINDOW_MS)] - start
                a = int(round(start * fs / 1000.0))
                b = a + int(round(WINDOW_MS * fs / 1000.0))
                names = [str(n).strip() for n in handle.sig_name]
                units = [str(u).strip() for u in (handle.units or [])]
                for index, lead in lead_items(names, max_leads):
                    yield record, offset, lead, handle.p_signal[a:b, index].astype(np.float64), fs, \
                        list(refs), (0.0, WINDOW_MS), None, \
                        {"lead_units": units[index] if index < len(units) else "",
                         "unit_scale": 1.0, "source_split": dataset, "repair": "none"}
    elif dataset == "mimic":
        for row in mimic_manifest():
            handle = wfdb.rdrecord(str(MIMIC / row["path"]))
            fs = float(handle.fs)
            b = min(handle.p_signal.shape[0], int(round(10.0 * fs)))
            names = [str(n).strip() for n in handle.sig_name]
            units = [str(u).strip() for u in (handle.units or [])]
            for index, lead in lead_items(names, max_leads):
                yield row["cohort_id"], 0, lead, handle.p_signal[:b, index].astype(np.float64), fs, \
                    [], None, float(row["ref_hr"]), \
                    {"lead_units": units[index] if index < len(units) else "",
                     "unit_scale": 1.0, "source_split": "cohort", "repair": "truncate_10s"}
    elif dataset == "mimic_eval":
        for row in mimic_eval_manifest():
            handle = wfdb.rdrecord(str(MIMIC / row["path"]))
            fs = float(handle.fs)
            b = min(handle.p_signal.shape[0], int(round(10.0 * fs)))
            names = [str(n).strip() for n in handle.sig_name]
            units = [str(u).strip() for u in (handle.units or [])]
            for index, lead in lead_items(names, max_leads):
                yield row["cohort_id"], 0, lead, handle.p_signal[:b, index].astype(np.float64), fs, \
                    [], None, float(row["ref_hr"]), \
                    {"lead_units": units[index] if index < len(units) else "",
                     "unit_scale": 1.0, "source_split": "cohort", "repair": "truncate_10s"}
    elif dataset == "ptbxl":
        for row in ptbxl_manifest():
            handle = wfdb.rdrecord(str(PTBXL / row["filename_hr"]))
            fs = float(handle.fs)
            b = min(handle.p_signal.shape[0], int(round(10.0 * fs)))
            names = [str(n).strip() for n in handle.sig_name]
            units = [str(u).strip() for u in (handle.units or [])]
            for index, lead in lead_items(names, max_leads):
                yield row["ecg_id"], 0, lead, handle.p_signal[:b, index].astype(np.float64), fs, \
                    [], None, float(row["ref_hr"]), \
                    {"lead_units": units[index] if index < len(units) else "",
                     "unit_scale": 1.0, "source_split": str(row["strat_fold"]), "repair": "none"}
    else:
        raise ValueError(dataset)


# ------------------------------------------------------------------ inference

def run_scope_signature(datasets, max_records, max_leads, max_models, models_to_run) -> str:
    """Signature of the inference scope; prevents cache mixing across runs."""
    payload = {
        "datasets": list(datasets), "max_records": max_records,
        "max_leads": max_leads, "max_models": max_models,
        "models": list(models_to_run), "offsets_s": list(OFFSETS_S),
        "window_ms": WINDOW_MS, "match_ms": MATCH_MS,
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()[:12]


def cache_root(tag: str = "") -> Path:
    return CACHE / tag if tag else CACHE


def chunk_files(dataset: str, index: int, tag: str = "") -> tuple[Path, Path]:
    root = cache_root(tag)
    return (root / f"events_{dataset}_{index:04d}.parquet",
            root / f"calls_{dataset}_{index:04d}.parquet")


def iter_chunks(dataset: str, size: int, max_records: int | None = None,
                max_leads: int | None = None):
    chunk = []
    current = None
    records = 0
    for unit in iter_record_units(dataset, max_leads):
        if current is None:
            current = unit[0]
            records = 1
        elif unit[0] != current:
            if max_records is not None and records >= max_records:
                break
            if records % size == 0:
                yield chunk
                chunk = []
            current = unit[0]
            records += 1
        chunk.append(unit)
    if chunk:
        yield chunk


def predict_events(model_name: str, model, signal, fs, lead, alpha):
    """Return (events, audit) for one model call."""
    model.last_diagnostics = {}
    features = model.predict(signal, fs, lead)
    events = []
    audit = {"skipped_onsets": None, "unused_offsets": None}
    if model_name in RPEAK_MODELS:
        for feature in features:
            if feature.feature == "R_peak":
                events.append(("rpeak", float(feature.time_ms)))
    elif model_name == "openecg":
        for feature in features:
            if feature.feature == "R_peak":
                events.append(("rpeak", float(feature.time_ms)))
        onsets = [float(f.time_ms) for f in features if f.feature == "QRS_onset"]
        offsets = [float(f.time_ms) for f in features if f.feature == "QRS_offset"]
        pairs, audit = pair_qrs_audit(onsets, offsets)
        for onset, off in pairs:
            events.append(("qrs_estimate", onset + alpha * (off - onset)))
    else:
        onsets = [float(f.time_ms) for f in features if f.feature == "QRS_onset"]
        offsets = [float(f.time_ms) for f in features if f.feature == "QRS_offset"]
        pairs, audit = pair_qrs_audit(onsets, offsets)
        for onset, off in pairs:
            events.append(("qrs_estimate", onset + alpha * (off - onset)))
    return events, audit


def run(datasets: list[str], max_records: int | None = None, max_leads: int | None = None,
        max_models: int | None = None, tag: str = "") -> int:
    CACHE.mkdir(parents=True, exist_ok=True)
    cache_root(tag).mkdir(parents=True, exist_ok=True)
    LOCAL.mkdir(parents=True, exist_ok=True)
    fit = load_alpha()
    import torch

    torch.set_num_threads(2)
    models_to_run = list(MODELS[:max_models] if max_models else MODELS)
    models = {}
    for name in models_to_run:
        model = build_model(name)
        if hasattr(model, "_load"):
            model._load()
        elif hasattr(model, "_get_codec"):
            model._get_codec()
        models[name] = model

    provenance = build_provenance(datasets)
    config_id = provenance["config_id"]
    scope = {
        "scope_signature": run_scope_signature(datasets, max_records, max_leads,
                                               max_models, models_to_run),
        "config_id": config_id,
        "datasets": datasets, "max_records": max_records, "max_leads": max_leads,
        "max_models": max_models, "models": models_to_run,
    }
    run_meta = cache_root(tag) / "run.json"
    if run_meta.exists():
        previous = json.loads(run_meta.read_text(encoding="utf-8"))
        if (previous.get("scope_signature") != scope["scope_signature"]
                or previous.get("config_id") != config_id):
            raise SystemExit(
                "cache tag contains a different run scope or configuration: "
                f"tag={tag!r}. Use a new --cache-tag or remove the cache directory.")
    else:
        run_meta.write_text(json.dumps(scope, indent=2) + "\n", encoding="utf-8")
    (cache_root(tag) / "provenance.json").write_text(
        json.dumps(provenance, indent=2) + "\n", encoding="utf-8")

    for dataset in datasets:
        print(f"=== {dataset} ===", flush=True)
        for chunk_index, chunk in enumerate(iter_chunks(dataset, CHUNK[dataset], max_records, max_leads)):
            event_path, call_path = chunk_files(dataset, chunk_index, tag)
            signal_path = cache_root(tag) / f"signals_{dataset}_{chunk_index:04d}.parquet"
            if event_path.exists() and call_path.exists() and signal_path.exists():
                print(f"  chunk {chunk_index + 1} cached", flush=True)
                continue
            event_rows = []
            call_rows = []
            signal_rows = []
            started_chunk = time.perf_counter()
            seen_records = set()
            for record, offset, lead, signal, fs, reference_ms, zone, _ref_hr, meta in chunk:
                seen_records.add(record)
                values = np.asarray(signal, dtype=float)
                finite = values[np.isfinite(values)]
                signal_rows.append({
                    "dataset": dataset, "record": record, "offset_s": offset, "lead": lead,
                    "fs": float(fs), "n_samples": int(values.size),
                    "lead_units": meta.get("lead_units", ""),
                    "unit_scale": float(meta.get("unit_scale", 1.0)),
                    "source_split": meta.get("source_split", ""),
                    "repair": meta.get("repair", "none"),
                    "nonfinite_samples": int(values.size - finite.size),
                    "flatline_fraction": flatline_run_fraction(values, fs),
                })
                alpha = alpha_for(lead, fit)
                for model_name in models_to_run:
                    started = time.perf_counter()
                    diagnostics = {}
                    try:
                        events, audit = predict_events(model_name, models[model_name], signal, fs, lead, alpha)
                        status = "ok"
                        diagnostics = getattr(models[model_name], "last_diagnostics", {}) or {}
                    except Exception as exc:
                        events = []
                        audit = {"skipped_onsets": None, "unused_offsets": None,
                                 "n_pairs": 0}
                        status = f"error:{type(exc).__name__}"
                    runtime_ms = (time.perf_counter() - started) * 1000.0
                    rpeak_n = sum(1 for kind, _ in events if kind == "rpeak")
                    qrs_n = len(events) - rpeak_n
                    states = classify_call(model_name, len(events), rpeak_n, qrs_n,
                                           audit, diagnostics, status != "ok")
                    call_rows.append({
                        "dataset": dataset, "record": record, "offset_s": offset, "lead": lead,
                        "model": model_name, "config_id": config_id,
                        "status": status, **states,
                        "error": diagnostics.get("error", ""),
                        "n_events": len(events), "n_rpeaks": rpeak_n, "n_qrs_events": qrs_n,
                        "unpaired_onsets": audit.get("skipped_onsets"),
                        "unpaired_offsets": audit.get("unused_offsets"),
                        "rpeak_error": diagnostics.get("rpeak_error", ""),
                        "delineation_error": diagnostics.get("delineation_error", ""),
                        "runtime_ms": runtime_ms,
                    })
                    for event_index, (kind, time_ms) in enumerate(events):
                        event_rows.append({"dataset": dataset, "record": record, "offset_s": offset,
                                           "lead": lead, "model": model_name, "kind": kind,
                                           "event_index": event_index, "time_ms": time_ms})
            event_schema = {"dataset": pl.Utf8, "record": pl.Utf8, "offset_s": pl.Int64,
                            "lead": pl.Utf8, "model": pl.Utf8, "kind": pl.Utf8,
                            "event_index": pl.Int64, "time_ms": pl.Float64}
            call_schema = {"dataset": pl.Utf8, "record": pl.Utf8, "offset_s": pl.Int64,
                           "lead": pl.Utf8, "model": pl.Utf8, "config_id": pl.Utf8,
                           "status": pl.Utf8, "inference_status": pl.Utf8,
                           "detection_status": pl.Utf8, "delineation_status": pl.Utf8,
                           "error": pl.Utf8, "n_events": pl.Int64, "n_rpeaks": pl.Int64,
                           "n_qrs_events": pl.Int64,
                           "unpaired_onsets": pl.Int64, "unpaired_offsets": pl.Int64,
                           "rpeak_error": pl.Utf8, "delineation_error": pl.Utf8,
                           "runtime_ms": pl.Float64}
            signal_schema = {"dataset": pl.Utf8, "record": pl.Utf8, "offset_s": pl.Int64,
                             "lead": pl.Utf8, "fs": pl.Float64, "n_samples": pl.Int64,
                             "lead_units": pl.Utf8, "unit_scale": pl.Float64,
                             "source_split": pl.Utf8, "repair": pl.Utf8,
                             "nonfinite_samples": pl.Int64, "flatline_fraction": pl.Float64}
            pl.DataFrame(event_rows, schema=event_schema).write_parquet(event_path)
            pl.DataFrame(call_rows, schema=call_schema).write_parquet(call_path)
            pl.DataFrame(signal_rows, schema=signal_schema).write_parquet(signal_path)
            elapsed = time.perf_counter() - started_chunk
            print(f"  chunk {chunk_index + 1} done in {elapsed:.1f}s "
                  f"({len(event_rows)} events, {len(call_rows)} calls, "
                  f"{len(seen_records)} records)", flush=True)
    return 0


# ------------------------------------------------------------------ analysis

def reference_lookup(dataset: str):
    """Return a callable (record, offset, lead) -> (ref_ms, zone_ms, machine_hr)."""
    fit = load_alpha()
    cache = {}
    if dataset in {"mitdb", "incart"}:
        paths = {record: (MIT / record) if dataset == "mitdb" else (INC / record)
                 for record in (ds.mit_records() if dataset == "mitdb" else ds.incart_records())}
        fs_of = {"mitdb": 360.0, "incart": 257.0}
        beats = {}

        def lookup(record, offset, lead):
            if record not in beats:
                ann = wfdb.rdann(str(paths[record]), "atr")
                fs = fs_of[dataset]
                beats[record] = np.array([s * 1000.0 / fs for s, sym in zip(ann.sample, ann.symbol)
                                          if sym in ds.BEAT_SYMBOLS])
            start = offset * 1000.0
            values = beats[record]
            ref = values[(values >= start) & (values < start + WINDOW_MS)] - start
            return ref, (0.0, WINDOW_MS), None
        return lookup

    if dataset == "ludb":
        def lookup(record, offset, lead):
            key = (record, lead)
            if key not in cache:
                reference = ds.ludb_reference(record, lead)
                cache[key] = (np.asarray(reference.rpeaks_ms, dtype=float), reference.zone_ms)
            return cache[key][0], cache[key][1], None
        return lookup

    if dataset == "isp":
        rows = {f"{row['split']}:{row['file_name']}": row for row in ds.isp_rows()}
        pooled = float(fit["pooled_median"])

        def lookup(record, offset, lead):
            if record not in cache:
                reference = ds.isp_reference(rows[record], "ii")
                onsets = reference.waves.get("QRS_onset", [])
                offsets = reference.waves.get("QRS_offset", [])
                peaks = np.array([o + pooled * (q - o) for o, q in zip(onsets, offsets)], dtype=float)
                cache[record] = (peaks, reference.zone_ms)
            return cache[record][0], cache[record][1], None
        return lookup

    if dataset == "mimic":
        manifest = {row["cohort_id"]: float(row["ref_hr"]) for row in mimic_manifest()}

        def lookup(record, offset, lead):
            return np.array([]), None, manifest.get(record)
        return lookup

    if dataset == "mimic_eval":
        manifest = {row["cohort_id"]: float(row["ref_hr"]) for row in mimic_eval_manifest()}

        def lookup(record, offset, lead):
            return np.array([]), None, manifest.get(record)
        return lookup

    if dataset == "ptbxl":
        manifest = {str(row["ecg_id"]): float(row["ref_hr"]) for row in ptbxl_manifest()}

        def lookup(record, offset, lead):
            return np.array([]), None, manifest.get(str(record))
        return lookup

    raise ValueError(dataset)


MODEL_KINDS = {
    "wfdb_xqrs": ("rpeak",), "neurokit2": ("rpeak",), "wfdb_gqrs": ("rpeak",),
    "heartpy": ("rpeak",), "biosppy": ("rpeak",),
    "openecg": ("rpeak", "qrs_estimate"),
    "yolo1d": ("qrs_estimate",), "semiseg": ("qrs_estimate",),
}


def analyze(datasets: list[str], tag: str = "") -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    LOCAL.mkdir(parents=True, exist_ok=True)
    root = cache_root(tag)
    beat_frames = []
    hr_metric_frames = []
    coverage_frames = []
    signal_qc_frames = []

    for dataset in datasets:
        event_files = sorted(root.glob(f"events_{dataset}_*.parquet"))
        call_files = sorted(root.glob(f"calls_{dataset}_*.parquet"))
        if not call_files:
            print(f"{dataset}: no cache files", flush=True)
            continue
        events = (pl.concat([pl.read_parquet(path) for path in event_files])
                  if event_files else pl.DataFrame(schema={"dataset": pl.Utf8, "record": pl.Utf8,
                                                           "offset_s": pl.Int64, "lead": pl.Utf8,
                                                           "model": pl.Utf8, "kind": pl.Utf8,
                                                           "event_index": pl.Int64,
                                                           "time_ms": pl.Float64}))
        calls = pl.concat([pl.read_parquet(path) for path in call_files])
        lookup = reference_lookup(dataset)
        etimes = defaultdict(list)
        for row in events.iter_rows(named=True):
            etimes[(row["record"], int(row["offset_s"]), row["lead"],
                    row["model"], row["kind"])].append(float(row["time_ms"]))

        derived_dir = root / "derived"
        derived_dir.mkdir(parents=True, exist_ok=True)
        for call_path in call_files:
            chunk_calls = pl.read_parquet(call_path)
            stem = call_path.stem.replace(f"calls_{dataset}_", "")
            beat_rows = []
            hr_rows = []
            ref_cache = {}
            for call in chunk_calls.iter_rows(named=True):
                record = call["record"]
                offset = int(call["offset_s"])
                lead = call["lead"]
                model = call["model"]
                key = (record, offset, lead)
                if key not in ref_cache:
                    ref_cache[key] = lookup(record, offset, lead)
                ref, zone, machine_hr = ref_cache[key]
                for kind in MODEL_KINDS.get(model, ("rpeak",)):
                    times = etimes.get((record, offset, lead, model, kind), [])
                    pred_all = sorted(times)
                    if zone is not None:
                        pred_zone = [t for t in pred_all if zone[0] <= t <= zone[1]]
                        ref_zone = ref[(ref >= zone[0]) & (ref <= zone[1])] if ref.size else ref
                    else:
                        pred_zone, ref_zone = pred_all, ref
                    if ref.size:
                        primary = match_events(pred_zone, ref_zone)
                        full = match_events(pred_all, ref)
                        beat_rows.append({"dataset": dataset, "record": record, "offset_s": offset,
                                          "lead": lead, "model": model, "kind": kind,
                                          "n_ref": int(ref.size), "n_ref_zone": int(ref_zone.size),
                                          "tp": primary["tp"], "fp": primary["fp"],
                                          "fn": primary["fn"],
                                          "mae": primary["mae"], "bias": primary["bias"],
                                          "tp_full": full["tp"], "fp_full": full["fp"],
                                          "fn_full": full["fn"]})
                    pred_hr = hr_values(pred_zone)
                    row = {"dataset": dataset, "record": record, "offset_s": offset, "lead": lead,
                           "model": model, "kind": kind,
                           "pred_n": pred_hr.get("n", 0),
                           "machine_hr": machine_hr,
                           "call_status": call["status"]}
                    for metric in ("median", "trace", "low", "high"):
                        row[f"pred_{metric}"] = pred_hr.get(metric)
                    if ref.size:
                        ref_hr = hr_values(ref_zone)
                        row["ref_n"] = ref_hr.get("n", 0)
                        for metric in ("median", "trace", "low", "high"):
                            row[f"ref_{metric}"] = ref_hr.get(metric)
                    hr_rows.append(row)
            if beat_rows:
                pl.DataFrame(beat_rows).write_parquet(derived_dir / f"{dataset}_{stem}_beat.parquet")
            if hr_rows:
                pl.DataFrame(hr_rows).write_parquet(derived_dir / f"{dataset}_{stem}_hr.parquet")

        target_dir = LOCAL if dataset in {"isp", "mimic"} else OUT
        beat_parts = sorted(derived_dir.glob(f"{dataset}_*_beat.parquet"))
        if beat_parts:
            beat = pl.concat([pl.read_parquet(path) for path in beat_parts])
            beat.write_csv(target_dir / f"beat_units_{dataset}.csv")
            beat_frames.append(beat)
            by_record = beat.group_by(["dataset", "record", "model", "kind"]).agg([
                pl.col("tp").sum(), pl.col("fp").sum(), pl.col("fn").sum()]).with_columns([
                (pl.col("tp") / (pl.col("tp") + pl.col("fn"))).alias("sensitivity"),
                (pl.col("tp") / (pl.col("tp") + pl.col("fp"))).alias("ppv"),
                (2 * pl.col("tp") / (2 * pl.col("tp") + pl.col("fp") + pl.col("fn"))).alias("f1")])
            by_record.write_csv(target_dir / f"beat_metrics_by_record_{dataset}.csv")

        hr_parts = sorted(derived_dir.glob(f"{dataset}_*_hr.parquet"))
        if hr_parts:
            hr_frame = pl.concat([pl.read_parquet(path) for path in hr_parts])
            hr_frame.write_csv(target_dir / f"hr_units_{dataset}.csv")
            metrics, reference_type = hr_metric_pairs(dataset)
            for metric, reference_col in metrics:
                if reference_col not in hr_frame.columns:
                    continue
                valid = hr_frame.filter(pl.col(f"pred_{metric}").is_not_null() &
                                        pl.col(reference_col).is_not_null()).with_columns(
                    (pl.col(f"pred_{metric}") - pl.col(reference_col)).alias("error"))
                if valid.height == 0:
                    continue
                per_lead = valid.group_by(["dataset", "lead", "model", "kind"]).agg([
                    pl.len().alias("n"),
                    pl.col("error").abs().mean().alias("mae"),
                    (pl.col("error") ** 2).mean().sqrt().alias("rmse"),
                    pl.col("error").mean().alias("bias"),
                    (pl.col("error").mean() - 1.96 * pl.col("error").std()).alias("loa_low"),
                    (pl.col("error").mean() + 1.96 * pl.col("error").std()).alias("loa_high"),
                ]).with_columns(pl.lit(metric).alias("hr_metric"),
                                pl.lit(reference_type).alias("reference_type"),
                                pl.lit("lead").alias("level"))
                pooled = valid.group_by(["dataset", "model", "kind"]).agg([
                    pl.len().alias("n"),
                    pl.col("error").abs().mean().alias("mae"),
                    (pl.col("error") ** 2).mean().sqrt().alias("rmse"),
                    pl.col("error").mean().alias("bias"),
                    (pl.col("error").mean() - 1.96 * pl.col("error").std()).alias("loa_low"),
                    (pl.col("error").mean() + 1.96 * pl.col("error").std()).alias("loa_high"),
                ]).with_columns(pl.lit(metric).alias("hr_metric"),
                                pl.lit(reference_type).alias("reference_type"),
                                pl.lit("pooled").alias("level"))
                hr_metric_frames.extend([per_lead, pooled])

        coverage = calls.group_by(["dataset", "model"]).agg([
            pl.len().alias("calls"),
            (pl.col("inference_status") == "complete").sum().alias("inference_complete"),
            (pl.col("inference_status") == "failed").sum().alias("inference_failed"),
            (pl.col("detection_status") == "events").sum().alias("detection_events"),
            (pl.col("detection_status") == "zero_detection").sum().alias("detection_zero"),
            (pl.col("detection_status") == "failed").sum().alias("detection_failed"),
            (pl.col("delineation_status") == "complete").sum().alias("delineation_complete"),
            (pl.col("delineation_status") == "partial").sum().alias("delineation_partial"),
            (pl.col("delineation_status") == "zero_detection").sum().alias("delineation_zero"),
            (pl.col("delineation_status") == "failed").sum().alias("delineation_failed"),
            (pl.col("delineation_status") == "not_applicable").sum().alias("delineation_na"),
            (pl.col("n_events") == 0).sum().alias("zero_event_calls"),
            pl.col("runtime_ms").median().alias("median_ms"),
            pl.col("runtime_ms").sum().alias("total_ms"),
        ])
        coverage_frames.append(coverage)

        signal_files = sorted(root.glob(f"signals_{dataset}_*.parquet"))
        if signal_files:
            signals = pl.concat([pl.read_parquet(path) for path in signal_files])
            signal_qc_frames.append(signals.group_by("dataset").agg([
                pl.len().alias("lead_windows"),
                (pl.col("unit_scale") != 1.0).sum().alias("unit_scaled_windows"),
                (pl.col("nonfinite_samples") > 0).sum().alias("windows_with_nonfinite"),
                (pl.col("flatline_fraction") > 0.5).sum().alias("flatline_windows"),
                pl.col("nonfinite_samples").sum().alias("nonfinite_samples"),
            ]))

    if beat_frames:
        beat = pl.concat(beat_frames, how="diagonal_relaxed")
        beat.write_csv(LOCAL / "beat_units_all.csv")
        for prefix, columns in (("", ("tp", "fp", "fn")),
                                ("full_", ("tp_full", "fp_full", "fn_full"))):
            per_lead = beat.group_by(["dataset", "lead", "model", "kind"]).agg([
                pl.col(c).sum() for c in columns]).with_columns([
                (pl.col(columns[0]) / (pl.col(columns[0]) + pl.col(columns[2]))).alias("sensitivity"),
                (pl.col(columns[0]) / (pl.col(columns[0]) + pl.col(columns[1]))).alias("ppv"),
                (2 * pl.col(columns[0]) / (2 * pl.col(columns[0]) + pl.col(columns[1])
                                           + pl.col(columns[2]))).alias("f1")])
            per_lead.write_csv(OUT / (f"beat_metrics_by_lead{'_' + prefix.rstrip('_') if prefix else ''}.csv"))
            pooled = beat.group_by(["dataset", "model", "kind"]).agg([
                pl.col(c).sum() for c in columns]).with_columns([
                (pl.col(columns[0]) / (pl.col(columns[0]) + pl.col(columns[2]))).alias("sensitivity"),
                (pl.col(columns[0]) / (pl.col(columns[0]) + pl.col(columns[1]))).alias("ppv"),
                (2 * pl.col(columns[0]) / (2 * pl.col(columns[0]) + pl.col(columns[1])
                                           + pl.col(columns[2]))).alias("f1")])
            pooled.write_csv(OUT / (f"beat_metrics_pooled{'_' + prefix.rstrip('_') if prefix else ''}.csv"))
    if hr_metric_frames:
        pl.concat(hr_metric_frames, how="diagonal_relaxed").write_csv(OUT / "hr_metrics.csv")
    if coverage_frames:
        coverage = pl.concat(coverage_frames, how="diagonal_relaxed")
        coverage.write_csv(OUT / "coverage.csv")
        coverage.select(["dataset", "model", "calls", "median_ms", "total_ms"]).write_csv(OUT / "runtime.csv")
    if signal_qc_frames:
        pl.concat(signal_qc_frames, how="diagonal_relaxed").write_csv(OUT / "signal_qc.csv")
    print("wrote analysis tables to", OUT)
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    run_p = sub.add_parser("run")
    run_p.add_argument("--datasets", default="ludb,mitdb,incart,isp")
    run_p.add_argument("--max-records", type=int, default=None)
    run_p.add_argument("--max-leads", type=int, default=None)
    run_p.add_argument("--max-models", type=int, default=None)
    run_p.add_argument("--cache-tag", default="")
    ana_p = sub.add_parser("analyze")
    ana_p.add_argument("--datasets", default="ludb,mitdb,incart,isp,mimic")
    ana_p.add_argument("--cache-tag", default="")
    args = parser.parse_args()
    datasets = [d.strip() for d in args.datasets.split(",") if d.strip()]
    if args.command == "run":
        return run(datasets, args.max_records, args.max_leads, args.max_models, args.cache_tag)
    return analyze(datasets, args.cache_tag)


if __name__ == "__main__":
    raise SystemExit(main())
