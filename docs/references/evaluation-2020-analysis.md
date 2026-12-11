# Evaluation-2020 Scoring Implementation — Analysis

- **Repository:** <https://github.com/physionetchallenges/evaluation-2020>
- **Local clone:** `third_party/evaluation-2020`
- **Commit analysed:** `8ad0242` (2021-09-21)
- **Challenge page:** <https://physionet.org/content/challenge-2020/1.0.2/>
- **Purpose:** reference implementation of the PhysioNet/CinC Challenge 2020
  scoring metric and auxiliary metrics.

## 1. Repository contents

| File | Purpose |
|---|---|
| `evaluate_12ECG_score.py` | Python scorer |
| `evaluate_12ECG_score.m` | MATLAB scorer |
| `weights.csv` | 27×27 clinical-similarity weight matrix |
| `dx_mapping_scored.csv` | 27 scored diagnoses, SNOMED codes, per-source counts |
| `dx_mapping_unscored.csv` | 84 unscored diagnoses |
| `Results/physionet_2020_official_scores.csv` | Official team scores |
| `Results/physionet_2020_unofficial_scores.csv` | Unofficial team scores |
| `Results/physionet_2020_metrics_perDatabase_official_entries.csv` | Per-database metrics |
| `Results/physionet_2020_validation_metrics_by_class_official_entries.csv` | Per-class validation metrics |
| `README.md` | Usage instructions |

## 2. Input / output contract

The scorer takes two directories:

```bash
python evaluate_12ECG_score.py labels outputs [scores.csv] [class_scores.csv]
```

- `labels/` contains one `.hea` file per recording.
- `outputs/` contains one `.csv` file per recording, with the same stem.
- Every `.hea` must have a matching `.csv`; otherwise the scorer raises
  `IOError`.
- `scores.csv` and `class_scores.csv` are optional output files.

Each output `.csv` must have **three lines** with the **same number of columns**:

```text
<comma-separated class IDs>
<comma-separated binary outputs: 0/1>
<comma-separated probabilities>
```

The class IDs are matched against the scored classes (after equivalent-class
merging). Malformed output (wrong number of lines, unequal column counts, etc.)
causes the scorer to treat **all outputs as negative** for that recording.

Labels are read from lines beginning with `#Dx` in the `.hea` files, with
comma-separated SNOMED-CT codes.

## 3. Label set and equivalence classes

- **Scored classes:** 27 rows in `dx_mapping_scored.csv`.
- **Unscored classes:** 84 rows in `dx_mapping_unscored.csv`.
- **Normal class:** `426783006` (normal sinus rhythm, NSR), the largest scored
  class (20,846 records in the mapping table).
- **Equivalent-class groups:**

  ```python
  [['713427006', '59118001'],   # complete RBBB / RBBB
   ['284470004', '63593006'],   # PAC / SVPB
   ['427172004', '17338001']]   # PVC / VPB
  ```

- The first member of each group is the representative. The scorer replaces
  every equivalent code with the representative and deduplicates, leaving
  **24 effective scored classes**.
- If a recording/output lists multiple equivalent codes:
  - binary output = logical OR,
  - scalar output = mean.

## 4. Metrics

### AUROC and AUPRC

Per class, thresholds are taken at each distinct scalar output, plus one
threshold above the maximum. TPR, TNR, and PPV are computed at each threshold.
AUROC is the piecewise-linear area under TPR/TNR; AUPRC is the piecewise-constant
area under recall/precision. The macro values are `nanmean` over classes.

### Accuracy

Fraction of recordings where the entire binary output vector exactly equals the
label vector. This is a strict, recording-level exact-match metric.

### Macro F-measure

For each class, `F = 2·TP / (2·TP + FP + FN)`; macro-average over classes.

### F-beta and G-beta (unofficial-phase measures)

Using confusion matrices normalised by the number of positive labels per
recording:

- `F_beta = (1+β²)·TP / ((1+β²)·TP + FP + β²·FN)`, with β = 2.
- `G_beta = TP / (TP + FP + β·FN)`.

Both are macro-averaged over classes.

### Challenge metric (the official ranking score)

Let `A[j,k]` be the modified multi-class multi-label confusion matrix from
`compute_modified_confusion_matrix`:

- Rows are true labels (`j`); columns are predicted outputs (`k`).
- For each recording `i`, let
  `n_i = max(number of classes positive in either labels or outputs, 1)`.
- For every true label `j` and predicted output `k`, add `1/n_i` to `A[j,k]`.

Then:

```text
observed = Σ_{j,k} W[j,k] · A[j,k]
correct  = same computation with outputs = labels
inactive = same computation with outputs = only the normal class
score    = (observed - inactive) / (correct - inactive)
```

If `correct == inactive`, the score is defined as `0`. The normalisation gives:

- always-correct classifier → **1**,
- always-normal classifier → **0**,
- a classifier that returns only positives can score **below 0**.

The weight matrix rewards correct diagnoses (diagonal 1.0) and gives partial
credit to clinically similar errors.

## 5. Weight matrix properties

From `weights.csv`:

| Property | Value |
|---|---|
| Classes | 27 (24 effective after merging) |
| Diagonal | all 1.0 |
| Off-diagonal min | 0.15 |
| Off-diagonal max | 1.0 |
| Off-diagonal mean | 0.410 |
| Off-diagonal median | 0.425 |
| Symmetric | yes |
| Negative entries | none |

The weights are symmetric in this release, but the implementation supports
asymmetric weights. Equivalent classes have identical weight rows/columns
(asserted by `load_weights`).

## 6. Official results in the repository

`Results/physionet_2020_official_scores.csv` contains **41 official entries**.

- Test-set score range: **−0.658 to 0.533**
- Mean test score: **0.174**
- Median test score: **0.205**

Top five by test score:

| Rank | Team | Validation | Hidden CPSC | Hidden G12EC | Hidden Undisclosed | Test |
|---:|---|---:|---:|---:|---:|---:|
| 1 | prna | 0.587 | 0.761 | 0.558 | 0.492 | **0.533** |
| 2 | Between_a_ROC_and_a_heart_place | 0.672 | 0.845 | 0.639 | 0.412 | 0.520 |
| 3 | HeartBeats | 0.682 | 0.852 | 0.649 | 0.396 | 0.514 |
| 4 | Triage | 0.640 | 0.833 | 0.609 | 0.370 | 0.485 |
| 5 | Sharif AI Team | 0.609 | 0.793 | 0.577 | 0.314 | 0.437 |

The per-database table shows substantial domain shift: teams that score well on
hidden CPSC/G12EC can score much lower on the hidden undisclosed database.

## 7. Practical issues confirmed by inspection

### 7.1 `#Dx` vs `# Dx` — the scorer does not match the released headers

The released Challenge 2020 `.hea` files use a space after `#`:

```text
# Age: 81
# Sex: Female
# Dx: 164865005
# Rx: Unknown
# Hx: Unknown
```

The scorer's `load_labels` checks `l.startswith('#Dx')` (no space). I tested both
forms against the reference implementation:

```text
#Dx: 426783006   -> 1 positive label loaded
# Dx: 426783006  -> IndexError: list index out of range
```

So running the scorer directly on the released training headers fails. To use
it, either:

- normalise the label lines (`# Dx:` → `#Dx:`, `# Age:` → `#Age:`), or
- patch `load_labels` to accept optional whitespace after `#`.

The project page's example header also uses `#Dx:` without a space, so the page
example and the release are inconsistent.

### 7.2 NumPy `np.bool`

The scorer uses `np.bool`. On NumPy 2.4.6 this exists as an alias for
`np.bool_`, so it runs. On NumPy 1.24–1.26, `np.bool` was removed and the
scorer raises `AttributeError`. Pin NumPy or replace `np.bool` with `bool`.

### 7.3 Relative `weights.csv` path

`weights_file = 'weights.csv'` is relative to the current working directory.
Run the scorer from the repository root or patch the path.

### 7.4 Strict output format

The output loader requires exactly three non-comment lines with equal column
counts. A missing or malformed output file causes all-negative outputs for that
recording, which can silently depress the score. Validate outputs before
scoring.

### 7.5 Equivalent classes in the output header

The output header may include both members of an equivalent pair. They are
merged, so the effective class count is 24, not 27. Do not assume the output
header must contain only the 24 representatives.

## 8. How to run locally

```bash
cd third_party/evaluation-2020

# 1. Ensure labels use #Dx (no space) or patch load_labels.
# 2. Ensure labels/ and outputs/ have matching .hea / .csv stems.
python evaluate_12ECG_score.py /path/to/labels /path/to/outputs \
  scores.csv class_scores.csv
```

The script prints the metrics and writes the optional CSVs.

## 9. Implications for this project

- The official metric is **not** plain accuracy. It is a weighted, normalised
  confusion score with partial credit for clinically similar errors.
- The effective scored label set is **24 classes** after merging equivalents;
  84 additional diagnoses are unscored and ignored.
- Any local evaluation of Challenge 2020 data must reproduce this metric
  faithfully, including the normal-class baseline and the equivalent-class
  merge.
- The released training headers and the reference scorer disagree on label-line
  spacing; an adapter/normalisation step is mandatory.
- The hidden test set is unavailable. Local evaluation must use held-out
  training data, and the resulting scores are not directly comparable to the
  official hidden-test leaderboard.
- The `ptb` and `ptb-xl` subsets overlap with databases already used in this
  project. They must be deduplicated before any pooled analysis.
