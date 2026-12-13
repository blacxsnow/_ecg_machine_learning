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
from scipy.optimize import linear_sum_assignment

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from ecg_ml.feature_bench import datasets as ds  # noqa: E402
from ecg_ml.feature_bench.models import build_model, YOLO_ROOT  # noqa: E402

OUT = PROJECT_ROOT / "results/tables/all_model_all_lead"
CACHE = OUT / "cache"
LOCAL = OUT / "local_only"
ALPHA_FIT = PROJECT_ROOT / "results/tables/qrs_rpeak_position/alpha_fit_excluding_benchmark_test.json"
MIT = PROJECT_ROOT / "datasets/mit-bih-arrhythmia-database-1.0.0"
INC = PROJECT_ROOT / "datasets/incartdb-1.0.0/files"
MIMIC = PROJECT_ROOT / "datasets/mimic-iv-ecg-1.0/mimic-iv-ecg-diagnostic-electrocardiogram-matched-subset-1.0"

SEED = 20261213
N_MIMIC = 5_000
OFFSETS_S = (0, 300, 600, 900, 1200, 1500)
WINDOW_MS = 10_000.0
MATCH_MS = 100.0
MODELS = ("wfdb_xqrs", "neurokit2", "openecg", "yolo1d", "semiseg",
          "wfdb_gqrs", "heartpy", "biosppy")
RPEAK_MODELS = {"wfdb_xqrs", "neurokit2", "wfdb_gqrs", "heartpy", "biosppy"}
CHUNK = {"ludb": 10, "mitdb": 10, "incart": 5, "isp": 25, "mimic": 25}
LUDB_SPLIT = YOLO_ROOT / "weights/ecg/splits/fold_0/test.txt"


# ------------------------------------------------------------------ helpers

def load_alpha() -> dict:
    return json.loads(ALPHA_FIT.read_text())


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
    """Optimal one-to-one matching: maximise matches, then minimise total |error|."""
    predicted = np.sort(np.asarray(predicted, dtype=float))
    reference = np.sort(np.asarray(reference, dtype=float))
    n, m = reference.size, predicted.size
    if n == 0 or m == 0:
        return {"tp": 0, "fp": m, "fn": n, "mae": None, "bias": None}
    distances = np.abs(reference[:, None] - predicted[None, :])
    big = 1e9
    cost = np.where(distances <= tolerance, distances, big)
    size = max(n, m)
    padded = np.full((size, size), big, dtype=float)
    padded[:n, :m] = cost
    rows, cols = linear_sum_assignment(padded)
    pairs = [(r, c) for r, c in zip(rows, cols) if r < n and c < m and distances[r, c] <= tolerance]
    errors = np.array([predicted[c] - reference[r] for r, c in pairs], dtype=float)
    tp = len(pairs)
    return {"tp": tp, "fp": m - tp, "fn": n - tp,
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
            for index, lead in lead_items(names, max_leads):
                reference = ds.ludb_reference(record, lead)
                yield record, 0, lead, handle.p_signal[:, index].astype(np.float64), float(handle.fs), \
                    list(reference.rpeaks_ms), reference.zone_ms, None
    elif dataset == "isp":
        for row in ds.isp_rows():
            path = (ds.ISP_ROOT / ("train_data" if row["split"] == "train" else "test_data")
                    / str(row["file_name"]))
            handle = wfdb.rdrecord(str(path))
            units = [str(u).strip().lower() for u in (handle.units or [])]
            if len(set(units)) > 1:
                raise ValueError(f"ISP {row['file_name']}: mixed lead units {units}")
            scale = 0.001 if units and units[0] == "mkv" else 1.0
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
                signal = handle.p_signal[:, index].astype(np.float64) * scale
                yield key, 0, lead, signal, float(handle.fs), peaks, \
                    (0.0, float(signal.size * 1000.0 / handle.fs)), None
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
                for index, lead in lead_items(names, max_leads):
                    yield record, offset, lead, handle.p_signal[a:b, index].astype(np.float64), fs, \
                        list(refs), (0.0, WINDOW_MS), None
    elif dataset == "mimic":
        for row in mimic_manifest():
            handle = wfdb.rdrecord(str(MIMIC / row["path"]))
            fs = float(handle.fs)
            b = min(handle.p_signal.shape[0], int(round(10.0 * fs)))
            names = [str(n).strip() for n in handle.sig_name]
            for index, lead in lead_items(names, max_leads):
                yield row["cohort_id"], 0, lead, handle.p_signal[:b, index].astype(np.float64), fs, \
                    [], None, float(row["ref_hr"])
    else:
        raise ValueError(dataset)


# ------------------------------------------------------------------ inference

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

    for dataset in datasets:
        print(f"=== {dataset} ===", flush=True)
        for chunk_index, chunk in enumerate(iter_chunks(dataset, CHUNK[dataset], max_records, max_leads)):
            event_path, call_path = chunk_files(dataset, chunk_index, tag)
            if event_path.exists() and call_path.exists():
                print(f"  chunk {chunk_index + 1} cached", flush=True)
                continue
            event_rows = []
            call_rows = []
            started_chunk = time.perf_counter()
            seen_records = set()
            for record, offset, lead, signal, fs, reference_ms, zone, _ref_hr in chunk:
                seen_records.add(record)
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
                        audit = {"skipped_onsets": None, "unused_offsets": None}
                        status = f"error:{type(exc).__name__}"
                    runtime_ms = (time.perf_counter() - started) * 1000.0
                    call_rows.append({
                        "dataset": dataset, "record": record, "offset_s": offset, "lead": lead,
                        "model": model_name, "status": status,
                        "error": diagnostics.get("error", ""),
                        "n_events": len(events),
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
                           "lead": pl.Utf8, "model": pl.Utf8, "status": pl.Utf8,
                           "error": pl.Utf8, "n_events": pl.Int64,
                           "unpaired_onsets": pl.Int64, "unpaired_offsets": pl.Int64,
                           "rpeak_error": pl.Utf8, "delineation_error": pl.Utf8,
                           "runtime_ms": pl.Float64}
            pl.DataFrame(event_rows, schema=event_schema).write_parquet(event_path)
            pl.DataFrame(call_rows, schema=call_schema).write_parquet(call_path)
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
            metrics = [("median", "ref_median"), ("trace", "ref_trace"),
                       ("low", "ref_low"), ("high", "ref_high")]
            reference_type = "reference_beats"
            if dataset == "mimic":
                metrics = [(m, "machine_hr") for m in ("median", "trace", "low", "high")]
                reference_type = "machine_hr"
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
            (pl.col("status") == "ok").sum().alias("ok"),
            (pl.col("n_events") == 0).sum().alias("zero_event_calls"),
            (pl.col("status") != "ok").sum().alias("failed_calls"),
            pl.col("runtime_ms").median().alias("median_ms"),
            pl.col("runtime_ms").sum().alias("total_ms"),
        ])
        coverage_frames.append(coverage)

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
