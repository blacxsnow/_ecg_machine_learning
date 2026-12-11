"""Independent verification of Experiment A saved test predictions.

This script does not train or modify the model.  It reloads the frozen manifest
and the saved probability table, checks split integrity, and recomputes the
reported metrics from the saved probabilities.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import polars as pl

from ecg_ml.challenge2020 import load_label_map, load_scored_codes
from ecg_ml.evaluation import (
    calibration_metrics,
    challenge_score,
    multilabel_f1,
    official_auc,
    per_class_metrics,
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
TABLES = PROJECT_ROOT / "results/tables/experiment_a"
MANIFEST = TABLES / "cohort_manifest.parquet"
PREDICTIONS = TABLES / "test_predictions.csv"
METRICS = TABLES / "test_metrics.json"
VERIFICATION = TABLES / "verification.json"
REPORT = PROJECT_ROOT / "results/reports/experiment_a_verification.md"


def close(a, b, tolerance=1e-6) -> bool:
    if a is None or b is None:
        return a is None and b is None
    if isinstance(a, float) and math.isnan(a):
        return isinstance(b, float) and math.isnan(b)
    return abs(float(a) - float(b)) <= tolerance


def main() -> int:
    if not PREDICTIONS.exists() or not METRICS.exists():
        raise SystemExit("run experiments/21_experiment_a_baseline.py first")

    manifest = pl.read_parquet(MANIFEST)
    predictions = pl.read_csv(PREDICTIONS)
    metrics = json.loads(METRICS.read_text())
    scored_codes = load_scored_codes()
    label_map = load_label_map()

    test_rows = manifest.filter(pl.col("split") == "test")
    test_uids = set(test_rows["record_uid"].to_list())
    pred_uids = set(predictions["record_uid"].to_list())

    checks: list[dict] = []

    def check(name: str, ok: bool, detail: str = "") -> None:
        checks.append({"check": name, "ok": bool(ok), "detail": detail})

    check(
        "prediction row count equals test split",
        predictions.height == test_rows.height,
        f"{predictions.height} vs {test_rows.height}",
    )
    check(
        "prediction UIDs equal test split UIDs",
        pred_uids == test_uids,
        f"missing={len(test_uids - pred_uids)} extra={len(pred_uids - test_uids)}",
    )
    check(
        "no duplicate prediction UIDs",
        predictions.height == len(pred_uids),
    )
    train_uids = set(
        manifest.filter(pl.col("split") == "train")["record_uid"].to_list()
    )
    val_uids = set(
        manifest.filter(pl.col("split") == "val")["record_uid"].to_list()
    )
    check(
        "no train UIDs in test predictions",
        not (pred_uids & train_uids),
    )
    check(
        "no validation UIDs in test predictions",
        not (pred_uids & val_uids),
    )

    # Align predictions to manifest order.
    order = {uid: i for i, uid in enumerate(predictions["record_uid"].to_list())}
    indices = [order[uid] for uid in test_rows["record_uid"].to_list()]
    prob_columns = [f"prob_{code}" for code in scored_codes]
    label_columns = [f"label_{code}" for code in scored_codes]
    probs = predictions.select(prob_columns).to_numpy()[indices].astype(np.float64)
    labels = predictions.select(label_columns).to_numpy()[indices].astype(np.int64)

    check("probability matrix shape", probs.shape == (len(test_rows), 27), str(probs.shape))
    check("label matrix shape", labels.shape == (len(test_rows), 27), str(labels.shape))
    check("probabilities finite", bool(np.isfinite(probs).all()))
    check("probabilities in [0, 1]", bool((probs >= 0).all() and (probs <= 1).all()))
    check("labels binary", bool(np.isin(labels, [0, 1]).all()))

    # Recompute metrics from saved predictions.
    f1 = multilabel_f1(probs, labels)
    auc = official_auc(probs, labels, scored_codes)
    challenge = challenge_score(probs, labels, scored_codes)
    calibration = calibration_metrics(probs, labels)
    per_class = per_class_metrics(probs, labels, scored_codes, label_map)

    reported = metrics["test"]
    check(
        "micro F1 matches",
        close(f1["micro_f1"], reported["multilabel_f1"]["micro_f1"]),
        f"{f1['micro_f1']} vs {reported['multilabel_f1']['micro_f1']}",
    )
    check(
        "macro F1 matches",
        close(f1["macro_f1"], reported["multilabel_f1"]["macro_f1"]),
        f"{f1['macro_f1']} vs {reported['multilabel_f1']['macro_f1']}",
    )
    check(
        "official macro AUROC matches",
        close(auc["macro_auroc"], reported["official_auc"]["macro_auroc"]),
        f"{auc['macro_auroc']} vs {reported['official_auc']['macro_auroc']}",
    )
    check(
        "official macro AUPRC matches",
        close(auc["macro_auprc"], reported["official_auc"]["macro_auprc"]),
        f"{auc['macro_auprc']} vs {reported['official_auc']['macro_auprc']}",
    )
    check(
        "official Challenge score matches",
        close(challenge, reported["challenge_score"]),
        f"{challenge} vs {reported['challenge_score']}",
    )
    check(
        "macro Brier matches",
        close(
            calibration["macro_brier"],
            reported["calibration"]["macro_brier"],
        ),
    )
    check(
        "macro ECE matches",
        close(calibration["macro_ece"], reported["calibration"]["macro_ece"]),
    )

    reported_per_class = {
        row["code"]: row for row in reported["per_class"]
    }
    per_class_mismatches = []
    for row in per_class:
        reference = reported_per_class.get(row["code"])
        if reference is None:
            per_class_mismatches.append(f"{row['code']}: missing")
            continue
        for key in ("precision", "recall", "specificity", "f1", "auroc", "auprc"):
            if not close(row[key], reference[key], tolerance=1e-6):
                per_class_mismatches.append(
                    f"{row['code']}.{key}: {row[key]} vs {reference[key]}"
                )
    check(
        "per-class metrics match",
        not per_class_mismatches,
        "; ".join(per_class_mismatches[:5]),
    )

    # Check the saved manifest's split-group and signal-hash integrity.
    group_counts = (
        manifest.group_by("split_group_id")
        .agg(pl.col("split").n_unique().alias("n"))
        .filter(pl.col("n") > 1)
    )
    check(
        "no split-group spans partitions",
        group_counts.height == 0,
        f"{group_counts.height} groups",
    )
    hash_counts = (
        manifest.group_by("signal_hash")
        .agg(pl.col("split").n_unique().alias("n"))
        .filter(pl.col("n") > 1)
    )
    check(
        "no signal hash spans partitions",
        hash_counts.height == 0,
        f"{hash_counts.height} hashes",
    )

    all_ok = all(item["ok"] for item in checks)
    output = {
        "all_checks_passed": all_ok,
        "checks": checks,
        "recomputed": {
            "micro_f1": f1["micro_f1"],
            "macro_f1": f1["macro_f1"],
            "macro_auroc": auc["macro_auroc"],
            "macro_auprc": auc["macro_auprc"],
            "challenge_score": challenge,
            "macro_brier": calibration["macro_brier"],
            "macro_ece": calibration["macro_ece"],
        },
        "test_records": len(test_rows),
        "manifest_sha256": (
            TABLES / "cohort_manifest.sha256"
        ).read_text().strip(),
    }
    VERIFICATION.write_text(
        json.dumps(output, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )

    lines = [
        "# Experiment A — independent verification",
        "",
        f"Overall: **{'PASS' if all_ok else 'FAIL'}**",
        "",
        "The saved probability table was reloaded and all reported test metrics",
        "were recomputed from it. No model training or inference was performed.",
        "",
        "| Check | Result | Detail |",
        "|---|---|---|",
    ]
    for item in checks:
        status = "PASS" if item["ok"] else "FAIL"
        detail = item["detail"].replace("|", "\\|")
        lines.append(f"| {item['check']} | {status} | {detail} |")
    lines.append("")
    lines.append("## Recomputed test metrics")
    lines.append("")
    lines.append("| Metric | Value |")
    lines.append("|---|---:|")
    for key, value in output["recomputed"].items():
        if value is None:
            rendered = "n/a"
        elif isinstance(value, float):
            rendered = f"{value:.6f}"
        else:
            rendered = str(value)
        lines.append(f"| {key} | {rendered} |")
    lines.append("")
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(json.dumps(output, indent=2, sort_keys=True))
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
