"""Experiment A: full-scale ungrouped Conv1D ECG baseline.

Trains the fixed baseline architecture on the frozen Experiment A cohort,
selects the best checkpoint on the validation split, and evaluates the held-out
test split exactly once after model selection.

This script never writes to a source dataset.  It reads the frozen manifest and
the preprocessed cache created by ``20_build_experiment_a_cohort.py``.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import random
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import polars as pl
import torch
from torch import nn
from torch.utils.data import DataLoader, Dataset
from tqdm import tqdm

from ecg_ml.challenge2020 import labels_to_multihot, load_label_map, load_scored_codes
from ecg_ml.evaluation import (
    calibration_metrics,
    challenge_score,
    multilabel_f1,
    official_auc,
    per_class_metrics,
    reliability_curve,
    save_probability_table,
)
from ecg_ml.models import BaselineCNN1D

PROJECT_ROOT = Path(__file__).resolve().parent.parent
TABLES = PROJECT_ROOT / "results/tables/experiment_a"
FIGURES = PROJECT_ROOT / "results/figures/experiment_a"
REPORT = PROJECT_ROOT / "results/reports/experiment_a_baseline.md"

MANIFEST = TABLES / "cohort_manifest.parquet"
CACHE = TABLES / "cache/signals_f16.npy"
HISTORY = TABLES / "training_history.csv"
RUN_CONFIG = TABLES / "run_config.json"
BEST = TABLES / "best_model.pt"
FINAL = TABLES / "final_model.pt"
LAST = TABLES / "last_model.pt"

SEED = 20261210
THRESHOLD = 0.5


class CachedECGDataset(Dataset):
    """Read preprocessed model inputs from a float16 memmap."""

    def __init__(
        self,
        cache_path: Path,
        cache_indices: np.ndarray,
        targets: np.ndarray,
    ) -> None:
        self.cache = np.load(cache_path, mmap_mode="r")
        self.cache_indices = np.asarray(cache_indices, dtype=np.int64)
        self.targets = np.asarray(targets, dtype=np.float32)

    def __len__(self) -> int:
        return len(self.cache_indices)

    def __getitem__(self, index: int):
        signal = np.asarray(
            self.cache[self.cache_indices[index]], dtype=np.float32
        )
        target = self.targets[index]
        return torch.from_numpy(signal), torch.from_numpy(target)


def _clean(value):
    """Recursively convert numpy values and non-finite floats for JSON."""

    if isinstance(value, dict):
        return {str(key): _clean(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_clean(item) for item in value]
    if isinstance(value, np.generic):
        value = value.item()
    if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
        return None
    return value


def _fmt(value, digits: int = 4) -> str:
    if value is None:
        return "n/a"
    if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
        return "n/a"
    if isinstance(value, int):
        return str(value)
    return f"{value:.{digits}f}"


def _label_text(codes: list[str], label_map: dict[str, dict[str, object]]) -> str:
    return ", ".join(
        f"{code} ({label_map.get(code, {}).get('acronym', '?')})" for code in codes
    )


def evaluate_split(
    probs: np.ndarray,
    labels: np.ndarray,
    scored_codes: list[str],
    label_map: dict[str, dict[str, object]],
) -> dict:
    per_class = per_class_metrics(
        probs, labels, scored_codes, label_map, threshold=THRESHOLD
    )
    f1 = multilabel_f1(probs, labels, threshold=THRESHOLD)
    calibration = calibration_metrics(probs, labels)
    auc = official_auc(probs, labels, scored_codes)
    try:
        challenge = challenge_score(probs, labels, scored_codes, threshold=THRESHOLD)
    except Exception as exc:  # pragma: no cover - defensive
        challenge = None
        auc["challenge_score_error"] = str(exc)
    return _clean(
        {
            "per_class": per_class,
            "multilabel_f1": f1,
            "calibration": calibration,
            "official_auc": auc,
            "challenge_score": challenge,
        }
    )


def predict(
    model: nn.Module,
    loader: DataLoader,
    device: torch.device,
    loss_fn: nn.Module | None = None,
):
    model.eval()
    probabilities: list[np.ndarray] = []
    targets: list[np.ndarray] = []
    total_loss = 0.0
    total_samples = 0
    with torch.no_grad():
        for signals, labels in tqdm(
        loader,
        desc="predict",
        leave=False,
        disable=os.environ.get("TQDM_DISABLE") == "1",
    ):
            signals = signals.to(device, non_blocking=True)
            labels = labels.to(device, non_blocking=True)
            logits = model(signals)
            if loss_fn is not None:
                total_loss += float(loss_fn(logits, labels).item()) * signals.shape[0]
                total_samples += signals.shape[0]
            probabilities.append(torch.sigmoid(logits).cpu().numpy())
            targets.append(labels.cpu().numpy())
    mean_loss = total_loss / total_samples if total_samples else None
    return np.concatenate(probabilities), np.concatenate(targets), mean_loss


def train_one_epoch(
    model: nn.Module,
    loader: DataLoader,
    optimizer: torch.optim.Optimizer,
    loss_fn: nn.Module,
    device: torch.device,
) -> float:
    model.train()
    total_loss = 0.0
    total_samples = 0
    for signals, labels in tqdm(
        loader,
        desc="train",
        leave=False,
        disable=os.environ.get("TQDM_DISABLE") == "1",
    ):
        signals = signals.to(device, non_blocking=True)
        labels = labels.to(device, non_blocking=True)
        optimizer.zero_grad(set_to_none=True)
        logits = model(signals)
        loss = loss_fn(logits, labels)
        loss.backward()
        optimizer.step()
        total_loss += float(loss.item()) * signals.shape[0]
        total_samples += signals.shape[0]
    return total_loss / max(total_samples, 1)


def build_manifest_targets(rows: list[dict], scored_codes: list[str]):
    targets = np.stack(
        [
            labels_to_multihot(json.loads(row["labels_scored"]), scored_codes)
            for row in rows
        ]
    )
    return targets.astype(np.float32)


def make_loader(
    rows: list[dict],
    targets: np.ndarray,
    cache_path: Path,
    *,
    shuffle: bool,
    batch_size: int,
) -> DataLoader:
    indices = np.asarray([int(row["cache_index"]) for row in rows], dtype=np.int64)
    dataset = CachedECGDataset(cache_path, indices, targets)
    return DataLoader(
        dataset,
        batch_size=batch_size,
        shuffle=shuffle,
        num_workers=0,
        pin_memory=False,
        drop_last=shuffle,
    )


def split_rows(rows: list[dict]):
    return {
        split: [row for row in rows if row["split"] == split]
        for split in ("train", "val", "test")
    }


def save_history(history: list[dict]) -> None:
    pl.DataFrame(history, infer_schema_length=None).write_csv(HISTORY)


def checkpoint_payload(
    model: nn.Module,
    optimizer: torch.optim.Optimizer,
    epoch: int,
    history: list[dict],
    config: dict,
) -> dict:
    return {
        "model_state": model.state_dict(),
        "optimizer_state": optimizer.state_dict(),
        "epoch": epoch,
        "history": history,
        "config": config,
    }


def load_checkpoint(path: Path, device: torch.device) -> dict:
    return torch.load(path, map_location=device, weights_only=False)


def plot_learning_curves(history: list[dict], path: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    epochs = [row["epoch"] for row in history]
    fig, axes = plt.subplots(2, 2, figsize=(12, 8), sharex=True)
    panels = [
        ("loss", "Loss", ("train_loss", "val_loss")),
        ("val_macro_auroc", "Validation macro AUROC", ("val_macro_auroc",)),
        ("val_macro_f1", "Validation macro F1", ("val_macro_f1",)),
        ("val_challenge_score", "Validation Challenge score", ("val_challenge_score",)),
    ]
    for ax, (key, title, keys) in zip(axes.ravel(), panels):
        for series in keys:
            values = [
                row.get(series) if row.get(series) is not None else np.nan
                for row in history
            ]
            ax.plot(epochs, values, marker="o", markersize=2.5, label=series)
        ax.set_title(title)
        ax.grid(alpha=0.3)
        if len(keys) > 1:
            ax.legend()
    for ax in axes[1]:
        ax.set_xlabel("Epoch")
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=180, facecolor="white")
    plt.close(fig)


def plot_per_class(per_class: list[dict], path: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    rows = [row for row in per_class if row["positives"] > 0]
    labels = [f"{row['acronym'] or row['code']}" for row in rows]
    f1_values = [row["f1"] if row["f1"] is not None else 0.0 for row in rows]
    support = [row["positives"] for row in rows]
    order = np.argsort(f1_values)
    fig, ax = plt.subplots(figsize=(10, max(5, 0.28 * len(rows) + 1.5)))
    positions = np.arange(len(rows))
    ax.barh(positions, [f1_values[i] for i in order], color="#1f77b4")
    ax.set_yticks(positions)
    ax.set_yticklabels([f"{labels[i]} (n={support[i]})" for i in order], fontsize=8)
    ax.set_xlabel("F1 at threshold 0.5")
    ax.set_title("Experiment A — per-class test F1")
    ax.set_xlim(0, 1)
    ax.grid(axis="x", alpha=0.3)
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=180, facecolor="white")
    plt.close(fig)


def plot_calibration(
    probs: np.ndarray,
    labels: np.ndarray,
    per_class: list[dict],
    scored_codes: list[str],
    path: Path,
) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    ranked = [row for row in per_class if row["positives"] > 0]
    ranked.sort(key=lambda row: row["positives"], reverse=True)
    selected = ranked[:6]
    fig, axes = plt.subplots(2, 3, figsize=(13, 8), sharex=True, sharey=True)
    for ax, row in zip(axes.ravel(), selected):
        index = row["class_index"]
        points = reliability_curve(probs, labels, index)
        if points:
            xs = [point[0] for point in points]
            ys = [point[1] for point in points]
            ax.plot(xs, ys, marker="o", label="observed")
        ax.plot([0, 1], [0, 1], linestyle="--", color="grey", label="ideal")
        ax.set_title(f"{row['acronym']} (n={row['positives']})", fontsize=9)
        ax.grid(alpha=0.3)
    for ax in axes[-1]:
        ax.set_xlabel("Mean predicted probability")
    for ax in axes[:, 0]:
        ax.set_ylabel("Observed positive rate")
    fig.suptitle("Experiment A — reliability of the six most frequent test classes")
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=180, facecolor="white")
    plt.close(fig)


def by_source_metrics(
    rows: list[dict],
    probs: np.ndarray,
    labels: np.ndarray,
    scored_codes: list[str],
    label_map: dict[str, dict[str, object]],
) -> list[dict]:
    sources = sorted({row["source"] for row in rows})
    output: list[dict] = []
    for source in sources:
        indices = [i for i, row in enumerate(rows) if row["source"] == source]
        if not indices:
            continue
        source_probs = probs[indices]
        source_labels = labels[indices]
        f1 = multilabel_f1(source_probs, source_labels, threshold=THRESHOLD)
        try:
            challenge = challenge_score(
                source_probs, source_labels, scored_codes, threshold=THRESHOLD
            )
        except Exception:
            challenge = None
        try:
            auc = official_auc(source_probs, source_labels, scored_codes)
            macro_auroc = auc["macro_auroc"]
            macro_auprc = auc["macro_auprc"]
        except Exception:
            macro_auroc = None
            macro_auprc = None
        support = int(source_labels.sum())
        output.append(
            {
                "source": source,
                "records": len(indices),
                "positive_labels": support,
                "micro_f1": f1["micro_f1"],
                "macro_f1": f1["macro_f1"],
                "macro_auroc": macro_auroc,
                "macro_auprc": macro_auprc,
                "challenge_score": challenge,
            }
        )
    return output


def class_support_by_source(
    rows: list[dict], scored_codes: list[str]
) -> list[dict]:
    output = []
    sources = sorted({row["source"] for row in rows})
    for source in sources:
        counts = {code: 0 for code in scored_codes}
        n = 0
        for row in rows:
            if row["source"] != source:
                continue
            n += 1
            for code in json.loads(row["labels_scored"]):
                counts[code] = counts.get(code, 0) + 1
        for code in scored_codes:
            output.append(
                {"source": source, "records": n, "code": code, "positives": counts[code]}
            )
    return output


def failure_cases(
    rows: list[dict],
    probs: np.ndarray,
    labels: np.ndarray,
    scored_codes: list[str],
    label_map: dict[str, dict[str, object]],
    *,
    limit: int = 100,
) -> list[dict]:
    binary = (probs >= THRESHOLD).astype(np.int64)
    output = []
    for index, row in enumerate(rows):
        truth = labels[index]
        pred = binary[index]
        fp = int(((pred == 1) & (truth == 0)).sum())
        fn = int(((pred == 0) & (truth == 1)).sum())
        true_codes = [
            scored_codes[i] for i in range(len(scored_codes)) if truth[i] == 1
        ]
        pred_codes = [
            scored_codes[i] for i in range(len(scored_codes)) if pred[i] == 1
        ]
        missed = [code for code in true_codes if code not in pred_codes]
        extra = [code for code in pred_codes if code not in true_codes]
        output.append(
            {
                "record_uid": row["record_uid"],
                "source": row["source"],
                "errors": fp + fn,
                "false_positives": fp,
                "false_negatives": fn,
                "true_labels": _label_text(true_codes, label_map),
                "predicted_labels": _label_text(pred_codes, label_map),
                "missed": _label_text(missed, label_map),
                "extra": _label_text(extra, label_map),
                "max_probability": float(probs[index].max()),
            }
        )
    output.sort(key=lambda row: (-row["errors"], -row["max_probability"]))
    return output[:limit]


def write_report(
    *,
    config: dict,
    cohort: dict,
    history: list[dict],
    test_metrics: dict,
    per_class_test: list[dict],
    by_source: list[dict],
    failures: list[dict],
    elapsed_seconds: float,
    peak_gpu_mb: float,
    parameter_count: int,
    run_errors: list[str],
) -> None:
    def metric(value, digits=4):
        return _fmt(value, digits)

    best_row = max(
        history,
        key=lambda row: (
            row.get("val_macro_auroc") if row.get("val_macro_auroc") is not None else -1
        ),
    )
    last_row = history[-1]
    lines: list[str] = []
    lines.append("# Experiment A — full ECG CNN baseline\n")
    lines.append(
        f"Completed: {datetime.now(timezone.utc).isoformat()}\n"
    )
    lines.append(
        "Architecture: ungrouped Conv1D baseline (12×5000 input, 27 logits). "
        "No grouped convolution, no model architecture changes.\n"
    )
    lines.append("## Cohort\n")
    lines.append(f"- Records: **{cohort['included_records']}**")
    lines.append(f"- Train / val / test: **{cohort['included_by_split'].get('train', 0)} / "
                 f"{cohort['included_by_split'].get('val', 0)} / "
                 f"{cohort['included_by_split'].get('test', 0)}**")
    lines.append(f"- Manifest SHA-256: `{cohort.get('manifest_sha256', 'n/a')}`")
    lines.append("")
    lines.append("| Source | Records |")
    lines.append("|---|---:|")
    for source, count in cohort["included_by_source"].items():
        lines.append(f"| {source} | {count} |")
    lines.append("")
    lines.append("### Excluded source records\n")
    lines.append("| Reason | Records |")
    lines.append("|---|---:|")
    for reason, count in cohort.get("excluded_by_reason", {}).items():
        lines.append(f"| {reason} | {count} |")
    lines.append("")
    lines.append("## Training configuration\n")
    lines.append(f"- Epochs completed: **{len(history)}** (configured {config['epochs']})")
    lines.append(f"- Batch size: {config['batch_size']}")
    lines.append(f"- Optimizer: {config['optimizer']}, learning rate {config['learning_rate']}")
    lines.append(f"- Loss: {config['loss']}")
    lines.append(f"- Seed: {config['seed']}")
    lines.append(
        f"- Device: {config.get('device')} ({config.get('cuda_device')}); "
        f"torch {config.get('torch_version')}"
    )
    lines.append(f"- Parameters: **{parameter_count:,}**")
    lines.append(f"- Wall-clock training + evaluation: **{elapsed_seconds/60:.2f} min**")
    lines.append(f"- Peak CUDA memory allocated: **{peak_gpu_mb:.1f} MB**")
    lines.append("")
    lines.append("## Learning-curve summary\n")
    lines.append("| Epoch | Train loss | Val loss | Val macro AUROC | Val macro F1 | Val Challenge |")
    lines.append("|---:|---:|---:|---:|---:|---:|")
    for row in history:
        lines.append(
            f"| {row['epoch']} | {metric(row.get('train_loss'))} | "
            f"{metric(row.get('val_loss'))} | {metric(row.get('val_macro_auroc'))} | "
            f"{metric(row.get('val_macro_f1'))} | "
            f"{metric(row.get('val_challenge_score'))} |"
        )
    lines.append("")
    lines.append(
        f"Best validation epoch: **{best_row['epoch']}** "
        f"(macro AUROC {metric(best_row.get('val_macro_auroc'))}). "
        f"Final validation epoch: **{last_row['epoch']}** "
        f"(macro AUROC {metric(last_row.get('val_macro_auroc'))}).\n"
    )
    lines.append("## Held-out test metrics\n")
    lines.append("| Metric | Value |")
    lines.append("|---|---:|")
    lines.append(f"| Micro F1 | {metric(test_metrics['multilabel_f1']['micro_f1'])} |")
    lines.append(f"| Macro F1 | {metric(test_metrics['multilabel_f1']['macro_f1'])} |")
    lines.append(f"| Official macro AUROC (24 scored classes) | {metric(test_metrics['official_auc']['macro_auroc'])} |")
    lines.append(f"| Official macro AUPRC (24 scored classes) | {metric(test_metrics['official_auc']['macro_auprc'])} |")
    lines.append(f"| Official Challenge score | {metric(test_metrics['challenge_score'])} |")
    lines.append(f"| Macro Brier score | {metric(test_metrics['calibration']['macro_brier'])} |")
    lines.append(f"| Macro ECE (10 bins) | {metric(test_metrics['calibration']['macro_ece'])} |")
    lines.append("")
    lines.append("## Per-class test performance\n")
    lines.append(
        "| Code | Class | Support | Precision | Recall | Specificity | F1 | AUROC | AUPRC |"
    )
    lines.append("|---|---|---:|---:|---:|---:|---:|---:|---:|")
    for row in per_class_test:
        lines.append(
            f"| {row['code']} | {row['acronym'] or row['name']} | {row['positives']} | "
            f"{metric(row['precision'])} | {metric(row['recall'])} | "
            f"{metric(row['specificity'])} | {metric(row['f1'])} | "
            f"{metric(row['auroc'])} | {metric(row['auprc'])} |"
        )
    lines.append("")
    lines.append("## Test performance by source\n")
    lines.append("| Source | Records | Positive labels | Micro F1 | Macro F1 | Macro AUROC | Macro AUPRC | Challenge |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|---:|")
    for row in by_source:
        lines.append(
            f"| {row['source']} | {row['records']} | {row['positive_labels']} | "
            f"{metric(row['micro_f1'])} | {metric(row['macro_f1'])} | "
            f"{metric(row['macro_auroc'])} | {metric(row['macro_auprc'])} | "
            f"{metric(row['challenge_score'])} |"
        )
    lines.append("")
    lines.append("## Failure cases (top 15 by error count)\n")
    lines.append("| Record | Source | Errors | FP | FN | Missed | Extra |")
    lines.append("|---|---|---:|---:|---:|---|---|")
    for row in failures[:15]:
        lines.append(
            f"| {row['record_uid']} | {row['source']} | {row['errors']} | "
            f"{row['false_positives']} | {row['false_negatives']} | "
            f"{row['missed']} | {row['extra']} |"
        )
    lines.append("")
    lines.append("## Poorly represented classes\n")
    weak = [
        row
        for row in per_class_test
        if row["positives"] < 20 or (row["f1"] is not None and row["f1"] < 0.2)
    ]
    if weak:
        lines.append(
            "| Code | Class | Support | F1 | Note |"
        )
        lines.append("|---|---|---:|---:|---|")
        for row in weak:
            note = "low support" if row["positives"] < 20 else "low F1"
            lines.append(
                f"| {row['code']} | {row['acronym'] or row['name']} | "
                f"{row['positives']} | {metric(row['f1'])} | {note} |"
            )
    else:
        lines.append("No class met the low-support or low-F1 reporting rule.")
    lines.append("")
    lines.append("## Errors and warnings during the run\n")
    if run_errors:
        for item in run_errors:
            lines.append(f"- {item}")
    else:
        lines.append("- None recorded.")
    lines.append("")
    lines.append("## Limitations\n")
    lines.append(
        "- The 27-class target is the Challenge scored ontology. Reliable source labels outside "
        "that ontology are preserved in the manifest but were not training targets; records with "
        "no scored target were excluded from this experiment."
    )
    lines.append(
        "- CPSC 2018, CPSC-Extra, Georgia and Chapman have no public patient identifier, so "
        "patient-level leakage cannot be ruled out for those sources. Exact duplicate model inputs "
        "were removed globally, but different recordings from the same patient may remain."
    )
    lines.append(
        "- The test split was evaluated once after checkpoint selection. No threshold tuning, "
        "calibration fitting or model selection used the test split."
    )
    lines.append(
        "- Single seed, fixed architecture, fixed optimizer and no hyperparameter search. Results "
        "are a baseline, not a tuned benchmark."
    )
    lines.append(
        "- Source labels are reference annotations, not a multi-reader consensus ground truth. "
        "Unresolved conflicts and uncertain records were excluded rather than adjudicated."
    )
    lines.append("")
    lines.append("## Artifacts\n")
    for item in [
        "results/tables/experiment_a/cohort_manifest.parquet",
        "results/tables/experiment_a/training_history.csv",
        "results/tables/experiment_a/best_model.pt",
        "results/tables/experiment_a/final_model.pt",
        "results/tables/experiment_a/last_model.pt",
        "results/tables/experiment_a/test_predictions.csv",
        "results/tables/experiment_a/test_metrics.json",
        "results/tables/experiment_a/per_class_test.csv",
        "results/tables/experiment_a/per_class_val.csv",
        "results/tables/experiment_a/by_source_test.csv",
        "results/tables/experiment_a/failure_cases.csv",
        "results/figures/experiment_a/learning_curves.png",
        "results/figures/experiment_a/per_class_f1.png",
        "results/figures/experiment_a/calibration.png",
    ]:
        lines.append(f"- `{item}`")
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--epochs", type=int, default=30)
    parser.add_argument("--batch-size", type=int, default=8)
    parser.add_argument("--lr", type=float, default=1e-3)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--device", default="cuda" if torch.cuda.is_available() else "cpu")
    args = parser.parse_args()

    TABLES.mkdir(parents=True, exist_ok=True)
    FIGURES.mkdir(parents=True, exist_ok=True)
    run_errors: list[str] = []

    random.seed(SEED)
    np.random.seed(SEED)
    torch.manual_seed(SEED)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(SEED)
        torch.cuda.reset_peak_memory_stats()
    torch.backends.cudnn.benchmark = False
    torch.backends.cudnn.deterministic = False

    scored_codes = load_scored_codes()
    label_map = load_label_map()
    rows = pl.read_parquet(MANIFEST).to_dicts()
    targets = build_manifest_targets(rows, scored_codes)
    splits = split_rows(rows)
    # Build per-split target arrays from manifest order so row alignment is exact.
    manifest_target_by_uid = {
        row["record_uid"]: targets[i] for i, row in enumerate(rows)
    }
    split_targets = {
        split: np.stack(
            [manifest_target_by_uid[row["record_uid"]] for row in splits[split]]
        )
        if splits[split]
        else np.zeros((0, len(scored_codes)), dtype=np.float32)
        for split in ("train", "val", "test")
    }

    loaders = {
        split: make_loader(
            splits[split],
            split_targets[split],
            CACHE,
            shuffle=(split == "train"),
            batch_size=args.batch_size,
        )
        for split in ("train", "val", "test")
    }

    device = torch.device(args.device)
    model = BaselineCNN1D(12, len(scored_codes), 5000).to(device)
    optimizer = torch.optim.Adam(model.parameters(), lr=args.lr)
    loss_fn = nn.BCEWithLogitsLoss()

    config = {
        "experiment": "A",
        "model": model.describe(),
        "epochs": args.epochs,
        "batch_size": args.batch_size,
        "learning_rate": args.lr,
        "optimizer": "Adam",
        "loss": "BCEWithLogitsLoss",
        "threshold": THRESHOLD,
        "seed": SEED,
        "target_fs": 500,
        "target_length": 5000,
        "center_mean": True,
        "train_records": len(splits["train"]),
        "val_records": len(splits["val"]),
        "test_records": len(splits["test"]),
        "device": str(device),
        "torch_version": torch.__version__,
        "cuda_device": torch.cuda.get_device_name(0) if torch.cuda.is_available() else None,
        "started_utc": datetime.now(timezone.utc).isoformat(),
        "manifest": str(MANIFEST.relative_to(PROJECT_ROOT)),
    }
    RUN_CONFIG.write_text(json.dumps(config, indent=2, sort_keys=True) + "\n")

    history: list[dict] = []
    start_epoch = 0
    best_score = -math.inf
    if args.resume and LAST.exists():
        checkpoint = load_checkpoint(LAST, device)
        model.load_state_dict(checkpoint["model_state"])
        if "optimizer_state" in checkpoint:
            optimizer.load_state_dict(checkpoint["optimizer_state"])
        start_epoch = int(checkpoint["epoch"]) + 1
        history = checkpoint.get("history", [])
        best_score = max(
            [
                row.get("val_macro_auroc")
                if row.get("val_macro_auroc") is not None
                else -math.inf
                for row in history
            ],
            default=-math.inf,
        )
        print(f"resuming from epoch {start_epoch}")

    start_time = time.perf_counter()
    for epoch in range(start_epoch, args.epochs):
        epoch_start = time.perf_counter()
        train_loss = train_one_epoch(
            model, loaders["train"], optimizer, loss_fn, device
        )
        val_probs, val_labels, val_loss = predict(
            model, loaders["val"], device, loss_fn
        )
        val_eval = evaluate_split(val_probs, val_labels, scored_codes, label_map)
        selection_score = (
            val_eval["official_auc"]["macro_auroc"]
            if val_eval["official_auc"]["macro_auroc"] is not None
            else -val_loss
        )
        row = {
            "epoch": epoch + 1,
            "train_loss": float(train_loss),
            "val_loss": val_loss,
            "val_macro_auroc": val_eval["official_auc"]["macro_auroc"],
            "val_macro_auprc": val_eval["official_auc"]["macro_auprc"],
            "val_micro_f1": val_eval["multilabel_f1"]["micro_f1"],
            "val_macro_f1": val_eval["multilabel_f1"]["macro_f1"],
            "val_challenge_score": val_eval["challenge_score"],
            "val_macro_brier": val_eval["calibration"]["macro_brier"],
            "val_macro_ece": val_eval["calibration"]["macro_ece"],
            "epoch_seconds": time.perf_counter() - epoch_start,
            "elapsed_seconds": time.perf_counter() - start_time,
            "gpu_peak_mb": (
                torch.cuda.max_memory_allocated() / 1e6
                if torch.cuda.is_available()
                else 0.0
            ),
        }
        history.append(row)
        save_history(history)
        torch.save(
            checkpoint_payload(model, optimizer, epoch, history, config), LAST
        )
        if selection_score > best_score:
            best_score = selection_score
            torch.save(
                {
                    "model_state": model.state_dict(),
                    "epoch": epoch,
                    "history": history,
                    "config": config,
                },
                BEST,
            )
        print(
            f"epoch {epoch+1}/{args.epochs} "
            f"train_loss={train_loss:.4f} val_loss={val_loss:.4f} "
            f"val_auroc={val_eval['official_auc']['macro_auroc']} "
            f"val_f1={val_eval['multilabel_f1']['macro_f1']:.4f}",
            flush=True,
        )

    torch.save(
        {
            "model_state": model.state_dict(),
            "epoch": args.epochs - 1,
            "history": history,
            "config": config,
        },
        FINAL,
    )
    elapsed_seconds = time.perf_counter() - start_time
    peak_gpu_mb = (
        torch.cuda.max_memory_allocated() / 1e6 if torch.cuda.is_available() else 0.0
    )

    # Model selection is complete.  Evaluate the held-out test split once.
    best_checkpoint = load_checkpoint(BEST if BEST.exists() else FINAL, device)
    model.load_state_dict(best_checkpoint["model_state"])
    val_probs, val_labels, _ = predict(model, loaders["val"], device, loss_fn)
    test_probs, test_labels, _ = predict(model, loaders["test"], device, loss_fn)
    val_metrics = evaluate_split(val_probs, val_labels, scored_codes, label_map)
    test_metrics = evaluate_split(test_probs, test_labels, scored_codes, label_map)

    per_class_test = test_metrics["per_class"]
    per_class_val = val_metrics["per_class"]
    pl.DataFrame(per_class_test, infer_schema_length=None).write_csv(
        TABLES / "per_class_test.csv"
    )
    pl.DataFrame(per_class_val, infer_schema_length=None).write_csv(
        TABLES / "per_class_val.csv"
    )

    test_rows = splits["test"]
    save_probability_table(
        TABLES / "test_predictions.csv",
        [row["record_uid"] for row in test_rows],
        [row["source"] for row in test_rows],
        test_probs,
        test_labels,
        scored_codes,
    )
    by_source = by_source_metrics(
        test_rows, test_probs, test_labels, scored_codes, label_map
    )
    pl.DataFrame(by_source, infer_schema_length=None).write_csv(
        TABLES / "by_source_test.csv"
    )
    support_rows = class_support_by_source(rows, scored_codes)
    pl.DataFrame(support_rows, infer_schema_length=None).write_csv(
        TABLES / "class_support_by_source.csv"
    )
    failures = failure_cases(
        test_rows, test_probs, test_labels, scored_codes, label_map
    )
    pl.DataFrame(failures, infer_schema_length=None).write_csv(
        TABLES / "failure_cases.csv"
    )

    no_support = [
        f"{row['acronym'] or row['code']} ({row['code']})"
        for row in per_class_test
        if row["positives"] == 0
    ]
    if no_support:
        run_errors.append(
            "Classes with no positive support in the held-out test split: "
            + ", ".join(no_support)
        )
    if test_metrics.get("challenge_score") is None:
        run_errors.append(
            "Official Challenge score could not be calculated on the test split."
        )
    sparse_sources = [
        f"{row['source']} ({row['records']} test records)"
        for row in by_source
        if row["records"] < 50
    ]
    if sparse_sources:
        run_errors.append(
            "Sources with fewer than 50 test records: " + ", ".join(sparse_sources)
        )

    metrics_output = {
        "validation": val_metrics,
        "test": test_metrics,
        "by_source_test": by_source,
        "elapsed_seconds": elapsed_seconds,
        "peak_gpu_mb": peak_gpu_mb,
        "parameter_count": model.parameter_count(),
        "best_epoch": best_checkpoint.get("epoch"),
        "test_records": len(test_rows),
        "scored_codes": scored_codes,
    }
    (TABLES / "test_metrics.json").write_text(
        json.dumps(_clean(metrics_output), indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )

    plot_learning_curves(history, FIGURES / "learning_curves.png")
    plot_per_class(per_class_test, FIGURES / "per_class_f1.png")
    plot_calibration(
        test_probs,
        test_labels,
        per_class_test,
        scored_codes,
        FIGURES / "calibration.png",
    )

    config["completed_utc"] = datetime.now(timezone.utc).isoformat()
    config["elapsed_seconds"] = elapsed_seconds
    config["peak_gpu_mb"] = peak_gpu_mb
    config["parameter_count"] = model.parameter_count()
    config["best_epoch"] = best_checkpoint.get("epoch")
    RUN_CONFIG.write_text(json.dumps(config, indent=2, sort_keys=True) + "\n")

    write_report(
        config=config,
        cohort=json.loads((TABLES / "cohort_summary.json").read_text()),
        history=history,
        test_metrics=test_metrics,
        per_class_test=per_class_test,
        by_source=by_source,
        failures=failures,
        elapsed_seconds=elapsed_seconds,
        peak_gpu_mb=peak_gpu_mb,
        parameter_count=model.parameter_count(),
        run_errors=run_errors,
    )

    print(
        json.dumps(
            {
                "best_epoch": best_checkpoint.get("epoch"),
                "test_micro_f1": test_metrics["multilabel_f1"]["micro_f1"],
                "test_macro_f1": test_metrics["multilabel_f1"]["macro_f1"],
                "test_macro_auroc": test_metrics["official_auc"]["macro_auroc"],
                "test_macro_auprc": test_metrics["official_auc"]["macro_auprc"],
                "test_challenge_score": test_metrics["challenge_score"],
                "elapsed_minutes": elapsed_seconds / 60,
                "peak_gpu_mb": peak_gpu_mb,
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
