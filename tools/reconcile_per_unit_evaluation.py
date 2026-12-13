#!/usr/bin/env python3
"""Reconcile the per-unit evaluation aggregates with the 56 benchmark.

LUDB, MIT-BIH, INCART and ISP are recomputed from the same cache, so their
pooled detection counts must match the 56 ``beat_metrics_pooled.csv`` rows for
the five core models. Any difference indicates a matching or window bug.
"""

from __future__ import annotations

import csv
import sys
from pathlib import Path

import polars as pl

ROOT = Path(__file__).resolve().parents[1]
EVAL = ROOT / "results/tables/per_unit_evaluation"
BENCH = ROOT / "results/tables/all_model_all_lead"
CORE = ("wfdb_xqrs", "neurokit2", "openecg", "yolo1d", "semiseg")


def main() -> int:
    ours = pl.read_csv(EVAL / "summary_by_dataset_model.csv")
    theirs = pl.read_csv(BENCH / "beat_metrics_pooled.csv")
    theirs = theirs.filter(pl.col("model").is_in(CORE))
    failures = []
    for dataset in ("ludb", "mitdb", "incart", "isp"):
        for model in CORE:
            for kind in ("rpeak", "qrs_estimate"):
                a = ours.filter((pl.col("dataset") == dataset) & (pl.col("model") == model)
                                & (pl.col("stream") == kind))
                b = theirs.filter((pl.col("dataset") == dataset) & (pl.col("model") == model)
                                  & (pl.col("kind") == kind))
                if a.height == 0 and b.height == 0:
                    continue
                if a.height == 0 or b.height == 0:
                    failures.append(f"{dataset}/{model}/{kind}: missing on one side")
                    continue
                a, b = a.row(0, named=True), b.row(0, named=True)
                for field in ("tp", "fp", "fn"):
                    if int(a[field]) != int(b[field]):
                        failures.append(
                            f"{dataset}/{model}/{kind}: {field} {a[field]} != {b[field]}")
                print(f"{dataset:7s} {model:10s} {kind:13s} "
                      f"tp={a['tp']:6d} fp={a['fp']:6d} fn={a['fn']:6d}")
    if failures:
        print("\nRECONCILIATION FAILED")
        for item in failures:
            print(" -", item)
        return 1
    print("\nreconciliation OK: pooled TP/FP/FN match the 56 benchmark")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
