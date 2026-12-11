"""Experiment B: factorised spatiotemporal Transformer baseline.

Reuses the frozen Experiment A cohort, cache, splits, ontology and
preprocessing.  Writes only to experiment_b paths; Experiment A artifacts are
never modified.

Early stopping monitors the official Challenge validation score, maximises it,
and stops after exactly five consecutive non-improving epochs.  The best
checkpoint is restored for the single held-out test evaluation.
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

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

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
from ecg_ml.transformer import FactorisedSpatiotemporalTransformer

PROJECT_ROOT = Path(__file__).resolve().parent.parent
A_TABLES = PROJECT_ROOT / "results/tables/experiment_a"
TABLES = PROJECT_ROOT / "results/tables/experiment_b"
FIGURES = PROJECT_ROOT / "results/figures/experiment_b"
REPORT = PROJECT_ROOT / "results/reports/experiment_b_transformer.md"

MANIFEST = A_TABLES / "cohort_manifest.parquet"
CACHE = A_TABLES / "cache/signals_f16.npy"
MANIFEST_HASH = A_TABLES / "cohort_manifest.sha256"

HISTORY = TABLES / "training_history.csv"
RUN_CONFIG = TABLES / "run_config.json"
BEST = TABLES / "best_model.pt"
FINAL = TABLES / "final_model.pt"
LAST = TABLES / "last_model.pt"

SEED = 20261210
BATCH_SIZE = 32
MAX_EPOCHS = 50
LR = 1e-4
WEIGHT_DECAY = 1e-4
GRAD_CLIP = 1.0
PATIENCE = 5
THRESHOLD = 0.5


class CachedECGDataset(Dataset):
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


def build_targets(rows: list[dict], scored_codes: list[str]) -> np.ndarray:
    return np.stack(
        [
            labels_to_multihot(json.loads(row["labels_scored"]), scored_codes)
            for row in rows
        ]
    ).astype(np.float32)


def make_loader(
    rows: list[dict],
    targets: np.ndarray,
    *,
    shuffle: bool,
    batch_size: int,
) -> DataLoader:
    indices = np.asarray([int(row["cache_index"]) for row in rows], dtype=np.int64)
    return DataLoader(
        CachedECGDataset(CACHE, indices, targets),
        batch_size=batch_size,
        shuffle=shuffle,
        num_workers=0,
        pin_memory=False,
        drop_last=shuffle,
    )


def train_one_epoch(
    model: nn.Module,
    loader: DataLoader,
    optimizer: torch.optim.Optimizer,
    loss_fn: nn.Module,
    scaler: torch.amp.GradScaler,
    device: torch.device,
    use_amp: bool,
    *,
    epoch: int = 0,
    log_interval: int = 0,
) -> float:
    model.train()
    total_loss = 0.0
    total_samples = 0
    autocast = torch.amp.autocast(
        device_type=device.type,
        dtype=torch.float16,
        enabled=use_amp,
    )
    for step, (signals, targets) in enumerate(
        tqdm(
            loader,
            desc="train",
            leave=False,
            disable=os.environ.get("TQDM_DISABLE") == "1",
        ),
        start=1,
    ):
        signals = signals.to(device, non_blocking=True)
        targets = targets.to(device, non_blocking=True)
        optimizer.zero_grad(set_to_none=True)
        with autocast:
            logits = model(signals)
            loss = loss_fn(logits, targets)
        if not torch.isfinite(loss):
            raise FloatingPointError(f"non-finite training loss: {loss.item()}")
        scaler.scale(loss).backward()
        scaler.unscale_(optimizer)
        torch.nn.utils.clip_grad_norm_(model.parameters(), GRAD_CLIP)
        scaler.step(optimizer)
        scaler.update()
        total_loss += float(loss.item()) * signals.shape[0]
        total_samples += signals.shape[0]
        if log_interval and step % log_interval == 0:
            print(
                f"  epoch {epoch} train step {step}/{len(loader)} "
                f"loss={total_loss / max(total_samples, 1):.4f}",
                flush=True,
            )
    return total_loss / max(total_samples, 1)


def predict(
    model: nn.Module,
    loader: DataLoader,
    device: torch.device,
    loss_fn: nn.Module | None,
    use_amp: bool,
    *,
    log_interval: int = 0,
    label: str = "val",
):
    model.eval()
    probabilities: list[np.ndarray] = []
    targets: list[np.ndarray] = []
    total_loss = 0.0
    total_samples = 0
    autocast = torch.amp.autocast(
        device_type=device.type,
        dtype=torch.float16,
        enabled=use_amp,
    )
    with torch.no_grad():
        for step, (signals, labels) in enumerate(
            tqdm(
                loader,
                desc="predict",
                leave=False,
                disable=os.environ.get("TQDM_DISABLE") == "1",
            ),
            start=1,
        ):
            signals = signals.to(device, non_blocking=True)
            labels = labels.to(device, non_blocking=True)
            with autocast:
                logits = model(signals)
                if loss_fn is not None:
                    loss = loss_fn(logits, labels)
            if loss_fn is not None:
                total_loss += float(loss.item()) * signals.shape[0]
                total_samples += signals.shape[0]
            probabilities.append(torch.sigmoid(logits.float()).cpu().numpy())
            targets.append(labels.cpu().numpy())
            if log_interval and step % log_interval == 0:
                print(
                    f"  {label} step {step}/{len(loader)}",
                    flush=True,
                )
    mean_loss = total_loss / total_samples if total_samples else None
    return np.concatenate(probabilities), np.concatenate(targets), mean_loss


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
    challenge = challenge_score(probs, labels, scored_codes, threshold=THRESHOLD)
    return _clean(
        {
            "per_class": per_class,
            "multilabel_f1": f1,
            "calibration": calibration,
            "official_auc": auc,
            "challenge_score": challenge,
        }
    )


def save_history(history: list[dict]) -> None:
    pl.DataFrame(history, infer_schema_length=None).write_csv(HISTORY)


def checkpoint_payload(
    model: nn.Module,
    optimizer: torch.optim.Optimizer,
    scaler: torch.amp.GradScaler,
    scheduler: torch.optim.lr_scheduler.ReduceLROnPlateau,
    epoch: int,
    history: list[dict],
    best_score: float,
    best_epoch: int | None,
    patience_counter: int,
    stopping_epoch: int | None,
    config: dict,
) -> dict:
    return {
        "model_state": model.state_dict(),
        "optimizer_state": optimizer.state_dict(),
        "scaler_state": scaler.state_dict(),
        "scheduler_state": scheduler.state_dict(),
        "epoch": epoch,
        "history": history,
        "best_score": best_score,
        "best_epoch": best_epoch,
        "patience_counter": patience_counter,
        "stopping_epoch": stopping_epoch,
        "config": config,
    }


def load_checkpoint(path: Path, device: torch.device) -> dict:
    return torch.load(path, map_location=device, weights_only=False)


def plot_learning_curves(history: list[dict], path: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    epochs = [row["epoch"] for row in history]
    fig, axes = plt.subplots(2, 3, figsize=(16, 8), sharex=True)
    panels = [
        ("loss", "Loss", ("train_loss", "val_loss")),
        ("val_challenge_score", "Validation Challenge score", ("val_challenge_score",)),
        ("val_macro_auroc", "Validation macro AUROC", ("val_macro_auroc",)),
        ("val_macro_f1", "Validation macro F1", ("val_macro_f1",)),
        ("lr", "Learning rate", ("lr",)),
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
    axes[1, 2].axis("off")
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
    ax.set_yticklabels(
        [f"{labels[i]} (n={support[i]})" for i in order], fontsize=8
    )
    ax.set_xlabel("F1 at threshold 0.5")
    ax.set_title("Experiment B — per-class test F1")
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
    fig.suptitle(
        "Experiment B — reliability of the six most frequent test classes"
    )
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=180, facecolor="white")
    plt.close(fig)


def by_source_metrics(
    rows: list[dict],
    probs: np.ndarray,
    labels: np.ndarray,
    scored_codes: list[str],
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
        output.append(
            {
                "source": source,
                "records": len(indices),
                "positive_labels": int(source_labels.sum()),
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
                {
                    "source": source,
                    "records": n,
                    "code": code,
                    "positives": counts[code],
                }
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
            row.get("val_challenge_score")
            if row.get("val_challenge_score") is not None
            else -math.inf
        ),
    )
    lines: list[str] = []
    lines.append("# Experiment B — factorised spatiotemporal Transformer\n")
    lines.append(f"Completed: {datetime.now(timezone.utc).isoformat()}\n")
    lines.append(
        "Architecture: shared patch projection, learned temporal/lead embeddings, "
        "2 temporal pre-LN blocks shared across leads, 2 inter-lead pre-LN blocks "
        "shared across patches, global average pooling, 27 logits.\n"
    )
    lines.append("## Cohort\n")
    lines.append(f"- Records: **{cohort['included_records']}**")
    lines.append(
        f"- Train / val / test: **{cohort['included_by_split'].get('train', 0)} / "
        f"{cohort['included_by_split'].get('val', 0)} / "
        f"{cohort['included_by_split'].get('test', 0)}**"
    )
    lines.append(f"- Manifest SHA-256: `{cohort.get('manifest_sha256', 'n/a')}`")
    lines.append("")
    lines.append("## Training configuration\n")
    lines.append(f"- Epochs completed: **{len(history)}** (maximum {config['max_epochs']})")
    lines.append(f"- Batch size: {config['batch_size']}")
    lines.append(f"- Optimizer: AdamW, lr {config['learning_rate']}, weight decay {config['weight_decay']}")
    lines.append(f"- Loss: BCEWithLogitsLoss")
    lines.append(f"- Gradient clipping: {config['grad_clip']}")
    lines.append(f"- Mixed precision: {config['mixed_precision']}")
    lines.append(f"- Seed: {config['seed']}")
    lines.append(f"- Parameters: **{parameter_count:,}**")
    lines.append(
        f"- Device: {config.get('device')} ({config.get('cuda_device')}); "
        f"torch {config.get('torch_version')}"
    )
    lines.append(f"- Wall-clock training + evaluation: **{elapsed_seconds/60:.2f} min**")
    lines.append(f"- Peak CUDA memory allocated: **{peak_gpu_mb:.1f} MB**")
    lines.append("")
    lines.append("## Early stopping\n")
    lines.append(
        f"- Monitor: validation official Challenge score (maximise)"
    )
    lines.append(f"- Patience: {config['early_stopping']['patience']} consecutive non-improving epochs")
    lines.append(f"- Best epoch: **{config['best_epoch']}**")
    lines.append(f"- Stopping epoch: **{config['stopping_epoch']}**")
    lines.append(f"- Best validation Challenge: **{metric(config['best_val_challenge'])}**")
    lines.append(f"- Best checkpoint restored for test evaluation: **yes**")
    lines.append("")
    lines.append("## Validation score history\n")
    lines.append("| Epoch | Val Challenge | Val macro AUROC | Val macro F1 | LR |")
    lines.append("|---:|---:|---:|---:|---:|")
    for row in history:
        lines.append(
            f"| {row['epoch']} | {metric(row.get('val_challenge_score'))} | "
            f"{metric(row.get('val_macro_auroc'))} | "
            f"{metric(row.get('val_macro_f1'))} | "
            f"{row.get('lr', 0.0):.2e} |"
        )
    lines.append("")
    lines.append("## Held-out test metrics\n")
    lines.append("| Metric | Value |")
    lines.append("|---|---:|")
    lines.append(f"| Micro F1 | {metric(test_metrics['multilabel_f1']['micro_f1'])} |")
    lines.append(f"| Macro F1 | {metric(test_metrics['multilabel_f1']['macro_f1'])} |")
    lines.append(
        f"| Official macro AUROC (24 scored classes) | "
        f"{metric(test_metrics['official_auc']['macro_auroc'])} |"
    )
    lines.append(
        f"| Official macro AUPRC (24 scored classes) | "
        f"{metric(test_metrics['official_auc']['macro_auprc'])} |"
    )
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
    lines.append(
        "| Source | Records | Positive labels | Micro F1 | Macro F1 | Macro AUROC | Macro AUPRC | Challenge |"
    )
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
    lines.append("## Errors and warnings during the run\n")
    if run_errors:
        for item in run_errors:
            lines.append(f"- {item}")
    else:
        lines.append("- None recorded.")
    lines.append("")
    lines.append("## Limitations\n")
    lines.append(
        "- The 27-class target is the Challenge scored ontology. Records with no "
        "scored target were excluded from the shared Experiment A cohort."
    )
    lines.append(
        "- CPSC 2018, CPSC-Extra, Georgia and Chapman have no public patient "
        "identifier, so patient-level leakage cannot be ruled out for those sources."
    )
    lines.append(
        "- The test split was evaluated once after early stopping and best-checkpoint "
        "restoration. No test-based threshold tuning or model selection was performed."
    )
    lines.append(
        "- Single seed, fixed architecture, fixed optimizer and no hyperparameter search."
    )
    lines.append(
        "- Source labels are reference annotations, not a multi-reader consensus ground truth."
    )
    lines.append("")
    lines.append("## Artifacts\n")
    for item in [
        "results/tables/experiment_b/run_config.json",
        "results/tables/experiment_b/training_history.csv",
        "results/tables/experiment_b/best_model.pt",
        "results/tables/experiment_b/final_model.pt",
        "results/tables/experiment_b/last_model.pt",
        "results/tables/experiment_b/validation_predictions.csv",
        "results/tables/experiment_b/test_predictions.csv",
        "results/tables/experiment_b/test_metrics.json",
        "results/tables/experiment_b/per_class_test.csv",
        "results/tables/experiment_b/per_class_val.csv",
        "results/tables/experiment_b/by_source_test.csv",
        "results/tables/experiment_b/class_support_by_source.csv",
        "results/tables/experiment_b/failure_cases.csv",
        "results/figures/experiment_b/learning_curves.png",
        "results/figures/experiment_b/per_class_f1.png",
        "results/figures/experiment_b/calibration.png",
    ]:
        lines.append(f"- `{item}`")
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--max-epochs", type=int, default=MAX_EPOCHS)
    parser.add_argument("--batch-size", type=int, default=BATCH_SIZE)
    parser.add_argument("--lr", type=float, default=LR)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--log-interval", type=int, default=50)
    parser.add_argument(
        "--device", default="cuda" if torch.cuda.is_available() else "cpu"
    )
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
    manifest = pl.read_parquet(MANIFEST)
    rows = manifest.to_dicts()
    targets = build_targets(rows, scored_codes)
    target_by_uid = {row["record_uid"]: targets[i] for i, row in enumerate(rows)}
    splits = {
        split: [row for row in rows if row["split"] == split]
        for split in ("train", "val", "test")
    }
    split_targets = {
        split: np.stack([target_by_uid[row["record_uid"]] for row in splits[split]])
        if splits[split]
        else np.zeros((0, len(scored_codes)), dtype=np.float32)
        for split in ("train", "val", "test")
    }

    loaders = {
        split: make_loader(
            splits[split],
            split_targets[split],
            shuffle=(split == "train"),
            batch_size=args.batch_size,
        )
        for split in ("train", "val", "test")
    }

    device = torch.device(args.device)
    use_amp = device.type == "cuda"
    model = FactorisedSpatiotemporalTransformer().to(device)
    optimizer = torch.optim.AdamW(
        model.parameters(), lr=args.lr, weight_decay=WEIGHT_DECAY
    )
    loss_fn = nn.BCEWithLogitsLoss()
    scaler = torch.amp.GradScaler(device.type, enabled=use_amp)
    scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(
        optimizer,
        mode="max",
        factor=0.5,
        patience=2,
        threshold=1e-4,
        min_lr=1e-6,
    )

    print(
        f"Experiment B: {model.parameter_count():,} parameters; "
        f"train={len(splits['train'])}, val={len(splits['val'])}, "
        f"test={len(splits['test'])}; batch={args.batch_size}; "
        f"AMP={use_amp}; max_epochs={args.max_epochs}; "
        f"early_stop_patience={PATIENCE}",
        flush=True,
    )
    config = {
        "experiment": "B",
        "model": model.describe(),
        "max_epochs": args.max_epochs,
        "batch_size": args.batch_size,
        "learning_rate": args.lr,
        "weight_decay": WEIGHT_DECAY,
        "optimizer": "AdamW",
        "loss": "BCEWithLogitsLoss",
        "grad_clip": GRAD_CLIP,
        "mixed_precision": use_amp,
        "seed": SEED,
        "threshold": THRESHOLD,
        "scheduler": {
            "name": "ReduceLROnPlateau",
            "mode": "max",
            "factor": 0.5,
            "patience": 2,
            "threshold": 1e-4,
            "min_lr": 1e-6,
        },
        "early_stopping": {
            "monitor": "validation_challenge_score",
            "mode": "max",
            "patience": PATIENCE,
            "restore_best": True,
        },
        "train_records": len(splits["train"]),
        "val_records": len(splits["val"]),
        "test_records": len(splits["test"]),
        "device": str(device),
        "torch_version": torch.__version__,
        "cuda_device": torch.cuda.get_device_name(0) if torch.cuda.is_available() else None,
        "manifest": str(MANIFEST.relative_to(PROJECT_ROOT)),
        "manifest_sha256": MANIFEST_HASH.read_text().strip(),
        "started_utc": datetime.now(timezone.utc).isoformat(),
        "best_epoch": None,
        "stopping_epoch": None,
        "best_val_challenge": None,
        "epochs_completed": 0,
    }
    RUN_CONFIG.write_text(json.dumps(config, indent=2, sort_keys=True) + "\n")

    history: list[dict] = []
    start_epoch = 0
    best_score = -math.inf
    best_epoch: int | None = None
    patience_counter = 0
    stopping_epoch: int | None = None
    if args.resume and LAST.exists():
        checkpoint = load_checkpoint(LAST, device)
        model.load_state_dict(checkpoint["model_state"])
        optimizer.load_state_dict(checkpoint["optimizer_state"])
        scaler.load_state_dict(checkpoint["scaler_state"])
        scheduler.load_state_dict(checkpoint["scheduler_state"])
        start_epoch = int(checkpoint["epoch"]) + 1
        history = checkpoint.get("history", [])
        best_score = float(checkpoint.get("best_score", -math.inf))
        best_epoch = checkpoint.get("best_epoch")
        patience_counter = int(checkpoint.get("patience_counter", 0))
        stopping_epoch = checkpoint.get("stopping_epoch")
        if stopping_epoch is not None:
            start_epoch = args.max_epochs
        print(
            f"resuming at epoch {start_epoch}; best={best_score}; "
            f"patience_counter={patience_counter}"
        )

    start_time = time.perf_counter()
    epoch_times: list[float] = []
    for epoch in range(start_epoch, args.max_epochs):
        epoch_start = time.perf_counter()
        if torch.cuda.is_available():
            torch.cuda.reset_peak_memory_stats()
        lr_before = float(optimizer.param_groups[0]["lr"])
        train_loss = train_one_epoch(
            model,
            loaders["train"],
            optimizer,
            loss_fn,
            scaler,
            device,
            use_amp,
            epoch=epoch + 1,
            log_interval=args.log_interval,
        )
        val_probs, val_labels, val_loss = predict(
            model,
            loaders["val"],
            device,
            loss_fn,
            use_amp,
            log_interval=max(1, args.log_interval * 2),
            label="val",
        )
        val_eval = evaluate_split(val_probs, val_labels, scored_codes, label_map)
        val_challenge = val_eval["challenge_score"]
        if val_challenge is None:
            raise RuntimeError("official Challenge validation score is None")
        improved = val_challenge > best_score
        if improved:
            best_score = float(val_challenge)
            best_epoch = epoch + 1
            patience_counter = 0
            torch.save(
                {
                    "model_state": model.state_dict(),
                    "epoch": epoch,
                    "best_score": best_score,
                    "config": config,
                },
                BEST,
            )
        else:
            patience_counter += 1

        scheduler.step(val_challenge)

        row = {
            "epoch": epoch + 1,
            "train_loss": float(train_loss),
            "val_loss": float(val_loss) if val_loss is not None else None,
            "val_challenge_score": float(val_challenge),
            "val_macro_auroc": val_eval["official_auc"]["macro_auroc"],
            "val_macro_auprc": val_eval["official_auc"]["macro_auprc"],
            "val_micro_f1": val_eval["multilabel_f1"]["micro_f1"],
            "val_macro_f1": val_eval["multilabel_f1"]["macro_f1"],
            "val_macro_brier": val_eval["calibration"]["macro_brier"],
            "val_macro_ece": val_eval["calibration"]["macro_ece"],
            "lr": lr_before,
            "patience_counter": patience_counter,
            "best_so_far": best_score,
            "epoch_seconds": time.perf_counter() - epoch_start,
            "elapsed_seconds": time.perf_counter() - start_time,
            "gpu_peak_mb": (
                torch.cuda.max_memory_allocated() / 1e6
                if torch.cuda.is_available()
                else 0.0
            ),
        }
        history.append(row)
        epoch_times.append(row["epoch_seconds"])
        save_history(history)
        torch.save(
            checkpoint_payload(
                model,
                optimizer,
                scaler,
                scheduler,
                epoch,
                history,
                best_score,
                best_epoch,
                patience_counter,
                stopping_epoch,
                config,
            ),
            LAST,
        )
        print(
            f"epoch {epoch+1}/{args.max_epochs} "
            f"train_loss={train_loss:.4f} val_loss={row['val_loss']} "
            f"val_challenge={val_challenge:.4f} "
            f"val_auroc={row['val_macro_auroc']} "
            f"patience={patience_counter}/{PATIENCE} "
            f"lr={lr_before:.2e}",
            flush=True,
        )
        if patience_counter >= PATIENCE:
            stopping_epoch = epoch + 1
            print(
                f"early stopping at epoch {stopping_epoch}: "
                f"{PATIENCE} consecutive non-improving epochs",
                flush=True,
            )
            break

    torch.save(
        {
            "model_state": model.state_dict(),
            "epoch": (len(history) - 1) if history else -1,
            "history": history,
            "config": config,
        },
        FINAL,
    )
    elapsed_seconds = time.perf_counter() - start_time
    peak_gpu_mb = (
        torch.cuda.max_memory_allocated() / 1e6 if torch.cuda.is_available() else 0.0
    )

    if not BEST.exists():
        raise RuntimeError("no best checkpoint was saved")
    best_checkpoint = load_checkpoint(BEST, device)
    model.load_state_dict(best_checkpoint["model_state"])

    val_probs, val_labels, _ = predict(
        model, loaders["val"], device, loss_fn, use_amp
    )
    test_probs, test_labels, _ = predict(
        model, loaders["test"], device, loss_fn, use_amp
    )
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

    save_probability_table(
        TABLES / "validation_predictions.csv",
        [row["record_uid"] for row in splits["val"]],
        [row["source"] for row in splits["val"]],
        val_probs,
        val_labels,
        scored_codes,
    )
    save_probability_table(
        TABLES / "test_predictions.csv",
        [row["record_uid"] for row in splits["test"]],
        [row["source"] for row in splits["test"]],
        test_probs,
        test_labels,
        scored_codes,
    )

    by_source = by_source_metrics(
        splits["test"], test_probs, test_labels, scored_codes
    )
    pl.DataFrame(by_source, infer_schema_length=None).write_csv(
        TABLES / "by_source_test.csv"
    )
    support_rows = class_support_by_source(rows, scored_codes)
    pl.DataFrame(support_rows, infer_schema_length=None).write_csv(
        TABLES / "class_support_by_source.csv"
    )
    failures = failure_cases(
        splits["test"], test_probs, test_labels, scored_codes, label_map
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
        "epochs_completed": len(history),
        "best_epoch": best_epoch,
        "stopping_epoch": stopping_epoch,
        "best_val_challenge": best_score,
        "patience": PATIENCE,
        "val_score_history": [
            {
                "epoch": row["epoch"],
                "val_challenge_score": row["val_challenge_score"],
            }
            for row in history
        ],
        "test_records": len(splits["test"]),
        "scored_codes": scored_codes,
    }
    (TABLES / "test_metrics.json").write_text(
        json.dumps(_clean(metrics_output), indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )

    plot_learning_curves(history, FIGURES / "learning_curves.png")
    plot_per_class(per_class_test, FIGURES / "per_class_f1.png")
    plot_calibration(
        test_probs, test_labels, per_class_test, FIGURES / "calibration.png"
    )

    config["completed_utc"] = datetime.now(timezone.utc).isoformat()
    config["elapsed_seconds"] = elapsed_seconds
    config["peak_gpu_mb"] = peak_gpu_mb
    config["parameter_count"] = model.parameter_count()
    config["epochs_completed"] = len(history)
    config["best_epoch"] = best_epoch
    config["stopping_epoch"] = stopping_epoch
    config["best_val_challenge"] = best_score
    config["epoch_times"] = epoch_times
    RUN_CONFIG.write_text(json.dumps(config, indent=2, sort_keys=True) + "\n")

    cohort = json.loads((A_TABLES / "cohort_summary.json").read_text())
    write_report(
        config=config,
        cohort=cohort,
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
                "epochs_completed": len(history),
                "best_epoch": best_epoch,
                "stopping_epoch": stopping_epoch,
                "best_val_challenge": best_score,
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
