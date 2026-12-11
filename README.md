# ECG Machine Learning — multi-source 12-lead ECG research

Reproducible research on 12-lead ECG signals: dataset auditing, exact-signal
deduplication, label-provenance and conflict triage, frozen training cohorts,
lead geometry and PCA/SVD reconstruction, and supervised ECG classification.

The repository currently contains:

- a frozen, auditable multi-source training cohort;
- a completed conventional Conv1D baseline (**Experiment A**);
- a completed factorised spatiotemporal Transformer baseline (**Experiment B**);
- external dataset audits for IKEM, ISP ECG delineation and MIMIC-IV-ECG;
- an ECG viewer for manual signal inspection.

Raw datasets are never modified or redistributed.

## Current status

| Item | State |
|---|---|
| Frozen training cohort | **80,691 records** |
| Train / validation / test | **56,584 / 12,050 / 12,057** |
| Experiment A — Conv1D baseline | **Completed** |
| Experiment B — factorised Transformer | **Completed, early stopped at epoch 18** |
| IKEM 1.0.0 | **Downloaded, checksums verified, audited** |
| ISP ECG delineation | **Current 14679837 downloaded and audited; superseded 11472366 retained for comparison** |
| MIMIC-IV-ECG matched subset 1.0 | **Local 800,035-record subset audited** |
| Raw datasets | Immutable; kept under `datasets/` and excluded from Git |
| Test-set policy | Evaluated once after model selection; no test tuning |

## Collaboration

This project is open to feedback, methodological insights and collaboration.
Please open an issue or pull request with concrete suggestions, corrections, or
dataset/annotation expertise. Contributions on label provenance, calibration,
external validation and clinical review are especially welcome.

## Training cohort

The cohort is frozen in:

```text
results/tables/experiment_a/cohort_manifest.parquet
results/tables/experiment_a/cohort_manifest.csv
results/tables/experiment_a/cohort_manifest.sha256
results/tables/experiment_a/exclusion_manifest.csv
results/tables/experiment_a/cohort_summary.json
```

Manifest SHA-256:

```text
5273cf010d7f6ce928c7bf141c4bfc21ad8c2e46ef270cd607fd0b3fd3585585
```

### Included sources

| Source | Records |
|---|---:|
| Chapman-Shaoxing/Ningbo 1.0.0 | 43,913 |
| PTB-XL 1.0.3 (official) | 21,539 |
| Georgia / G12EC (Challenge 2020) | 9,359 |
| CPSC 2018 (Challenge 2020) | 4,787 |
| CPSC-Extra (Challenge 2020) | 964 |
| PTB Diagnostic 1.0.0 (official) | 97 |
| INCART 1.0.0 (official) | 32 |

### Exclusions

| Reason | Records |
|---|---:|
| No label in the 27-class target ontology | 6,035 |
| Unresolved duplicate-label conflict | 357 |
| Implausible amplitude | 153 |
| Non-finite signal | 104 |
| Chapman duplicate group with annotation discrepancy | 86 |
| Redundant exact duplicate | 34 |
| Not in Challenge projection / official release | 36 |
| Malformed header | 1 |
| Load error | 1 |
| **Total excluded** | **6,807** |

No conflicting labels are unioned automatically. CRBBB/RBBB,
PAC/SVPB and PVC/VPB remain separate in the 27-class training space; the
official scorer merges equivalent classes only at evaluation time.

### Split policy

```text
split = sha256(seed | source | split_group_id) mod 100
```

- Train: 0–69
- Validation: 70–84
- Test: 85–99

Patient-level grouping is used where patient IDs exist (PTB, PTB-XL, INCART).
CPSC 2018, CPSC-Extra, Georgia and Chapman have no public patient identifier, so
patient-level leakage cannot be ruled out for those sources.  Exact duplicate
model inputs were removed globally; 34 identical signal groups were collapsed
and no duplicate conflict groups remained in the final cohort.

## Experiment A — conventional Conv1D baseline

Input `(12, 5000)` → Conv1D 12→32 → 64 → 128 → flatten → Linear 160000→27.
No grouped convolution, residual blocks, attention, dropout or augmentation.

**4,378,683 parameters.**

| Metric | Held-out test |
|---|---:|
| Micro F1 | 0.5038 |
| Macro F1 | 0.2365 |
| Official macro AUROC | 0.8380 |
| Official macro AUPRC | 0.3503 |
| Official Challenge score | 0.0998 |
| Macro Brier | 0.0347 |
| Macro ECE | 0.0109 |

Training: Adam, `lr=1e-3`, batch 8, 30 epochs, 50.15 min, 146 MB peak CUDA.
Validation macro AUROC peaked at epoch 2 (0.8417); the model overfit strongly.
The best checkpoint was used for the single held-out test evaluation.

Artifacts:

- `results/reports/experiment_a_baseline.md`
- `results/reports/experiment_a_cohort.md`
- `results/reports/experiment_a_model_architecture.md`
- `results/tables/experiment_a/`
- `results/figures/experiment_a/`

## Experiment B — factorised spatiotemporal Transformer

Input `(B, 12, 5000)` → patch length 100 → shared patch projection 100→256 →
learned temporal and lead embeddings → 2 temporal pre-LN blocks (8 heads,
head dim 32, FFN 256→1024→256, shared across leads) → 2 separate inter-lead
pre-LN blocks (shared across temporal patches) → global average pooling →
`256→512→27` head.

**3,346,203 parameters.**

Training: AdamW, `lr=1e-4`, weight decay `1e-4`, batch 32, maximum 50 epochs,
gradient clipping 1.0, CUDA mixed precision, fixed seed, ReduceLROnPlateau in
max mode.  Early stopping monitors the official Challenge validation score,
with exactly five consecutive non-improving epochs and best-checkpoint restore.

| Item | Result |
|---|---:|
| Epochs completed | 18 |
| Best epoch | 13 |
| Stopping epoch | 18 |
| Best validation Challenge | 0.5105 |
| Test micro F1 | 0.7026 |
| Test macro F1 | 0.4342 |
| Test official macro AUROC | 0.9355 |
| Test official macro AUPRC | 0.5342 |
| Test Challenge score | 0.5033 |
| Macro Brier | 0.0244 |
| Macro ECE | 0.0096 |
| Wall-clock training + evaluation | 122.54 min |
| Peak CUDA memory | 1,068.5 MB |

Experiment B materially outperformed Experiment A, but it is not a controlled
ablation: architecture, optimizer, batch size, mixed precision, scheduler and
early stopping all differ.  Rare classes still have compressed probabilities at
the fixed 0.5 threshold, despite improved ranking (for example SVPB AUROC 0.928,
Brady 0.941, LPR 0.957).

Artifacts:

- `results/reports/experiment_b_transformer.md`
- `results/tables/experiment_b/`
- `results/figures/experiment_b/`
- `ecg_ml/transformer.py`
- `experiments/24_experiment_b_transformer.py`
- `experiments/25_experiment_b_smoke.py`
- `tests/test_experiment_b_model.py`

## External ECG datasets

| Dataset | Records | Format | License | Audit |
|---|---:|---|---|---|
| IKEM 1.0.0 | 98,130 ECGs / 30,290 patients | HDF5, 4096×8 int16, 8 reduced leads | CC BY-NC-ND 4.0 | `results/reports/external_ecg_datasets_audit.md` |
| ISP ECG delineation | 475 current / 499 superseded | WFDB, 12 leads, 1000 Hz, 9998–9999 samples | CC BY-ND 4.0 | same |
| MIMIC-IV-ECG matched subset | 800,035 | WFDB, 12 leads, 500 Hz, 5000 samples | ODbL 1.0 | same |

### IKEM

- **98,130** ECGs from **30,290** patients.
- `exams_part_1.hdf5`, `exams_part_2.hdf5`, `exams_part_3.hdf5` plus `exams.csv`.
- Four HDF5 columns: `exam_id`, `hashes` (SHA-1), `real_lengths`,
  `tracings (N, 4096, 8)` int16 at **4.88 µV/LSB**.
- `exams.csv` has 9 columns, but **no diagnostic labels**; only demographics
  and ventricular/atrial rates.  Missing values are `-1`.
- Stored length is 4096 samples (8.192 s at 500 Hz), though the release
  description says 10 s; `real_lengths` is 4096 for 98,082 records and 2500 for
  48 records.
- All five MD5 checksums match the Zenodo record.
- Missing/sentinel (`-1`): age 8,816; sex 376; weight 87,916; height 87,674;
  ventricular rate 6; atrial rate 410.
- Signal-quality flags: one all-zero tracing, five positive-rail samples,
  ±32767 ADC extremes and 65.99M zero values.  The implied ±159.9 mV physical
  range is implausible for surface ECG and needs calibration/saturation review
  before modelling.

### ISP ECG delineation

- Current Zenodo record **14679837**: **475** records (403 train / 72 test).
- Superseded record **11472366**: **499** records.
- WFDB 12-lead records at **1000 Hz**, **9998–9999 samples**, format 80.
- Annotation CSVs contain `file_name`, `age`, `sex`, `target`; `target` is a
  list of `(class, start, end)` tuples with class `0=P`, `1=QRS`, `2=T`.
- Both ZIP MD5 checksums match the Zenodo records.
- Train/test record names collide: all 72 test names also occur in the train
  split.  Use `(split, file_name)` as the unique key.
- Four invalid intervals and 187 coarse ordering flags were found; the ordering
  check may flag mid-beat starts, so review before treating them as errors.
- CC BY-ND 4.0: do not redistribute adapted signals/annotations.

### MIMIC-IV-ECG

- Local matched subset: **800,035** WFDB records, **96 GB**.
- 12 leads, **500 Hz**, 5000 samples (10 s), format 16, gain 200/mV.
- `record_list.csv`, `machine_measurements.csv`, `waveform_note_links.csv`,
  `SHA256SUMS.txt`.
- `machine_measurements.csv` provides machine-generated reports and
  P/QRS/T measurements; these are **not** a multi-reader human consensus.
- Measurement columns contain extreme codes (`0`, `29999`, `32767`, `65535`,
  `-32768`) that are likely missing/sentinel values; the data dictionary does
  not document missing codes.
- ODbL 1.0; cite Gow et al. (2023), DOI `10.13026/4nqg-sb35`.
- The audit uses multiprocessing for file counting, checksum sampling and
  signal sampling; full 96 GB SHA-256 verification is not claimed.
- Public audit artifacts are aggregate. Row-level IKEM/ISP/MIMIC-derived
  tables are retained locally under
  `results/tables/external_ecg_datasets_audit/local_only/` and excluded from
  Git because of NoDerivatives and data-use terms.

## Dataset licenses and citations

See **`docs/dataset_licenses.md`** for the complete table.  Key points:

- Challenge 2020 / CPSC / Georgia / PTB-XL / Chapman: **CC BY 4.0**
- PTB Diagnostic / INCART / LUDB: **ODC-By 1.0**
- Brugada-HUCA: **CC BY-SA 4.0**
- IKEM: **CC BY-NC-ND 4.0** (included LICENSE; Zenodo API says `other-at`)
- ISP: **CC BY-ND 4.0**
- MIMIC-IV-ECG: **ODbL 1.0**

Raw data are excluded from Git.  No-derivatives and non-commercial datasets
must not be redistributed in modified form; check the source terms before
publishing derived datasets or models.

## Research lines

**1. Multilead structure and reconstruction.** The six frontal leads have rank
two under the Einthoven/Goldberger definitions; the full 12-lead matrix has
additional low-rank structure.  Reports: `results/reports/pca_*.md`,
`structural_rank_vs_pca_100_records.md`,
`full_cohort_pca_sampling_filter_comparison.md`, `incart_defects.md`.

**2. Challenge 2020 integrity.** Audit, exact-signal deduplication, canonical
inventory, conflict triage.  Reports: `results/reports/challenge_2020_audit.md`,
`challenge2020_dedup.md`, `challenge2020_conflict_reconciliation.md`,
`challenge2020_reconciliation_v1.md`.

**3. Frozen cohort and supervised baselines.** Experiment A Conv1D and
Experiment B factorised Transformer on the same 80,691-record cohort.

**4. External dataset audits.** IKEM, ISP delineation, MIMIC-IV-ECG.

## Data policy

- Raw recordings are never modified.
- Signal identity is exact raw-int16 SHA-256, not file name or file checksum.
- If a Challenge PTB-XL record matches a local PTB-XL 1.0.3 record exactly, the
  local record is canonical.
- Original IDs, source provenance and annotations are preserved.
- Conflicting labels are not automatically unioned or discarded.
- `split_group_id` is the unit that must remain on one side of a split.
- Datasets without patient IDs are split at record level and documented as such.

## Input convention

Every model input is a fixed `(12, 5000)` tensor at **500 Hz** for **10 s**.

- Lead order: `I, II, III, aVR, aVL, aVF, V1–V6`.
- Long recordings: 10 s centre crop at native rate, then resample.
- Short recordings: resample in full and symmetric zero-pad.
- Per-lead mean centering over the window.
- No per-lead standardisation and no filtering in the baselines.

## Repository layout

```text
ecg_ml/                     analysis and pipeline modules
experiments/                runnable experiment scripts (01–27)
results/tables/             audit, cohort, dedup, reconciliation and experiment tables
results/figures/            generated figures
results/reports/            generated reports
third_party/evaluation-2020 official Challenge scoring code
tools/ecg-workbench/        vendored ECG viewer
tools/run-ecg-workbench.sh  viewer launcher
tests/                      pytest suite
datasets/                   raw datasets (ignored by Git)
docs/dataset_licenses.md    licenses, access terms and citations
LICENSE                    MIT license for the original code
THIRD_PARTY_NOTICES.md     third-party code and dataset-derived artifact notices
DISCLAIMER.md              research-only / not-a-medical-device statement
DATA_AVAILABILITY.md       raw-data access, derived-artifact scope and ethics
LICENSES/README.md         dataset/third-party license references
requirements-cnn.txt       pinned deep-learning dependencies
```

Key modules:

- `ecg_ml/leads.py` — limb-lead geometry and rank diagnostics.
- `ecg_ml/linear_algebra.py`, `ecg_ml/pca.py` — covariance/PCA/SVD analyses.
- `ecg_ml/calibration.py` — ADC quantisation and WFDB calibration helpers.
- `ecg_ml/io.py` — PTB-XL/MIT-BIH loading and metadata.
- `ecg_ml/challenge2020.py` — Challenge inventory, hashing, canonical mapping,
  fixed-length preprocessing and labels.
- `ecg_ml/reconciliation.py` — canonical 25-class mapping and 25→24 evaluator
  adapter.
- `ecg_ml/models.py` — `BaselineCNN1D`.
- `ecg_ml/transformer.py` — factorised spatiotemporal Transformer.
- `ecg_ml/evaluation.py` — official Challenge adapter, per-class metrics and
  calibration helpers.

## Setup

The project uses the Conda environment `medresearch` (Python 3.11, PyTorch,
NumPy, SciPy, WFDB, Matplotlib, scikit-learn, Polars, h5py, tqdm).

```bash
conda activate medresearch
python -m pip install -e .
# optional pinned deep-learning specification:
python -m pip install -r requirements-cnn.txt
```

Place raw datasets under `datasets/`; they are excluded from Git.
`ECG_DATASETS_DIR` and `PTBXL_DATABASE` can override default dataset paths.

## Reproduce

```bash
# Challenge audit, deduplication, reconciliation
python experiments/09_audit_challenge_2020.py
python experiments/11_dedup_challenge2020.py
python experiments/15_reconciliation_v1.py

# Frozen Experiment A cohort and cache
python experiments/20_build_experiment_a_cohort.py

# Experiment A — Conv1D baseline
python experiments/21_experiment_a_baseline.py

# Experiment A verification
python experiments/23_verify_experiment_a.py

# Experiment B — factorised Transformer
python experiments/25_experiment_b_smoke.py
python experiments/24_experiment_b_transformer.py

# External dataset audits (IKEM, ISP, MIMIC-IV-ECG)
python experiments/27_audit_external_ecg_datasets.py

# ECG viewer
tools/run-ecg-workbench.sh

# Tests
python -m pytest -q
```

## Outputs

| Path | Contents |
|---|---|
| `results/tables/challenge_2020_audit/` | Challenge source inventory, checksums, signal validation |
| `results/tables/challenge2020_dedup/` | canonical inventory, mapping, duplicate groups, conflicts |
| `results/tables/challenge2020_reconciliation_v1/` | label map, PTB-XL resolution, review workbooks |
| `results/tables/experiment_a/` | frozen cohort, Experiment A history, checkpoints, predictions, metrics |
| `results/tables/experiment_b/` | Experiment B history, checkpoints, predictions, metrics |
| `results/tables/external_ecg_datasets_audit/` | IKEM/ISP/MIMIC integrity, structure, metadata and quality tables |
| `results/figures/experiment_a/`, `experiment_b/` | learning curves, per-class F1, calibration |
| `results/reports/` | cohort, experiment, audit and reconciliation reports |

Large raw data, the float16 cache and model checkpoints remain local.

## ECG viewer

```bash
tools/run-ecg-workbench.sh
# http://127.0.0.1:5001
```

The viewer includes a Challenge 2020 adapter for nested `g*` directories,
MATLAB-v4 `.mat`/`.hea` records, NaN-safe JSON and SNOMED label mapping.
See `docs/references/ecg-workbench-integration.md`.

## Scoring

The official Challenge 2020 scorer is kept intact under
`third_party/evaluation-2020/`.  `ecg_ml/evaluation.py` adapts the 27-class
training output to the official 24-class scored space using the verified
equivalent-class merge (CRBBB/RBBB, PAC/SVPB, PVC/VPB) and computes the
weighted, normalised Challenge metric.

## Research boundaries and limitations

- The cohort excludes unresolved conflicts and records without a scored label;
  6,807 records are preserved in the exclusion manifest.
- The 27-class target is the Challenge scored ontology; unscored source labels
  are preserved in provenance but are not training targets.
- CPSC, CPSC-Extra, Georgia and Chapman lack public patient IDs; patient-level
  leakage cannot be ruled out for those sources.
- Experiment A overfits; Experiment B early-stops but still has weak thresholded
  performance on several rare classes.
- Source labels are reference annotations, not a multi-reader consensus.
- The 10 s centre crop and resampling change long and high-rate signals.
- External dataset audits are structural and metadata-focused; they are not
  clinical validation or label adjudication.

## License and data use

- **Original code:** MIT, see `LICENSE`.
- **Third-party code:** see `THIRD_PARTY_NOTICES.md`; the Challenge scorer is
  BSD-2-Clause and the ECG Workbench is MIT.
- **Dataset-derived artifacts:** remain under the source dataset licenses; the
  MIT code license does not relicense them.  See `docs/dataset_licenses.md`.
- **Restricted row-level audits:** IKEM/ISP/MIMIC row-level derived tables are
  local-only and excluded from Git; see `DATA_AVAILABILITY.md`.
- **Clinical use:** research/education only, not a medical device; see
  `DISCLAIMER.md`.

## Citations

Key citations are listed in `docs/dataset_licenses.md`.  Core references:

- Wagner P, Strodthoff N, Bousseljot R-D, et al. *PTB-XL, a large publicly
  available electrocardiography dataset.* Scientific Data, 2020.
  <https://doi.org/10.1038/s41597-020-0495-6>
- Perez Alday EA, Gu A, Shah AJ, et al. *Classification of 12-lead ECGs: the
  PhysioNet/Computing in Cardiology Challenge 2020.* Physiological Measurement,
  2021. <https://doi.org/10.1088/1361-6579/abc960>
- Seják M, Sido J, Žahour D. *IKEM dataset v1.0.0.* Zenodo, 2023.
  <https://doi.org/10.5281/zenodo.8393007>
- Avetisyan A, Khachaturov N, Asatryan A, et al. *ISP ECG delineation dataset.*
  Zenodo, 2025. <https://doi.org/10.5281/zenodo.14679837>
- Gow B, Pollard T, Nathanson LA, et al. *MIMIC-IV-ECG: Diagnostic
  Electrocardiogram Matched Subset.* PhysioNet, 2023.
  <https://doi.org/10.13026/4nqg-sb35>

Datasets retain their original licenses. This repository does not redistribute
raw ECG recordings or restricted row-level IKEM/ISP/MIMIC-derived artifacts.
