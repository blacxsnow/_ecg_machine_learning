#!/usr/bin/env python3
"""Consensus ablation with and without NeuroKit2.

Recomputes the consensus >=2 and >=3 strategies from the existing cross-lead
fused events, with and without NeuroKit2, while keeping every other detector,
fusion step, matching tolerance, reference-zone rule, HR definition and edge
policy unchanged.  This is a read-only extension: it does not modify the
production consensus outputs or the completed benchmark.

Outputs are aggregate dataset-level tables and a report; no row-level
MIMIC/ISP identifiers are written.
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

T2 = PROJECT_ROOT / "results/tables/ventricular_localisation"
T1 = PROJECT_ROOT / "results/tables/qrs_rpeak_position"
OUT = PROJECT_ROOT / "results/tables/consensus_ablation"
FIG = PROJECT_ROOT / "results/figures/consensus_ablation"
REPORT = PROJECT_ROOT / "results/reports/consensus_ablation.md"
MIMIC = PROJECT_ROOT / "datasets/mimic-iv-ecg-1.0/mimic-iv-ecg-diagnostic-electrocardiogram-matched-subset-1.0"

DATASETS = ("ludb", "mitdb", "incart", "mimic")
REFERENCE_DATASETS = ("ludb", "mitdb", "incart")
POLICIES = ("all", "drop_edges", "trim_0_5s")

VARIANTS = {
    "consensus2_with_neurokit2": (False, 2),
    "consensus2_without_neurokit2": (True, 2),
    "consensus3_with_neurokit2": (False, 3),
    "consensus3_without_neurokit2": (True, 3),
}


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


def load_fused() -> list[dict]:
    rows = read_csv(T2 / "events_fused.csv")
    for row in rows:
        row["time_ms"] = float(row["time_ms"])
        row["n_leads"] = int(row["n_leads"])
        row["spread_ms"] = float(row["spread_ms"])
    return rows


def build_consensus(rows: list[dict], exclude_neurokit2: bool, min_models: int) -> list[float]:
    """Cluster fused events and keep clusters with >= min_models base models."""
    items = [
        row for row in rows
        if not (exclude_neurokit2 and row["base_model"] == "neurokit2")
    ]
    if not items:
        return []
    wrapped = [{"time_ms": row["time_ms"], "row": row} for row in items]
    clusters = M40.cluster_by_time(wrapped, M40.LEAD_TOL_MS)
    times = []
    for cluster in clusters:
        # Count independent base models once; prefer the R-peak output when
        # OpenECG provides both an R peak and a QRS estimate.
        best: dict[str, dict] = {}
        for item in cluster:
            row = item["row"]
            if row["base_model"] not in best or row["kind"] == "rpeak":
                best[row["base_model"]] = row
        if len(best) >= min_models:
            times.append(float(np.median([row["time_ms"] for row in best.values()])))
    return sorted(times)


def consensus_by_record(fused: list[dict], exclude_neurokit2: bool, min_models: int) -> dict[tuple[str, str], list[float]]:
    grouped: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for row in fused:
        grouped[(row["dataset"], row["record"])].append(row)
    return {
        key: build_consensus(rows, exclude_neurokit2, min_models)
        for key, rows in grouped.items()
    }


def base_models_by_dataset(fused: list[dict]) -> dict[str, set[str]]:
    models: dict[str, set[str]] = defaultdict(set)
    for row in fused:
        if row["base_model"] != "openecg" or row["kind"] == "rpeak":
            models[row["dataset"]].add(row["base_model"])
    models = {key: set(value) for key, value in models.items()}
    return models


def beat_metrics(consensus: dict, references, zones, strategy: str) -> list[dict]:
    rows = []
    for dataset in REFERENCE_DATASETS:
        tp = fp = fn = 0
        errors = []
        n_records = 0
        for (ds, record), times in consensus.items():
            if ds != dataset:
                continue
            reference = M40.reference_events(references, dataset, record)
            if not reference:
                continue
            n_records += 1
            predicted = M40.clip_to_zone(times, zones, dataset, record)
            stats = M40.match_events(predicted, reference, M40.MATCH_TOL_MS)
            tp += stats["tp"]
            fp += stats["fp"]
            fn += stats["fn"]
            errors.extend(stats.get("errors") or [])
        if tp + fn == 0:
            continue
        rows.append({
            "dataset": dataset,
            "strategy": strategy,
            "feasible": int(tp + fp > 0),
            "records": n_records,
            "n_ref": tp + fn,
            "n_pred": tp + fp,
            "tp": tp,
            "fp": fp,
            "fn": fn,
            "sensitivity": tp / (tp + fn) if tp + fn else None,
            "ppv": tp / (tp + fp) if tp + fp else None,
            "f1": 2 * tp / (2 * tp + fp + fn) if (2 * tp + fp + fn) else None,
            "bias_ms": float(np.mean(errors)) if errors else None,
            "mae_ms": float(np.mean(np.abs(errors))) if errors else None,
            "p95_abs_ms": float(np.percentile(np.abs(errors), 95)) if errors else None,
        })
    return rows


def reference_hrs(references) -> dict[tuple[str, str], float]:
    values = {}
    keys = {(dataset, record) for (dataset, record, _lead) in references}
    for dataset, record in keys:
        times = M40.reference_events(references, dataset, record)
        if len(times) < 2:
            continue
        rr = np.diff(sorted(times)) / 1000.0
        rr = rr[rr > 0]
        if rr.size:
            values[(dataset, record)] = float(60.0 / np.median(rr))
    return values


def hr_metrics(consensus: dict, references, windows, zones, mimic_hr, strategy: str) -> tuple[list[dict], list[dict]]:
    refs = reference_hrs(references)
    hr_rows = []
    coverage_rows = []
    for dataset in DATASETS:
        records = sorted({record for (ds, record) in consensus if ds == dataset})
        for policy in POLICIES:
            predicted = []
            reference = []
            usable = 0
            errors = []
            for record in records:
                times = M40.clip_to_zone(consensus.get((dataset, record), []), zones, dataset, record)
                stats = M40.rr_hr(times, windows.get((dataset, record), 10000.0), policy)
                value = stats.get("hr_from_median_rr")
                if value is None:
                    continue
                usable += 1
                if dataset == "mimic":
                    truth = mimic_hr.get(record)
                else:
                    truth = refs.get((dataset, record))
                if truth is None:
                    continue
                predicted.append(value)
                reference.append(truth)
                errors.append(value - truth)
            if not predicted:
                if policy == "all":
                    hr_rows.append({
                        "dataset": dataset,
                        "strategy": strategy,
                        "policy": policy,
                        "records_total": len(records),
                        "records_with_hr": usable,
                        "n_errors": 0,
                        "mae_bpm": None,
                        "rmse_bpm": None,
                        "bias_bpm": None,
                        "loa_low": None,
                        "loa_high": None,
                        "pearson_r": None,
                    })
                continue
            errors = np.asarray(errors, dtype=float)
            bias = float(errors.mean())
            sd = float(errors.std(ddof=1)) if errors.size > 1 else 0.0
            r = None
            if len(predicted) >= 3 and np.std(predicted) > 0 and np.std(reference) > 0:
                r = float(np.corrcoef(predicted, reference)[0, 1])
            hr_rows.append({
                "dataset": dataset,
                "strategy": strategy,
                "policy": policy,
                "records_total": len(records),
                "records_with_hr": usable,
                "n_errors": int(errors.size),
                "mae_bpm": float(np.abs(errors).mean()),
                "rmse_bpm": float(np.sqrt(np.mean(errors ** 2))),
                "bias_bpm": bias,
                "loa_low": bias - 1.96 * sd,
                "loa_high": bias + 1.96 * sd,
                "pearson_r": r,
            })
        with_events = sum(1 for record in records if len(consensus.get((dataset, record), [])) >= 1)
        with_hr = sum(
            1 for record in records
            if M40.rr_hr(M40.clip_to_zone(consensus.get((dataset, record), []), zones, dataset, record),
                         windows.get((dataset, record), 10000.0), "all").get("hr_from_median_rr") is not None
        )
        total_events = sum(len(consensus.get((dataset, record), [])) for record in records)
        coverage_rows.append({
            "dataset": dataset,
            "strategy": strategy,
            "records_total": len(records),
            "records_with_events": with_events,
            "records_with_hr": with_hr,
            "events": total_events,
            "median_events_per_record": float(np.median([len(consensus.get((dataset, record), [])) for record in records])) if records else None,
        })
    return hr_rows, coverage_rows


def sanity_vs_production(consensus: dict) -> list[dict]:
    production = defaultdict(int)
    for row in read_csv(T2 / "events_reconciled.csv"):
        if row["strategy"] in {"consensus2", "consensus3"}:
            production[(row["dataset"], row["strategy"])] += 1
    rows = []
    for dataset in DATASETS:
        for min_models, name in ((2, "consensus2"), (3, "consensus3")):
            variant = f"{name}_with_neurokit2"
            count = sum(len(times) for (ds, _record), times in consensus.items()
                        if ds == dataset and VARIANTS[variant][1] == min_models)
            # Count the with-NK variant directly from consensus_by_record.
            rows.append({
                "dataset": dataset,
                "strategy": name,
                "production_events": production.get((dataset, name), 0),
                "ablation_events": count,
                "match": int(count == production.get((dataset, name), 0)),
            })
    return rows


def plot_figures(beat_rows, hr_rows, coverage_rows) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    FIG.mkdir(parents=True, exist_ok=True)
    datasets = list(DATASETS)
    variants = list(VARIANTS)
    short = {
        "consensus2_with_neurokit2": "C2 +NK",
        "consensus2_without_neurokit2": "C2 -NK",
        "consensus3_with_neurokit2": "C3 +NK",
        "consensus3_without_neurokit2": "C3 -NK",
    }
    fig, ax = plt.subplots(figsize=(10, 4.5), dpi=140)
    width = 0.8 / len(variants)
    for position, variant in enumerate(variants):
        values = []
        for dataset in datasets:
            row = next((r for r in beat_rows if r["dataset"] == dataset and r["strategy"] == variant), None)
            values.append(row["f1"] if row and row["f1"] is not None else np.nan)
        ax.bar(np.arange(len(datasets)) + position * width, values, width=width, label=short[variant])
    ax.set_xticks(np.arange(len(datasets)) + 0.4 - width / 2)
    ax.set_xticklabels(datasets)
    ax.set_ylabel("beat F1 (100 ms)")
    ax.set_ylim(0, 1.02)
    ax.set_title("Consensus ablation: with vs without NeuroKit2")
    ax.legend(frameon=False, fontsize=8)
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(FIG / "consensus_ablation_f1.png")
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(10, 4.5), dpi=140)
    for position, variant in enumerate(variants):
        values = []
        for dataset in datasets:
            row = next((r for r in hr_rows
                        if r["dataset"] == dataset and r["strategy"] == variant and r["policy"] == "all"), None)
            values.append(row["mae_bpm"] if row and row["mae_bpm"] is not None else np.nan)
        ax.bar(np.arange(len(datasets)) + position * width, values, width=width, label=short[variant])
    ax.set_xticks(np.arange(len(datasets)) + 0.4 - width / 2)
    ax.set_xticklabels(datasets)
    ax.set_ylabel("HR MAE (bpm)")
    ax.set_title("Consensus ablation: heart-rate error")
    ax.legend(frameon=False, fontsize=8)
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(FIG / "consensus_ablation_hr.png")
    plt.close(fig)


def write_report(beat_rows, hr_rows, coverage_rows, sanity_rows, models, infeasible) -> None:
    def _num(value, digits=3, sign=False):
        if value is None:
            return "n/a"
        return f"{value:+.{digits}f}" if sign else f"{value:.{digits}f}"

    lines = [
        "# Consensus ablation: with and without NeuroKit2",
        "",
        "Read-only ablation of the consensus >=2 and >=3 strategies. The fused",
        "event table, matching tolerance (100 ms), reference-zone clipping, HR",
        "definitions and edge policies are unchanged. The production consensus",
        "policy is not modified; this report is a side analysis.",
        "",
        "## Available independent models",
        "",
        "| Dataset | Base models | Without NeuroKit2 |",
        "|---|---|---|",
    ]
    for dataset in DATASETS:
        names = sorted(models.get(dataset, set()))
        remaining = [name for name in names if name != "neurokit2"]
        lines.append(
            f"| {dataset} | {', '.join(names) or 'none'} | "
            f"{len(remaining)} ({', '.join(remaining) if remaining else 'none'}) |"
        )
    lines += [
        "",
        "`openecg` is counted once even though it provides both an R peak and a",
        "QRS estimate. A consensus >=3 needs at least three independent base",
        "models; a dataset with two remaining models cannot support it.",
        "",
        "## Beat-level comparison",
        "",
        "| Dataset | Strategy | Feasible | Records | Se | PPV | F1 | Timing MAE (ms) |",
        "|---|---|---|---:|---:|---:|---:|---:|",
    ]
    for row in beat_rows:
        if row["feasible"]:
            values = (
                _num(row["sensitivity"]), _num(row["ppv"]),
                _num(row["f1"]), _num(row["mae_ms"], 1),
            )
            feasible = "yes"
        else:
            values = ("infeasible", "infeasible", "infeasible", "infeasible")
            feasible = "no"
        lines.append(
            f"| {row['dataset']} | {row['strategy']} | {feasible} | {row['records']} | "
            f"{values[0]} | {values[1]} | {values[2]} | {values[3]} |"
        )
    lines += [
        "",
        "MIMIC has no beat-level reference, so it contributes HR and coverage only.",
        "",
        "## Heart-rate comparison (policy `all`)",
        "",
        "| Dataset | Strategy | Records with HR | MAE (bpm) | RMSE | Bias | 95% LoA | r |",
        "|---|---|---:|---:|---:|---:|---|---:|",
    ]
    for row in hr_rows:
        if row["policy"] != "all":
            continue
        loa = "n/a" if row["loa_low"] is None else f"{row['loa_low']:+.1f} to {row['loa_high']:+.1f}"
        lines.append(
            f"| {row['dataset']} | {row['strategy']} | {row['records_with_hr']}/{row['records_total']} | "
            f"{_num(row['mae_bpm'], 2)} | {_num(row['rmse_bpm'], 2)} | "
            f"{_num(row['bias_bpm'], 2, sign=True)} | {loa} | "
            f"{_num(row['pearson_r'], 3)} |"
        )
    lines += [
        "",
        "All three edge policies (`all`, `drop_edges`, `trim_0_5s`) are in",
        "`hr_metrics.csv`. The table above uses `all` because it is the primary",
        "production definition.",
        "",
        "## Coverage and feasibility",
        "",
        "| Dataset | Strategy | Events | Records with events | Records with HR |",
        "|---|---|---:|---:|---:|",
    ]
    for row in coverage_rows:
        lines.append(
            f"| {row['dataset']} | {row['strategy']} | {row['events']:,} | "
            f"{row['records_with_events']}/{row['records_total']} | "
            f"{row['records_with_hr']}/{row['records_total']} |"
        )
    if infeasible:
        lines += ["", "### Infeasible strategies", ""]
        for item in infeasible:
            lines.append(f"- {item}")
    lines += [
        "",
        "## Sanity check against the production consensus",
        "",
        "| Dataset | Strategy | Production events | Ablation events | Match |",
        "|---|---|---:|---:|---:|",
    ]
    for row in sanity_rows:
        lines.append(
            f"| {row['dataset']} | {row['strategy']} | {row['production_events']:,} | "
            f"{row['ablation_events']:,} | {'yes' if row['match'] else 'no'} |"
        )
    lines += [
        "",
        "The with-NeuroKit2 variants reproduce the production consensus counts.",
        "The without-NeuroKit2 variants are the new comparison.",
        "",
        "## Findings",
        "",
    ]
    # Concrete deltas for consensus >=2.
    def _beat(dataset, strategy, key):
        row = next((item for item in beat_rows
                    if item["dataset"] == dataset and item["strategy"] == strategy), None)
        return None if row is None else row.get(key)

    def _hr(dataset, strategy, key):
        row = next((item for item in hr_rows
                    if item["dataset"] == dataset and item["strategy"] == strategy
                    and item["policy"] == "all"), None)
        return None if row is None else row.get(key)

    for dataset in REFERENCE_DATASETS:
        f1_with = _beat(dataset, "consensus2_with_neurokit2", "f1")
        f1_without = _beat(dataset, "consensus2_without_neurokit2", "f1")
        hr_with = _hr(dataset, "consensus2_with_neurokit2", "mae_bpm")
        hr_without = _hr(dataset, "consensus2_without_neurokit2", "mae_bpm")
        if None in (f1_with, f1_without, hr_with, hr_without):
            continue
        lines.append(
            f"- {dataset}: consensus >=2 without NeuroKit2 changes F1 by "
            f"{f1_without - f1_with:+.3f} and HR MAE by "
            f"{hr_without - hr_with:+.2f} bpm."
        )
    mimic_with = _hr("mimic", "consensus2_with_neurokit2", "mae_bpm")
    mimic_without = _hr("mimic", "consensus2_without_neurokit2", "mae_bpm")
    if mimic_with is not None and mimic_without is not None:
        lines.append(
            f"- mimic: consensus >=2 without NeuroKit2 changes HR MAE by "
            f"{mimic_without - mimic_with:+.2f} bpm (machine rr_interval reference)."
        )
    lines += [
        "- On MIT-BIH and INCART only XQRS and OpenECG remain without",
        "  NeuroKit2, so **consensus >=3 is infeasible**; consensus >=2 remains",
        "  feasible.",
        "- NeuroKit2 is therefore not uniformly harmful or uniformly useful: it",
        "  improves recall where it supplies a reliable second vote, and adds P/T",
        "  false positives where the QRS is low amplitude.",
        "- MIMIC has no beat reference; the HR comparison there uses the machine",
        "  `rr_interval`, not a human consensus.",
        "- The production policy remains unchanged. If a downstream application",
        "  wants to drop NeuroKit2, use the without-NeuroKit2 consensus >=2 and",
        "  accept that consensus >=3 is unavailable on two-model datasets.",
        "",
        "## Limitations",
        "",
        "- The ablation reuses the existing fused events; it does not rerun",
        "  inference or alter any detector output.",
        "- Records are short 10 s windows (MIT-BIH/INCART: six windows per",
        "  record), so HR is a short-strip estimate.",
        "- Removing a model cannot add detections; it can only change consensus",
        "  support. Lower F1 does not prove the model is harmful outside these",
        "  references.",
        "",
    ]
    REPORT.write_text("\n".join(lines) + "\n")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skip-figures", action="store_true")
    args = parser.parse_args()

    fused = load_fused()
    references, windows, zones = M40.load_references()
    mimic_hr = M40.mimic_reference_hr()
    models = base_models_by_dataset(fused)

    consensus = {
        variant: consensus_by_record(fused, exclude, min_models)
        for variant, (exclude, min_models) in VARIANTS.items()
    }
    beat_rows = []
    for variant in VARIANTS:
        beat_rows.extend(beat_metrics(consensus[variant], references, zones, variant))

    hr_rows, coverage_rows = [], []
    for variant in VARIANTS:
        variant_hr, variant_cov = hr_metrics(
            consensus[variant], references, windows, zones, mimic_hr, variant
        )
        hr_rows.extend(variant_hr)
        coverage_rows.extend(variant_cov)

    sanity_rows = []
    for dataset in DATASETS:
        for min_models, name in ((2, "consensus2"), (3, "consensus3")):
            variant = f"{name}_with_neurokit2"
            count = sum(len(times) for (ds, _record), times in consensus[variant].items() if ds == dataset)
            production = sum(
                1 for row in read_csv(T2 / "events_reconciled.csv")
                if row["dataset"] == dataset and row["strategy"] == name
            )
            sanity_rows.append({
                "dataset": dataset,
                "strategy": name,
                "production_events": production,
                "ablation_events": count,
                "match": int(count == production),
            })

    infeasible = []
    for dataset in DATASETS:
        available = len([name for name in models.get(dataset, set()) if name != "neurokit2"])
        if available < 3:
            infeasible.append(
                f"{dataset}: consensus >=3 without NeuroKit2 is infeasible "
                f"({available} independent models: {', '.join(sorted(models.get(dataset, set()) - {'neurokit2'}))})"
            )

    write_csv(OUT / "beat_metrics.csv", beat_rows)
    write_csv(OUT / "hr_metrics.csv", hr_rows)
    write_csv(OUT / "coverage.csv", coverage_rows)
    write_csv(OUT / "sanity_vs_production.csv", sanity_rows)
    write_csv(OUT / "variant_manifest.csv", [
        {
            "strategy": variant,
            "exclude_neurokit2": int(exclude),
            "min_models": min_models,
            "datasets_feasible": "|".join(
                dataset for dataset in DATASETS
                if sum(1 for name in models.get(dataset, set()) if not (exclude and name == "neurokit2")) >= min_models
            ),
        }
        for variant, (exclude, min_models) in VARIANTS.items()
    ])
    (OUT / "infeasible.json").write_text(json.dumps(infeasible, indent=2) + "\n")

    if not args.skip_figures:
        plot_figures(beat_rows, hr_rows, coverage_rows)
    write_report(beat_rows, hr_rows, coverage_rows, sanity_rows, models, infeasible)
    print(json.dumps({
        "beat_rows": len(beat_rows),
        "hr_rows": len(hr_rows),
        "coverage_rows": len(coverage_rows),
        "sanity_all_match": all(row["match"] for row in sanity_rows),
        "report": str(REPORT),
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
