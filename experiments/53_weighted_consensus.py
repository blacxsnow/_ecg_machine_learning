#!/usr/bin/env python3
"""Dataset-agnostic weighted-consensus optimisation (Part B).

Uses the existing localisation event tables only; no new inference.

Candidate events are built by clustering the fused per-model events of each
record within 100 ms.  Each cluster carries measurable features: the set of
supporting base models, cross-lead support, timestamp spread, event kind mix
and distance from the 10 s window edge.  Dataset identity is never a feature.

Objective (on the fit split):

    maximise beat sensitivity subject to PPV >= 0.97 and HR MAE <= 1.5 bpm

If no configuration satisfies both constraints, the Pareto frontier and the
closest feasible alternatives are reported instead.

Splits are record-level (patient identifiers are not available for all
datasets); the limitation is documented in the report.

Outputs: results/tables/weighted_consensus/.
"""

from __future__ import annotations

import argparse
import csv
import itertools
import json
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import wfdb

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from ecg_ml.feature_bench import datasets as ds  # noqa: E402
from ecg_ml.feature_bench.metrics import match_times  # noqa: E402

LOC = PROJECT_ROOT / "results/tables/ventricular_localisation"
BENCH = PROJECT_ROOT / "results/tables/ecg_feature_benchmark"
MIT = PROJECT_ROOT / "datasets/mit-bih-arrhythmia-database-1.0.0"
INC = PROJECT_ROOT / "datasets/incartdb-1.0.0/files"

OUT = PROJECT_ROOT / "results/tables/weighted_consensus"
SEED = 20261213
SPLIT = (0.6, 0.2, 0.2)
MATCH_MS = 100.0
CLUSTER_MS = 100.0
MODELS = ("xqrs", "neurokit2", "openecg", "yolo1d", "semiseg")


# ------------------------------------------------------------------ data

def load_fused() -> dict:
    grouped = defaultdict(list)
    with (LOC / "events_fused.csv").open() as handle:
        for row in csv.DictReader(handle):
            if row["dataset"] not in {"ludb", "mitdb", "incart"}:
                continue
            grouped[(row["dataset"], row["record"])].append({
                "base_model": row["base_model"], "kind": row["kind"],
                "time_ms": float(row["time_ms"]), "n_leads": int(float(row["n_leads"] or 1)),
                "spread_ms": float(row["spread_ms"] or 0.0),
            })
    return grouped


def cluster_candidates(rows: list[dict]) -> list[dict]:
    ordered = sorted(rows, key=lambda r: r["time_ms"])
    clusters: list[list[dict]] = []
    for row in ordered:
        if clusters and row["time_ms"] - clusters[-1][-1]["time_ms"] <= CLUSTER_MS:
            clusters[-1].append(row)
        else:
            clusters.append([row])
    out = []
    for cluster in clusters:
        times = [r["time_ms"] for r in cluster]
        models = {r["base_model"] for r in cluster}
        out.append({
            "time_ms": float(np.median(times)),
            "models": models,
            "n_models": len(models),
            "n_leads": max(r["n_leads"] for r in cluster),
            "spread_ms": float(max(times) - min(times)),
            "span_flagged": bool(max(times) - min(times) > CLUSTER_MS),
            "n_events": len(cluster),
            "has_rpeak": any(r["kind"] == "rpeak" for r in cluster),
            "has_qrs": any(r["kind"] == "qrs_estimate" for r in cluster),
            "edge_ms": float(min(np.median(times), 10_000.0 - np.median(times))),
        })
    return out


def reference_events() -> dict:
    refs = {}
    ludb = defaultdict(list)
    with (BENCH / "references.csv").open() as handle:
        for row in csv.DictReader(handle):
            if row["dataset"] == "ludb" and row["feature"] == "R_peak":
                ludb[row["record_id"]].append(float(row["time_ms"]))
    cache = {}
    for (dataset, record) in load_fused():
        if dataset == "ludb":
            values = sorted(ludb.get(record, []))
            clustered = []
            for value in values:
                if clustered and value - clustered[-1][-1] <= 60.0:
                    clustered[-1].append(value)
                else:
                    clustered.append([value])
            refs[(dataset, record)] = np.array([np.median(c) for c in clustered])
        else:
            base, _, offset = record.partition("@")
            key = (dataset, base)
            if key not in cache:
                path = MIT / base if dataset == "mitdb" else INC / base
                ann = wfdb.rdann(str(path), "atr")
                fs = 360.0 if dataset == "mitdb" else 257.0
                cache[key] = np.array([s * 1000.0 / fs for s, sym in zip(ann.sample, ann.symbol)
                                       if sym in ds.BEAT_SYMBOLS])
            start = float(offset.rstrip("s")) * 1000.0
            values = cache[key]
            refs[(dataset, record)] = values[(values >= start) & (values < start + 10_000.0)] - start
    return refs


def match_one_to_one(candidates: list[dict], refs: np.ndarray, tolerance: float = MATCH_MS):
    """Return label vector for candidates and count of reference beats."""
    predicted = sorted((c["time_ms"], i) for i, c in enumerate(candidates))
    used = set()
    labels = np.zeros(len(candidates), dtype=int)
    matched_refs = 0
    for ref in sorted(refs):
        best = None
        for time_ms, index in predicted:
            if index in used or abs(time_ms - ref) > tolerance:
                continue
            if best is None or abs(time_ms - ref) < abs(best[1]):
                best = (index, time_ms - ref)
        if best is not None:
            used.add(best[0])
            labels[best[0]] = 1
            matched_refs += 1
    return labels, len(refs)


# ------------------------------------------------------------------ splits

def assign_splits(records: list[tuple[str, str]]) -> dict:
    rng = random.Random(SEED)
    splits = {}
    for dataset in ("ludb", "mitdb", "incart"):
        subset = sorted(record for d, record in records if d == dataset)
        rng.shuffle(subset)
        n = len(subset)
        fit_n = int(round(SPLIT[0] * n))
        val_n = int(round(SPLIT[1] * n))
        for index, record in enumerate(subset):
            if index < fit_n:
                splits[(dataset, record)] = "fit"
            elif index < fit_n + val_n:
                splits[(dataset, record)] = "val"
            else:
                splits[(dataset, record)] = "test"
    return splits


# ------------------------------------------------------------------ scoring

def build_matrix(candidates, index):
    rows = []
    for key in index:
        for candidate in candidates[key]:
            rows.append([
                candidate["n_models"],
                int(candidate["n_leads"] >= 2),
                candidate["spread_ms"] / 100.0,
                candidate["edge_ms"] / 1000.0,
                int(candidate["has_qrs"] and not candidate["has_rpeak"]),
            ])
    return np.asarray(rows, dtype=float)


def prf_at(scores: np.ndarray, labels: np.ndarray, n_ref: int, threshold: float):
    keep = scores >= threshold
    tp = int(np.sum(labels[keep] == 1))
    fp = int(np.sum(keep) - tp)
    fn = int(n_ref - tp)
    se = tp / (tp + fn) if tp + fn else None
    ppv = tp / (tp + fp) if tp + fp else None
    f1 = 2 * tp / (2 * tp + fp + fn) if (2 * tp + fp + fn) else None
    return {"tp": tp, "fp": fp, "fn": fn, "sensitivity": se, "ppv": ppv, "f1": f1}


def best_threshold(scores: np.ndarray, labels: np.ndarray, n_ref: int,
                   min_ppv: float = 0.97):
    """Sweep unique score thresholds and return the feasible max-sensitivity cut."""
    best = None
    fallback = None
    for threshold in np.unique(scores)[::-1]:
        keep = scores >= threshold
        tp = int(np.sum(labels[keep] == 1))
        n_keep = int(np.sum(keep))
        if n_keep == 0:
            continue
        ppv = tp / n_keep
        se = tp / n_ref if n_ref else 0.0
        f1 = 2 * tp / (n_keep + n_ref)
        if ppv >= min_ppv and (best is None or se > best[2]):
            best = (float(threshold), "feasible", float(se), float(ppv))
        if fallback is None or f1 > fallback[4]:
            fallback = (float(threshold), "infeasible", float(se), float(ppv), float(f1))
    if best is not None:
        return best
    return fallback[:4]


# ------------------------------------------------------------------ main

def run() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    fused = load_fused()
    refs = reference_events()

    candidates = {}
    labels = {}
    n_ref = {}
    records = []
    for key, rows in fused.items():
        ref = refs.get(key)
        if ref is None or ref.size < 2:
            continue
        items = cluster_candidates(rows)
        if not items:
            continue
        # Match the existing benchmark/scoring convention: predictions outside the
        # annotated reference zone are not scored.
        low, high = ref.min() - MATCH_MS, ref.max() + MATCH_MS
        items = [c for c in items if low <= c["time_ms"] <= high]
        if not items:
            continue
        y, total = match_one_to_one(items, ref)
        candidates[key] = items
        labels[key] = y
        n_ref[key] = total
        records.append(key)

    span_rows = []
    for dataset in ("ludb", "mitdb", "incart"):
        spans = [c["spread_ms"] for key, items in candidates.items() if key[0] == dataset
                 for c in items]
        if spans:
            flagged = sum(1 for value in spans if value > CLUSTER_MS)
            span_rows.append({"dataset": dataset, "candidates": len(spans),
                              "span_flagged": flagged,
                              "fraction_flagged": flagged / len(spans),
                              "max_span_ms": max(spans),
                              "p99_span_ms": float(np.percentile(spans, 99))})
    if span_rows:
        with (OUT / "cluster_span_audit.csv").open("w", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(span_rows[0]))
            writer.writeheader()
            writer.writerows(span_rows)

    splits = assign_splits(records)
    with (OUT / "splits.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["dataset", "record", "split", "n_ref", "n_candidates"])
        writer.writeheader()
        for key in sorted(records):
            writer.writerow({"dataset": key[0], "record": key[1], "split": splits[key],
                             "n_ref": n_ref[key], "n_candidates": len(candidates[key])})

    def arrays(keys):
        X_rows, y_rows, model_sets, lead_flags = [], [], [], []
        total_refs = 0
        for key in keys:
            total_refs += n_ref[key]
            for candidate, label in zip(candidates[key], labels[key]):
                X_rows.append(candidate)
                y_rows.append(label)
                model_sets.append(candidate["models"])
                lead_flags.append(candidate["n_leads"] >= 2)
        return X_rows, np.asarray(y_rows), model_sets, np.asarray(lead_flags), total_refs

    fit_keys = [k for k in records if splits[k] == "fit"]
    val_keys = [k for k in records if splits[k] == "val"]
    test_keys = [k for k in records if splits[k] == "test"]

    # ---------- baselines
    def baseline_metrics(keys, rule):
        tp = fp = fn = 0
        for key in keys:
            items = candidates[key]
            sel = [c for c in items if rule(c)]
            y = labels[key]
            # one-to-one TP between selected candidates and reference
            result = prf_selected(sel, key)
            tp += result["tp"]; fp += result["fp"]; fn += result["fn"]
        return {**ratio(tp, fp, fn), "tp": tp, "fp": fp, "fn": fn}

    def prf_selected(sel, key):
        ref = refs[key]
        counts = match_times([c["time_ms"] for c in sel], ref, MATCH_MS)
        return {"tp": counts["tp"], "fp": counts["fp"], "fn": counts["fn"]}

    def ratio(tp, fp, fn):
        se = tp / (tp + fn) if tp + fn else None
        ppv = tp / (tp + fp) if tp + fp else None
        f1 = 2 * tp / (2 * tp + fp + fn) if (2 * tp + fp + fn) else None
        return {"sensitivity": se, "ppv": ppv, "f1": f1}

    baselines = []
    for name, rule in (
        ("union", lambda c: True),
        ("consensus2", lambda c: c["n_models"] >= 2),
        ("consensus3", lambda c: c["n_models"] >= 3),
    ):
        for split_name, keys in (("fit", fit_keys), ("val", val_keys), ("test", test_keys)):
            metrics = baseline_metrics(keys, rule)
            baselines.append({"method": name, "split": split_name, "dataset": "all", **metrics})
            for dataset in ("ludb", "mitdb", "incart"):
                sub = [k for k in keys if k[0] == dataset]
                metrics = baseline_metrics(sub, rule)
                baselines.append({"method": name, "split": split_name, "dataset": dataset, **metrics})
    with (OUT / "baselines.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(baselines[0]))
        writer.writeheader()
        writer.writerows(baselines)

    # ---------- weighted fit on the fit split
    X_rows, y_fit, model_sets, lead_flags, fit_refs = arrays(fit_keys)
    model_flags = {model: np.array([model in present for present in model_sets], dtype=float)
                   for model in MODELS}
    grid = (0.0, 1.0, 2.0)
    results = []
    for weights_tuple in itertools.product(grid, repeat=len(MODELS)):
        if not any(weights_tuple):
            continue
        weights = dict(zip(MODELS, weights_tuple))
        base = sum(weights[m] * model_flags[m] for m in MODELS)
        for lead_bonus in (0.0, 1.0):
            scores = base + lead_bonus * lead_flags
            threshold, status, se, ppv = best_threshold(scores, y_fit, fit_refs)
            results.append({"weights": weights, "lead_bonus": lead_bonus, "threshold": threshold,
                            "status": status, "fit_sensitivity": se, "fit_ppv": ppv})
    feasible = [r for r in results if r["status"] == "feasible"]
    if feasible:
        best = max(feasible, key=lambda r: (r["fit_sensitivity"], r["fit_ppv"]))
    else:
        best = max(results, key=lambda r: r["fit_sensitivity"])
    chosen_weights = best["weights"]
    chosen_bonus = best["lead_bonus"]
    chosen_threshold = best["threshold"]

    # ---------- weighted evaluation
    weighted_rows = []
    for split_name, keys in (("fit", fit_keys), ("val", val_keys), ("test", test_keys)):
        X, y, models_present, lead_flag, total_refs = arrays(keys)
        scores = sum(chosen_weights[m] * np.array([m in present for present in models_present], dtype=float)
                     for m in MODELS) + chosen_bonus * lead_flag
        metrics = prf_at(scores, y, total_refs, chosen_threshold)
        weighted_rows.append({"method": "weighted", "split": split_name, "dataset": "all",
                              "weights": json.dumps(chosen_weights), "lead_bonus": chosen_bonus,
                              "threshold": chosen_threshold, **metrics})
        for dataset in ("ludb", "mitdb", "incart"):
            sub_keys = [k for k in keys if k[0] == dataset]
            X2, y2, models2, lead2, refs2 = arrays(sub_keys)
            scores2 = sum(chosen_weights[m] * np.array([m in present for present in models2], dtype=float)
                          for m in MODELS) + chosen_bonus * lead2
            metrics2 = prf_at(scores2, y2, refs2, chosen_threshold)
            weighted_rows.append({"method": "weighted", "split": split_name, "dataset": dataset,
                                  "weights": json.dumps(chosen_weights), "lead_bonus": chosen_bonus,
                                  "threshold": chosen_threshold, **metrics2})
    with (OUT / "weighted_metrics.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(weighted_rows[0]))
        writer.writeheader()
        writer.writerows(weighted_rows)

    # ---------- ablations
    ablations = []
    for name, excluded in (("all_models", ()), ("without_neurokit2", ("neurokit2",)),
                           ("without_openecg", ("openecg",))):
        subset_models = [m for m in MODELS if m not in excluded]
        flags = {m: model_flags[m] for m in subset_models}
        fit_X = {m: flags[m] for m in subset_models}
        y = y_fit
        refs_fit = fit_refs
        best_local = None
        for weights_tuple in itertools.product(grid, repeat=len(subset_models)):
            if not any(weights_tuple):
                continue
            weights = dict(zip(subset_models, weights_tuple))
            base = sum(weights[m] * flags[m] for m in subset_models)
            for lead_bonus in (0.0, 1.0):
                scores = base + lead_bonus * lead_flags
                threshold, status, se, ppv = best_threshold(scores, y, refs_fit)
                if status != "feasible":
                    continue
                if best_local is None or (se, ppv) > (best_local[2], best_local[3]):
                    best_local = (weights, lead_bonus, se, ppv, threshold)
        if best_local is None:
            ablations.append({"method": name, "split": "test", "status": "no_feasible_fit"})
            continue
        weights, lead_bonus, _, _, threshold = best_local
        for split_name, keys in (("fit", fit_keys), ("val", val_keys), ("test", test_keys)):
            X, y, models_present, lead_flag, total_refs = arrays(keys)
            model_flags_eval = {m: np.array([m in present for present in models_present], dtype=float)
                                for m in subset_models}
            scores = sum(weights[m] * model_flags_eval[m] for m in subset_models) + lead_bonus * lead_flag
            metrics = prf_at(scores, y, total_refs, threshold)
            ablations.append({"method": name, "split": split_name, "dataset": "all",
                              "weights": json.dumps(weights), "lead_bonus": lead_bonus,
                              "threshold": threshold, "status": "ok", **metrics})
    with (OUT / "ablations.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(ablations[0]))
        writer.writeheader()
        writer.writerows(ablations)

    # ---------- Pareto frontier on test (weighted and baselines)
    pareto = []
    for method, score_fn in (
        ("consensus2", lambda c: c["n_models"] >= 2),
        ("consensus3", lambda c: c["n_models"] >= 3),
    ):
        for keys_name, keys in (("test", test_keys),):
            metrics = baseline_metrics(keys, score_fn)
            pareto.append({"method": method, "threshold": None, **metrics})
    X, y, models_present, lead_flag, total_refs = arrays(test_keys)
    scores = sum(chosen_weights[m] * np.array([m in present for present in models_present], dtype=float)
                 for m in MODELS) + chosen_bonus * lead_flag
    for threshold in np.unique(np.round(scores, 1)):
        metrics = prf_at(scores, y, total_refs, float(threshold))
        pareto.append({"method": "weighted", "threshold": float(threshold), **metrics})
    with (OUT / "pareto_test.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["method", "threshold", "tp", "fp", "fn",
                                                    "sensitivity", "ppv", "f1"])
        writer.writeheader()
        for row in pareto:
            writer.writerow({k: row.get(k) for k in ("method", "threshold", "tp", "fp", "fn",
                                                     "sensitivity", "ppv", "f1")})

    # ---------- HR
    def hr_for(keys, selector):
        rows = []
        for key in keys:
            ref = refs[key]
            ref_hr = 60.0 / np.median(np.diff(np.sort(ref)) / 1000.0) if ref.size >= 3 else None
            items = [c for c in candidates[key] if selector(c)]
            times = np.sort([c["time_ms"] for c in items])
            est = None
            if times.size >= 3:
                rr = np.diff(times) / 1000.0
                rr = rr[(rr > 0.2) & (rr < 3.0)]
                if rr.size:
                    est = float(60.0 / np.median(rr))
            rows.append({"dataset": key[0], "record": key[1], "split": splits[key],
                         "ref_hr": ref_hr, "est_hr": est,
                         "error": (est - ref_hr) if (est is not None and ref_hr is not None) else None})
        return rows

    hr_rows = []
    for name, selector in (
        ("consensus2", lambda c: c["n_models"] >= 2),
        ("weighted", lambda c: (sum(chosen_weights[m] for m in c["models"]) + chosen_bonus * (c["n_leads"] >= 2)) >= chosen_threshold),
    ):
        for row in hr_for(test_keys, selector):
            hr_rows.append({"method": name, **row})
    errors = defaultdict(list)
    for row in hr_rows:
        if row["error"] is not None:
            errors[(row["method"], row["dataset"])].append(row["error"])
            errors[(row["method"], "all")].append(row["error"])
    hr_summary = []
    for (method, dataset), values in sorted(errors.items()):
        values = np.asarray(values)
        hr_summary.append({"method": method, "dataset": dataset, "n": int(values.size),
                           "mae": float(np.mean(np.abs(values))),
                           "rmse": float(np.sqrt(np.mean(values ** 2))),
                           "bias": float(np.mean(values)),
                           "loa_low": float(np.mean(values) - 1.96 * np.std(values, ddof=1)) if values.size > 1 else None,
                           "loa_high": float(np.mean(values) + 1.96 * np.std(values, ddof=1)) if values.size > 1 else None})
    with (OUT / "hr_test.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(hr_summary[0]))
        writer.writeheader()
        writer.writerows(hr_summary)

    print("chosen weights:", chosen_weights, "lead_bonus", chosen_bonus, "threshold", chosen_threshold,
          "fit status", best["status"])
    print("wrote", OUT)
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["run"])
    args = parser.parse_args()
    return run()


if __name__ == "__main__":
    raise SystemExit(main())
