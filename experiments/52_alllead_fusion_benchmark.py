#!/usr/bin/env python3
"""All-lead fusion benchmark for INCART and MIT-BIH (Part A).

Runs the five core models on every lead of 20 deterministic records per
dataset, derives QRS-boundary beat estimates with the project alpha mapping,
fuses events across leads within each model, and evaluates:

  * per-lead performance
  * within-model all-lead fusion
  * validation-selected best-N lead subsets
  * lead-quality-weighted fusion
  * consensus >=2 / >=3 / union across fused model streams
  * HR from median RR

No model is retrained; existing checkpoints are used read-only.

Stages (resumable):
    python experiments/52_alllead_fusion_benchmark.py run
    python experiments/52_alllead_fusion_benchmark.py analyze

Outputs: results/tables/alllead_fusion/.
"""

from __future__ import annotations

import argparse
import csv
import json
import random
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import wfdb

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from ecg_ml.feature_bench import datasets as ds  # noqa: E402
from ecg_ml.feature_bench.metrics import match_times  # noqa: E402
from ecg_ml.feature_bench.models import build_model  # noqa: E402

OUT = PROJECT_ROOT / "results/tables/alllead_fusion"
ALPHA_FIT = PROJECT_ROOT / "results/tables/qrs_rpeak_position/alpha_fit_excluding_benchmark_test.json"
MIT = PROJECT_ROOT / "datasets/mit-bih-arrhythmia-database-1.0.0"
INC = PROJECT_ROOT / "datasets/incartdb-1.0.0/files"

SEED = 20261213
N_RECORDS = 20
OFFSETS_S = (0, 300, 600, 900, 1200, 1500)
WINDOW_MS = 10_000.0
MATCH_MS = 100.0
FUSE_MS = 100.0
MODELS = ("xqrs", "neurokit2", "openecg", "yolo1d", "semiseg")
SPLITS = (12, 4, 4)  # fit, validation, test record counts
BEST_N = (1, 2, 3, 4, 6, 8, 12)
WEIGHT_THRESHOLDS = (0.2, 0.4, 0.6, 0.8, 1.0, 1.2, 1.5, 2.0)


# ------------------------------------------------------------------ helpers

def load_alpha() -> dict:
    return json.loads(ALPHA_FIT.read_text())


def alpha_for(lead: str, fit: dict) -> float:
    key = {"mlii": "ii", "ml ii": "ii"}.get(str(lead).strip().lower(), str(lead).strip().lower())
    return float(fit["lead_median"].get(key, fit["pooled_median"]))


def pair_qrs(onsets, offsets, min_ms: float = 30.0, max_ms: float = 300.0):
    onsets = sorted(float(v) for v in onsets)
    offsets = sorted(float(v) for v in offsets)
    used = set()
    pairs = []
    for onset in onsets:
        candidates = [(i, off) for i, off in enumerate(offsets) if off > onset and i not in used]
        if not candidates:
            continue
        index, off = candidates[0]
        if min_ms <= (off - onset) <= max_ms:
            used.add(index)
            pairs.append((onset, off))
    return pairs


def cluster_events(events: list[dict], tolerance: float = FUSE_MS) -> list[dict]:
    """Single-link cluster events in time, preserving lead/model provenance."""
    ordered = sorted(events, key=lambda e: e["time_ms"])
    clusters: list[list[dict]] = []
    for event in ordered:
        if clusters and event["time_ms"] - clusters[-1][-1]["time_ms"] <= tolerance:
            clusters[-1].append(event)
        else:
            clusters.append([event])
    fused = []
    for cluster in clusters:
        times = [e["time_ms"] for e in cluster]
        leads = sorted({e["lead"] for e in cluster})
        models = sorted({e["base_model"] for e in cluster})
        fused.append({
            "time_ms": float(np.median(times)),
            "n_leads": len(leads),
            "leads": "|".join(leads),
            "n_models": len(models),
            "models": "|".join(models),
            "n_events": len(cluster),
            "spread_ms": float(max(times) - min(times)),
            "span_flagged": bool(max(times) - min(times) > tolerance),
            "kinds": "|".join(sorted({e["kind"] for e in cluster})),
            "weight": float(sum(e.get("quality", 1.0) for e in cluster)),
        })
    return fused


def match_events(predicted, reference, tolerance: float = MATCH_MS) -> dict:
    counts = match_times(predicted, reference, tolerance)
    errors = np.asarray([item[2] for item in counts["matches"]], dtype=float)
    return {"tp": counts["tp"], "fp": counts["fp"], "fn": counts["fn"],
            "n_pred": counts["predicted"], "n_ref": counts["reference"],
            "mae": float(np.abs(errors).mean()) if errors.size else None,
            "bias": float(errors.mean()) if errors.size else None}


def prf(tp: int, fp: int, fn: int) -> dict:
    se = tp / (tp + fn) if tp + fn else None
    ppv = tp / (tp + fp) if tp + fp else None
    f1 = 2 * tp / (2 * tp + fp + fn) if (2 * tp + fp + fn) else None
    return {"sensitivity": se, "ppv": ppv, "f1": f1}


def hr_from_median_rr(times, min_events: int = 3):
    values = np.sort(np.asarray(times, dtype=float))
    if values.size < min_events:
        return None
    rr = np.diff(values) / 1000.0
    rr = rr[(rr > 0.2) & (rr < 3.0)]
    if rr.size == 0:
        return None
    return float(60.0 / np.median(rr))


def hr_from_instantaneous(times, min_events: int = 3):
    values = np.sort(np.asarray(times, dtype=float))
    if values.size < min_events:
        return None
    rr = np.diff(values) / 1000.0
    rr = rr[(rr > 0.2) & (rr < 3.0)]
    if rr.size == 0:
        return None
    return float(np.mean(60.0 / rr))


def hr_metrics(errors) -> dict:
    values = np.asarray([e for e in errors if e is not None and np.isfinite(e)], dtype=float)
    if values.size == 0:
        return {"n": 0}
    return {
        "n": int(values.size),
        "mae": float(np.mean(np.abs(values))),
        "rmse": float(np.sqrt(np.mean(values ** 2))),
        "bias": float(np.mean(values)),
        "loa_low": float(np.mean(values) - 1.96 * np.std(values, ddof=1)) if values.size > 1 else None,
        "loa_high": float(np.mean(values) + 1.96 * np.std(values, ddof=1)) if values.size > 1 else None,
    }


def lead_quality(signal: np.ndarray, fs: float) -> float:
    """Measurable signal-quality proxy in [0, 1]; 1 is clean."""
    x = np.asarray(signal, dtype=np.float64)
    if x.size < 8 or not np.all(np.isfinite(x)):
        return 0.0
    scale = np.std(x)
    if scale < 1e-9:
        return 0.0
    noise = np.std(np.diff(x)) / (np.sqrt(2.0) * scale)
    return float(1.0 / (1.0 + 8.0 * noise))


# ------------------------------------------------------------------ records

def select_records(dataset: str) -> list[dict]:
    ids = sorted(ds.incart_records() if dataset == "incart" else ds.mit_records())
    rng = random.Random(SEED)
    rng.shuffle(ids)
    chosen = ids[:N_RECORDS]
    rng = random.Random(SEED + 1)
    rng.shuffle(chosen)
    fit_n, val_n, _ = SPLITS
    rows = []
    for index, record in enumerate(chosen):
        split = "fit" if index < fit_n else ("val" if index < fit_n + val_n else "test")
        rows.append({"dataset": dataset, "record": record, "split": split})
    return rows


def record_path(dataset: str, record: str) -> Path:
    return (MIT / record) if dataset == "mitdb" else (INC / record)


def load_leads(dataset: str, record: str):
    handle = wfdb.rdrecord(str(record_path(dataset, record)))
    return handle.p_signal.astype(np.float64), float(handle.fs), [str(n).strip() for n in handle.sig_name]


def reference_beats(dataset: str, record: str, start_ms: float, window_ms: float):
    ann = wfdb.rdann(str(record_path(dataset, record)), "atr")
    fs = 360.0 if dataset == "mitdb" else 257.0
    times = np.array([s * 1000.0 / fs for s, sym in zip(ann.sample, ann.symbol)
                      if sym in ds.BEAT_SYMBOLS])
    inside = times[(times >= start_ms) & (times < start_ms + window_ms)]
    return inside - start_ms


# ------------------------------------------------------------------ inference

def load_models():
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
    return models


def predict_events(model_name: str, model, signal: np.ndarray, fs: float, lead: str,
                   alpha: float) -> list[dict]:
    features = model.predict(signal, fs, lead)
    events = []
    if model_name in {"xqrs", "neurokit2"}:
        for feature in features:
            if feature.feature == "R_peak":
                events.append({"kind": "rpeak", "time_ms": float(feature.time_ms)})
    elif model_name == "openecg":
        for feature in features:
            if feature.feature == "R_peak":
                events.append({"kind": "rpeak", "time_ms": float(feature.time_ms)})
        onsets = [float(f.time_ms) for f in features if f.feature == "QRS_onset"]
        offsets = [float(f.time_ms) for f in features if f.feature == "QRS_offset"]
        for onset, offset in pair_qrs(onsets, offsets):
            events.append({"kind": "qrs_estimate", "time_ms": onset + alpha * (offset - onset)})
    else:
        onsets = [float(f.time_ms) for f in features if f.feature == "QRS_onset"]
        offsets = [float(f.time_ms) for f in features if f.feature == "QRS_offset"]
        for onset, offset in pair_qrs(onsets, offsets):
            events.append({"kind": "qrs_estimate", "time_ms": onset + alpha * (offset - onset)})
    return events


def event_cache_path() -> Path:
    return OUT / "events_raw.csv"


def done_cache_path() -> Path:
    return OUT / "done_calls.csv"


def read_done(path: Path) -> set:
    """Read completed (dataset, record, offset, lead, model) calls."""
    keys = set()
    if not path.exists():
        return keys
    with path.open() as handle:
        for row in csv.DictReader(handle):
            keys.add((row["dataset"], row["record"], int(row["offset_s"]),
                      row["lead"], row["model"]))
    return keys


def load_cache() -> tuple[dict, set]:
    cache = {}
    keys = set()
    path = event_cache_path()
    if not path.exists():
        return cache, keys
    with path.open() as handle:
        for row in csv.DictReader(handle):
            key = (row["dataset"], row["record"], int(row["offset_s"]), row["lead"], row["model"],
                   int(row["event_index"]))
            cache[key] = row
            keys.add((row["dataset"], row["record"], int(row["offset_s"]), row["lead"], row["model"]))
    return cache, keys


def run_inference() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    fit = load_alpha()
    path = event_cache_path()
    done_path = done_cache_path()
    if not done_path.exists() and path.exists():
        backup = path.with_suffix(".csv.bak")
        path.rename(backup)
        print(f"moved legacy event cache to {backup}; starting a clean call manifest", flush=True)
    done_keys = read_done(done_path)
    header = ["dataset", "record", "offset_s", "lead", "model", "kind", "event_index",
              "time_ms", "status", "runtime_ms"]
    new_file = not path.exists()
    handle = path.open("a", newline="")
    writer = csv.DictWriter(handle, fieldnames=header)
    if new_file:
        writer.writeheader()
    done_new = not done_path.exists()
    done_handle = done_path.open("a", newline="")
    done_writer = csv.DictWriter(done_handle, fieldnames=[
        "dataset", "record", "offset_s", "lead", "model", "status", "n_events", "runtime_ms"])
    if done_new:
        done_writer.writeheader()

    models = load_models()
    records = []
    for dataset in ("incart", "mitdb"):
        records.extend(select_records(dataset))

    with (OUT / "records.csv").open("w", newline="") as out:
        mwriter = csv.DictWriter(out, fieldnames=["dataset", "record", "split", "offsets_s", "leads"])
        mwriter.writeheader()
        for entry in records:
            _, _, leads = load_leads(entry["dataset"], entry["record"])
            mwriter.writerow({**entry, "offsets_s": "|".join(str(o) for o in OFFSETS_S),
                              "leads": "|".join(leads)})

    jobs = []
    for entry in records:
        dataset, record = entry["dataset"], entry["record"]
        signal, fs, leads = load_leads(dataset, record)
        duration_ms = signal.shape[0] * 1000.0 / fs
        for offset in OFFSETS_S:
            start_ms = offset * 1000.0
            if start_ms + WINDOW_MS > duration_ms + 1e-6:
                continue
            jobs.append((dataset, record, offset, signal, fs, leads))

    total = len(jobs)
    for index, (dataset, record, offset, signal, fs, leads) in enumerate(jobs, 1):
        a = int(round(offset * 1000.0 * fs / 1000.0))
        b = a + int(round(WINDOW_MS * fs / 1000.0))
        for lead_index, lead in enumerate(leads):
            alpha = alpha_for(lead, fit)
            x = signal[a:b, lead_index]
            for model_name in MODELS:
                if (dataset, record, offset, lead, model_name) in done_keys:
                    continue
                started = time.perf_counter()
                try:
                    events = predict_events(model_name, models[model_name], x, fs, lead, alpha)
                    status = "ok"
                except Exception as exc:
                    events = []
                    status = f"error:{type(exc).__name__}"
                runtime_ms = (time.perf_counter() - started) * 1000.0
                done_writer.writerow({"dataset": dataset, "record": record,
                                      "offset_s": offset, "lead": lead, "model": model_name,
                                      "status": status, "n_events": len(events),
                                      "runtime_ms": f"{runtime_ms:.3f}"})
                done_handle.flush()
                for event_index, event in enumerate(events):
                    writer.writerow({"dataset": dataset, "record": record, "offset_s": offset,
                                     "lead": lead, "model": model_name, "kind": event["kind"],
                                     "event_index": event_index,
                                     "time_ms": f"{event['time_ms']:.3f}",
                                     "status": status,
                                     "runtime_ms": f"{runtime_ms:.3f}" if event_index == 0 else ""})
                done_keys.add((dataset, record, offset, lead, model_name))
        print(f"[{index}/{total}] {dataset} {record} @{offset}s", flush=True)
    handle.close()
    done_handle.close()
    print(f"events cached at {path}; calls at {done_path}")
    return 0


# ------------------------------------------------------------------ analysis

def load_events() -> dict:
    grouped = defaultdict(list)
    with event_cache_path().open() as handle:
        for row in csv.DictReader(handle):
            if row["status"] != "ok":
                continue
            grouped[(row["dataset"], row["record"], int(row["offset_s"]))].append({
                "lead": row["lead"], "model": row["model"], "base_model": row["model"],
                "kind": row["kind"], "time_ms": float(row["time_ms"]),
            })
    return grouped


def consensus_from(clusters: list[dict], min_models: int, min_leads: int = 1) -> list[dict]:
    """Merge per-model clusters into consensus events with correct lead counts."""
    if min_leads > 1:
        clusters = [cluster for cluster in clusters if cluster["n_leads"] >= min_leads]
    events = []
    for cluster in clusters:
        for model in cluster["models"].split("|"):
            events.append({"time_ms": cluster["time_ms"], "model": model,
                           "n_leads": cluster["n_leads"], "leads": cluster["leads"]})
    events.sort(key=lambda e: e["time_ms"])
    groups: list[list[dict]] = []
    for event in events:
        if groups and event["time_ms"] - groups[-1][-1]["time_ms"] <= FUSE_MS:
            groups[-1].append(event)
        else:
            groups.append([event])
    out = []
    for group in groups:
        models = {event["model"] for event in group}
        if len(models) < min_models:
            continue
        leads = set()
        for event in group:
            leads.update(part for part in event["leads"].split("|") if part)
        times = [event["time_ms"] for event in group]
        out.append({"time_ms": float(np.median(times)), "n_models": len(models),
                    "models": "|".join(sorted(models)), "n_leads": len(leads),
                    "leads": "|".join(sorted(leads))})
    return out


def fuse_stream(rows: list[dict], allowed_leads=None, weighted: bool = False) -> list[dict]:
    if allowed_leads is not None:
        rows = [row for row in rows if row["lead"] in allowed_leads]
    clusters = cluster_events(rows)
    if not weighted:
        return clusters
    return clusters


def stream_rows(events: dict, dataset: str, record: str, offset: int, model: str, kind: str,
                quality: dict) -> list[dict]:
    rows = []
    for row in events.get((dataset, record, offset), []):
        if row["model"] == model and row["kind"] == kind:
            rows.append({**row, "quality": quality.get((dataset, record, offset, row["lead"]), 1.0)})
    return rows


def analyze() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    events = load_events()
    records = list(csv.DictReader((OUT / "records.csv").open()))
    split_of = {(r["dataset"], r["record"]): r["split"] for r in records}
    leads_of = {(r["dataset"], r["record"]): r["leads"].split("|") for r in records}
    core_lead = {("incart", r): "II" for d, r in split_of if d == "incart"}
    core_lead.update({("mitdb", r): leads_of[("mitdb", r)][0] for d, r in split_of if d == "mitdb"})

    quality = {}
    quality_rows = []
    reference = {}
    for dataset, record in split_of:
        signal, fs, leads = load_leads(dataset, record)
        duration_ms = signal.shape[0] * 1000.0 / fs
        for offset in OFFSETS_S:
            start_ms = offset * 1000.0
            if start_ms + WINDOW_MS > duration_ms + 1e-6:
                continue
            a = int(round(start_ms * fs / 1000.0))
            b = a + int(round(WINDOW_MS * fs / 1000.0))
            reference[(dataset, record, offset)] = reference_beats(dataset, record, start_ms, WINDOW_MS)
            for index, lead in enumerate(leads):
                value = lead_quality(signal[a:b, index], fs)
                quality[(dataset, record, offset, lead)] = value
                quality_rows.append({"dataset": dataset, "record": record, "offset_s": offset,
                                     "lead": lead, "quality": value})
    with (OUT / "lead_quality.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(quality_rows[0]))
        writer.writeheader()
        writer.writerows(quality_rows)

    # ---------- per-lead metrics (per window, one-to-one matching)
    grouped = defaultdict(list)
    for key, rows in events.items():
        for row in rows:
            grouped[(key[0], key[1], key[2], row["lead"], row["model"], row["kind"])].append(row["time_ms"])
    per_lead = defaultdict(lambda: {"tp": 0, "fp": 0, "fn": 0, "errors": []})
    window_lead = {}
    for (dataset, record, offset, lead, model, kind), times in grouped.items():
        refs = reference[(dataset, record, offset)]
        result = match_events(times, refs)
        window_lead[(dataset, record, offset, lead, model, kind)] = result
        bucket = per_lead[(dataset, model, kind, lead)]
        bucket["tp"] += result["tp"]; bucket["fp"] += result["fp"]; bucket["fn"] += result["fn"]
        if result["mae"] is not None:
            bucket["errors"].append(result["mae"])
    per_lead_rows = []
    for (dataset, model, kind, lead), bucket in sorted(per_lead.items()):
        per_lead_rows.append({"dataset": dataset, "model": model, "kind": kind, "lead": lead,
                              "tp": bucket["tp"], "fp": bucket["fp"], "fn": bucket["fn"],
                              **prf(bucket["tp"], bucket["fp"], bucket["fn"]),
                              "mae_ms": float(np.mean(bucket["errors"])) if bucket["errors"] else None})
    with (OUT / "per_lead_metrics.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(per_lead_rows[0]))
        writer.writeheader()
        writer.writerows(per_lead_rows)

    # ---------- fused per model, per strategy
    def evaluate_clusters(dataset, split, clusters_by_key, model, kind):
        tp = fp = fn = 0
        errors = []
        for key, clusters in clusters_by_key.items():
            if key[0] != dataset:
                continue
            if split != "all" and split_of[(key[0], key[1])] != split:
                continue
            result = match_events([c["time_ms"] for c in clusters], reference[key])
            tp += result["tp"]; fp += result["fp"]; fn += result["fn"]
            if result["mae"] is not None:
                errors.append(result["mae"])
        return {**prf(tp, fp, fn), "tp": tp, "fp": fp, "fn": fn,
                "mae_ms": float(np.mean(errors)) if errors else None}

    strategy_rows = []
    stream_keys = sorted({(k[0], row["model"], row["kind"]) for k, rows in events.items() for row in rows})
    # per-lead fit aggregate for ranking
    lead_fit = defaultdict(lambda: {"tp": 0, "fp": 0, "fn": 0})
    for (dataset, record, offset, lead, model, kind), result in window_lead.items():
        if split_of.get((dataset, record)) != "fit":
            continue
        bucket = lead_fit[(dataset, model, kind, lead)]
        bucket["tp"] += result["tp"]; bucket["fp"] += result["fp"]; bucket["fn"] += result["fn"]
    for dataset in ("incart", "mitdb"):
        all_leads = sorted({lead for (d, r), leads in leads_of.items() if d == dataset for lead in leads})
        for model in MODELS:
            kinds = {kind for (d, m, kind) in stream_keys if d == dataset and m == model}
            for kind in sorted(kinds):
                def lead_score(lead):
                    bucket = lead_fit.get((dataset, model, kind, lead), {"tp": 0, "fp": 0, "fn": 0})
                    return prf(bucket["tp"], bucket["fp"], bucket["fn"])["f1"] or -1.0
                ranked = sorted(all_leads, key=lambda lead: -lead_score(lead))
                # all leads
                clusters_all = {}
                for key in reference:
                    if key[0] != dataset:
                        continue
                    rows = stream_rows(events, key[0], key[1], key[2], model, kind, quality)
                    clusters_all[key] = fuse_stream(rows)
                for split in ("fit", "val", "test", "all"):
                    metrics = evaluate_clusters(dataset, split, clusters_all, model, kind)
                    strategy_rows.append({"dataset": dataset, "model": model, "kind": kind,
                                          "strategy": "all_leads", "n_leads": len(ranked),
                                          "leads_used": "|".join(ranked), "split": split, **metrics})

                # cross-lead agreement: keep only clusters supported by >= 2 leads
                clusters_lead2 = {key: [c for c in items if c["n_leads"] >= 2]
                                  for key, items in clusters_all.items()}
                for split in ("fit", "val", "test", "all"):
                    metrics = evaluate_clusters(dataset, split, clusters_lead2, model, kind)
                    strategy_rows.append({"dataset": dataset, "model": model, "kind": kind,
                                          "strategy": "fused_lead2", "n_leads": len(ranked),
                                          "leads_used": "|".join(ranked), "split": split, **metrics})

                # best-N selected on validation
                best = None
                for n in BEST_N:
                    if n > len(ranked):
                        continue
                    clusters_n = {}
                    for key in reference:
                        if key[0] != dataset:
                            continue
                        available = set(leads_of[(key[0], key[1])])
                        allowed = set(ranked[:n]) & available
                        if not allowed:
                            allowed = available
                        rows = stream_rows(events, key[0], key[1], key[2], model, kind, quality)
                        clusters_n[key] = fuse_stream(rows, allowed_leads=allowed)
                    val_metrics = evaluate_clusters(dataset, "val", clusters_n, model, kind)
                    score = val_metrics["f1"] if val_metrics["f1"] is not None else -1.0
                    if best is None or score > best[0]:
                        best = (score, n, clusters_n)
                if best is not None:
                    _, n_best, clusters_n = best
                    for split in ("fit", "val", "test", "all"):
                        metrics = evaluate_clusters(dataset, split, clusters_n, model, kind)
                        strategy_rows.append({"dataset": dataset, "model": model, "kind": kind,
                                              "strategy": "best_n", "n_leads": n_best,
                                              "leads_used": "|".join(ranked[:n_best]),
                                              "split": split, **metrics})

                # lead-quality weighted: keep clusters whose summed quality >= threshold
                clusters_weighted = {}
                for key in reference:
                    if key[0] != dataset:
                        continue
                    rows = stream_rows(events, key[0], key[1], key[2], model, kind, quality)
                    clusters_weighted[key] = fuse_stream(rows)
                best = None
                for threshold in WEIGHT_THRESHOLDS:
                    filtered = {key: [c for c in items if c["weight"] >= threshold]
                                for key, items in clusters_weighted.items()}
                    val_metrics = evaluate_clusters(dataset, "val", filtered, model, kind)
                    score = val_metrics["f1"] if val_metrics["f1"] is not None else -1.0
                    if best is None or score > best[0]:
                        best = (score, threshold, filtered)
                if best is not None:
                    _, threshold, filtered = best
                    for split in ("fit", "val", "test", "all"):
                        metrics = evaluate_clusters(dataset, split, filtered, model, kind)
                        strategy_rows.append({"dataset": dataset, "model": model, "kind": kind,
                                              "strategy": f"weighted@{threshold}", "n_leads": len(ranked),
                                              "leads_used": "|".join(ranked), "split": split, **metrics})
    with (OUT / "strategy_metrics.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(strategy_rows[0]))
        writer.writeheader()
        writer.writerows(strategy_rows)

    # cross-lead cluster span audit (single-link semantics retained)
    audit_rows = []
    for dataset in ("incart", "mitdb"):
        stream_keys = {(key[0], row["model"], row["kind"])
                       for key, rows in events.items() for row in rows}
        for model in MODELS:
            for kind in sorted({k for (d, m, k) in stream_keys if d == dataset and m == model}):
                spans = []
                for key, streams in fused.items():
                    if key[0] != dataset:
                        continue
                    spans.extend(c["spread_ms"] for c in streams.get((model, kind), []))
                if spans:
                    flagged = sum(1 for value in spans if value > FUSE_MS)
                    audit_rows.append({"dataset": dataset, "model": model, "kind": kind,
                                       "clusters": len(spans), "span_flagged": flagged,
                                       "fraction_flagged": flagged / len(spans),
                                       "max_span_ms": max(spans),
                                       "p99_span_ms": float(np.percentile(spans, 99))})
    if audit_rows:
        with (OUT / "cluster_span_audit.csv").open("w", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(audit_rows[0]))
            writer.writeheader()
            writer.writerows(audit_rows)

    # ---------- consensus + HR
    def all_clusters_for(key):
        rows = []
        for model in MODELS:
            kinds = {row["kind"] for row in events.get(key, []) if row["model"] == model}
            for kind in kinds:
                rows.extend(stream_rows(events, key[0], key[1], key[2], model, kind, quality))
        return cluster_events(rows)

    def core_clusters_for(key):
        dataset, record, offset = key
        rows = []
        for model in MODELS:
            kinds = {row["kind"] for row in events.get(key, []) if row["model"] == model}
            for kind in kinds:
                rows.extend(row for row in stream_rows(events, dataset, record, offset, model, kind, quality)
                            if row["lead"] == core_lead[(dataset, record)])
        return cluster_events(rows)

    clusters_cache = {key: all_clusters_for(key) for key in reference}
    core_cache = {key: core_clusters_for(key) for key in reference}

    consensus_rows = []
    for dataset in ("incart", "mitdb"):
        for strategy, min_models, min_leads in (
                ("union", 1, 1), ("consensus2", 2, 1), ("consensus3", 3, 1),
                ("consensus2_lead2", 2, 2), ("consensus3_lead2", 3, 2)):
            for split in ("fit", "val", "test", "all"):
                tp = fp = fn = 0
                errors = []
                for key in reference:
                    if key[0] != dataset or (split != "all" and split_of[(key[0], key[1])] != split):
                        continue
                    clusters = clusters_cache[key]
                    cons = consensus_from(clusters, min_models, min_leads)
                    result = match_events([c["time_ms"] for c in cons], reference[key])
                    tp += result["tp"]; fp += result["fp"]; fn += result["fn"]
                    if result["mae"] is not None:
                        errors.append(result["mae"])
                consensus_rows.append({"dataset": dataset, "strategy": strategy, "split": split,
                                       "tp": tp, "fp": fp, "fn": fn, **prf(tp, fp, fn),
                                       "mae_ms": float(np.mean(errors)) if errors else None})
    # core-lead (single-lead) reference strategies
    for dataset in ("incart", "mitdb"):
        for strategy, min_models in (("core_lead_union", 1), ("core_lead_consensus2", 2)):
            for split in ("fit", "val", "test", "all"):
                tp = fp = fn = 0
                errors = []
                for key in reference:
                    if key[0] != dataset or (split != "all" and split_of[(key[0], key[1])] != split):
                        continue
                    cons = consensus_from(core_cache[key], min_models)
                    result = match_events([c["time_ms"] for c in cons], reference[key])
                    tp += result["tp"]; fp += result["fp"]; fn += result["fn"]
                    if result["mae"] is not None:
                        errors.append(result["mae"])
                consensus_rows.append({"dataset": dataset, "strategy": strategy, "split": split,
                                       "tp": tp, "fp": fp, "fn": fn, **prf(tp, fp, fn),
                                       "mae_ms": float(np.mean(errors)) if errors else None})
    with (OUT / "consensus_metrics.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(consensus_rows[0]))
        writer.writeheader()
        writer.writerows(consensus_rows)

    # ---------- cross-lead fragmentation: clusters per reference beat per model
    fragmentation = []
    for dataset in ("incart", "mitdb"):
        for model in MODELS:
            kinds = {row["kind"] for key, rows in events.items() if key[0] == dataset
                     for row in rows if row["model"] == model}
            for kind in sorted(kinds):
                refs_total = 0
                fragmented = 0
                extra = 0
                for key in reference:
                    if key[0] != dataset:
                        continue
                    refs = reference[key]
                    clusters = fuse_stream(stream_rows(events, key[0], key[1], key[2], model, kind, quality))
                    for ref in refs:
                        refs_total += 1
                        near = sum(1 for c in clusters if abs(c["time_ms"] - ref) <= MATCH_MS)
                        if near > 1:
                            fragmented += 1
                            extra += near - 1
                fragmentation.append({"dataset": dataset, "model": model, "kind": kind,
                                      "reference_beats": refs_total,
                                      "beats_with_multiple_clusters": fragmented,
                                      "extra_clusters": extra,
                                      "fraction": fragmented / refs_total if refs_total else None})
    with (OUT / "fragmentation.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(fragmentation[0]))
        writer.writeheader()
        writer.writerows(fragmentation)

    hr_rows = []
    for key in sorted(reference):
        dataset, record, offset = key
        refs = reference[key]
        ref_hr = hr_from_median_rr(refs)
        core_rows = []
        for model in MODELS:
            kinds = {row["kind"] for row in events.get(key, []) if row["model"] == model}
            for kind in kinds:
                core_rows.extend(row for row in stream_rows(events, dataset, record, offset, model, kind, quality)
                                 if row["lead"] == core_lead[(dataset, record)])
        core_clusters = fuse_stream(core_rows)
        clusters = clusters_cache[key]
        variants = {
            "core_lead_union": [c["time_ms"] for c in core_clusters],
            "core_lead_consensus2": [c["time_ms"] for c in consensus_from(core_clusters, 2)],
            "all_leads_union": [c["time_ms"] for c in clusters],
            "all_leads_consensus2": [c["time_ms"] for c in consensus_from(clusters, 2)],
            "all_leads_consensus3": [c["time_ms"] for c in consensus_from(clusters, 3)],
            "all_leads_consensus2_lead2": [c["time_ms"] for c in consensus_from(clusters, 2, 2)],
        }
        for strategy, times in variants.items():
            est = hr_from_median_rr(times)
            hr_rows.append({"dataset": dataset, "record": record, "offset_s": offset,
                            "split": split_of[(dataset, record)], "strategy": strategy,
                            "ref_hr": ref_hr, "est_hr": est,
                            "error": (est - ref_hr) if (est is not None and ref_hr is not None) else None,
                            "instantaneous_hr": hr_from_instantaneous(times)})
    with (OUT / "hr_windows.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(hr_rows[0]))
        writer.writeheader()
        writer.writerows(hr_rows)

    hr_summary = []
    for dataset in ("incart", "mitdb", "all"):
        for strategy in ("core_lead_union", "core_lead_consensus2", "all_leads_union",
                         "all_leads_consensus2", "all_leads_consensus3", "all_leads_consensus2_lead2"):
            subset = [r for r in hr_rows if (dataset == "all" or r["dataset"] == dataset)
                      and r["strategy"] == strategy]
            hr_summary.append({"dataset": dataset, "strategy": strategy, "n_windows": len(subset),
                               **hr_metrics([r["error"] for r in subset])})
    with (OUT / "hr_summary.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(hr_summary[0]))
        writer.writeheader()
        writer.writerows(hr_summary)

    # ---------- recovered beats / introduced false events
    recovered, introduced = [], []
    for key in sorted(reference):
        dataset, record, offset = key
        refs = reference[key]
        core_cons = consensus_from(core_cache[key], 2)
        all_cons = consensus_from(clusters_cache[key], 2)
        core_hit = {i for i, ref in enumerate(refs) if any(abs(c["time_ms"] - ref) <= MATCH_MS for c in core_cons)}
        all_hit = {i for i, ref in enumerate(refs) if any(abs(c["time_ms"] - ref) <= MATCH_MS for c in all_cons)}
        for index in sorted(all_hit - core_hit):
            recovered.append({"dataset": dataset, "record": record, "offset_s": offset,
                              "split": split_of[(dataset, record)],
                              "reference_ms": f"{refs[index]:.1f}", "lead": core_lead[(dataset, record)]})
        for cluster in all_cons:
            if any(abs(cluster["time_ms"] - ref) <= MATCH_MS for ref in refs):
                continue
            introduced.append({"dataset": dataset, "record": record, "offset_s": offset,
                               "split": split_of[(dataset, record)], "time_ms": f"{cluster['time_ms']:.1f}",
                               "n_leads": cluster["n_leads"], "n_models": cluster["n_models"],
                               "leads": cluster["leads"], "models": cluster["models"]})
    for name, rows in (("recovered_beats.csv", recovered), ("introduced_fp.csv", introduced)):
        with (OUT / name).open("w", newline="") as handle:
            if rows:
                writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
                writer.writeheader()
                writer.writerows(rows)

    # ---------- T-wave events (lead/model level and consensus level)
    tw_rows = []
    for key, rows in events.items():
        refs = reference[key]
        for row in rows:
            if any(abs(row["time_ms"] - ref) <= MATCH_MS for ref in refs):
                continue
            previous = refs[refs < row["time_ms"]]
            if previous.size and 150.0 <= row["time_ms"] - previous[-1] <= 500.0:
                tw_rows.append({"dataset": key[0], "record": key[1], "offset_s": key[2],
                                "level": "lead", "lead": row["lead"], "model": row["model"],
                                "kind": row["kind"], "time_ms": f"{row['time_ms']:.1f}"})
        for cluster in consensus_from(clusters_cache[key], 2):
            if any(abs(cluster["time_ms"] - ref) <= MATCH_MS for ref in refs):
                continue
            previous = refs[refs < cluster["time_ms"]]
            if previous.size and 150.0 <= cluster["time_ms"] - previous[-1] <= 500.0:
                tw_rows.append({"dataset": key[0], "record": key[1], "offset_s": key[2],
                                "level": "consensus2", "lead": cluster["leads"], "model": "consensus2",
                                "kind": "fused", "time_ms": f"{cluster['time_ms']:.1f}"})
    with (OUT / "twave_events.csv").open("w", newline="") as handle:
        if tw_rows:
            writer = csv.DictWriter(handle, fieldnames=list(tw_rows[0]))
            writer.writeheader()
            writer.writerows(tw_rows)

    # ---------- runtime
    runtime = defaultdict(list)
    seen_calls = set()
    with event_cache_path().open() as handle:
        for row in csv.DictReader(handle):
            call = (row["dataset"], row["record"], row["offset_s"], row["lead"], row["model"])
            if call in seen_calls or not row["runtime_ms"]:
                continue
            seen_calls.add(call)
            runtime[(row["dataset"], row["model"])].append(float(row["runtime_ms"]))
    with (OUT / "runtime.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["dataset", "model", "runs", "median_ms", "total_s"])
        writer.writeheader()
        for (dataset, model), values in sorted(runtime.items()):
            writer.writerow({"dataset": dataset, "model": model, "runs": len(values),
                             "median_ms": f"{np.median(values):.2f}",
                             "total_s": f"{np.sum(values) / 1000.0:.1f}"})

    print("wrote analysis tables to", OUT)
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("run")
    sub.add_parser("analyze")
    args = parser.parse_args()
    return run_inference() if args.command == "run" else analyze()


if __name__ == "__main__":
    raise SystemExit(main())
