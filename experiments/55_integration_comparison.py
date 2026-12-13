#!/usr/bin/env python3
"""Part C: integration comparison of lead fusion and weighted consensus.

Four configurations on the Part A all-lead event cache:

  1. core_consensus2      - >=2 models on the scored lead (production-like)
  2. alllead_consensus2   - >=2 models after all-lead within-model fusion
  3. core_weighted        - Part B weights (xqrs 1, openecg 1) on the scored lead
  4. alllead_weighted     - the same weights applied to all-lead fused events

Weights come from Part B and are applied, not refitted: this is an external
application, not a tuned result.

Outputs: results/tables/alllead_fusion/integration_comparison.csv
"""

from __future__ import annotations

import csv
import importlib.util
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from ecg_ml.feature_bench import datasets as ds  # noqa: E402,F401

OUT = PROJECT_ROOT / "results/tables/alllead_fusion"
WEIGHTS = {"xqrs": 1.0, "openecg": 1.0}
THRESHOLD = 1.0


def load_module():
    spec = importlib.util.spec_from_file_location(
        "alllead", PROJECT_ROOT / "experiments/52_alllead_fusion_benchmark.py")
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def combine(module, key, events, use_all_leads, core_lead):
    rows = events.get(key, [])
    if not use_all_leads:
        rows = [row for row in rows if row["lead"] == core_lead]
        pseudo = [{"time_ms": row["time_ms"], "models": row["model"], "leads": row["lead"],
                   "n_leads": 1} for row in rows]
        return module.consensus_from(pseudo, 1)
    per_model = defaultdict(list)
    for row in rows:
        per_model[row["model"]].append(row)
    fused = []
    for items in per_model.values():
        for cluster in module.cluster_events(items):
            fused.append({"time_ms": cluster["time_ms"], "models": cluster["models"],
                          "leads": cluster["leads"], "n_leads": cluster["n_leads"]})
    return module.consensus_from(fused, 1)


def main() -> int:
    module = load_module()
    records = list(csv.DictReader((OUT / "records.csv").open()))
    split_of = {(r["dataset"], r["record"]): r["split"] for r in records}
    leads_of = {(r["dataset"], r["record"]): r["leads"].split("|") for r in records}
    core_lead = {("incart", r): "II" for d, r in split_of if d == "incart"}
    core_lead.update({("mitdb", r): leads_of[("mitdb", r)][0] for d, r in split_of if d == "mitdb"})

    events = defaultdict(list)
    with (OUT / "events_raw.csv").open() as handle:
        for row in csv.DictReader(handle):
            if row["status"] != "ok":
                continue
            events[(row["dataset"], row["record"], int(row["offset_s"]))].append({
                "lead": row["lead"], "model": row["model"], "base_model": row["model"],
                "kind": row["kind"], "time_ms": float(row["time_ms"])})

    reference = {}
    for dataset, record in split_of:
        signal, fs, _ = module.load_leads(dataset, record)
        duration_ms = signal.shape[0] * 1000.0 / fs
        for offset in module.OFFSETS_S:
            start_ms = offset * 1000.0
            if start_ms + module.WINDOW_MS > duration_ms + 1e-6:
                continue
            reference[(dataset, record, offset)] = module.reference_beats(
                dataset, record, start_ms, module.WINDOW_MS)

    configs = (
        ("core_consensus2", False, "consensus"),
        ("alllead_consensus2", True, "consensus"),
        ("core_weighted", False, "weighted"),
        ("alllead_weighted", True, "weighted"),
    )
    rows = []
    for dataset in ("incart", "mitdb"):
        for config, use_all, mode in configs:
            for split in ("fit", "val", "test", "all"):
                tp = fp = fn = 0
                hr_errors = []
                for key, refs in reference.items():
                    if key[0] != dataset:
                        continue
                    if split != "all" and split_of[(key[0], key[1])] != split:
                        continue
                    clusters = combine(module, key, events, use_all, core_lead[(dataset, key[1])])
                    if mode == "consensus":
                        selected = [c for c in clusters if c["n_models"] >= 2]
                    else:
                        selected = [c for c in clusters
                                    if sum(WEIGHTS.get(model, 0.0)
                                           for model in c["models"].split("|")) >= THRESHOLD]
                    result = module.match_events([c["time_ms"] for c in selected], refs)
                    tp += result["tp"]; fp += result["fp"]; fn += result["fn"]
                    est = module.hr_from_median_rr([c["time_ms"] for c in selected])
                    ref_hr = module.hr_from_median_rr(refs)
                    if est is not None and ref_hr is not None:
                        hr_errors.append(est - ref_hr)
                se = tp / (tp + fn) if tp + fn else None
                ppv = tp / (tp + fp) if tp + fp else None
                f1 = 2 * tp / (2 * tp + fp + fn) if (2 * tp + fp + fn) else None
                rows.append({"dataset": dataset, "config": config, "split": split,
                             "tp": tp, "fp": fp, "fn": fn,
                             "sensitivity": se, "ppv": ppv, "f1": f1,
                             "n_hr": len(hr_errors),
                             "hr_mae": float(np.mean(np.abs(hr_errors))) if hr_errors else None})

    with (OUT / "integration_comparison.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    for row in rows:
        if row["split"] == "test":
            print(f"{row['dataset']:7s}{row['config']:20s} Se {row['sensitivity']:.3f} "
                  f"PPV {row['ppv']:.3f} F1 {row['f1']:.3f} HR {row['hr_mae']:.2f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
