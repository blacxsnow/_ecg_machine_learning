"""End-to-end smoke test for the Challenge 2020 baseline 1D CNN.

This verifies dataset loading, preprocessing, batching, forward/backward,
loss, optimizer update, validation, metrics, and checkpoint reload.  It is
not a performance experiment and its metrics must not be interpreted as model
quality.
"""

from __future__ import annotations

import json
import math
import random
import sys
import time
from pathlib import Path

import numpy as np
import polars as pl
import torch
import wfdb
from sklearn.metrics import average_precision_score, f1_score, roc_auc_score
from torch import nn
from torch.utils.data import DataLoader, Dataset

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from ecg_ml.challenge2020 import (
    DATASET_ROOT,
    TARGET_FS,
    TARGET_LENGTH,
    labels_to_multihot,
    load_label_map,
    load_scored_codes,
    preprocess_signal,
)
from ecg_ml.models import BaselineCNN1D

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEDUP = PROJECT_ROOT / "results/tables/challenge2020_dedup"
TABLES = PROJECT_ROOT / "results/tables/challenge2020_baseline"
REPORT = PROJECT_ROOT / "results/reports/challenge2020_baseline_smoke.md"
SEED = 20261209
BATCH_SIZE = 8
EPOCHS = 2
LR = 1e-3
THRESHOLD = 0.5

SAMPLE_TARGETS = {
    "ptb-xl": 40,
    "georgia": 25,
    "cpsc_2018": 20,
    "cpsc_2018_extra": 15,
    "ptb": 10,
    "st_petersburg_incart": 10,
}


class ECGDataset(Dataset):
    def __init__(self, rows: list[dict], scored_codes: list[str]):
        self.items: list[tuple[np.ndarray, np.ndarray]] = []
        for row in rows:
            header = DATASET_ROOT / str(row["header_path"])
            record = wfdb.rdrecord(str(header.with_suffix("")))
            signal = preprocess_signal(
                np.asarray(record.p_signal, dtype=float), float(record.fs)
            )
            labels = (
                json.loads(row["dx_resolved"]) if row["dx_resolved"] else []
            )
            target = labels_to_multihot(labels, scored_codes)
            self.items.append((signal, target))

    def __len__(self) -> int:
        return len(self.items)

    def __getitem__(self, index: int):
        signal, target = self.items[index]
        return torch.from_numpy(signal), torch.from_numpy(target)


def _sample_rows(canonical: pl.DataFrame, rng: random.Random):
    sampled: dict[str, list[dict]] = {}
    for source, target in SAMPLE_TARGETS.items():
        subset = canonical.filter(
            (pl.col("source") == source)
            & (pl.col("modelling_status") == "included")
            & (pl.col("scored_label_count") > 0)
        ).unique(subset=["split_group_id"], keep="first")
        rows = subset.sort("canonical_id").to_dicts()
        n = min(target, len(rows))
        sampled[source] = rng.sample(rows, n)
    return sampled


def _split_rows(sampled: dict[str, list[dict]], rng: random.Random):
    train, val = [], []
    for source, rows in sampled.items():
        rows = list(rows)
        rng.shuffle(rows)
        n_val = max(1, int(round(0.2 * len(rows)))) if len(rows) > 1 else 0
        val.extend(rows[:n_val])
        train.extend(rows[n_val:])
    return train, val


def _safe_auroc(y_true: np.ndarray, y_prob: np.ndarray) -> float | None:
    if y_true.min() == y_true.max():
        return None
    return float(roc_auc_score(y_true, y_prob))


def _safe_auprc(y_true: np.ndarray, y_prob: np.ndarray) -> float | None:
    if y_true.min() == y_true.max():
        return None
    return float(average_precision_score(y_true, y_prob))


def _per_class_metrics(
    y_true: np.ndarray,
    y_prob: np.ndarray,
    scored_codes: list[str],
    label_map: dict[str, dict[str, object]],
) -> pl.DataFrame:
    rows = []
    y_pred = (y_prob >= THRESHOLD).astype(np.int64)
    for index, code in enumerate(scored_codes):
        truth = y_true[:, index].astype(np.int64)
        pred = y_pred[:, index]
        positives = int(truth.sum())
        negatives = int(len(truth) - positives)
        tp = int(((truth == 1) & (pred == 1)).sum())
        fp = int(((truth == 0) & (pred == 1)).sum())
        fn = int(((truth == 1) & (pred == 0)).sum())
        tn = int(((truth == 0) & (pred == 0)).sum())
        sensitivity = tp / (tp + fn) if tp + fn else None
        specificity = tn / (tn + fp) if tn + fp else None
        precision = tp / (tp + fp) if tp + fp else None
        f1 = 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else None
        info = label_map.get(code, {})
        rows.append(
            {
                "class_index": index,
                "code": code,
                "name": info.get("name", ""),
                "acronym": info.get("acronym", ""),
                "positives": positives,
                "negatives": negatives,
                "auroc": _safe_auroc(truth, y_prob[:, index]),
                "auprc": _safe_auprc(truth, y_prob[:, index]),
                "sensitivity": sensitivity,
                "specificity": specificity,
                "precision": precision,
                "f1": f1,
            }
        )
    return pl.DataFrame(rows)


def main() -> int:
    start = time.perf_counter()
    TABLES.mkdir(parents=True, exist_ok=True)
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    random.seed(SEED)
    np.random.seed(SEED)
    torch.manual_seed(SEED)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(SEED)
        torch.cuda.reset_peak_memory_stats()

    canonical = pl.read_parquet(DEDUP / "canonical_inventory.parquet")
    scored_codes = load_scored_codes()
    label_map = load_label_map()
    rng = random.Random(SEED)
    sampled = _sample_rows(canonical, rng)
    train_rows, val_rows = _split_rows(sampled, rng)

    manifest_rows = []
    for split_name, rows in [("train", train_rows), ("val", val_rows)]:
        for row in rows:
            labels = json.loads(row["dx_resolved"]) if row["dx_resolved"] else []
            target = labels_to_multihot(labels, scored_codes)
            manifest_rows.append(
                {
                    "canonical_id": row["canonical_id"],
                    "source": row["source"],
                    "split": split_name,
                    "fs": row["fs"],
                    "duration_s": row["duration_s"],
                    "scored_positive_count": int(target.sum()),
                    "labels": json.dumps(labels),
                }
            )
    pl.DataFrame(manifest_rows).write_csv(TABLES / "smoke_manifest.csv")

    train_ds = ECGDataset(train_rows, scored_codes)
    val_ds = ECGDataset(val_rows, scored_codes)
    train_loader = DataLoader(
        train_ds, batch_size=BATCH_SIZE, shuffle=True, drop_last=True
    )
    val_loader = DataLoader(val_ds, batch_size=BATCH_SIZE, shuffle=False)

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model = BaselineCNN1D(
        n_leads=12, n_classes=len(scored_codes), input_length=TARGET_LENGTH
    ).to(device)
    criterion = nn.BCEWithLogitsLoss()
    optimizer = torch.optim.Adam(model.parameters(), lr=LR)

    initial_classifier = model.classifier.weight.detach().clone()
    train_losses = []
    grad_finite = True
    loss_finite = True
    output_finite = True

    model.train()
    for epoch in range(EPOCHS):
        for features, targets in train_loader:
            features = features.to(device)
            targets = targets.to(device)
            optimizer.zero_grad()
            logits = model(features)
            loss = criterion(logits, targets)
            loss.backward()
            for parameter in model.parameters():
                if parameter.grad is not None and not torch.isfinite(
                    parameter.grad
                ).all():
                    grad_finite = False
            optimizer.step()
            train_losses.append(float(loss.detach().cpu()))
            loss_finite = loss_finite and math.isfinite(train_losses[-1])
            output_finite = output_finite and bool(torch.isfinite(logits).all())

    parameter_delta = float(
        (model.classifier.weight.detach() - initial_classifier).abs().max().cpu()
    )

    model.eval()
    val_losses = []
    logits_all = []
    targets_all = []
    with torch.no_grad():
        for features, targets in val_loader:
            features = features.to(device)
            targets = targets.to(device)
            logits = model(features)
            loss = criterion(logits, targets)
            val_losses.append(float(loss.cpu()))
            logits_all.append(logits.cpu())
            targets_all.append(targets.cpu())

    val_logits = torch.cat(logits_all, dim=0)
    val_targets = torch.cat(targets_all, dim=0)
    val_prob = torch.sigmoid(val_logits).numpy()
    val_true = val_targets.numpy()
    val_pred = (val_prob >= THRESHOLD).astype(np.int64)

    per_class = _per_class_metrics(
        val_true, val_prob, scored_codes, label_map
    )
    per_class.write_csv(TABLES / "per_class_metrics.csv")
    macro_f1 = float(
        f1_score(val_true, val_pred, average="macro", zero_division=0)
    )
    micro_f1 = float(
        f1_score(val_true, val_pred, average="micro", zero_division=0)
    )

    checkpoint_path = TABLES / "checkpoint.pt"
    torch.save(
        {
            "model_state_dict": model.state_dict(),
            "model_config": model.describe(),
            "scored_codes": scored_codes,
            "input_length": TARGET_LENGTH,
            "target_fs": TARGET_FS,
            "seed": SEED,
        },
        checkpoint_path,
    )
    checkpoint = torch.load(
        checkpoint_path, map_location=device, weights_only=False
    )
    reloaded = BaselineCNN1D(
        n_leads=12, n_classes=len(scored_codes), input_length=TARGET_LENGTH
    ).to(device)
    reloaded.load_state_dict(checkpoint["model_state_dict"])
    reloaded.eval()
    fixed_batch = next(iter(val_loader))[0].to(device)
    with torch.no_grad():
        reload_ok = bool(
            torch.allclose(model(fixed_batch), reloaded(fixed_batch), atol=1e-6)
        )

    gpu_memory_mb = None
    if torch.cuda.is_available():
        gpu_memory_mb = round(
            torch.cuda.max_memory_allocated() / 1024**2, 1
        )

    metrics = {
        "seed": SEED,
        "device": str(device),
        "n_train": len(train_ds),
        "n_val": len(val_ds),
        "train_batches_per_epoch": len(train_loader),
        "val_batches": len(val_loader),
        "epochs": EPOCHS,
        "batch_size": BATCH_SIZE,
        "learning_rate": LR,
        "threshold": THRESHOLD,
        "input_shape": [BATCH_SIZE, 12, TARGET_LENGTH],
        "output_shape": [BATCH_SIZE, len(scored_codes)],
        "parameter_count": model.parameter_count(),
        "train_loss_first": train_losses[0],
        "train_loss_last": train_losses[-1],
        "train_loss_mean": float(np.mean(train_losses)),
        "val_loss_mean": float(np.mean(val_losses)),
        "macro_f1": macro_f1,
        "micro_f1": micro_f1,
        "gpu_memory_mb": gpu_memory_mb,
        "checks": {
            "loss_finite": bool(loss_finite),
            "gradients_finite": bool(grad_finite),
            "outputs_finite": bool(output_finite),
            "parameter_updated": bool(parameter_delta > 0),
            "parameter_delta": parameter_delta,
            "checkpoint_reload_ok": reload_ok,
            "no_nan_or_inf": bool(
                loss_finite and grad_finite and output_finite
            ),
        },
        "elapsed_seconds": time.perf_counter() - start,
    }
    config = {
        "seed": SEED,
        "target_fs": TARGET_FS,
        "target_length": TARGET_LENGTH,
        "target_seconds": TARGET_LENGTH / TARGET_FS,
        "center_mean": True,
        "crop_before_resample": True,
        "batch_size": BATCH_SIZE,
        "epochs": EPOCHS,
        "learning_rate": LR,
        "loss": "BCEWithLogitsLoss",
        "optimizer": "Adam",
        "model": model.describe(),
        "samples_per_source": {
            source: len(rows) for source, rows in sampled.items()
        },
    }
    (TABLES / "smoke_metrics.json").write_text(
        json.dumps(metrics, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    (TABLES / "smoke_config.json").write_text(
        json.dumps(config, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )

    _write_report(metrics, config, per_class, checkpoint_path)
    print(json.dumps(metrics, indent=2, sort_keys=True))
    return 0


def _write_report(metrics, config, per_class, checkpoint_path) -> None:
    env_path = TABLES / "environment.json"
    env = json.loads(env_path.read_text()) if env_path.exists() else {}
    lines = [
        "# Challenge 2020 — Baseline 1D CNN Smoke Test",
        "",
        "This is a pipeline-verification run, not a performance experiment.",
        "The smoke-test metrics are not evidence of model quality.",
        "",
        "## Environment",
        "",
        f"- Python: {env.get('python', 'unknown')}",
        f"- PyTorch: {env.get('torch_version', 'unknown')}",
        f"- CUDA available: {env.get('cuda_available', 'unknown')}",
        f"- Device: {env.get('cuda_device', 'CPU')}",
        f"- GPU memory: {env.get('cuda_total_memory_mb', 'n/a')} MB",
        f"- Packages: `{json.dumps(env.get('packages', {}), sort_keys=True)}`",
        "",
        "## Input convention",
        "",
        "- Target sampling rate: **500 Hz**.",
        "- Target duration: **10 s**.",
        "- Tensor: **`(batch, 12, 5000)`**, lead order I, II, III, aVR, aVL, aVF, V1–V6.",
        "- Long recordings: 10 s centre crop at native sampling rate, then resample to 500 Hz.",
        "- Short recordings: full record resampled to 500 Hz and symmetric zero-padded.",
        "- Per-lead mean centering over the 10 s window; no per-lead standardisation, no filtering.",
        "",
        "## Architecture",
        "",
        "| Stage | Output shape |",
        "|---|---|",
        "| Input | (B, 12, 5000) |",
        "| Conv1D 12→32, k=7, pad=3 + BN + ReLU | (B, 32, 5000) |",
        "| MaxPool 2 | (B, 32, 2500) |",
        "| Conv1D 32→64, k=7, pad=3 + BN + ReLU | (B, 64, 2500) |",
        "| MaxPool 2 | (B, 64, 1250) |",
        "| Conv1D 64→128, k=5, pad=2 + BN + ReLU | (B, 128, 1250) |",
        "| Flatten | (B, 160000) |",
        "| Linear 160000→27 | (B, 27 logits) |",
        "",
        f"**Trainable parameters:** {metrics['parameter_count']:,}",
        "",
        "## Smoke run",
        "",
        f"- Train records: {metrics['n_train']}",
        f"- Validation records: {metrics['n_val']}",
        f"- Train batches/epoch: {metrics['train_batches_per_epoch']}",
        f"- Epochs: {metrics['epochs']}",
        f"- Batch size: {metrics['batch_size']}",
        f"- Device: {metrics['device']}",
        f"- GPU peak memory: {metrics['gpu_memory_mb']} MB",
        f"- Train loss first/last/mean: {metrics['train_loss_first']:.6f} / "
        f"{metrics['train_loss_last']:.6f} / {metrics['train_loss_mean']:.6f}",
        f"- Validation loss mean: {metrics['val_loss_mean']:.6f}",
        f"- Macro-F1 (threshold 0.5): {metrics['macro_f1']:.4f}",
        f"- Micro-F1 (threshold 0.5): {metrics['micro_f1']:.4f}",
        "",
        "### Pipeline checks",
        "",
        "| Check | Result |",
        "|---|---|",
    ]
    for name, value in metrics["checks"].items():
        lines.append(f"| {name} | {value} |")
    lines += [
        "",
        "The checkpoint was saved and reloaded; reloaded outputs match the",
        "original model on a fixed validation batch.",
        "",
        f"Checkpoint: `{checkpoint_path.relative_to(PROJECT_ROOT)}`",
        "",
        "## Per-class instrumentation",
        "",
        "Full per-class metrics are in `per_class_metrics.csv`.  Classes without",
        "both positives and negatives in the smoke validation set report `None`",
        "for AUROC/AUPRC; this is expected for a small smoke split.",
        "",
        "| Class | Positives | AUROC | AUPRC | F1 |",
        "|---|---:|---:|---:|---:|",
    ]
    for row in per_class.iter_rows(named=True):
        if row["positives"] == 0:
            continue
        auroc = "—" if row["auroc"] is None else f"{row['auroc']:.3f}"
        auprc = "—" if row["auprc"] is None else f"{row['auprc']:.3f}"
        f1 = "—" if row["f1"] is None else f"{row['f1']:.3f}"
        lines.append(
            f"| {row['acronym'] or row['code']} | {row['positives']} | "
            f"{auroc} | {auprc} | {f1} |"
        )
    lines += [
        "",
        "## Limitations",
        "",
        "- The smoke split is small and not a formal train/validation/test partition.",
        "- Metrics are unstable and must not be interpreted as model performance.",
        "- No class weighting, focal loss, attention, residual blocks, Transformers or",
        "  ensembles were used, by design.",
        "- The official Challenge metric is not computed here; ordinary BCE/F1 is not",
        "  equivalent to the Challenge metric.",
        "- The 10 s centre crop can miss paroxysmal events in long recordings.",
        "- Resampling to 500 Hz changes the spectral content of 1000 Hz PTB and 257 Hz",
        "  INCART recordings; this is a documented baseline convention, not a clinical",
        "  recommendation.",
        "",
        "## Files",
        "",
        "- `smoke_metrics.json`",
        "- `smoke_config.json`",
        "- `smoke_manifest.csv`",
        "- `per_class_metrics.csv`",
        "- `checkpoint.pt`",
        "- `environment.json`",
    ]
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(main())
