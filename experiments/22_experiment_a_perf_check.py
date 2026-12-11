"""Bounded GPU/time check for Experiment A.

This is a performance smoke check, not a scientific training result.  It uses
the real frozen cohort and the real preprocessed cache, samples a bounded
subset of the training and validation splits, and measures:

  * data-loading time per batch
  * forward/backward/optimizer time per batch
  * end-to-end step time
  * validation inference throughput
  * peak CUDA memory
  * extrapolated full-epoch and 30-epoch wall-clock time

The held-out test split is not read.  No checkpoints or full-run artifacts are
written.
"""

from __future__ import annotations

import argparse
import json
import math
import statistics
import subprocess
import time
from pathlib import Path

import numpy as np
import polars as pl
import torch
from torch import nn
from torch.utils.data import DataLoader, Dataset

from ecg_ml.challenge2020 import labels_to_multihot, load_scored_codes
from ecg_ml.models import BaselineCNN1D

PROJECT_ROOT = Path(__file__).resolve().parent.parent
TABLES = PROJECT_ROOT / "results/tables/experiment_a"
MANIFEST = TABLES / "cohort_manifest.parquet"
CACHE = TABLES / "cache/signals_f16.npy"
OUT = TABLES / "perf_check"
REPORT = PROJECT_ROOT / "results/reports/experiment_a_perf_check.md"

SEED = 20261210


class CachedDataset(Dataset):
    def __init__(self, cache_path: Path, cache_indices: np.ndarray, targets: np.ndarray):
        self.cache = np.load(cache_path, mmap_mode="r")
        self.cache_indices = np.asarray(cache_indices, dtype=np.int64)
        self.targets = np.asarray(targets, dtype=np.float32)

    def __len__(self) -> int:
        return len(self.cache_indices)

    def __getitem__(self, index: int):
        signal = np.asarray(self.cache[self.cache_indices[index]], dtype=np.float32)
        return torch.from_numpy(signal), torch.from_numpy(self.targets[index])


def infinite_batches(loader: DataLoader):
    while True:
        for batch in loader:
            yield batch


def build_subset(rows: list[dict], targets: np.ndarray, count: int, rng):
    count = min(count, len(rows))
    indices = rng.choice(len(rows), size=count, replace=False)
    subset_rows = [rows[int(i)] for i in indices]
    subset_targets = targets[indices]
    return subset_rows, subset_targets


def make_loader(rows, targets, batch_size: int, *, shuffle: bool) -> DataLoader:
    indices = np.asarray([int(row["cache_index"]) for row in rows], dtype=np.int64)
    return DataLoader(
        CachedDataset(CACHE, indices, targets),
        batch_size=batch_size,
        shuffle=shuffle,
        num_workers=0,
        pin_memory=False,
        drop_last=shuffle,
    )


def rss_mb() -> float:
    try:
        for line in Path("/proc/self/status").read_text().splitlines():
            if line.startswith("VmRSS:"):
                return float(line.split()[1]) / 1024.0
    except OSError:
        pass
    return float("nan")


def gpu_context() -> dict:
    context = {
        "torch_version": torch.__version__,
        "cuda_available": torch.cuda.is_available(),
    }
    if not torch.cuda.is_available():
        return context
    properties = torch.cuda.get_device_properties(0)
    context.update(
        {
            "gpu_name": torch.cuda.get_device_name(0),
            "gpu_total_memory_mb": properties.total_memory / 1e6,
        }
    )
    try:
        output = subprocess.check_output(
            [
                "nvidia-smi",
                "--query-gpu=driver_version,utilization.gpu,memory.used,memory.total",
                "--format=csv,noheader",
            ],
            text=True,
            timeout=10,
        ).strip()
        context["nvidia_smi"] = output
    except Exception:
        context["nvidia_smi"] = None
    return context


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--train-records", type=int, default=4096)
    parser.add_argument("--val-records", type=int, default=1024)
    parser.add_argument("--batch-size", type=int, default=8)
    parser.add_argument("--warmup-steps", type=int, default=10)
    parser.add_argument("--timed-steps", type=int, default=100)
    parser.add_argument(
        "--device", default="cuda" if torch.cuda.is_available() else "cpu"
    )
    args = parser.parse_args()

    OUT.mkdir(parents=True, exist_ok=True)
    torch.manual_seed(SEED)
    np.random.seed(SEED)
    rng = np.random.default_rng(SEED)
    device = torch.device(args.device)

    scored_codes = load_scored_codes()
    manifest = pl.read_parquet(MANIFEST).to_dicts()
    targets = np.stack(
        [
            labels_to_multihot(json.loads(row["labels_scored"]), scored_codes)
            for row in manifest
        ]
    ).astype(np.float32)
    target_by_uid = {row["record_uid"]: targets[i] for i, row in enumerate(manifest)}
    train_rows = [row for row in manifest if row["split"] == "train"]
    val_rows = [row for row in manifest if row["split"] == "val"]

    train_subset, train_targets = build_subset(
        train_rows, targets[:0] if not train_rows else np.stack(
            [target_by_uid[row["record_uid"]] for row in train_rows]
        ), args.train_records, rng
    )
    val_subset, val_targets = build_subset(
        val_rows, np.stack([target_by_uid[row["record_uid"]] for row in val_rows]),
        args.val_records, rng
    )

    train_loader = make_loader(
        train_subset, train_targets, args.batch_size, shuffle=True
    )
    val_loader = make_loader(
        val_subset, val_targets, args.batch_size, shuffle=False
    )

    model = BaselineCNN1D(12, len(scored_codes), 5000).to(device)
    optimizer = torch.optim.Adam(model.parameters(), lr=1e-3)
    loss_fn = nn.BCEWithLogitsLoss()
    torch.backends.cudnn.benchmark = False

    if torch.cuda.is_available():
        torch.cuda.reset_peak_memory_stats()
    iterator = infinite_batches(train_loader)

    # Warmup.
    model.train()
    for _ in range(args.warmup_steps):
        signals, labels = next(iterator)
        signals = signals.to(device, non_blocking=True)
        labels = labels.to(device, non_blocking=True)
        optimizer.zero_grad(set_to_none=True)
        loss = loss_fn(model(signals), labels)
        loss.backward()
        optimizer.step()
    if device.type == "cuda":
        torch.cuda.synchronize()

    data_times: list[float] = []
    compute_times: list[float] = []
    step_times: list[float] = []
    model.train()
    for _ in range(args.timed_steps):
        t0 = time.perf_counter()
        signals, labels = next(iterator)
        t1 = time.perf_counter()
        signals = signals.to(device, non_blocking=True)
        labels = labels.to(device, non_blocking=True)
        optimizer.zero_grad(set_to_none=True)
        loss = loss_fn(model(signals), labels)
        loss.backward()
        optimizer.step()
        if device.type == "cuda":
            torch.cuda.synchronize()
        t2 = time.perf_counter()
        data_times.append(t1 - t0)
        compute_times.append(t2 - t1)
        step_times.append(t2 - t0)

    train_peak_allocated = (
        torch.cuda.max_memory_allocated() / 1e6 if device.type == "cuda" else None
    )
    train_peak_reserved = (
        torch.cuda.max_memory_reserved() / 1e6 if device.type == "cuda" else None
    )

    # Validation inference throughput.
    if torch.cuda.is_available():
        torch.cuda.reset_peak_memory_stats()
    model.eval()
    val_batch_times: list[float] = []
    with torch.no_grad():
        for signals, labels in val_loader:
            t0 = time.perf_counter()
            signals = signals.to(device, non_blocking=True)
            _ = torch.sigmoid(model(signals))
            if device.type == "cuda":
                torch.cuda.synchronize()
            val_batch_times.append(time.perf_counter() - t0)
    val_peak_allocated = (
        torch.cuda.max_memory_allocated() / 1e6 if device.type == "cuda" else None
    )

    mean_step = statistics.mean(step_times)
    mean_data = statistics.mean(data_times)
    mean_compute = statistics.mean(compute_times)
    mean_val_batch = statistics.mean(val_batch_times) if val_batch_times else None

    full_train_steps = len(
        [row for row in manifest if row["split"] == "train"]
    ) // args.batch_size
    full_val_batches = math.ceil(
        len([row for row in manifest if row["split"] == "val"]) / args.batch_size
    )
    train_epoch_seconds = mean_step * full_train_steps
    val_epoch_seconds = (
        mean_val_batch * full_val_batches if mean_val_batch is not None else None
    )
    epoch_seconds = train_epoch_seconds + (val_epoch_seconds or 0.0)
    full_30_epoch_seconds = epoch_seconds * 30

    result = {
        "created_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "status": "bounded performance check; not a training result",
        "device": str(device),
        "gpu_context": gpu_context(),
        "parameters": model.parameter_count(),
        "batch_size": args.batch_size,
        "train_subset_records": len(train_subset),
        "val_subset_records": len(val_subset),
        "warmup_steps": args.warmup_steps,
        "timed_steps": args.timed_steps,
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
            "p95": sorted(step_times)[int(0.95 * (len(step_times) - 1))] * 1000,
            "min": min(step_times) * 1000,
            "max": max(step_times) * 1000,
        },
        "train_samples_per_second": args.batch_size / mean_step,
        "train_steps_per_second": 1.0 / mean_step,
        "validation_ms_per_batch": (
            mean_val_batch * 1000 if mean_val_batch is not None else None
        ),
        "validation_samples_per_second": (
            args.batch_size / mean_val_batch if mean_val_batch is not None else None
        ),
        "gpu_peak_allocated_mb_train": train_peak_allocated,
        "gpu_peak_reserved_mb_train": train_peak_reserved,
        "gpu_peak_allocated_mb_validation": val_peak_allocated,
        "cpu_rss_mb": rss_mb(),
        "full_train_steps": full_train_steps,
        "full_val_batches": full_val_batches,
        "estimated_train_epoch_seconds": train_epoch_seconds,
        "estimated_val_epoch_seconds": val_epoch_seconds,
        "estimated_epoch_seconds": epoch_seconds,
        "estimated_30_epoch_seconds": full_30_epoch_seconds,
        "estimated_30_epoch_hours": full_30_epoch_seconds / 3600.0,
        "notes": [
            "Times exclude per-epoch metric computation and checkpoint writing.",
            "The held-out test split was not read.",
            "The validation inference pass uses forward-only execution.",
            "Data loading uses num_workers=0 and the real memmap cache.",
        ],
    }

    (OUT / "perf_check.json").write_text(
        json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )

    lines = [
        "# Experiment A — bounded GPU/time check",
        "",
        f"Created: {result['created_utc']}",
        "",
        "This is a performance check on a bounded subset of the real frozen",
        "cohort. It is **not** a training result. The held-out test split was",
        "not read.",
        "",
        "## Configuration",
        "",
        "| Field | Value |",
        "|---|---|",
        f"| Device | {result['device']} |",
        f"| GPU | {result['gpu_context'].get('gpu_name')} |",
        f"| Batch size | {args.batch_size} |",
        f"| Train subset | {len(train_subset)} records |",
        f"| Validation subset | {len(val_subset)} records |",
        f"| Warmup steps | {args.warmup_steps} |",
        f"| Timed steps | {args.timed_steps} |",
        f"| Parameters | {model.parameter_count():,} |",
        "",
        "## Measured throughput",
        "",
        "| Metric | Value |",
        "|---|---:|",
        f"| Data loading / batch | {mean_data*1000:.2f} ms |",
        f"| Forward + backward + step / batch | {mean_compute*1000:.2f} ms |",
        f"| End-to-end step / batch | {mean_step*1000:.2f} ms |",
        f"| Step p95 | {result['step_time_ms']['p95']:.2f} ms |",
        f"| Training throughput | {result['train_samples_per_second']:.1f} samples/s |",
        f"| Training steps/s | {result['train_steps_per_second']:.2f} |",
        f"| Validation inference / batch | {result['validation_ms_per_batch']:.2f} ms |",
        f"| Validation throughput | {result['validation_samples_per_second']:.1f} samples/s |",
        "",
        "## GPU memory",
        "",
        "| Phase | Peak allocated | Peak reserved |",
        "|---|---:|---:|",
        f"| Training | {train_peak_allocated:.1f} MB | {train_peak_reserved:.1f} MB |",
        f"| Validation | {val_peak_allocated:.1f} MB | — |",
        "",
        "## Extrapolation",
        "",
        "| Quantity | Estimate |",
        "|---|---:|",
        f"| Full train steps / epoch | {full_train_steps:,} |",
        f"| Full validation batches / epoch | {full_val_batches:,} |",
        f"| Train epoch | {train_epoch_seconds/60:.2f} min |",
        f"| Validation epoch | {(val_epoch_seconds or 0)/60:.2f} min |",
        f"| Total epoch | {epoch_seconds/60:.2f} min |",
        f"| Full 30 epochs | {full_30_epoch_seconds/3600:.2f} h |",
        "",
        "Extrapolations exclude per-epoch metric computation, checkpoint writing,",
        "and any slowdown from a cold page cache.",
        "",
    ]
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text("\n".join(lines), encoding="utf-8")

    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
