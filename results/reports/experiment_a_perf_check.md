# Experiment A — bounded GPU/time check

Created: 2026-12-09T23:09:07Z

This is a performance check on a bounded subset of the real frozen
cohort. It is **not** a training result. The held-out test split was
not read.

## Configuration

| Field | Value |
|---|---|
| Device | cuda |
| GPU | NVIDIA GeForce RTX 3050 Laptop GPU |
| Batch size | 8 |
| Train subset | 4096 records |
| Validation subset | 1024 records |
| Warmup steps | 10 |
| Timed steps | 100 |
| Parameters | 4,378,683 |

## Measured throughput

| Metric | Value |
|---|---:|
| Data loading / batch | 12.77 ms |
| Forward + backward + step / batch | 6.99 ms |
| End-to-end step / batch | 19.75 ms |
| Step p95 | 26.98 ms |
| Training throughput | 405.0 samples/s |
| Training steps/s | 50.62 |
| Validation inference / batch | 2.12 ms |
| Validation throughput | 3771.8 samples/s |

## GPU memory

| Phase | Peak allocated | Peak reserved |
|---|---:|---:|
| Training | 146.1 MB | 163.6 MB |
| Validation | 101.8 MB | — |

## Extrapolation

| Quantity | Estimate |
|---|---:|
| Full train steps / epoch | 7,073 |
| Full validation batches / epoch | 1,507 |
| Train epoch | 2.33 min |
| Validation epoch | 0.05 min |
| Total epoch | 2.38 min |
| Full 30 epochs | 1.19 h |

Extrapolations exclude per-epoch metric computation, checkpoint writing,
and any slowdown from a cold page cache.
