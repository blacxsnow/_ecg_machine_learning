# Experiment A — training architecture and model overview

Recorded: 2026-12-10

Status: the cohort is frozen; the model and training pipeline are defined.
Training had not started when this overview was recorded.

## 1. Model identity

| Field | Value |
|---|---|
| Class | `BaselineCNN1D` |
| File | `ecg_ml/models.py` |
| Task | Multi-label 12-lead ECG classification |
| Input | `(B, 12, 5000)` — 12 leads, 500 Hz, 10 s |
| Output | `(B, 27)` raw logits |
| Parameters | **4,378,683** |
| Grouped convolution | No |
| Residual connections | No |
| Attention | No |
| Dropout | No |
| Global average pooling | No |

This is the conventional ungrouped Conv1D baseline specified for Experiment A.

## 2. Architecture

```text
Input
(B, 12, 5000)
      │
      ▼
Conv1d(12 → 32, kernel 7, padding 3)
BatchNorm1d(32)
ReLU
MaxPool1d(2)
      │
      ▼
(B, 32, 2500)
      │
      ▼
Conv1d(32 → 64, kernel 7, padding 3)
BatchNorm1d(64)
ReLU
MaxPool1d(2)
      │
      ▼
(B, 64, 1250)
      │
      ▼
Conv1d(64 → 128, kernel 5, padding 2)
BatchNorm1d(128)
ReLU
      │
      ▼
(B, 128, 1250)
      │
      ▼
Flatten
(B, 160000)
      │
      ▼
Linear(160000 → 27)
      │
      ▼
Logits
(B, 27)
```

### Tensor shapes

| Stage | Shape |
|---|---|
| Input | `(B, 12, 5000)` |
| After Conv1 + BN + ReLU | `(B, 32, 5000)` |
| After MaxPool 1 | `(B, 32, 2500)` |
| After Conv2 + BN + ReLU | `(B, 64, 2500)` |
| After MaxPool 2 | `(B, 64, 1250)` |
| After Conv3 + BN + ReLU | `(B, 128, 1250)` |
| After Flatten | `(B, 160000)` |
| Output | `(B, 27)` |

## 3. Parameter breakdown

| Layer | Weight shape | Params |
|---|---|---:|
| Conv1 | `(32, 12, 7)` + bias | 2,720 |
| BatchNorm1 | 32 scale + 32 shift | 64 |
| Conv2 | `(64, 32, 7)` + bias | 14,400 |
| BatchNorm2 | 64 + 64 | 128 |
| Conv3 | `(128, 64, 5)` + bias | 41,088 |
| BatchNorm3 | 128 + 128 | 256 |
| Linear | `(27, 160000)` + bias | 4,320,027 |
| **Total** | | **4,378,683** |

The dense classifier contains:

```text
4,320,027 / 4,378,683 = 98.66%
```

of all parameters. The convolutional feature extractor has only **58,656**
parameters. This makes the head very large relative to the feature extractor
and makes overfitting likely.

### Receptive field

The effective receptive field is approximately:

```text
38 samples = 76 ms at 500 Hz
```

This is short relative to a full P-QRS-T complex or long rhythm context.

## 4. Input pipeline

For each record:

```text
WFDB record
  → select the 12 standard leads
  → convert to physical units (mV)
  → resample to 500 Hz with polyphase resampling
  → centre-crop or symmetric zero-pad to 5000 samples
  → subtract the per-lead mean
  → store as float16 in the cache
  → cast to float32 for each training batch
```

Lead order is fixed:

```text
I, II, III, aVR, aVL, aVF, V1, V2, V3, V4, V5, V6
```

Not applied: bandpass filtering, per-lead variance scaling, amplitude
normalisation, augmentation, random cropping, or noise injection.

### Cache

| Item | Value |
|---|---:|
| Cache shape | `(80,975, 12, 5000)` |
| Stored dtype | `float16` |
| Size | ~9.1 GiB |
| Training dtype | `float32` |
| Row lookup | `cache_index` from the frozen manifest |

## 5. Labels and output semantics

| Item | Value |
|---|---|
| Target space | 27 Challenge scored SNOMED classes |
| Encoding | Multi-hot |
| Overlap | Allowed; classes are not mutually exclusive |
| Loss | `BCEWithLogitsLoss` |
| Inference | Sigmoid per class |
| Threshold | `0.5` |

The 27 training outputs keep these distinctions:

- CRBBB `713427006` and RBBB `59118001` remain separate.
- PAC `284470004` and SVPB `63593006` remain separate.
- PVC `427172004` and VPB `17338001` remain separate.

For the official Challenge score, equivalent classes are merged using the
verified scorer semantics, producing the official 24-class scored space. The
training output dimension is not changed.

## 6. Training configuration

| Field | Value |
|---|---|
| Optimizer | Adam |
| Learning rate | `1e-3` |
| Betas | Default `(0.9, 0.999)` |
| Weight decay | None |
| Loss | `BCEWithLogitsLoss` |
| Batch size | 8 |
| Epochs | 30 |
| Steps per epoch | 7,073 |
| Total optimisation steps | 212,190 |
| Shuffle | Yes, training only |
| Drop last | Yes, training only |
| LR schedule | None |
| Early stopping | None |
| Gradient clipping | None |
| Class weighting | None |
| Seed | `20261210` |

### Dataset partitions

| Split | Records |
|---|---:|
| Train | 56,584 |
| Validation | 12,050 |
| Test | 12,057 |
| **Total** | **80,691** |

### Included sources

| Source | Records |
|---|---:|
| Chapman-Shaoxing/Ningbo | 43,913 |
| PTB-XL 1.0.3 | 21,539 |
| Georgia / G12EC | 9,359 |
| CPSC 2018 | 4,787 |
| CPSC-Extra | 964 |
| PTB 1.0.0 | 97 |
| INCART 1.0.0 | 32 |

### Split policy

```text
split = sha256(seed | source | split_group_id) mod 100
```

- `< 70` → train
- `70–84` → validation
- `85–99` → test

Patient-level grouping is used where patient identifiers exist: PTB, PTB-XL,
and INCART. Record-level grouping is used for CPSC 2018, CPSC-Extra, Georgia,
and Chapman because no public patient identifier is available. Exact duplicate
model inputs were removed globally; unresolved duplicate conflicts were
excluded.

## 7. Checkpointing and model selection

Every epoch:

- training loss is recorded;
- validation loss is recorded;
- validation macro AUROC, macro F1, Challenge score, Brier score, and ECE are
  recorded;
- `last_model.pt` is saved;
- `best_model.pt` is saved when validation official 24-class macro AUROC
  improves.

After training:

- `final_model.pt` is saved;
- the best checkpoint is reloaded;
- validation is re-evaluated;
- the held-out test split is evaluated once.

No test data is used for checkpoint selection, threshold tuning, or calibration
fitting.

## 8. Evaluation

The held-out test evaluation reports:

- per-class precision;
- per-class recall / sensitivity;
- per-class specificity;
- per-class F1;
- per-class AUROC;
- per-class AUPRC;
- micro-F1 and macro-F1;
- official Challenge score;
- official 24-class macro AUROC and AUPRC;
- Brier score and expected calibration error;
- reliability curves;
- performance by dataset source;
- class support by source;
- failure cases;
- poorly represented classes.

## 9. Hardware and resource profile

| Resource | Value |
|---|---|
| GPU | NVIDIA RTX 3050 Laptop, 4 GB |
| System RAM | 14 GB |
| Storage | WD PC SN5000S NVMe, 477 GB |
| Measured synthetic step | ~7.6 ms per batch of 8 |
| Synthetic step throughput | ~132 steps/s |
| CUDA memory in benchmark | ~146 MB allocated |
| Expected training character | GPU compute-bound |

The model fits comfortably in the 4 GB GPU at batch size 8. The main runtime
uncertainty is memmap data loading and page-cache pressure, not GPU memory.

## 10. Intentionally omitted

This baseline omits:

- grouped convolution;
- residual or inception blocks;
- attention or transformers;
- dropout;
- global average pooling;
- class-balanced loss;
- focal loss;
- data augmentation;
- learning-rate scheduling;
- test-time augmentation;
- calibration fitting;
- hyperparameter search.

It is a controlled baseline, not a tuned state-of-the-art model. Its purpose is
to establish the full training, checkpointing, and evaluation pipeline on the
frozen cohort before any architecture experiment.

## 11. Artifacts produced by the full run

```text
results/tables/experiment_a/
  cohort_manifest.parquet
  cohort_manifest.csv
  cohort_manifest.sha256
  exclusion_manifest.csv
  cohort_summary.json
  training_history.csv
  run_config.json
  best_model.pt
  final_model.pt
  last_model.pt
  test_predictions.csv
  test_metrics.json
  per_class_test.csv
  per_class_val.csv
  by_source_test.csv
  class_support_by_source.csv
  failure_cases.csv

results/figures/experiment_a/
  learning_curves.png
  per_class_f1.png
  calibration.png

results/reports/
  experiment_a_cohort.md
  experiment_a_baseline.md
```
