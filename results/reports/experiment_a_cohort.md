# Experiment A cohort

Created: 2026-12-09T23:00:36.734580+00:00

This cohort is frozen. Source datasets and annotations were not modified.

## Included records by source

| Source | Included |
|---|---:|
| chapman_ningbo | 43913 |
| cpsc_2018 | 4787 |
| cpsc_2018_extra | 964 |
| georgia | 9359 |
| ptb | 97 |
| ptb-xl | 21539 |
| st_petersburg_incart | 32 |
| **Total** | **80691** |

## Included records by split

| Split | Records |
|---|---:|
| train | 56584 |
| val | 12050 |
| test | 12057 |

## Exclusion reasons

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
| **Total excluded** | **6807** |

## Label support (27 scored classes)

| Code | Overall | Train | Val | Test |
|---|---:|---:|---:|---:|
| 270492004 | 3419 | 2364 | 549 | 506 |
| 164889003 | 4926 | 3483 | 731 | 712 |
| 164890007 | 8313 | 5839 | 1258 | 1216 |
| 426627000 | 263 | 181 | 43 | 39 |
| 713427006 | 1723 | 1202 | 241 | 280 |
| 713426002 | 1811 | 1262 | 276 | 273 |
| 445118002 | 2179 | 1508 | 346 | 325 |
| 39732003 | 7619 | 5336 | 1154 | 1129 |
| 164909002 | 1216 | 849 | 174 | 193 |
| 251146004 | 1595 | 1149 | 218 | 228 |
| 698252002 | 1756 | 1266 | 249 | 241 |
| 10370003 | 1462 | 1010 | 221 | 231 |
| 284470004 | 2933 | 2072 | 424 | 437 |
| 427172004 | 1207 | 851 | 189 | 167 |
| 164947007 | 391 | 279 | 61 | 51 |
| 111975006 | 1898 | 1284 | 310 | 304 |
| 164917005 | 2063 | 1437 | 300 | 326 |
| 47665007 | 1274 | 889 | 216 | 169 |
| 59118001 | 2801 | 1955 | 430 | 416 |
| 427393009 | 3751 | 2694 | 515 | 542 |
| 426177001 | 18805 | 13122 | 2828 | 2855 |
| 426783006 | 28838 | 20215 | 4313 | 4310 |
| 427084000 | 9558 | 6799 | 1337 | 1422 |
| 63593006 | 209 | 145 | 32 | 32 |
| 164934002 | 11653 | 8105 | 1755 | 1793 |
| 59931005 | 3966 | 2768 | 574 | 624 |
| 17338001 | 651 | 459 | 94 | 98 |

## Duplicate audit

- duplicate_groups: 34
- duplicate_redundant_records: 34
- duplicate_conflict_groups: 0

## Policy

- 27 Challenge scored SNOMED outputs are the training targets.
- Unscored source labels are preserved in labels_all but are not targets.
- Records with no scored target are excluded from this experiment.
- No conflicting labels are unioned or resolved automatically.
- CRBBB and RBBB remain separate training targets.

## Split policy

- Method: `sha256(seed|source|split_group_id) mod 100`
- Train 70%, validation 15%, test 15%
- Grouping: patient-level where a patient identifier exists (PTB, PTB-XL, INCART); record-level otherwise. Patient-level leakage cannot be ruled out for CPSC, CPSC-Extra, Georgia and Chapman because no public patient identifier is available.
- Test use: held out; not used for model selection or threshold tuning

## Files

- `results/tables/experiment_a/cohort_manifest.parquet`
- `results/tables/experiment_a/cohort_manifest.csv`
- `results/tables/experiment_a/cohort_manifest.sha256`
- `results/tables/experiment_a/exclusion_manifest.csv`
- `results/tables/experiment_a/cohort_summary.json`
