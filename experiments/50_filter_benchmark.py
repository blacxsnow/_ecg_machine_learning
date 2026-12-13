#!/usr/bin/env python3
"""Filter ablation on the ventricular-localisation failure and control records.

Question: do standard ECG pre-filters rescue the records the core already
flags as failures, without damaging typical records?

The failure set is ``results/tables/ventricular_localisation/manual_review_candidates.csv``
restricted to datasets with a beat reference (MIT-BIH, INCART, LUDB). Controls
are records with consensus2 F1 >= 0.97 sampled per dataset.

Filters are applied to the whole source trace before cropping the scored 10 s
window, so the filter edge transient does not land inside the window.
MIT-BIH/INCART windows are read from the full 30 min record; LUDB records are
10 s and are filtered whole.

Metrics: per-model beat TP/FP/FN, consensus >=2 beat metrics, and HR error from
median RR against the reference beats.

Outputs:
    results/tables/filter_benchmark/windows.csv
    results/tables/filter_benchmark/metrics_by_filter_model.csv
    results/tables/filter_benchmark/consensus_by_filter.csv
    results/tables/filter_benchmark/per_record.csv

Usage:
    python experiments/50_filter_benchmark.py run
    python experiments/50_filter_benchmark.py report
"""

from __future__ import annotations

import argparse
import csv
import json
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import wfdb
from scipy.ndimage import median_filter
from scipy.signal import butter, filtfilt, iirnotch, sosfiltfilt

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from ecg_ml.feature_bench import datasets as ds  # noqa: E402
from ecg_ml.feature_bench.models import build_model  # noqa: E402

LOCALISATION = PROJECT_ROOT / "results/tables/ventricular_localisation"
BENCH = PROJECT_ROOT / "results/tables/ecg_feature_benchmark"
ALPHA_FIT = PROJECT_ROOT / "results/tables/qrs_rpeak_position/alpha_fit_excluding_benchmark_test.json"
OUT = PROJECT_ROOT / "results/tables/filter_benchmark"
REPORT = PROJECT_ROOT / "results/reports/filter_benchmark.md"

MIT = PROJECT_ROOT / "datasets/mit-bih-arrhythmia-database-1.0.0"
INC = PROJECT_ROOT / "datasets/incartdb-1.0.0/files"

MODELS = ("xqrs", "neurokit2", "openecg", "yolo1d", "semiseg")
FILTERS = ("raw", "monitor", "diagnostic", "baseline", "median")
SCORED_DATASETS = ("mitdb", "incart", "ludb")
N_CONTROLS = 10
SEED = 20261213
WINDOW_MS = 10_000.0
MATCH_MS = 100.0


# ---------------------------------------------------------------- filtering

def _mains(fs: float) -> float:
    return 50.0 if abs(fs - 257.0) < 1.0 else 60.0


def _dcblock(signal: np.ndarray, fs: float, fc: float) -> np.ndarray:
    alpha = float(np.exp(-2.0 * np.pi * fc / fs))
    return filtfilt([alpha, -alpha], [1.0, -alpha], signal)


def _notch(signal: np.ndarray, fs: float, f0: float) -> np.ndarray:
    b, a = iirnotch(f0, 30.0, fs)
    return filtfilt(b, a, signal)


def _lowpass(signal: np.ndarray, fs: float, fc: float, order: int = 3) -> np.ndarray:
    sos = butter(order, fc, "lowpass", fs=fs, output="sos")
    return sosfiltfilt(sos, signal)


def apply_filter(name: str, signal: np.ndarray, fs: float) -> np.ndarray:
    signal = np.asarray(signal, dtype=np.float64)
    f0 = _mains(fs)
    if name == "raw":
        return signal
    if name == "monitor":  # 0.5-40 Hz + mains notch
        return _lowpass(_notch(_dcblock(signal, fs, 0.5), fs, f0), fs, 40.0)
    if name == "diagnostic":  # 0.05 Hz - min(150, 0.45 fs) + notch
        return _lowpass(_notch(_dcblock(signal, fs, 0.05), fs, f0), fs, 0.45 * fs)
    if name == "baseline":  # 0.5 Hz high-pass + notch, no low-pass
        return _notch(_dcblock(signal, fs, 0.5), fs, f0)
    if name == "median":  # running-median baseline removal + 40 Hz LP + notch
        baseline = median_filter(median_filter(signal, size=51), size=155)
        return _lowpass(_notch(signal - baseline, fs, f0), fs, 40.0)
    raise ValueError(name)


# ---------------------------------------------------------------- records

def load_alpha() -> dict:
    return json.loads(ALPHA_FIT.read_text())


def alpha_for(lead: str, fit: dict) -> float:
    key = {"mlii": "ii", "ml ii": "ii"}.get(str(lead).strip().lower(), str(lead).strip().lower())
    return float(fit["lead_median"].get(key, fit["pooled_median"]))


def pair_qrs(onsets: list[float], offsets: list[float]) -> list[tuple[float, float]]:
    onsets = sorted(float(v) for v in onsets)
    offsets = sorted(float(v) for v in offsets)
    used = set()
    pairs = []
    for onset in onsets:
        candidates = [(i, off) for i, off in enumerate(offsets) if off > onset and i not in used]
        if not candidates:
            continue
        index, off = candidates[0]
        if 30.0 <= (off - onset) <= 300.0:
            used.add(index)
            pairs.append((onset, off))
    return pairs


def select_records() -> list[dict]:
    metrics = {}
    for row in csv.DictReader((LOCALISATION / "rpeak_metrics_by_record.csv").open()):
        if row["strategy"] == "consensus2":
            metrics[(row["dataset"], row["record"])] = float(row["f1"])

    records = []
    seen = set()
    for row in csv.DictReader((LOCALISATION / "manual_review_candidates.csv").open()):
        dataset = row["dataset"]
        if dataset not in SCORED_DATASETS:
            continue
        key = (dataset, row["record"])
        if key in seen or key not in metrics:
            continue
        seen.add(key)
        records.append({"dataset": dataset, "record": row["record"], "split": "outlier",
                        "note": f"{row['priority']}: {row['reason']}"})

    rng = random.Random(SEED)
    for dataset in SCORED_DATASETS:
        good = [rec for (d, rec), f1 in sorted(metrics.items()) if d == dataset and f1 >= 0.97]
        good = [rec for rec in good if (dataset, rec) not in seen]
        rng.shuffle(good)
        for rec in good[:N_CONTROLS]:
            records.append({"dataset": dataset, "record": rec, "split": "control", "note": ""})
    return records


def load_record(entry: dict) -> dict:
    dataset, record = entry["dataset"], entry["record"]
    if dataset == "mitdb":
        base, _, offset = record.partition("@")
        start_ms = float(offset.rstrip("s")) * 1000.0
        signal, fs, lead, _ = ds.mit_signal_reference(base)
        ann = wfdb.rdann(str(MIT / base), "atr")
        beats = np.array([s * 1000.0 / fs for s, sym in zip(ann.sample, ann.symbol)
                          if sym in ds.BEAT_SYMBOLS])
        window = (start_ms, start_ms + WINDOW_MS)
    elif dataset == "incart":
        base, _, offset = record.partition("@")
        start_ms = float(offset.rstrip("s")) * 1000.0
        signal, fs, lead, _ = ds.incart_signal_reference(base)
        ann = wfdb.rdann(str(INC / base), "atr")
        beats = np.array([s * 1000.0 / fs for s, sym in zip(ann.sample, ann.symbol)
                          if sym in ds.BEAT_SYMBOLS])
        window = (start_ms, start_ms + WINDOW_MS)
    elif dataset == "ludb":
        signal, fs, lead = ds.ludb_signal(record, "ii")
        beats = np.array(ds.ludb_reference(record, "ii").rpeaks_ms, dtype=float)
        window = (0.0, WINDOW_MS)
    else:
        raise ValueError(dataset)
    return {"dataset": dataset, "record": record, "signal": signal, "fs": fs, "lead": lead,
            "beats": beats, "window": window, "split": entry["split"], "note": entry["note"]}


def window_slice(item: dict) -> tuple[int, int, np.ndarray]:
    start_ms, end_ms = item["window"]
    fs = item["fs"]
    start = int(round(start_ms * fs / 1000.0))
    end = start + int(round((end_ms - start_ms) * fs / 1000.0))
    beats = item["beats"]
    inside = beats[(beats >= start_ms) & (beats < end_ms)]
    return start, end, inside - start_ms


# ---------------------------------------------------------------- metrics

def beat_metrics(pred: np.ndarray, ref: np.ndarray, tol: float = MATCH_MS) -> tuple[int, int, int]:
    pred = np.sort(np.asarray(pred, dtype=float))
    ref = np.sort(np.asarray(ref, dtype=float))
    used = set()
    tp = 0
    for value in ref:
        best = None
        for index, candidate in enumerate(pred):
            if index in used or abs(candidate - value) > tol:
                continue
            if best is None or abs(candidate - value) < abs(best[1]):
                best = (index, candidate - value)
        if best is not None:
            used.add(best[0])
            tp += 1
    return tp, len(pred) - tp, len(ref) - tp


def consensus_events(model_events: dict[str, np.ndarray], tol: float = MATCH_MS) -> np.ndarray:
    events = sorted((float(t), model) for model, times in model_events.items() for t in times)
    clusters: list[list[tuple[float, str]]] = []
    for time_ms, model in events:
        if clusters and time_ms - clusters[-1][-1][0] <= tol:
            clusters[-1].append((time_ms, model))
        else:
            clusters.append([(time_ms, model)])
    out = []
    for cluster in clusters:
        if len({model for _, model in cluster}) >= 2:
            out.append(float(np.median([time for time, _ in cluster])))
    return np.array(sorted(out))


def hr_from_median_rr(times: np.ndarray, min_events: int = 3) -> float | None:
    values = np.sort(np.asarray(times, dtype=float))
    if values.size < min_events:
        return None
    rr = np.diff(values) / 1000.0
    rr = rr[(rr > 0.2) & (rr < 3.0)]
    if rr.size == 0:
        return None
    return float(60.0 / np.median(rr))


# ---------------------------------------------------------------- run

def run() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    fit = load_alpha()
    records = select_records()
    print(f"records: {len(records)} "
          f"({Counter((r['dataset'], r['split']) for r in records)})", flush=True)

    import torch
    torch.set_num_threads(2)
    models = {}
    for name in MODELS:
        model = build_model("wfdb_xqrs" if name == "xqrs" else name)
        if hasattr(model, "_load"):
            model._load()
        elif hasattr(model, "_get_codec"):
            model._get_codec()
        models[name] = model

    windows = []
    per_model = defaultdict(lambda: {"tp": 0, "fp": 0, "fn": 0})
    error_counts = defaultdict(int)
    consensus_errors = defaultdict(int)
    per_record = []
    for entry in records:
        item = load_record(entry)
        start, end, refs = window_slice(item)
        label = f"{item['dataset']} {item['record']} [{item['split']}]"
        windows.append({"dataset": item["dataset"], "record": item["record"], "split": item["split"],
                        "lead": item["lead"], "n_ref": int(refs.size),
                        "ref_hr": hr_from_median_rr(refs, 2)})
        for filt in FILTERS:
            filtered = apply_filter(filt, item["signal"], item["fs"])
            x = filtered[start:end]
            model_events = {}
            unit_error = False
            for name in MODELS:
                try:
                    with torch.inference_mode():
                        features = models[name].predict(x, item["fs"], item["lead"])
                except Exception:
                    model_events[name] = np.array([])
                    error_counts[(filt, name, item["dataset"], item["split"])] += 1
                    unit_error = True
                    continue
                if name in {"xqrs", "neurokit2", "openecg"}:
                    events = np.array([float(f.time_ms) for f in features if f.feature == "R_peak"])
                else:
                    onsets = [float(f.time_ms) for f in features if f.feature == "QRS_onset"]
                    offsets = [float(f.time_ms) for f in features if f.feature == "QRS_offset"]
                    fraction = alpha_for(item["lead"], fit)
                    events = np.array([o + fraction * (p - o)
                                       for o, p in pair_qrs(onsets, offsets)])
                model_events[name] = events
                tp, fp, fn = beat_metrics(events, refs)
                entry_key = (filt, name, item["dataset"], item["split"])
                bucket = per_model[entry_key]
                bucket["tp"] += tp
                bucket["fp"] += fp
                bucket["fn"] += fn
            if unit_error:
                for dataset_key in (item["dataset"], "all"):
                    for split_key in (item["split"], "all"):
                        consensus_errors[(filt, dataset_key, split_key)] += 1
            consensus = consensus_events(model_events)
            tp, fp, fn = beat_metrics(consensus, refs)
            per_model[(filt, "consensus2", item["dataset"], item["split"])]["tp"] += tp
            per_model[(filt, "consensus2", item["dataset"], item["split"])]["fp"] += fp
            per_model[(filt, "consensus2", item["dataset"], item["split"])]["fn"] += fn
            ref_hr = hr_from_median_rr(refs, 2)
            est_hr = hr_from_median_rr(consensus, 2)
            per_record.append({
                "dataset": item["dataset"], "record": item["record"], "split": item["split"],
                "filter": filt, "n_ref": int(refs.size), "ref_hr": ref_hr, "consensus_hr": est_hr,
                "tp": tp, "fp": fp, "fn": fn,
                "sensitivity": tp / (tp + fn) if tp + fn else None,
                "ppv": tp / (tp + fp) if tp + fp else None,
                "f1": 2 * tp / (2 * tp + fp + fn) if (2 * tp + fp + fn) else None,
            })
        print(f"  {label} done", flush=True)

    # windows.csv
    with (OUT / "windows.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(windows[0]))
        writer.writeheader()
        writer.writerows(windows)

    # metrics_by_filter_model.csv
    rows = []
    for (filt, model, dataset, split), bucket in sorted(per_model.items()):
        tp, fp, fn = bucket["tp"], bucket["fp"], bucket["fn"]
        rows.append({
            "filter": filt, "model": model, "dataset": dataset, "split": split,
            "tp": tp, "fp": fp, "fn": fn,
            "sensitivity": tp / (tp + fn) if tp + fn else None,
            "ppv": tp / (tp + fp) if tp + fp else None,
            "f1": 2 * tp / (2 * tp + fp + fn) if (2 * tp + fp + fn) else None,
            "errors": error_counts.get((filt, model, dataset, split), 0),
        })
    with (OUT / "metrics_by_filter_model.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    # consensus_by_filter.csv
    rows = []
    for (filt, model, dataset, split), bucket in sorted(per_model.items()):
        if model != "consensus2":
            continue
        subset = [r for r in per_record if r["filter"] == filt and
                  (dataset in ("all", r["dataset"])) and (split in ("all", r["split"]))]
        errors = [abs(r["consensus_hr"] - r["ref_hr"]) for r in subset
                  if r["consensus_hr"] is not None and r["ref_hr"] is not None]
        tp, fp, fn = bucket["tp"], bucket["fp"], bucket["fn"]
        rows.append({
            "filter": filt, "dataset": dataset, "split": split,
            "tp": tp, "fp": fp, "fn": fn,
            "sensitivity": tp / (tp + fn) if tp + fn else None,
            "ppv": tp / (tp + fp) if tp + fp else None,
            "f1": 2 * tp / (2 * tp + fp + fn) if (2 * tp + fp + fn) else None,
            "n_hr": len(errors),
            "hr_mae": float(np.mean(errors)) if errors else None,
            "hr_rmse": float(np.sqrt(np.mean(np.square(errors)))) if errors else None,
            "consensus_errors": consensus_errors.get((filt, dataset, split), 0),
        })
    with (OUT / "consensus_by_filter.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    # per_record.csv
    with (OUT / "per_record.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(per_record[0]))
        writer.writeheader()
        writer.writerows(per_record)
    print(f"wrote {OUT}")
    return 0


def report() -> int:
    with (OUT / "consensus_by_filter.csv").open() as handle:
        rows = list(csv.DictReader(handle))
    header = "| filter | dataset | split | n | Se | PPV | F1 | HR MAE |"
    print(header)
    print("|---|---|---|---:|---:|---:|---:|---:|")
    for row in rows:
        n = int(row["tp"]) + int(row["fn"])
        print(f"| {row['filter']} | {row['dataset']} | {row['split']} | {n} | "
              f"{float(row['sensitivity']):.3f} | {float(row['ppv']):.3f} | "
              f"{float(row['f1']):.3f} | "
              f"{float(row['hr_mae']):.2f} |" if row["hr_mae"] else
              f"| {row['filter']} | {row['dataset']} | {row['split']} | {n} | "
              f"{float(row['sensitivity']):.3f} | {float(row['ppv']):.3f} | "
              f"{float(row['f1']):.3f} | - |")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("run")
    sub.add_parser("report")
    args = parser.parse_args()
    return run() if args.command == "run" else report()


if __name__ == "__main__":
    raise SystemExit(main())
