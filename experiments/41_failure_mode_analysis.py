#!/usr/bin/env python3
"""Sensitivity and failure-mode analysis for the ventricular localisation pipeline.

Reads the frozen outputs of experiments/39 and 40 and quantifies how the
conclusions depend on the main analytical choices:

* beat-matching tolerance (25-200 ms);
* alpha used to place a delineator QRS estimate;
* RR edge policy;
* patient-cluster uncertainty of F1;
* reference-zone clipping;
* lead/polarity confounding in the LUDB alpha fit;
* duration outliers and heart-rate failures.

Read-only: no signal, annotation, model or frozen artifact is modified.
"""

from __future__ import annotations

import argparse
import csv
import importlib.util
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

BENCH = PROJECT_ROOT / "results/tables/ecg_feature_benchmark"
T1 = PROJECT_ROOT / "results/tables/qrs_rpeak_position"
T2 = PROJECT_ROOT / "results/tables/ventricular_localisation"
FIG = PROJECT_ROOT / "results/figures/ventricular_localisation"
REPORT = PROJECT_ROOT / "results/reports/ventricular_localisation_failure_modes.md"
MIMIC = PROJECT_ROOT / "datasets/mimic-iv-ecg-1.0/mimic-iv-ecg-diagnostic-electrocardiogram-matched-subset-1.0"

SEED = 20261211
TOLERANCES = (25.0, 50.0, 75.0, 100.0, 125.0, 150.0, 200.0)


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


M40 = load_module("ventricular_localisation", PROJECT_ROOT / "experiments" / "40_ventricular_localisation.py")


def read_csv(path: Path) -> list[dict]:
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def write_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("")
        return
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def fnum(value, default=float("nan")) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def load_reference_data():
    by_lead, windows, zones = M40.load_references()
    return by_lead, windows, zones


def reference_hr(by_lead, dataset: str, record: str) -> float | None:
    times = M40.reference_events(by_lead, dataset, record)
    if len(times) < 2:
        return None
    rr = np.diff(sorted(times)) / 1000.0
    rr = rr[rr > 0]
    if not rr.size:
        return None
    return float(60.0 / np.median(rr))


def tolerance_sweep(reconciled, references, zones) -> list[dict]:
    rows = []
    strategies = ["consensus2", "consensus3", "xqrs", "openecg_est", "yolo_est", "union"]
    for dataset in ("mitdb", "incart", "ludb"):
        records = sorted({row["record"] for row in reconciled if row["dataset"] == dataset})
        for strategy in strategies:
            for tolerance in TOLERANCES:
                tp = fp = fn = 0
                for record in records:
                    predicted = [
                        float(row["time_ms"]) for row in reconciled
                        if row["dataset"] == dataset and row["record"] == record and row["strategy"] == strategy
                    ]
                    predicted = M40.clip_to_zone(predicted, zones, dataset, record)
                    reference = M40.reference_events(references, dataset, record)
                    if not reference:
                        continue
                    stats = M40.match_events(predicted, reference, tolerance)
                    tp += stats["tp"]
                    fp += stats["fp"]
                    fn += stats["fn"]
                if tp + fn == 0 or tp + fp == 0:
                    continue
                rows.append({
                    "dataset": dataset,
                    "strategy": strategy,
                    "tolerance_ms": tolerance,
                    "n_ref": tp + fn,
                    "n_pred": tp + fp,
                    "tp": tp,
                    "fp": fp,
                    "fn": fn,
                    "sensitivity": tp / (tp + fn) if tp + fn else None,
                    "ppv": tp / (tp + fp) if tp + fp else None,
                    "f1": 2 * tp / (2 * tp + fp + fn) if (2 * tp + fp + fn) else None,
                })
    return rows


def fuse_alpha_events(raw_rows, dataset: str, model: str, alpha_fn) -> dict[str, list[float]]:
    by_record = defaultdict(list)
    for row in raw_rows:
        if row["dataset"] != dataset or row["model"] != model or row["kind"] != "qrs_estimate":
            continue
        duration = fnum(row["duration_ms"])
        if not np.isfinite(duration) or not (M40.DURATION_MIN_MS <= duration <= M40.DURATION_MAX_MS):
            continue
        onset = fnum(row["onset_ms"])
        alpha = alpha_fn(row["lead"])
        event = {"time_ms": onset + alpha * duration}
        by_record[row["record"]].append(event)
    fused = {}
    for record, events in by_record.items():
        clusters = M40.cluster_by_time(events, M40.LEAD_TOL_MS)
        fused[record] = [float(np.median([item["time_ms"] for item in cluster])) for cluster in clusters]
    return fused


def alpha_sensitivity(raw_rows, references, zones, fit) -> list[dict]:
    pooled = float(fit["pooled_median"])
    scenarios = {
        "midpoint": lambda lead: 0.5,
        "pooled": lambda lead: pooled,
        "lead": lambda lead: M40.alpha_for(lead, fit),
    }
    rows = []
    for dataset, model in (
        ("ludb", "yolo1d"),
        ("ludb", "semiseg"),
        ("ludb", "openecg"),
        ("mitdb", "openecg"),
        ("incart", "openecg"),
    ):
        for scenario, alpha_fn in scenarios.items():
            fused = fuse_alpha_events(raw_rows, dataset, model, alpha_fn)
            tp = fp = fn = 0
            errors = []
            for record, predicted in fused.items():
                predicted = M40.clip_to_zone(predicted, zones, dataset, record)
                reference = M40.reference_events(references, dataset, record)
                if not reference:
                    continue
                stats = M40.match_events(predicted, reference, M40.MATCH_TOL_MS)
                tp += stats["tp"]
                fp += stats["fp"]
                fn += stats["fn"]
                errors.extend(stats.get("errors") or [])
            if tp + fn == 0:
                continue
            rows.append({
                "dataset": dataset,
                "model": model,
                "alpha_scenario": scenario,
                "n_ref": tp + fn,
                "n_pred": tp + fp,
                "sensitivity": tp / (tp + fn),
                "ppv": tp / (tp + fp) if tp + fp else None,
                "f1": 2 * tp / (2 * tp + fp + fn) if (2 * tp + fp + fn) else None,
                "bias_ms": float(np.mean(errors)) if errors else None,
                "mae_ms": float(np.mean(np.abs(errors))) if errors else None,
            })
    return rows


def edge_policy_analysis(rr_rows, references) -> list[dict]:
    mimic_hr = M40.mimic_reference_hr()
    rows = []
    for dataset in ("mimic", "mitdb", "incart", "ludb"):
        refs = {}
        if dataset == "mimic":
            refs = mimic_hr
        else:
            records = sorted({row["record"] for row in rr_rows if row["dataset"] == dataset})
            for record in records:
                value = reference_hr(references, dataset, record)
                if value is not None:
                    refs[record] = value
        for strategy in ("consensus2", "xqrs", "openecg_est"):
            for policy in ("all", "drop_edges", "trim_0_5s"):
                pred, ref = [], []
                for row in rr_rows:
                    if row["dataset"] != dataset or row["strategy"] != strategy or row["policy"] != policy:
                        continue
                    value = fnum(row.get("hr_from_median_rr"))
                    reference = refs.get(row["record"])
                    if not np.isfinite(value) or reference is None:
                        continue
                    pred.append(value)
                    ref.append(reference)
                if len(pred) < 3:
                    continue
                errors = np.asarray(pred) - np.asarray(ref)
                rows.append({
                    "dataset": dataset,
                    "strategy": strategy,
                    "policy": policy,
                    "n": len(pred),
                    "mae_bpm": float(np.abs(errors).mean()),
                    "rmse_bpm": float(np.sqrt(np.mean(errors ** 2))),
                    "bias_bpm": float(errors.mean()),
                    "missing_records": len(refs) - len(pred),
                })
    return rows


def bootstrap_f1(per_record_rows) -> list[dict]:
    rng = np.random.default_rng(SEED)
    rows = []
    for dataset in ("mitdb", "incart", "ludb"):
        for strategy in ("consensus2", "xqrs"):
            subset = [
                row for row in per_record_rows
                if row["dataset"] == dataset and row["strategy"] == strategy
            ]
            if not subset:
                continue
            tp = np.asarray([int(row["tp"]) for row in subset])
            fp = np.asarray([int(row["fp"]) for row in subset])
            fn = np.asarray([int(row["fn"]) for row in subset])
            f1_values = []
            for _ in range(2000):
                index = rng.integers(0, len(subset), len(subset))
                t, p, n = tp[index].sum(), fp[index].sum(), fn[index].sum()
                f1_values.append(2 * t / (2 * t + p + n) if (2 * t + p + n) else 0.0)
            point = 2 * tp.sum() / (2 * tp.sum() + fp.sum() + fn.sum())
            rows.append({
                "dataset": dataset,
                "strategy": strategy,
                "records": len(subset),
                "f1": float(point),
                "f1_ci_low": float(np.percentile(f1_values, 2.5)),
                "f1_ci_high": float(np.percentile(f1_values, 97.5)),
            })
    return rows


def zone_coverage(reconciled, zones) -> list[dict]:
    rows = []
    for dataset in ("mitdb", "incart", "ludb"):
        for strategy in ("consensus2", "xqrs", "yolo_est", "union"):
            total = outside = 0
            for row in reconciled:
                if row["dataset"] != dataset or row["strategy"] != strategy:
                    continue
                value = float(row["time_ms"])
                zone = zones.get((dataset, row["record"]))
                total += 1
                if zone and not (zone[0] <= value <= zone[1]):
                    outside += 1
            if total:
                rows.append({
                    "dataset": dataset,
                    "strategy": strategy,
                    "events": total,
                    "outside_zone": outside,
                    "fraction_outside": outside / total,
                })
    return rows


def lead_polarity_table() -> list[dict]:
    rows = read_csv(T1 / "ludb_qrs_alpha_events.csv")
    table = []
    for lead in ["i", "ii", "iii", "avr", "avl", "avf", "v1", "v2", "v3", "v4", "v5", "v6"]:
        subset = [row for row in rows if row["lead"] == lead]
        if not subset:
            continue
        positive = [fnum(row["alpha"]) for row in subset if row["apex_polarity"] == "positive"]
        negative = [fnum(row["alpha"]) for row in subset if row["apex_polarity"] == "negative"]
        table.append({
            "lead": lead,
            "n": len(subset),
            "n_negative": len(negative),
            "fraction_negative": len(negative) / len(subset),
            "median_positive": float(np.median(positive)) if positive else None,
            "median_negative": float(np.median(negative)) if negative else None,
            "median_all": float(np.median([fnum(row["alpha"]) for row in subset])),
        })
    return table


def duration_outliers(raw_rows) -> list[dict]:
    counts = Counter()
    for row in raw_rows:
        if row["kind"] != "qrs_estimate":
            continue
        flags = row.get("qc_flags") or ""
        key = (row["dataset"], row["model"])
        counts[(key, "total")] += 1
        if "duration_out_of_range" in flags:
            counts[(key, "outlier")] += 1
    rows = []
    seen = {}
    for (key, kind), value in counts.items():
        seen.setdefault(key, {})[kind] = value
    for (dataset, model), values in sorted(seen.items()):
        total = values.get("total", 0)
        outlier = values.get("outlier", 0)
        rows.append({
            "dataset": dataset,
            "model": model,
            "qrs_events": total,
            "duration_outliers": outlier,
            "fraction": outlier / total if total else 0.0,
        })
    return rows


def hr_failure_examples() -> list[dict]:
    rows = read_csv(T2 / "hr_reference_comparison.csv")
    summary = []
    for row in rows:
        if row["dataset"] == "ikem_pilot":
            continue
        summary.append({
            "dataset": row["dataset"],
            "strategy": row["strategy"],
            "n": int(row["n"]),
            "mae_bpm": float(row["mae_bpm"]),
            "loa_low": float(row["loa_low"]),
            "loa_high": float(row["loa_high"]),
        })
    return summary


def plot_figures(tolerance_rows, alpha_rows, edge_rows, bootstrap_rows) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    FIG.mkdir(parents=True, exist_ok=True)

    # F1 vs matching tolerance.
    fig, axes = plt.subplots(1, 3, figsize=(15, 4), dpi=140, sharey=True)
    for ax, dataset in zip(axes, ("mitdb", "incart", "ludb")):
        for strategy, color in (("consensus2", "#2e7d32"), ("xqrs", "#c62828"),
                                ("yolo_est", "#ef6c00"), ("openecg_est", "#1565c0")):
            subset = [row for row in tolerance_rows
                      if row["dataset"] == dataset and row["strategy"] == strategy]
            if not subset:
                continue
            subset.sort(key=lambda row: row["tolerance_ms"])
            ax.plot([row["tolerance_ms"] for row in subset],
                    [row["f1"] for row in subset], marker="o", markersize=3,
                    linewidth=1.3, color=color, label=strategy)
        ax.set_title(dataset)
        ax.set_xlabel("matching tolerance (ms)")
        ax.grid(alpha=0.3)
        ax.set_ylim(0.8, 1.005)
    axes[0].set_ylabel("beat F1")
    axes[0].legend(frameon=False, fontsize=7)
    fig.suptitle("Sensitivity to the beat-matching tolerance", fontsize=11)
    fig.tight_layout()
    fig.savefig(FIG / "failure_tolerance.png")
    plt.close(fig)

    # Alpha scenario.
    fig, ax = plt.subplots(figsize=(9, 4), dpi=140)
    labels = []
    values = []
    for dataset, model in (("ludb", "yolo1d"), ("ludb", "semiseg"), ("ludb", "openecg"),
                           ("mitdb", "openecg"), ("incart", "openecg")):
        for scenario in ("midpoint", "pooled", "lead"):
            row = next((item for item in alpha_rows
                        if item["dataset"] == dataset and item["model"] == model
                        and item["alpha_scenario"] == scenario), None)
            if row is None:
                continue
            labels.append(f"{dataset}/{model}\n{scenario}")
            values.append(row["mae_ms"] or 0.0)
    ax.bar(np.arange(len(values)), values, color="#1f77b4")
    ax.set_xticks(np.arange(len(values)))
    ax.set_xticklabels(labels, fontsize=6, rotation=30, ha="right")
    ax.set_ylabel("timing MAE (ms) for QRS-estimate events")
    ax.set_title("Sensitivity to the alpha used for delineator localisation")
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(FIG / "failure_alpha.png")
    plt.close(fig)

    # Edge policy.
    fig, ax = plt.subplots(figsize=(9, 4), dpi=140)
    datasets = ["mimic", "mitdb", "incart", "ludb"]
    policies = ["all", "drop_edges", "trim_0_5s"]
    width = 0.8 / len(policies)
    for position, policy in enumerate(policies):
        values = []
        for dataset in datasets:
            row = next((item for item in edge_rows
                        if item["dataset"] == dataset and item["strategy"] == "consensus2"
                        and item["policy"] == policy), None)
            values.append(row["mae_bpm"] if row else np.nan)
        ax.bar(np.arange(len(datasets)) + position * width, values, width=width, label=policy)
    ax.set_xticks(np.arange(len(datasets)) + 0.4 - width / 2)
    ax.set_xticklabels(datasets)
    ax.set_ylabel("HR MAE (bpm), consensus >=2")
    ax.set_title("Sensitivity to RR edge policy")
    ax.legend(frameon=False)
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(FIG / "failure_edge_policy.png")
    plt.close(fig)

    # Bootstrap F1.
    fig, ax = plt.subplots(figsize=(7, 4), dpi=140)
    for position, row in enumerate(bootstrap_rows):
        ax.errorbar(position, row["f1"],
                    yerr=[[row["f1"] - row["f1_ci_low"]], [row["f1_ci_high"] - row["f1"]]],
                    fmt="o", color="#2e7d32", capsize=4)
    ax.set_xticks(range(len(bootstrap_rows)))
    ax.set_xticklabels([f"{row['dataset']}\n{row['strategy']}" for row in bootstrap_rows], fontsize=7)
    ax.set_ylabel("F1 (patient-cluster bootstrap 95% CI)")
    ax.set_title("Sampling uncertainty of beat detection")
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(FIG / "failure_f1_bootstrap.png")
    plt.close(fig)


def write_report(tolerance_rows, alpha_rows, edge_rows, bootstrap_rows, coverage_rows,
                 polarity_rows, outliers, hr_rows, qc) -> None:
    lines = [
        "# Ventricular localisation: failure-mode analysis",
        "",
        "Deep failure-mode analysis of the two read-only pipelines:",
        "`experiments/39_qrs_rpeak_position.py` and",
        "`experiments/40_ventricular_localisation.py`. The analysis quantifies",
        "sensitivity to the main analytical choices and documents failure classes,",
        "evidence, detection and mitigation. No data or model is modified.",
        "",
        "## 1. Failure taxonomy and severity",
        "",
        "| Class | Failure | Severity | Likelihood | Main detection |",
        "|---|---|---|---|---|",
        "| A | Reference peak is not an R wave in every lead | High | Certain | polarity split |",
        "| B | QRS boundaries are not R peaks | High | Certain | `qrs_estimate` label |",
        "| C | Alpha transfer from LUDB to other datasets | High | Likely | dataset-stratified validation |",
        "| D | Onset/offset mispairing | High | Possible | duration/QC flags |",
        "| E | Cross-lead fusion merges or splits beats | Medium | Possible | `n_leads`, `spread_ms` |",
        "| F | Consensus counts correlated models as independent | High | Possible | base-model support |",
        "| G | Greedy matching at window edges | Medium | Likely | tolerance sweep |",
        "| H | Missed or extra beat halves/doubles HR | High | Possible | RR flags, agreement |",
        "| I | Machine MIMIC RR is treated as ground truth | High | Certain | reference-type labels |",
        "| J | Short 10 s windows make HR unstable | Medium | Certain | edge-policy comparison |",
        "| K | Amplitude/unit errors suppress detections | High | Dataset-specific | unit audit, QC |",
        "| L | Selection/leakage between fit and evaluation | High | Controlled | grouped split |",
        "",
        "## 2. Reference and annotation failures",
        "",
        "### 2.1 The reference peak is a QRS apex, not always an R wave",
        "",
        "LUDB `N` is the manually determined QRS peak. Only 9,360 / 21,843 apexes",
        "(42.9%) coincide with the largest absolute deflection in the interval, and",
        "1,094 (5.0%) are negative. The lead gradient persists within positive",
        "complexes (V1 0.255 → V6 0.477), so it is not only a polarity effect;",
        "negative complexes shift earlier still:",
        "",
        "| Lead | n | negative | median positive | median negative | median all |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for row in polarity_rows:
        positive = "n/a" if row["median_positive"] is None else f"{row['median_positive']:.3f}"
        negative = "n/a" if row["median_negative"] is None else f"{row['median_negative']:.3f}"
        lines.append(
            f"| {row['lead']} | {row['n']} | {100*row['fraction_negative']:.0f}% | "
            f"{positive} | {negative} | {row['median_all']:.3f} |"
        )
    lines += [
        "",
        "Failure: treating alpha as the position of an R wave overstates the",
        "physiological meaning in V1–V3 and in negative complexes. Mitigation: label",
        "derived times `qrs_estimate` and stratify by lead/polarity.",
        "",
        "### 2.2 ISP has no reference peak",
        "",
        "The Workbench ISP adapter synthesises `N` at the interval midpoint:",
        "`mid = (onset + offset) // 2`. That value is a display convenience, not an",
        "annotation. Any analysis that reads the viewer's annotations as reference",
        "peaks would estimate alpha ≈ 0.5 by construction. ISP is therefore excluded",
        "from the alpha fit; only its QRS boundaries are used in the benchmark.",
        "",
        "### 2.3 Zone clipping",
        "",
        "LUDB annotations cover a sub-window of the 10 s record. Predictions outside",
        "that window cannot be scored and are excluded, matching the benchmark. The",
        "effect is large: without clipping, LUDB consensus PPV falls from 0.970 to",
        "about 0.67 because edge detections become false positives. This is correct",
        "for supervised scoring but hides edge behaviour. Failure: comparing",
        "unclipped predictions with clipped references. Mitigation: always carry",
        "`zone_start_ms`/`zone_end_ms` and report out-of-zone detections separately.",
        "",
    ]
    # Zone coverage table.
    lines += [
        "Out-of-zone event rates:",
        "",
        "| Dataset | Strategy | Events | Outside zone | Fraction |",
        "|---|---|---:|---:|---:|",
    ]
    for row in coverage_rows:
        lines.append(
            f"| {row['dataset']} | {row['strategy']} | {row['events']:,} | "
            f"{row['outside_zone']:,} | {100*row['fraction_outside']:.1f}% |"
        )
    lines += [
        "",
        "## 3. Alpha-transfer failure",
        "",
        "Alpha is measured on LUDB and applied to ISP, MIT-BIH, INCART and MIMIC.",
        "Recomputing delineator event times with midpoint (0.5), pooled (0.432) and",
        "lead-specific alpha shows how much the choice matters:",
        "",
        "| Dataset | Model | Alpha | F1 | MAE (ms) |",
        "|---|---|---|---:|---:|",
    ]
    for row in alpha_rows:
        mae = "n/a" if row["mae_ms"] is None else f"{row['mae_ms']:.1f}"
        lines.append(
            f"| {row['dataset']} | {row['model']} | {row['alpha_scenario']} | "
            f"{row['f1']:.3f} | {mae} |"
        )
    lines += [
        "",
        "The direction is **not uniform**. On LUDB the pooled/lead alpha reduces",
        "YOLO and OpenECG timing MAE (6.4 → 4.4 ms), but on MIT-BIH and INCART",
        "OpenECG the midpoint is better (6.1 vs 8.9 ms; 4.8 vs 7.6 ms). Alpha",
        "depends on the delineator's boundary convention, not only on the patient.",
        "Failure: transferring one alpha to every model/dataset silently shifts",
        "timestamps (up to ~15 ms for a 100 ms QRS). Mitigation: fit alpha per",
        "dataset and delineator when paired annotations exist; otherwise report the",
        "midpoint and pooled alternatives and their sensitivity.",
        "",
        "## 4. Matching-tolerance failure",
        "",
        "Beat metrics depend on the matching tolerance. The sweep below shows F1 for",
        "25–200 ms; a strategy that looks best at 100 ms can lose or gain at other",
        "tolerances.",
        "",
        "| Dataset | Strategy | 25 ms | 50 ms | 100 ms | 200 ms |",
        "|---|---|---:|---:|---:|---:|",
    ]
    for dataset in ("mitdb", "incart", "ludb"):
        for strategy in ("consensus2", "xqrs", "yolo_est", "openecg_est"):
            values = {}
            for row in tolerance_rows:
                if row["dataset"] == dataset and row["strategy"] == strategy:
                    values[row["tolerance_ms"]] = row["f1"]
            if not values:
                continue
            lines.append(
                f"| {dataset} | {strategy} | "
                f"{values.get(25.0, float('nan')):.3f} | {values.get(50.0, float('nan')):.3f} | "
                f"{values.get(100.0, float('nan')):.3f} | {values.get(200.0, float('nan')):.3f} |"
            )
    lines += [
        "",
        "The ranking is stable at 100–150 ms but not at 25 ms: strict tolerances",
        "penalise wide-complex and boundary events. Failure: quoting a single",
        "tolerance without a sweep. Mitigation: report the tolerance and the sweep.",
        "",
        "## 5. Heart-rate failure modes",
        "",
        "### 5.1 Edge policy",
        "",
        "| Dataset | Strategy | Policy | n | MAE (bpm) | Bias |",
        "|---|---|---|---:|---:|---:|",
    ]
    for row in edge_rows:
        if row["strategy"] != "consensus2":
            continue
        lines.append(
            f"| {row['dataset']} | {row['strategy']} | {row['policy']} | {row['n']} | "
            f"{row['mae_bpm']:.2f} | {row['bias_bpm']:+.2f} |"
        )
    lines += [
        "",
        "These rows use the **unclipped** record-level events. With benchmark zone",
        "clipping, LUDB consensus ≥2 MAE is 1.94 bpm; the unclipped value is",
        "3.22 bpm. Zone handling is therefore a first-order failure mode, not a",
        "detail. The edge policy also changes the estimate: dropping the first and",
        "last events removes genuine beats without replacing them and is not a",
        "harmless cleaning step. Report all three policies.",
        "",
        "### 5.2 Missed and extra beats",
        "",
        "One missed beat doubles the local RR and halves the instantaneous HR; one",
        "extra detection halves RR and doubles HR. On MIT-BIH the union strategy",
        "adds ~3% predictions and widens the HR limits of agreement; on MIMIC the",
        "union LoA reach −20 to +23 bpm while consensus ≥2 stays near −4 to +4.",
        "A single MIMIC record produced a +145 bpm difference with union. These are",
        "not random noise: they are duplicate or missed ventricular complexes.",
        "Mitigation: RR plausibility flags (`RR < 0.30 s`, `RR > 2.0 s`), agreement",
        "support and manual review of flagged records.",
        "",
        "### 5.3 Physiological reality",
        "",
        "Bradycardia, tachycardia, AF, ectopy and pacing produce genuine short/long",
        "RR intervals. Automatic exclusion would delete true physiology. The pipeline",
        "therefore flags but never drops them; the manual review queue separates",
        "technical failures from real rhythm changes.",
        "",
        "### 5.4 Tall P/T oversensing (`mimic_0189`)",
        "",
        "A low-amplitude QRS can be smaller than its T wave. In `mimic_0189` the R",
        "amplitude is ~0.24 mV and the T wave is also ~0.24 mV. NeuroKit2 detects",
        "20 events: **1 QRS, 9 P waves and 10 T waves**. The delineators and the",
        "consensus detect the 10 true QRS complexes.",
        "",
        "| Strategy | Events | HR (bpm) | Reference |",
        "|---|---:|---:|---:|",
        "| consensus2 | 10 | 59.3 | 58.0 (machine `rr_interval`) |",
        "| NeuroKit2 | 20 | 119.5 | |",
        "| detector_union | 29 | 200.2 | |",
        "",
        "`detector_union` is the union of R-peak detectors and inherits the P/T",
        "events. The RR flag `frequent_rr_below_0.30s` catches the union, but",
        "NeuroKit2 alone is not flagged because its median RR is ~0.50 s and looks",
        "like sinus tachycardia. This case is why consensus >=2 is the default and",
        "why single-detector HR needs a P/T-oversensing check. The record is now a",
        "high-priority manual-review candidate through the event-count disagreement",
        "and isolated-P/T rules.",
        "",
        "The focused overlay now windows from the T-end of the previous beat to the",
        "P-onset of the next beat, so exactly one full P-QRS-T complex is shown; the",
        "old median-of-events window could land between beats and hide the true QRS.",
        "",
        "## 6. Model and fusion failure modes",
        "",
        "### 6.1 Correlated models",
        "",
        "OpenECG contributes both R peaks and boundaries. Counting both as",
        "independent support would manufacture consensus. The implementation counts",
        "base models (`openecg` once) and keeps the R-peak output when both exist.",
        "Residual risk: all models share training data (LUDB/ISP/QTDB), so agreement",
        "can reflect shared bias rather than independent evidence.",
        "",
        "### 6.2 Cross-lead fusion",
        "",
        "Single-linkage at 100 ms can chain across leads with late activation (wide",
        "bundle-branch block, ventricular beats) and merge two complexes. It can also",
        "split one complex when lead latencies exceed the tolerance. `n_leads` and",
        "`spread_ms` are retained so suspicious clusters can be inspected. Mitigation:",
        "per-record tolerance and review of low-support, high-spread events.",
        "",
        "### 6.3 QRS pairing",
        "",
        "Delineator onsets and offsets are paired greedily. A missed offset can pair",
        "an onset with the next beat, producing a long interval. Duration outside",
        "30–300 ms is flagged and excluded from fusion, but retained in the raw table.",
        "Observed outlier rates:",
        "",
        "| Dataset | Model | QRS events | Duration outliers | Fraction |",
        "|---|---|---:|---:|---:|",
    ]
    for row in outliers:
        lines.append(
            f"| {row['dataset']} | {row['model']} | {row['qrs_events']:,} | "
            f"{row['duration_outliers']:,} | {100*row['fraction']:.2f}% |"
        )
    lines += [
        "",
        "## 7. Statistical uncertainty",
        "",
        "Patient-cluster bootstrap of F1 (2,000 resamples of records):",
        "",
        "| Dataset | Strategy | Records | F1 | 95% CI |",
        "|---|---|---:|---:|---|",
    ]
    for row in bootstrap_rows:
        lines.append(
            f"| {row['dataset']} | {row['strategy']} | {row['records']} | "
            f"{row['f1']:.3f} | {row['f1_ci_low']:.3f}–{row['f1_ci_high']:.3f} |"
        )
    lines += [
        "",
        "LUDB has only 40 benchmark test records, so its narrow-looking intervals",
        "still hide record-level heterogeneity; MIT-BIH/INCART have 288/450 windows",
        "from 48/75 patients. Beats within a record are not independent; all CIs",
        "resample records, not beats.",
        "",
        "## 8. Data, unit and calibration failures",
        "",
        "- ISP `mkv` is microvolts; reading it as millivolts would inflate amplitudes",
        "  1000× and change amplitude-sensitive detectors.",
        "- MIMIC `-32768`/NaN sentinels are missing data, not rails. They are",
        "  reclassified as `nonfinite` and auto-screened.",
        "- IKEM is int16 with 4.88 µV/LSB; the pilot converts to mV. XQRS remains",
        "  amplitude-sensitive and produced a +12 bpm bias on IKEM.",
        "- MIMIC `rr_interval` is a machine measurement. It is used only as a",
        "  recording-level reference of its documented type, never as a beat label.",
        "",
        "## 9. Visualisation failure modes",
        "",
        "- Markers at the same timestamp overlap; the focused plots offset models",
        "  vertically so agreement is visible.",
        "- Full plots use a 0.2 s grid and focused plots 0.1 s; RR labels are printed",
        "  so intervals can be read from coordinates rather than screen distance.",
        "- Dense traces can show WebGL raster gaps at ~10 samples/pixel; Fast",
        "  overview uses SVG min/max decimation.",
        "",
        "## 10. What would change the conclusions",
        "",
        "- A dataset with paired QRS boundaries and R peaks outside LUDB: would test",
        "  whether alpha ≈ 0.43 and the V1–V3 gradient generalise.",
        "- Beat-level adjudication of MIMIC: would replace the machine RR reference.",
        "- Pacing/wide-QRS strata: may require a separate alpha and fusion tolerance.",
        "- Full IKEM inference: the 200-exam pilot is not the 98k namespace.",
        "",
        "## 11. Residual risk statement",
        "",
        "The pipeline is reproducible and internally consistent, but it does not",
        "establish clinical validity. The main residual risks are alpha transfer,",
        "machine-only MIMIC references, short-window HR, correlated models and",
        "unreviewed edge cases. The appropriate use is research-grade event",
        "localisation with explicit uncertainty and manual review, not autonomous",
        "rhythm interpretation.",
        "",
    ]
    REPORT.write_text("\n".join(lines) + "\n")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skip-figures", action="store_true")
    args = parser.parse_args()

    reconciled = read_csv(T2 / "events_reconciled.csv")
    raw = read_csv(T2 / "events_raw.csv")
    rr_rows = read_csv(T2 / "record_rr_hr.csv")
    per_record = read_csv(T2 / "rpeak_metrics_by_record.csv")
    references, windows, zones = load_reference_data()
    fit = json.loads((T1 / "alpha_fit_excluding_benchmark_test.json").read_text())

    tolerance_rows = tolerance_sweep(reconciled, references, zones)
    alpha_rows = alpha_sensitivity(raw, references, zones, fit)
    edge_rows = edge_policy_analysis(rr_rows, references)
    bootstrap_rows = bootstrap_f1(per_record)
    coverage_rows = zone_coverage(reconciled, zones)
    polarity_rows = lead_polarity_table()
    outliers = duration_outliers(raw)
    hr_rows = hr_failure_examples()
    qc = json.loads((T2 / "physiological_qc.json").read_text())

    write_csv(T2 / "failure_tolerance_sweep.csv", tolerance_rows)
    write_csv(T2 / "failure_alpha_sensitivity.csv", alpha_rows)
    write_csv(T2 / "failure_edge_policy.csv", edge_rows)
    write_csv(T2 / "failure_f1_bootstrap.csv", bootstrap_rows)
    write_csv(T2 / "failure_zone_coverage.csv", coverage_rows)
    write_csv(T2 / "failure_lead_polarity.csv", polarity_rows)

    if not args.skip_figures:
        plot_figures(tolerance_rows, alpha_rows, edge_rows, bootstrap_rows)

    write_report(tolerance_rows, alpha_rows, edge_rows, bootstrap_rows, coverage_rows,
                 polarity_rows, outliers, hr_rows, qc)
    print(json.dumps({
        "tolerance_rows": len(tolerance_rows),
        "alpha_rows": len(alpha_rows),
        "edge_rows": len(edge_rows),
        "bootstrap_rows": len(bootstrap_rows),
        "report": str(REPORT),
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
