# Project Memory

> Generated from SQLite. Do not edit by hand: update the database through
> the Recording Agent or its CLI, then rebuild the projection.

- Generated at: 2026-12-09T03:17:33.397Z
- Database: `database/research.db`
- Schema version: 1
- Counts: {"artifacts": 113, "decisions": 5, "events": 244, "experiments": 3, "memory_entries": 22, "observations": 9}

## Project Objectives

### Primary project objective

- Memory: `objective.primary` v1 (id 1)
- Knowledge type: `DEFINITION`
- Confidence: 1.0
- Provenance: `{"imported":true,"note":"Imported from an exploratory notebook on 2026-12-09. Not researcher-confirmed and not promoted to a finding.","seed_id":"initial-import-2026-12-09","source":"initialize.md"}`

Develop independent proficiency in the mathematical, statistical and computational foundations of machine learning through progressively more sophisticated experiments using standard ECG datasets. Initial scope: MIT-BIH, classical signal processing, statistical feature extraction, classical supervised ML and independent algorithm implementations. Long-term scope: PTB-XL, neural networks, ECG foundation models, transfer learning and clinical robustness.

## Research Hypotheses

_No active entries._

## Accepted Mathematical Foundations

### Limb leads have rank two under the standard definitions

- Memory: `mathematical_foundation.limb_rank` v1 (id 3)
- Knowledge type: `DEFINITION`
- Confidence: 1.0
- Provenance: `{"imported":true,"note":"Imported from an exploratory notebook on 2026-12-09. Not researcher-confirmed and not promoted to a finding.","seed_id":"initial-import-2026-12-09","source":["notebooks/archive/synthetic_limbs.ipynb","notebooks/archive/ptb_pca_study.ipynb"]}`

For ideal limb leads, III = II - I, aVR = -(I + II)/2, aVL = I - II/2 and aVF = II - I/2. Therefore the six frontal leads lie in a two-dimensional subspace. Empirical residuals are expected to be limited by quantisation and measurement error.

### Covariance PCA and SVD reconstruction identities

- Memory: `mathematical_foundation.pca_svd` v1 (id 4)
- Knowledge type: `DEFINITION`
- Confidence: 1.0
- Provenance: `{"imported":true,"note":"Imported from an exploratory notebook on 2026-12-09. Not researcher-confirmed and not promoted to a finding.","seed_id":"initial-import-2026-12-09","source":["notebooks/archive/svd.ipynb","notebooks/archive/basics_pca.ipynb"]}`

For a centred matrix X with n samples, the sample covariance is C = X^T X / (n - 1). Eigenvalues of C equal squared singular values divided by (n - 1). The best rank-k approximation in the Frobenius norm is the truncated SVD, with error sqrt(sum_{j>k} s_j^2). Covariance and correlation PCA differ by whether variables are standardised before decomposition.

## Current Scientific Understanding

### Paced ECG 21522 was the worst exploratory reconstruction case

- Memory: `observation.ptbxl_paced_record_21522` v1 (id 7)
- Knowledge type: `OBSERVATION`
- Confidence: 0.4
- Provenance: `{"imported":true,"note":"Imported from an exploratory notebook on 2026-12-09. Not researcher-confirmed and not promoted to a finding.","observation_id":5,"seed_id":"initial-import-2026-12-09"}`

PTB-XL ECG 21522 (patient 9941, SCP code PACE=100) had the largest patient-level k=8 reconstruction error in the exploratory validation run (about 40.7 uV mean RMSE). A single paced record does not establish a paced-versus-non-paced effect.

### Exploratory PTB-XL 100 Hz population PCA reconstruction

- Memory: `observation.ptbxl_population_pca_100hz` v1 (id 6)
- Knowledge type: `OBSERVATION`
- Confidence: 0.5
- Provenance: `{"imported":true,"note":"Imported from an exploratory notebook on 2026-12-09. Not researcher-confirmed and not promoted to a finding.","observation_id":4,"seed_id":"initial-import-2026-12-09"}`

In the exploratory notebook, covariance PCA fitted on folds 1-8 and evaluated on fold 9 gave k=8 pooled reconstruction RMSE of about 0.947 uV (covariance) and 0.952 uV (correlation). The covariance spectrum has eight components above a clear gap and a tail around 1e-6. These are provisional observations: the protocol was exploratory and has not been formally approved.

### Single-record PTB-XL PCA spectrum

- Memory: `observation.ptbxl_single_record_pca` v1 (id 5)
- Knowledge type: `OBSERVATION`
- Confidence: 0.5
- Provenance: `{"imported":true,"note":"Imported from an exploratory notebook on 2026-12-09. Not researcher-confirmed and not promoted to a finding.","observation_id":3,"seed_id":"initial-import-2026-12-09"}`

For PTB-XL record 1 at 100 Hz, the first two covariance PCs explain about 89.3% of variance and the first three about 95.5%. The remaining spectrum has a very small tail. This is one record, not a population result.

## Experimental Methodology

### PTB-XL exploratory fold convention

- Memory: `methodology.ptbxl_folds` v1 (id 2)
- Knowledge type: `METHOD`
- Confidence: 0.8
- Provenance: `{"imported":true,"note":"Imported from an exploratory notebook on 2026-12-09. Not researcher-confirmed and not promoted to a finding.","seed_id":"initial-import-2026-12-09","source":"notebooks/archive/ptb_full_pca.ipynb"}`

The exploratory notebooks use stratified folds 1-8 for training, fold 9 for validation and fold 10 as a held-out test set, at 100 Hz unless stated otherwise. This is a notebook convention, not an approved experiment protocol.

## Confirmed Findings

_No active entries._

## Rejected Hypotheses

_No active entries._

## Important Decisions

### Recording architecture

- Memory: `decision.recording_architecture` v1 (id 20)
- Knowledge type: `DECISION`
- Confidence: 1.0
- Provenance: `{"imported":true,"note":"Imported from an exploratory notebook on 2026-12-09. Not researcher-confirmed and not promoted to a finding.","seed_id":"initial-import-2026-12-09","source":"user task specification"}`

SQLite is the historical source of truth; memory is its curated knowledge representation; the Recording Agent maintains the relationship between them. Historical records are superseded, not overwritten.

### Recorded Decision Index

| ID | Title | Category | Status | Supersedes |
|---:|---|---|---|---:|
| 1 | Adopt SQLite as historical source of truth | ARCHITECTURE | ACTIVE |  |
| 2 | Use Polars rather than pandas for new analysis code | SOFTWARE | ACTIVE |  |
| 3 | Use the medresearch Conda environment | INFRASTRUCTURE | ACTIVE |  |
| 4 | Do not implement new ECG experiments during infrastructure work | EXPERIMENTAL | ACTIVE |  |
| 5 | Treat imported notebook outputs as provisional observations | SCIENTIFIC | ACTIVE |  |

## Known Limitations

### Archived notebooks are not the canonical implementation

- Memory: `limitation.archived_notebooks` v1 (id 10)
- Knowledge type: `LIMITATION`
- Confidence: 1.0
- Provenance: `{"imported":true,"note":"Imported from an exploratory notebook on 2026-12-09. Not researcher-confirmed and not promoted to a finding.","seed_id":"initial-import-2026-12-09","source":"notebooks/README.md"}`

The notebooks were moved to notebooks/archive without editing. Some use cwd-relative paths, ptb_full_pca imports a missing lib.ptblx_plot and calls an undefined load_, and two notebooks are empty. Use ecg_ml/ and experiments/ for runnable code.

### Historical corr_covar_pca reconstruction output is invalid

- Memory: `limitation.corr_covar_notebook` v1 (id 8)
- Knowledge type: `LIMITATION`
- Confidence: 1.0
- Provenance: `{"imported":true,"note":"Imported from an exploratory notebook on 2026-12-09. Not researcher-confirmed and not promoted to a finding.","observation_id":6,"seed_id":"initial-import-2026-12-09"}`

The final RMSE printed by corr_covar_pca.ipynb must not be cited as an ECG result. Later cells replace the ECG variables with a synthetic example before reconstruction and RMSE computation.

### Imported notebook outputs are provisional

- Memory: `limitation.imported_observations` v1 (id 11)
- Knowledge type: `LIMITATION`
- Confidence: 1.0
- Provenance: `{"imported":true,"note":"Imported from an exploratory notebook on 2026-12-09. Not researcher-confirmed and not promoted to a finding.","seed_id":"initial-import-2026-12-09","source":"import policy"}`

All scientific observations imported on 2026-12-09 come from exploratory notebooks. They have not been reproduced under an approved protocol or interpreted by the researcher, and must not be treated as established findings.

### Effective rank depends on an explicit tolerance

- Memory: `limitation.numerical_rank` v1 (id 9)
- Knowledge type: `LIMITATION`
- Confidence: 1.0
- Provenance: `{"imported":true,"note":"Imported from an exploratory notebook on 2026-12-09. Not researcher-confirmed and not promoted to a finding.","seed_id":"initial-import-2026-12-09","source":["notebooks/archive/ptb_pca_study.ipynb","notebooks/archive/ptb_full_pca.ipynb"]}`

The PTB-XL covariance eigenvalue tail is non-zero at the 1e-6 scale. np.linalg.matrix_rank with its default tolerance reports rank 12, while an effective-rank analysis may retain 8 components. Any rank claim must state the tolerance or variance threshold.

## Open Questions

### Does 500 Hz materially change the PCA reconstruction conclusions?

- Memory: `open_question.hz_100_vs_500` v1 (id 12)
- Knowledge type: `OPEN_QUESTION`
- Provenance: `{"imported":true,"note":"Imported from an exploratory notebook on 2026-12-09. Not researcher-confirmed and not promoted to a finding.","seed_id":"initial-import-2026-12-09","source":"project scope"}`

The existing population analysis is 100 Hz. A formal comparison must use the same cohort, folds, basis-fitting procedure, reconstruction metric and tolerance at both sampling rates. No such comparison has been run.

### Do paced recordings have systematically different reconstruction error?

- Memory: `open_question.paced_vs_nonpaced` v1 (id 13)
- Knowledge type: `OPEN_QUESTION`
- Provenance: `{"imported":true,"note":"Imported from an exploratory notebook on 2026-12-09. Not researcher-confirmed and not promoted to a finding.","seed_id":"initial-import-2026-12-09","source":"notebooks/archive/ptb_full_pca.ipynb"}`

One paced record (21522) was the worst exploratory reconstruction case. A formal paced-versus-non-paced analysis must define the cohort from SCP codes, match or adjust for confounders, and report uncertainty. No such analysis has been run.

### Which numerical-rank definition is scientifically appropriate?

- Memory: `open_question.rank_tolerance` v1 (id 14)
- Knowledge type: `OPEN_QUESTION`
- Provenance: `{"imported":true,"note":"Imported from an exploratory notebook on 2026-12-09. Not researcher-confirmed and not promoted to a finding.","seed_id":"initial-import-2026-12-09","source":"repository inspection"}`

The project needs a pre-specified tolerance or variance threshold for structural-rank claims, including whether quantisation noise should be modelled explicitly.

## Current Project Status

### Infrastructure initialised; experiments remain exploratory

- Memory: `project_status.initial` v1 (id 15)
- Knowledge type: `OBSERVATION`
- Confidence: 1.0
- Provenance: `{"imported":true,"note":"Imported from an exploratory notebook on 2026-12-09. Not researcher-confirmed and not promoted to a finding.","seed_id":"initial-import-2026-12-09","source":"bootstrap"}`

The SQLite research database, Recording Agent and persistent memory were initialised on 2026-12-09. Existing notebooks were archived and their reusable code was extracted into ecg_ml/. No formal experiment has been designed or approved, and no finding has been established.

## Next Planned Experiments

### Define a formal protocol before the next ECG experiment

- Memory: `next_experiment.define_protocol` v1 (id 16)
- Knowledge type: `ASSUMPTION`
- Provenance: `{"imported":true,"note":"Imported from an exploratory notebook on 2026-12-09. Not researcher-confirmed and not promoted to a finding.","seed_id":"initial-import-2026-12-09","source":"bootstrap"}`

The next scientific step requires a researcher-defined protocol with objective, hypothesis, cohort, folds, sampling rates, metrics, tolerances and stopping rules. This planning note is not an approved experiment.

## Datasets

### MIT-BIH Arrhythmia Database 1.0.0

- Memory: `dataset.mitbih` v1 (id 18)
- Knowledge type: `OBSERVATION`
- Confidence: 1.0
- Provenance: `{"dataset_id":2,"imported":true,"note":"Imported from an exploratory notebook on 2026-12-09. Not researcher-confirmed and not promoted to a finding.","seed_id":"initial-import-2026-12-09","source":"datasets/mit-bih-arrhythmia-database-1.0.0"}`

MIT-BIH Arrhythmia Database 1.0.0 is present under datasets/ at 360 Hz with two leads (MLII and V5) and WFDB annotations. The dataset directory is excluded from Git.

### PTB-XL 1.0.3

- Memory: `dataset.ptbxl` v1 (id 17)
- Knowledge type: `OBSERVATION`
- Confidence: 1.0
- Provenance: `{"dataset_id":1,"imported":true,"note":"Imported from an exploratory notebook on 2026-12-09. Not researcher-confirmed and not promoted to a finding.","seed_id":"initial-import-2026-12-09","source":"datasets/ptb-xl-a-large-publicly-available-electrocardiography-dataset-1.0.3"}`

PTB-XL 1.0.3 is present under datasets/ with 21,799 records, 100 Hz and 500 Hz WFDB signals, metadata CSV and bundled SHA256SUMS. The dataset directory is excluded from Git.

### Registered Datasets

| ID | Name | Version | Path |
|---:|---|---|---|
| 1 | PTB-XL | 1.0.3 | `datasets/ptb-xl-a-large-publicly-available-electrocardiography-dataset-1.0.3` |
| 2 | MIT-BIH Arrhythmia Database | 1.0.0 | `datasets/mit-bih-arrhythmia-database-1.0.0` |

## Important Artifact References

### Archived notebooks and plots

- Memory: `artifact_reference.notebooks` v1 (id 19)
- Knowledge type: `OBSERVATION`
- Confidence: 1.0
- Provenance: `{"artifact_ids":{"adc-qunatizer.ipynb":1,"basics_pca.ipynb":2,"corr_cov_recon_diff.png":12,"corr_covar_pca.ipynb":3,"mit-bih.ipynb":4,"naive_downsampling.png":13,"pca_recon_residuals.png":14,"per-lead_PCA_recon_err.png":15,"ptb_full_pca.ipynb":5,"ptb_pca_n+.ipynb":6,"ptb_pca_n200.ipynb":7,"ptb_pca_study.ipynb":8,"record_100.png":16,"record_100_100hz.png":17,"signal-study.ipynb":9,"svd.ipynb":10,"synthetic_limbs.ipynb":11,"truncated_recon.png":18},"imported":true,"note":"Imported from an exploratory notebook on 2026-12-09. Not researcher-confirmed and not promoted to a finding.","seed_id":"initial-import-2026-12-09"}`

The 11 original notebooks and 7 plots are registered as hashed artifacts. The notebooks are historical records; see notebooks/README.md for defects and canonical module mappings.

### Registered Artifacts

| ID | Name | Type | Status | Path |
|---:|---|---|---|---|
| 113 | Research database JSON export | OTHER | ACTIVE | `results/tables/research_export.json` |
| 112 | Full-cohort PCA sampling/filter report | REPORT | ACTIVE | `results/reports/full_cohort_pca_sampling_filter_comparison.md` |
| 111 | structural_vs_pca8 | PLOT | ACTIVE | `results/figures/full_cohort_pca_sampling_filter/structural_vs_pca8.png` |
| 110 | split_performance | PLOT | ACTIVE | `results/figures/full_cohort_pca_sampling_filter/split_performance.png` |
| 109 | sampling_rate_paired_rmse | PLOT | ACTIVE | `results/figures/full_cohort_pca_sampling_filter/sampling_rate_paired_rmse.png` |
| 108 | rmse_vs_components | PLOT | ACTIVE | `results/figures/full_cohort_pca_sampling_filter/rmse_vs_components.png` |
| 107 | patient_level_rmse | PLOT | ACTIVE | `results/figures/full_cohort_pca_sampling_filter/patient_level_rmse.png` |
| 106 | filtering_paired_rmse | PLOT | ACTIVE | `results/figures/full_cohort_pca_sampling_filter/filtering_paired_rmse.png` |
| 105 | filter_alteration_full_cohort | PLOT | ACTIVE | `results/figures/full_cohort_pca_sampling_filter/filter_alteration_full_cohort.png` |
| 104 | explained_variance | PLOT | ACTIVE | `results/figures/full_cohort_pca_sampling_filter/explained_variance.png` |
| 103 | filter_paired_rate | OTHER | ACTIVE | `results/tables/full_cohort_pca_sampling_filter/filter_paired_rate.parquet` |
| 102 | filter_metrics | OTHER | ACTIVE | `results/tables/full_cohort_pca_sampling_filter/filter_metrics.parquet` |
| 101 | paired_filter_records | OTHER | ACTIVE | `results/tables/full_cohort_pca_sampling_filter/paired_filter_records.parquet` |
| 100 | paired_rate_records | OTHER | ACTIVE | `results/tables/full_cohort_pca_sampling_filter/paired_rate_records.parquet` |
| 99 | patient_metrics | OTHER | ACTIVE | `results/tables/full_cohort_pca_sampling_filter/patient_metrics.parquet` |
| 98 | spectrum | OTHER | ACTIVE | `results/tables/full_cohort_pca_sampling_filter/spectrum.parquet` |
| 97 | structural_metrics | OTHER | ACTIVE | `results/tables/full_cohort_pca_sampling_filter/structural_metrics.parquet` |
| 96 | record_metrics | OTHER | ACTIVE | `results/tables/full_cohort_pca_sampling_filter/record_metrics.parquet` |
| 95 | Full-cohort filter paired-rate summary | CSV | ACTIVE | `results/tables/full_cohort_pca_sampling_filter/filter_paired_rate_summary.csv` |
| 94 | Full-cohort filter per-lead summary | CSV | ACTIVE | `results/tables/full_cohort_pca_sampling_filter/filter_per_lead_summary.csv` |
| 93 | Full-cohort filter alteration summary | CSV | ACTIVE | `results/tables/full_cohort_pca_sampling_filter/filter_summary.csv` |
| 92 | Full-cohort filter configuration | CONFIG | ACTIVE | `results/tables/full_cohort_pca_sampling_filter/filter_configuration.json` |
| 91 | Full-cohort spectrum summary | CSV | ACTIVE | `results/tables/full_cohort_pca_sampling_filter/spectrum_summary.csv` |
| 90 | Full-cohort limb identity summary | CSV | ACTIVE | `results/tables/full_cohort_pca_sampling_filter/limb_identity_summary.csv` |
| 89 | Full-cohort structural summary | CSV | ACTIVE | `results/tables/full_cohort_pca_sampling_filter/structural_summary.csv` |
| 88 | Full-cohort filtering paired summary | CSV | ACTIVE | `results/tables/full_cohort_pca_sampling_filter/paired_filter_summary.csv` |
| 87 | Full-cohort sampling-rate paired summary | CSV | ACTIVE | `results/tables/full_cohort_pca_sampling_filter/paired_rate_summary.csv` |
| 86 | Full-cohort split summary | CSV | ACTIVE | `results/tables/full_cohort_pca_sampling_filter/split_summary.csv` |
| 85 | Full-cohort per-lead summary | CSV | ACTIVE | `results/tables/full_cohort_pca_sampling_filter/per_lead_summary.csv` |
| 84 | Full-cohort distribution summary | CSV | ACTIVE | `results/tables/full_cohort_pca_sampling_filter/distribution_summary.csv` |

## Implementation Conventions

### Run in the medresearch Conda environment

- Memory: `convention.conda_medresearch` v1 (id 22)
- Knowledge type: `METHOD`
- Confidence: 1.0
- Provenance: `{"imported":true,"note":"Imported from an exploratory notebook on 2026-12-09. Not researcher-confirmed and not promoted to a finding.","seed_id":"initial-import-2026-12-09","source":"user instruction"}`

Use `conda run -n medresearch` (or activate medresearch) for analysis and tests. The recorder itself is standard-library only.

### Use Polars for new tabular code

- Memory: `convention.polars` v1 (id 21)
- Knowledge type: `METHOD`
- Confidence: 1.0
- Provenance: `{"imported":true,"note":"Imported from an exploratory notebook on 2026-12-09. Not researcher-confirmed and not promoted to a finding.","seed_id":"initial-import-2026-12-09","source":"user instruction"}`

New analysis code uses Polars for metadata and result tables; pandas is not a required dependency.
