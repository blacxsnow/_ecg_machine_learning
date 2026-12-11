"""Bounded OOM/bug and timing check for Experiment B.

Uses the real frozen cohort, cache and Experiment B training/evaluation code on
a small subset.  This is not a training result and does not write full-run
checkpoints.
"""

from __future__ import annotations

import importlib.util
import json
import math
import statistics
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import polars as pl
import torch
from torch import nn

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))
TABLES = PROJECT_ROOT / "results/tables/experiment_b"
OUT = TABLES / "smoke_check.json"

SEED = 20261210


def load_training_module():
    path = PROJECT_ROOT / "experiments/24_experiment_b_transformer.py"
    spec = importlib.util.spec_from_file_location("experiment_b", path)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def build_subset(rows, targets, count, rng):
    count = min(count, len(rows))
    indices = rng.choice(len(rows), size=count, replace=False)
    return [rows[int(i)] for i in indices], targets[indices]


def main() -> int:
    TABLES.mkdir(parents=True, exist_ok=True)
    module = load_training_module()
    from ecg_ml.challenge2020 import load_label_map, load_scored_codes

    random_state = np.random.default_rng(SEED)
    torch.manual_seed(SEED)
    np.random.seed(SEED)

    scored_codes = load_scored_codes()
    label_map = load_label_map()
    manifest = pl.read_parquet(module.MANIFEST)
    rows = manifest.to_dicts()
    targets = module.build_targets(rows, scored_codes)
    target_by_uid = {row["record_uid"]: targets[i] for i, row in enumerate(rows)}
    train_rows = [row for row in rows if row["split"] == "train"]
    val_rows = [row for row in rows if row["split"] == "val"]
    train_targets_all = np.stack(
        [target_by_uid[row["record_uid"]] for row in train_rows]
    )
    val_targets_all = np.stack(
        [target_by_uid[row["record_uid"]] for row in val_rows]
    )
    train_subset, train_targets = build_subset(
        train_rows, train_targets_all, 512, random_state
    )
    val_subset, val_targets = build_subset(
        val_rows, val_targets_all, 256, random_state
    )

    batch_size = 32
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    use_amp = device.type == "cuda"

    train_loader = module.make_loader(
        train_subset, train_targets, shuffle=True, batch_size=batch_size
    )
    val_loader = module.make_loader(
        val_subset, val_targets, shuffle=False, batch_size=batch_size
    )

    model = module.FactorisedSpatiotemporalTransformer().to(device)
    optimizer = torch.optim.AdamW(
        model.parameters(), lr=1e-4, weight_decay=1e-4
    )
    loss_fn = nn.BCEWithLogitsLoss()
    scaler = torch.amp.GradScaler(device.type, enabled=use_amp)

    # Explicit infinite batch iterator over the real loader.
    def infinite(loader):
        while True:
            for batch in loader:
                yield batch

    batches = infinite(train_loader)
    autocast = torch.amp.autocast(
        device_type=device.type, dtype=torch.float16, enabled=use_amp
    )

    if torch.cuda.is_available():
        torch.cuda.reset_peak_memory_stats()
    model.train()
    for _ in range(3):
        signals, labels = next(batches)
        signals = signals.to(device, non_blocking=True)
        labels = labels.to(device, non_blocking=True)
        optimizer.zero_grad(set_to_none=True)
        with autocast:
            loss = loss_fn(model(signals), labels)
        scaler.scale(loss).backward()
        scaler.unscale_(optimizer)
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        scaler.step(optimizer)
        scaler.update()
    if device.type == "cuda":
        torch.cuda.synchronize()

    data_times = []
    compute_times = []
    step_times = []
    losses = []
    for _ in range(10):
        t0 = time.perf_counter()
        signals, labels = next(batches)
        t1 = time.perf_counter()
        signals = signals.to(device, non_blocking=True)
        labels = labels.to(device, non_blocking=True)
        optimizer.zero_grad(set_to_none=True)
        with autocast:
            loss = loss_fn(model(signals), labels)
        scaler.scale(loss).backward()
        scaler.unscale_(optimizer)
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        scaler.step(optimizer)
        scaler.update()
        if device.type == "cuda":
            torch.cuda.synchronize()
        t2 = time.perf_counter()
        data_times.append(t1 - t0)
        compute_times.append(t2 - t1)
        step_times.append(t2 - t0)
        losses.append(float(loss.item()))

    train_peak = (
        torch.cuda.max_memory_allocated() / 1e6
        if device.type == "cuda"
        else None
    )
    train_reserved = (
        torch.cuda.max_memory_reserved() / 1e6
        if device.type == "cuda"
        else None
    )

    val_start = time.perf_counter()
    val_probs, val_labels, val_loss = module.predict(
        model, val_loader, device, loss_fn, use_amp
    )
    val_seconds = time.perf_counter() - val_start
    val_eval = module.evaluate_split(
        val_probs, val_labels, scored_codes, label_map
    )
    val_peak = (
        torch.cuda.max_memory_allocated() / 1e6
        if device.type == "cuda"
        else None
    )

    mean_step = statistics.mean(step_times)
    mean_data = statistics.mean(data_times)
    mean_compute = statistics.mean(compute_times)
    val_batches = len(val_loader)
    val_ms_per_batch = val_seconds / max(val_batches, 1) * 1000

    full_train_steps = 56584 // batch_size
    full_val_batches = math.ceil(12050 / batch_size)
    train_epoch_seconds = mean_step * full_train_steps
    val_epoch_seconds = (val_ms_per_batch / 1000) * full_val_batches
    epoch_seconds = train_epoch_seconds + val_epoch_seconds

    def epochs_to_hours(n: int) -> float:
        return (epoch_seconds * n) / 3600.0

    result = {
        "status": "bounded OOM/bug/timing check; not a training result",
        "created_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "device": str(device),
        "gpu_name": torch.cuda.get_device_name(0) if torch.cuda.is_available() else None,
        "torch_version": torch.__version__,
        "cuda_available": torch.cuda.is_available(),
        "mixed_precision": use_amp,
        "parameters": model.parameter_count(),
        "batch_size": batch_size,
        "train_subset_records": len(train_subset),
        "val_subset_records": len(val_subset),
        "losses": losses,
        "all_losses_finite": bool(np.isfinite(losses).all()),
        "data_time_ms": {
            "mean": mean_data * 1000,
            "median": statistics.median(data_times) * 1000,
        },
        "compute_time_ms": {
            "mean": mean_compute * 1000,
            "median": statistics.median(compute_times) * 1000,
        },
        "step_time_ms": {
            "mean": mean_step * 1000,
            "median": statistics.median(step_times) * 1000,
            "min": min(step_times) * 1000,
            "max": max(step_times) * 1000,
        },
        "train_samples_per_second": batch_size / mean_step,
        "train_steps_per_second": 1.0 / mean_step,
        "validation_seconds": val_seconds,
        "validation_ms_per_batch": val_ms_per_batch,
        "validation_loss": val_loss,
        "validation_challenge_score": val_eval["challenge_score"],
        "validation_macro_auroc": val_eval["official_auc"]["macro_auroc"],
        "validation_macro_f1": val_eval["multilabel_f1"]["macro_f1"],
        "gpu_peak_allocated_mb_train": train_peak,
        "gpu_peak_reserved_mb_train": train_reserved,
        "gpu_peak_allocated_mb_validation": val_peak,
        "cpu_rss_mb": float(
            [
                line.split()[1]
                for line in Path("/proc/self/status").read_text().splitlines()
                if line.startswith("VmRSS:")
            ][0]
        )
        / 1024.0,
        "full_train_steps": full_train_steps,
        "full_val_batches": full_val_batches,
        "estimated_train_epoch_seconds": train_epoch_seconds,
        "estimated_val_epoch_seconds": val_epoch_seconds,
        "estimated_epoch_seconds": epoch_seconds,
        "estimated_hours": {
            "10_epochs": epochs_to_hours(10),
            "15_epochs": epochs_to_hours(15),
            "20_epochs": epochs_to_hours(20),
            "30_epochs": epochs_to_hours(30),
            "50_epochs": epochs_to_hours(50),
        },
        "nvidia_smi": subprocess.check_output(
            [
                "nvidia-smi",
                "--query-gpu=driver_version,utilization.gpu,memory.used,memory.total",
                "--format=csv,noheader",
            ],
            text=True,
        ).strip(),
    }

    OUT.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
