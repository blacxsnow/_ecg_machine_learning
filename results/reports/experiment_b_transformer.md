# Experiment B — factorised spatiotemporal Transformer

Completed: 2026-12-11T01:31:31.499323+00:00

Architecture: shared patch projection, learned temporal/lead embeddings, 2 temporal pre-LN blocks shared across leads, 2 inter-lead pre-LN blocks shared across patches, global average pooling, 27 logits.

## Cohort

- Records: **80691**
- Train / val / test: **56584 / 12050 / 12057**
- Manifest SHA-256: `5273cf010d7f6ce928c7bf141c4bfc21ad8c2e46ef270cd607fd0b3fd3585585`

## Training configuration

- Epochs completed: **18** (maximum 50)
- Batch size: 32
- Optimizer: AdamW, lr 0.0001, weight decay 0.0001
- Loss: BCEWithLogitsLoss
- Gradient clipping: 1.0
- Mixed precision: True
- Seed: 20261210
- Parameters: **3,346,203**
- Device: cuda (NVIDIA GeForce RTX 3050 Laptop GPU); torch 2.12.0+cu130
- Wall-clock training + evaluation: **122.54 min**
- Peak CUDA memory allocated: **1068.5 MB**

## Early stopping

- Monitor: validation official Challenge score (maximise)
- Patience: 5 consecutive non-improving epochs
- Best epoch: **13**
- Stopping epoch: **18**
- Best validation Challenge: **0.5105**
- Best checkpoint restored for test evaluation: **yes**

## Validation score history

| Epoch | Val Challenge | Val macro AUROC | Val macro F1 | LR |
|---:|---:|---:|---:|---:|
| 1 | 0.2373 | 0.8633 | 0.1917 | 1.00e-04 |
| 2 | 0.2994 | 0.8973 | 0.2532 | 1.00e-04 |
| 3 | 0.3512 | 0.9114 | 0.3110 | 1.00e-04 |
| 4 | 0.3567 | 0.9201 | 0.3273 | 1.00e-04 |
| 5 | 0.4350 | 0.9240 | 0.3552 | 1.00e-04 |
| 6 | 0.4463 | 0.9278 | 0.3754 | 1.00e-04 |
| 7 | 0.4481 | 0.9303 | 0.3790 | 1.00e-04 |
| 8 | 0.4393 | 0.9342 | 0.3810 | 1.00e-04 |
| 9 | 0.4637 | 0.9352 | 0.3901 | 1.00e-04 |
| 10 | 0.4644 | 0.9351 | 0.4085 | 1.00e-04 |
| 11 | 0.4454 | 0.9363 | 0.4135 | 1.00e-04 |
| 12 | 0.4595 | 0.9391 | 0.4351 | 1.00e-04 |
| 13 | 0.5105 | 0.9377 | 0.4438 | 1.00e-04 |
| 14 | 0.4572 | 0.9398 | 0.4351 | 1.00e-04 |
| 15 | 0.4623 | 0.9372 | 0.4302 | 1.00e-04 |
| 16 | 0.4881 | 0.9386 | 0.4392 | 1.00e-04 |
| 17 | 0.4911 | 0.9395 | 0.4582 | 5.00e-05 |
| 18 | 0.4909 | 0.9380 | 0.4571 | 5.00e-05 |

## Held-out test metrics

| Metric | Value |
|---|---:|
| Micro F1 | 0.7026 |
| Macro F1 | 0.4342 |
| Official macro AUROC (24 scored classes) | 0.9355 |
| Official macro AUPRC (24 scored classes) | 0.5342 |
| Official Challenge score | 0.5033 |
| Macro Brier score | 0.0244 |
| Macro ECE (10 bins) | 0.0096 |

## Per-class test performance

| Code | Class | Support | Precision | Recall | Specificity | F1 | AUROC | AUPRC |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| 270492004 | IAVB | 506 | 0.6105 | 0.4585 | 0.9872 | 0.5237 | 0.9555 | 0.5757 |
| 164889003 | AF | 712 | 0.6436 | 0.4312 | 0.9850 | 0.5164 | 0.9514 | 0.6052 |
| 164890007 | AFL | 1216 | 0.7158 | 0.7664 | 0.9659 | 0.7403 | 0.9739 | 0.7477 |
| 426627000 | Brady | 39 | 0.6667 | 0.0513 | 0.9999 | 0.0952 | 0.9405 | 0.2107 |
| 713427006 | CRBBB | 280 | 0.5565 | 0.7214 | 0.9863 | 0.6283 | 0.9890 | 0.6320 |
| 713426002 | IRBBB | 273 | 0.5969 | 0.2821 | 0.9956 | 0.3831 | 0.9398 | 0.4230 |
| 445118002 | LAnFB | 325 | 0.6111 | 0.5754 | 0.9899 | 0.5927 | 0.9783 | 0.6473 |
| 39732003 | LAD | 1129 | 0.6813 | 0.6723 | 0.9675 | 0.6768 | 0.9625 | 0.7546 |
| 164909002 | LBBB | 193 | 0.8348 | 0.4974 | 0.9984 | 0.6234 | 0.9869 | 0.7156 |
| 251146004 | LQRSV | 228 | 0.3636 | 0.2632 | 0.9911 | 0.3053 | 0.9391 | 0.2822 |
| 698252002 | NSIVCB | 241 | 0.4688 | 0.0622 | 0.9986 | 0.1099 | 0.8529 | 0.1891 |
| 10370003 | PR | 231 | 0.8652 | 0.6667 | 0.9980 | 0.7531 | 0.9752 | 0.7942 |
| 284470004 | PAC | 437 | 0.6000 | 0.0481 | 0.9988 | 0.0890 | 0.8148 | 0.2041 |
| 427172004 | PVC | 167 | 0.6562 | 0.3772 | 0.9972 | 0.4791 | 0.9615 | 0.5036 |
| 164947007 | LPR | 51 | 0.2105 | 0.0784 | 0.9988 | 0.1143 | 0.9573 | 0.1583 |
| 111975006 | LQT | 304 | 0.6429 | 0.1184 | 0.9983 | 0.2000 | 0.8867 | 0.3087 |
| 164917005 | QAb | 326 | 0.4565 | 0.0644 | 0.9979 | 0.1129 | 0.8784 | 0.2330 |
| 47665007 | RAD | 169 | 0.4892 | 0.4024 | 0.9940 | 0.4416 | 0.9742 | 0.4345 |
| 59118001 | RBBB | 416 | 0.7563 | 0.4327 | 0.9950 | 0.5505 | 0.9773 | 0.7055 |
| 427393009 | SA | 542 | 0.6923 | 0.1162 | 0.9976 | 0.1991 | 0.8021 | 0.2606 |
| 426177001 | SB | 2855 | 0.8625 | 0.9517 | 0.9529 | 0.9049 | 0.9908 | 0.9702 |
| 426783006 | NSR | 4310 | 0.8559 | 0.8722 | 0.9183 | 0.8639 | 0.9612 | 0.9328 |
| 427084000 | STach | 1422 | 0.8816 | 0.8748 | 0.9843 | 0.8782 | 0.9911 | 0.9423 |
| 63593006 | SVPB | 32 | n/a | 0.0000 | 1.0000 | 0.0000 | 0.9280 | 0.0687 |
| 164934002 | TAb | 1793 | 0.5839 | 0.5416 | 0.9326 | 0.5619 | 0.8978 | 0.5916 |
| 59931005 | TInv | 624 | 0.5589 | 0.2660 | 0.9885 | 0.3605 | 0.9172 | 0.4220 |
| 17338001 | VPB | 98 | 1.0000 | 0.0102 | 1.0000 | 0.0202 | 0.9144 | 0.1318 |

## Test performance by source

| Source | Records | Positive labels | Micro F1 | Macro F1 | Macro AUROC | Macro AUPRC | Challenge |
|---|---:|---:|---:|---:|---:|---:|---:|
| chapman_ningbo | 6544 | 10062 | 0.7336 | 0.3823 | 0.9412 | 0.5027 | 0.6134 |
| cpsc_2018 | 684 | 705 | 0.5250 | 0.1344 | 0.9276 | 0.7831 | 0.3077 |
| cpsc_2018_extra | 135 | 159 | 0.3697 | 0.1316 | 0.8133 | 0.3794 | 0.3516 |
| georgia | 1449 | 2406 | 0.5105 | 0.2705 | 0.8745 | 0.4140 | 0.2860 |
| ptb | 23 | 23 | 0.6538 | 0.0331 | 0.9181 | 0.6738 | -0.8717 |
| ptb-xl | 3218 | 5559 | 0.7605 | 0.3369 | 0.9090 | 0.4734 | 0.3740 |
| st_petersburg_incart | 4 | 5 | 0.2000 | 0.0247 | 0.3333 | 0.5556 | 0.2541 |

## Failure cases (top 15 by error count)

| Record | Source | Errors | FP | FN | Missed | Extra |
|---|---|---:|---:|---:|---|---|
| chapman:JS09764 | chapman_ningbo | 8 | 3 | 5 | 270492004 (IAVB), 164909002 (LBBB), 59118001 (RBBB), 426177001 (SB), 164934002 (TAb) | 164890007 (AFL), 713427006 (CRBBB), 445118002 (LAnFB) |
| chapman:JS07354 | chapman_ningbo | 7 | 3 | 4 | 164889003 (AF), 164909002 (LBBB), 59118001 (RBBB), 164934002 (TAb) | 164890007 (AFL), 713427006 (CRBBB), 445118002 (LAnFB) |
| chapman:JS08578 | chapman_ningbo | 7 | 4 | 3 | 164889003 (AF), 164909002 (LBBB), 59118001 (RBBB) | 164890007 (AFL), 713427006 (CRBBB), 445118002 (LAnFB), 39732003 (LAD) |
| ptbxl:10646_hr | ptb-xl | 7 | 2 | 5 | 270492004 (IAVB), 698252002 (NSIVCB), 164947007 (LPR), 164917005 (QAb), 426783006 (NSR) | 426177001 (SB), 164934002 (TAb) |
| chapman:JS14529 | chapman_ningbo | 7 | 3 | 4 | 164890007 (AFL), 427172004 (PVC), 164917005 (QAb), 59931005 (TInv) | 445118002 (LAnFB), 39732003 (LAD), 426783006 (NSR) |
| chapman:JS08239 | chapman_ningbo | 7 | 4 | 3 | 164889003 (AF), 164909002 (LBBB), 698252002 (NSIVCB) | 164890007 (AFL), 39732003 (LAD), 164917005 (QAb), 164934002 (TAb) |
| challenge:georgia/g2/E01661 | georgia | 7 | 2 | 5 | 270492004 (IAVB), 111975006 (LQT), 164917005 (QAb), 59931005 (TInv), 17338001 (VPB) | 426177001 (SB), 164934002 (TAb) |
| ptbxl:17719_hr | ptb-xl | 6 | 2 | 4 | 270492004 (IAVB), 39732003 (LAD), 164909002 (LBBB), 426783006 (NSR) | 10370003 (PR), 426177001 (SB) |
| chapman:JS08288 | chapman_ningbo | 6 | 1 | 5 | 39732003 (LAD), 251146004 (LQRSV), 698252002 (NSIVCB), 164917005 (QAb), 426177001 (SB) | 164890007 (AFL) |
| challenge:georgia/g6/E05707 | georgia | 6 | 3 | 3 | 59118001 (RBBB), 164934002 (TAb), 17338001 (VPB) | 713427006 (CRBBB), 445118002 (LAnFB), 426783006 (NSR) |
| chapman:JS11549 | chapman_ningbo | 6 | 2 | 4 | 270492004 (IAVB), 284470004 (PAC), 427084000 (STach), 164934002 (TAb) | 164890007 (AFL), 10370003 (PR) |
| chapman:JS05309 | chapman_ningbo | 6 | 3 | 3 | 164889003 (AF), 59118001 (RBBB), 164934002 (TAb) | 164890007 (AFL), 713427006 (CRBBB), 59931005 (TInv) |
| chapman:JS09673 | chapman_ningbo | 6 | 2 | 4 | 164889003 (AF), 164909002 (LBBB), 164917005 (QAb), 164934002 (TAb) | 164890007 (AFL), 445118002 (LAnFB) |
| chapman:JS11673 | chapman_ningbo | 6 | 1 | 5 | 270492004 (IAVB), 164917005 (QAb), 427393009 (SA), 426177001 (SB), 59931005 (TInv) | 164934002 (TAb) |
| ptbxl:18078_hr | ptb-xl | 6 | 1 | 5 | 270492004 (IAVB), 445118002 (LAnFB), 698252002 (NSIVCB), 164947007 (LPR), 426783006 (NSR) | 164889003 (AF) |

## Errors and warnings during the run

- Sources with fewer than 50 test records: ptb (23 test records), st_petersburg_incart (4 test records)

## Limitations

- The 27-class target is the Challenge scored ontology. Records with no scored target were excluded from the shared Experiment A cohort.
- CPSC 2018, CPSC-Extra, Georgia and Chapman have no public patient identifier, so patient-level leakage cannot be ruled out for those sources.
- The test split was evaluated once after early stopping and best-checkpoint restoration. No test-based threshold tuning or model selection was performed.
- Single seed, fixed architecture, fixed optimizer and no hyperparameter search.
- Source labels are reference annotations, not a multi-reader consensus ground truth.

## Artifacts

- `results/tables/experiment_b/run_config.json`
- `results/tables/experiment_b/training_history.csv`
- `results/tables/experiment_b/best_model.pt`
- `results/tables/experiment_b/final_model.pt`
- `results/tables/experiment_b/last_model.pt`
- `results/tables/experiment_b/validation_predictions.csv`
- `results/tables/experiment_b/test_predictions.csv`
- `results/tables/experiment_b/test_metrics.json`
- `results/tables/experiment_b/per_class_test.csv`
- `results/tables/experiment_b/per_class_val.csv`
- `results/tables/experiment_b/by_source_test.csv`
- `results/tables/experiment_b/class_support_by_source.csv`
- `results/tables/experiment_b/failure_cases.csv`
- `results/figures/experiment_b/learning_curves.png`
- `results/figures/experiment_b/per_class_f1.png`
- `results/figures/experiment_b/calibration.png`
