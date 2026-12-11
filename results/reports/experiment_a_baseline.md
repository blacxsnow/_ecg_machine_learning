# Experiment A — full ECG CNN baseline

Completed: 2026-12-10T00:01:32.884173+00:00

Architecture: ungrouped Conv1D baseline (12×5000 input, 27 logits). No grouped convolution, no model architecture changes.

## Cohort

- Records: **80691**
- Train / val / test: **56584 / 12050 / 12057**
- Manifest SHA-256: `5273cf010d7f6ce928c7bf141c4bfc21ad8c2e46ef270cd607fd0b3fd3585585`

| Source | Records |
|---|---:|
| chapman_ningbo | 43913 |
| cpsc_2018 | 4787 |
| cpsc_2018_extra | 964 |
| georgia | 9359 |
| ptb | 97 |
| ptb-xl | 21539 |
| st_petersburg_incart | 32 |

### Excluded source records

| Reason | Records |
|---|---:|
| chapman_duplicate_conflict | 86 |
| duplicate_signal_redundant | 34 |
| excluded_implausible_amplitude | 153 |
| excluded_load_error | 1 |
| excluded_nonfinite | 104 |
| excluded_unresolved_conflict | 357 |
| malformed_header | 1 |
| no_scored_label | 6035 |
| not_in_challenge_projection | 34 |
| not_in_official_v103 | 2 |

## Training configuration

- Epochs completed: **30** (configured 30)
- Batch size: 8
- Optimizer: Adam, learning rate 0.001
- Loss: BCEWithLogitsLoss
- Seed: 20261210
- Device: cuda (NVIDIA GeForce RTX 3050 Laptop GPU); torch 2.12.0+cu130
- Parameters: **4,378,683**
- Wall-clock training + evaluation: **50.15 min**
- Peak CUDA memory allocated: **146.1 MB**

## Learning-curve summary

| Epoch | Train loss | Val loss | Val macro AUROC | Val macro F1 | Val Challenge |
|---:|---:|---:|---:|---:|---:|
| 1 | 0.1655 | 0.1298 | 0.8371 | 0.2279 | 0.0944 |
| 2 | 0.1219 | 0.1270 | 0.8417 | 0.2376 | 0.1025 |
| 3 | 0.0953 | 0.1372 | 0.8263 | 0.2547 | 0.1558 |
| 4 | 0.0678 | 0.1609 | 0.8099 | 0.2837 | 0.1822 |
| 5 | 0.0455 | 0.1902 | 0.8010 | 0.2909 | 0.2465 |
| 6 | 0.0315 | 0.2410 | 0.7913 | 0.2793 | 0.1930 |
| 7 | 0.0224 | 0.3308 | 0.7824 | 0.2674 | 0.1322 |
| 8 | 0.0171 | 0.3346 | 0.7862 | 0.2726 | 0.1808 |
| 9 | 0.0137 | 0.3728 | 0.7876 | 0.2773 | 0.1875 |
| 10 | 0.0112 | 0.4215 | 0.7860 | 0.2541 | 0.1496 |
| 11 | 0.0096 | 0.4564 | 0.7870 | 0.2562 | 0.1492 |
| 12 | 0.0083 | 0.4654 | 0.7725 | 0.2631 | 0.1623 |
| 13 | 0.0072 | 0.4727 | 0.7752 | 0.2685 | 0.1821 |
| 14 | 0.0067 | 0.5544 | 0.7672 | 0.2516 | 0.1413 |
| 15 | 0.0062 | 0.5353 | 0.7763 | 0.2579 | 0.1475 |
| 16 | 0.0056 | 0.5106 | 0.7751 | 0.2609 | 0.1764 |
| 17 | 0.0051 | 0.5445 | 0.7757 | 0.2685 | 0.1766 |
| 18 | 0.0048 | 0.6019 | 0.7717 | 0.2529 | 0.1199 |
| 19 | 0.0045 | 0.6479 | 0.7747 | 0.2419 | 0.1163 |
| 20 | 0.0045 | 0.5798 | 0.7646 | 0.2613 | 0.1639 |
| 21 | 0.0038 | 0.6102 | 0.7811 | 0.2730 | 0.1985 |
| 22 | 0.0038 | 0.6734 | 0.7640 | 0.2563 | 0.1498 |
| 23 | 0.0035 | 0.6147 | 0.7725 | 0.2568 | 0.1684 |
| 24 | 0.0033 | 0.8253 | 0.7551 | 0.2269 | 0.1094 |
| 25 | 0.0032 | 0.7311 | 0.7570 | 0.2459 | 0.1296 |
| 26 | 0.0030 | 0.6353 | 0.7733 | 0.2667 | 0.1959 |
| 27 | 0.0031 | 0.7083 | 0.7571 | 0.2507 | 0.1580 |
| 28 | 0.0028 | 0.6864 | 0.7731 | 0.2639 | 0.1905 |
| 29 | 0.0028 | 0.7531 | 0.7691 | 0.2480 | 0.1621 |
| 30 | 0.0027 | 0.7235 | 0.7659 | 0.2497 | 0.1481 |

Best validation epoch: **2** (macro AUROC 0.8417). Final validation epoch: **30** (macro AUROC 0.7659).

## Held-out test metrics

| Metric | Value |
|---|---:|
| Micro F1 | 0.5038 |
| Macro F1 | 0.2365 |
| Official macro AUROC (24 scored classes) | 0.8380 |
| Official macro AUPRC (24 scored classes) | 0.3503 |
| Official Challenge score | 0.0998 |
| Macro Brier score | 0.0347 |
| Macro ECE (10 bins) | 0.0109 |

## Per-class test performance

| Code | Class | Support | Precision | Recall | Specificity | F1 | AUROC | AUPRC |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| 270492004 | IAVB | 506 | 0.2727 | 0.0059 | 0.9993 | 0.0116 | 0.6745 | 0.0825 |
| 164889003 | AF | 712 | 0.3901 | 0.0772 | 0.9924 | 0.1290 | 0.8746 | 0.2939 |
| 164890007 | AFL | 1216 | 0.6544 | 0.4095 | 0.9757 | 0.5038 | 0.9360 | 0.5816 |
| 426627000 | Brady | 39 | 0.0000 | 0.0000 | 0.9999 | 0.0000 | 0.7898 | 0.0299 |
| 713427006 | CRBBB | 280 | 0.5217 | 0.1714 | 0.9963 | 0.2581 | 0.9680 | 0.4179 |
| 713426002 | IRBBB | 273 | 0.4750 | 0.0696 | 0.9982 | 0.1214 | 0.9193 | 0.2727 |
| 445118002 | LAnFB | 325 | 0.5861 | 0.4923 | 0.9904 | 0.5351 | 0.9674 | 0.5330 |
| 39732003 | LAD | 1129 | 0.6419 | 0.3747 | 0.9784 | 0.4732 | 0.9329 | 0.5788 |
| 164909002 | LBBB | 193 | 0.6839 | 0.6166 | 0.9954 | 0.6485 | 0.9733 | 0.6014 |
| 251146004 | LQRSV | 228 | 0.3333 | 0.0044 | 0.9998 | 0.0087 | 0.8549 | 0.1439 |
| 698252002 | NSIVCB | 241 | n/a | 0.0000 | 1.0000 | 0.0000 | 0.7308 | 0.0582 |
| 10370003 | PR | 231 | 0.9448 | 0.5931 | 0.9993 | 0.7287 | 0.9574 | 0.7578 |
| 284470004 | PAC | 437 | n/a | 0.0000 | 1.0000 | 0.0000 | 0.6048 | 0.0499 |
| 427172004 | PVC | 167 | n/a | 0.0000 | 1.0000 | 0.0000 | 0.7228 | 0.0422 |
| 164947007 | LPR | 51 | n/a | 0.0000 | 1.0000 | 0.0000 | 0.7078 | 0.0168 |
| 111975006 | LQT | 304 | 0.5000 | 0.0033 | 0.9999 | 0.0065 | 0.7476 | 0.0863 |
| 164917005 | QAb | 326 | 1.0000 | 0.0031 | 1.0000 | 0.0061 | 0.7629 | 0.1135 |
| 47665007 | RAD | 169 | 0.6154 | 0.0473 | 0.9996 | 0.0879 | 0.9355 | 0.2624 |
| 59118001 | RBBB | 416 | 0.6468 | 0.4183 | 0.9918 | 0.5080 | 0.9661 | 0.5719 |
| 427393009 | SA | 542 | 0.3333 | 0.0424 | 0.9960 | 0.0753 | 0.6702 | 0.1069 |
| 426177001 | SB | 2855 | 0.7909 | 0.7538 | 0.9382 | 0.7719 | 0.9509 | 0.8529 |
| 426783006 | NSR | 4310 | 0.7278 | 0.5849 | 0.8783 | 0.6486 | 0.8324 | 0.7384 |
| 427084000 | STach | 1422 | 0.8215 | 0.5373 | 0.9844 | 0.6497 | 0.9445 | 0.7672 |
| 63593006 | SVPB | 32 | n/a | 0.0000 | 1.0000 | 0.0000 | 0.6917 | 0.0071 |
| 164934002 | TAb | 1793 | 0.5053 | 0.1327 | 0.9773 | 0.2102 | 0.8287 | 0.4061 |
| 59931005 | TInv | 624 | 0.3333 | 0.0016 | 0.9998 | 0.0032 | 0.8166 | 0.1744 |
| 17338001 | VPB | 98 | n/a | 0.0000 | 1.0000 | 0.0000 | 0.7188 | 0.0264 |

## Test performance by source

| Source | Records | Positive labels | Micro F1 | Macro F1 | Macro AUROC | Macro AUPRC | Challenge |
|---|---:|---:|---:|---:|---:|---:|---:|
| chapman_ningbo | 6544 | 10062 | 0.5013 | 0.2010 | 0.8335 | 0.3217 | 0.2057 |
| cpsc_2018 | 684 | 705 | 0.3397 | 0.0768 | 0.8244 | 0.5600 | -0.1400 |
| cpsc_2018_extra | 135 | 159 | 0.2160 | 0.0716 | 0.7693 | 0.3117 | 0.0699 |
| georgia | 1449 | 2406 | 0.2835 | 0.1537 | 0.7822 | 0.2883 | -0.0672 |
| ptb | 23 | 23 | 0.6222 | 0.0296 | 0.8759 | 0.6691 | -1.9431 |
| ptb-xl | 3218 | 5559 | 0.6188 | 0.1891 | 0.8157 | 0.3428 | -0.0486 |
| st_petersburg_incart | 4 | 5 | 0.2500 | 0.0247 | 0.5278 | 0.6389 | 0.1772 |

## Failure cases (top 15 by error count)

| Record | Source | Errors | FP | FN | Missed | Extra |
|---|---|---:|---:|---:|---|---|
| chapman:JS13108 | chapman_ningbo | 7 | 2 | 5 | 164890007 (AFL), 39732003 (LAD), 10370003 (PR), 427172004 (PVC), 164934002 (TAb) | 164909002 (LBBB), 426783006 (NSR) |
| challenge:georgia/g2/E01661 | georgia | 7 | 2 | 5 | 270492004 (IAVB), 111975006 (LQT), 164917005 (QAb), 59931005 (TInv), 17338001 (VPB) | 445118002 (LAnFB), 39732003 (LAD) |
| chapman:JS11549 | chapman_ningbo | 6 | 2 | 4 | 270492004 (IAVB), 284470004 (PAC), 427084000 (STach), 164934002 (TAb) | 39732003 (LAD), 164909002 (LBBB) |
| chapman:JS04944 | chapman_ningbo | 6 | 2 | 4 | 164889003 (AF), 164909002 (LBBB), 164934002 (TAb), 17338001 (VPB) | 445118002 (LAnFB), 39732003 (LAD) |
| chapman:JS09673 | chapman_ningbo | 6 | 3 | 3 | 164889003 (AF), 164909002 (LBBB), 164917005 (QAb) | 164890007 (AFL), 445118002 (LAnFB), 39732003 (LAD) |
| chapman:JS11673 | chapman_ningbo | 6 | 0 | 6 | 270492004 (IAVB), 713427006 (CRBBB), 251146004 (LQRSV), 164917005 (QAb), 427393009 (SA), 59931005 (TInv) |  |
| chapman:JS11702 | chapman_ningbo | 6 | 1 | 5 | 270492004 (IAVB), 713427006 (CRBBB), 426783006 (NSR), 164934002 (TAb), 59931005 (TInv) | 39732003 (LAD) |
| challenge:georgia/g2/E01166 | georgia | 6 | 2 | 4 | 251146004 (LQRSV), 111975006 (LQT), 164934002 (TAb), 59931005 (TInv) | 39732003 (LAD), 426783006 (NSR) |
| chapman:JS11657 | chapman_ningbo | 6 | 1 | 5 | 270492004 (IAVB), 713427006 (CRBBB), 427172004 (PVC), 427393009 (SA), 164934002 (TAb) | 59118001 (RBBB) |
| chapman:JS08288 | chapman_ningbo | 6 | 0 | 6 | 39732003 (LAD), 251146004 (LQRSV), 698252002 (NSIVCB), 164917005 (QAb), 164934002 (TAb), 59931005 (TInv) |  |
| challenge:georgia/g2/E01509 | georgia | 6 | 2 | 4 | 270492004 (IAVB), 111975006 (LQT), 164917005 (QAb), 59931005 (TInv) | 426177001 (SB), 164934002 (TAb) |
| chapman:JS22470 | chapman_ningbo | 6 | 1 | 5 | 39732003 (LAD), 10370003 (PR), 426177001 (SB), 164934002 (TAb), 59931005 (TInv) | 445118002 (LAnFB) |
| challenge:georgia/g1/E00623 | georgia | 6 | 1 | 5 | 164889003 (AF), 713426002 (IRBBB), 111975006 (LQT), 164934002 (TAb), 59931005 (TInv) | 59118001 (RBBB) |
| challenge:georgia/g3/E02490 | georgia | 6 | 2 | 4 | 270492004 (IAVB), 39732003 (LAD), 111975006 (LQT), 17338001 (VPB) | 445118002 (LAnFB), 426783006 (NSR) |
| chapman:JS23664 | chapman_ningbo | 6 | 1 | 5 | 445118002 (LAnFB), 251146004 (LQRSV), 427172004 (PVC), 164917005 (QAb), 427084000 (STach) | 39732003 (LAD) |

## Poorly represented classes

| Code | Class | Support | F1 | Note |
|---|---|---:|---:|---|
| 270492004 | IAVB | 506 | 0.0116 | low F1 |
| 164889003 | AF | 712 | 0.1290 | low F1 |
| 426627000 | Brady | 39 | 0.0000 | low F1 |
| 713426002 | IRBBB | 273 | 0.1214 | low F1 |
| 251146004 | LQRSV | 228 | 0.0087 | low F1 |
| 698252002 | NSIVCB | 241 | 0.0000 | low F1 |
| 284470004 | PAC | 437 | 0.0000 | low F1 |
| 427172004 | PVC | 167 | 0.0000 | low F1 |
| 164947007 | LPR | 51 | 0.0000 | low F1 |
| 111975006 | LQT | 304 | 0.0065 | low F1 |
| 164917005 | QAb | 326 | 0.0061 | low F1 |
| 47665007 | RAD | 169 | 0.0879 | low F1 |
| 427393009 | SA | 542 | 0.0753 | low F1 |
| 63593006 | SVPB | 32 | 0.0000 | low F1 |
| 59931005 | TInv | 624 | 0.0032 | low F1 |
| 17338001 | VPB | 98 | 0.0000 | low F1 |

## Errors and warnings during the run

- Sources with fewer than 50 test records: ptb (23 test records), st_petersburg_incart (4 test records)

## Limitations

- The 27-class target is the Challenge scored ontology. Reliable source labels outside that ontology are preserved in the manifest but were not training targets; records with no scored target were excluded from this experiment.
- CPSC 2018, CPSC-Extra, Georgia and Chapman have no public patient identifier, so patient-level leakage cannot be ruled out for those sources. Exact duplicate model inputs were removed globally, but different recordings from the same patient may remain.
- The test split was evaluated once after checkpoint selection. No threshold tuning, calibration fitting or model selection used the test split.
- Single seed, fixed architecture, fixed optimizer and no hyperparameter search. Results are a baseline, not a tuned benchmark.
- Source labels are reference annotations, not a multi-reader consensus ground truth. Unresolved conflicts and uncertain records were excluded rather than adjudicated.

## Artifacts

- `results/tables/experiment_a/cohort_manifest.parquet`
- `results/tables/experiment_a/training_history.csv`
- `results/tables/experiment_a/best_model.pt`
- `results/tables/experiment_a/final_model.pt`
- `results/tables/experiment_a/last_model.pt`
- `results/tables/experiment_a/test_predictions.csv`
- `results/tables/experiment_a/test_metrics.json`
- `results/tables/experiment_a/per_class_test.csv`
- `results/tables/experiment_a/per_class_val.csv`
- `results/tables/experiment_a/by_source_test.csv`
- `results/tables/experiment_a/failure_cases.csv`
- `results/figures/experiment_a/learning_curves.png`
- `results/figures/experiment_a/per_class_f1.png`
- `results/figures/experiment_a/calibration.png`
