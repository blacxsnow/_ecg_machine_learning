# Challenge 2020 — Baseline 1D CNN Smoke Test

This is a pipeline-verification run, not a performance experiment.
The smoke-test metrics are not evidence of model quality.

## Environment

- Python: 3.11.15
- PyTorch: 2.12.0+cu130
- CUDA available: True
- Device: NVIDIA GeForce RTX 3050 Laptop GPU
- GPU memory: 3790.0 MB
- Packages: `{"matplotlib": "3.10.9", "numpy": "2.4.6", "pandas": "2.3.3", "polars": "2.2.0", "scikit-learn": "1.8.0", "scipy": "1.17.1", "torch": "2.12.0", "tqdm": "4.67.3", "wfdb": "4.3.1"}`

## Input convention

- Target sampling rate: **500 Hz**.
- Target duration: **10 s**.
- Tensor: **`(batch, 12, 5000)`**, lead order I, II, III, aVR, aVL, aVF, V1–V6.
- Long recordings: 10 s centre crop at native sampling rate, then resample to 500 Hz.
- Short recordings: full record resampled to 500 Hz and symmetric zero-padded.
- Per-lead mean centering over the 10 s window; no per-lead standardisation, no filtering.

## Architecture

| Stage | Output shape |
|---|---|
| Input | (B, 12, 5000) |
| Conv1D 12→32, k=7, pad=3 + BN + ReLU | (B, 32, 5000) |
| MaxPool 2 | (B, 32, 2500) |
| Conv1D 32→64, k=7, pad=3 + BN + ReLU | (B, 64, 2500) |
| MaxPool 2 | (B, 64, 1250) |
| Conv1D 64→128, k=5, pad=2 + BN + ReLU | (B, 128, 1250) |
| Flatten | (B, 160000) |
| Linear 160000→27 | (B, 27 logits) |

**Trainable parameters:** 4,378,683

## Smoke run

- Train records: 96
- Validation records: 24
- Train batches/epoch: 12
- Epochs: 2
- Batch size: 8
- Device: cuda
- GPU peak memory: 155.8 MB
- Train loss first/last/mean: 0.717597 / 0.544469 / 1.467144
- Validation loss mean: 0.512067
- Macro-F1 (threshold 0.5): 0.0316
- Micro-F1 (threshold 0.5): 0.2105

### Pipeline checks

| Check | Result |
|---|---|
| loss_finite | True |
| gradients_finite | True |
| outputs_finite | True |
| parameter_updated | True |
| parameter_delta | 0.014432963915169239 |
| checkpoint_reload_ok | True |
| no_nan_or_inf | True |

The checkpoint was saved and reloaded; reloaded outputs match the
original model on a fixed validation batch.

Checkpoint: `results/tables/challenge2020_baseline/checkpoint.pt`

## Per-class instrumentation

Full per-class metrics are in `per_class_metrics.csv`.  Classes without
both positives and negatives in the smoke validation set report `None`
for AUROC/AUPRC; this is expected for a small smoke split.

| Class | Positives | AUROC | AUPRC | F1 |
|---|---:|---:|---:|---:|
| IAVB | 2 | 0.273 | 0.085 | 0.000 |
| AF | 5 | 0.432 | 0.233 | 0.000 |
| Brady | 2 | 0.295 | 0.086 | 0.000 |
| LAD | 2 | 0.841 | 0.292 | 0.000 |
| LQRSV | 1 | 0.913 | 0.333 | 0.000 |
| PAC | 1 | 0.826 | 0.200 | 0.000 |
| RBBB | 1 | 0.826 | 0.200 | 0.000 |
| NSR | 10 | 0.571 | 0.579 | 0.455 |
| STach | 4 | 0.712 | 0.484 | 0.400 |
| TAb | 1 | 0.870 | 0.250 | 0.000 |
| VPB | 1 | 0.957 | 0.500 | 0.000 |

## Limitations

- The smoke split is small and not a formal train/validation/test partition.
- Metrics are unstable and must not be interpreted as model performance.
- No class weighting, focal loss, attention, residual blocks, Transformers or
  ensembles were used, by design.
- The official Challenge metric is not computed here; ordinary BCE/F1 is not
  equivalent to the Challenge metric.
- The 10 s centre crop can miss paroxysmal events in long recordings.
- Resampling to 500 Hz changes the spectral content of 1000 Hz PTB and 257 Hz
  INCART recordings; this is a documented baseline convention, not a clinical
  recommendation.

## Files

- `smoke_metrics.json`
- `smoke_config.json`
- `smoke_manifest.csv`
- `per_class_metrics.csv`
- `checkpoint.pt`
- `environment.json`
