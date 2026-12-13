# ECG Machine Learning — multi-source 12-lead ECG research

A reproducible research project investigating computational methods for
multi-source 12-lead electrocardiography. The project combines dataset auditing,
signal processing, linear algebra, supervised deep learning, model evaluation
and external dataset validation.

The primary objective is to develop and evaluate robust ECG analysis pipelines
while maintaining rigorous data provenance, reproducibility and methodological
transparency.

**Research focus**

- Multi-source ECG dataset integration and quality assessment.
- Exact-signal deduplication and label-provenance reconciliation.
- Lead geometry, dimensionality reduction and PCA/SVD reconstruction.
- Supervised multi-label ECG classification.
- Conventional signal-processing and learned ECG feature detection.
- Self-supervised representation learning and hybrid architectures.
- Cross-dataset generalisation, calibration and robustness evaluation.

This repository contains original research code and documentation. Raw ECG
recordings are not redistributed. Record-level waveform images and benchmark
overlay PNGs are not published. See **Data-use and release scope**.

## Current status

| Component | Status |
|---|---|
| Frozen multi-source training cohort | **Completed** — 80,691 records |
| Train / validation / test split | 56,584 / 12,050 / 12,057 |
| Experiment A — Conv1D baseline | Completed |
| Experiment B — Factorised spatiotemporal Transformer | Completed |
| IKEM 1.0.0 audit | Completed |
| ISP ECG delineation audit | Completed |
| MIMIC-IV-ECG audit | Completed |
| Lead geometry and PCA/SVD analyses | Completed / documented |
| ECG viewer | Available |
| Conventional feature-detection benchmark | **Completed** — 8 models, 5 datasets |
| Learned ECG delineation inference benchmark | **Completed** — pretrained inference only; no training or fine-tuning |
| Self-supervised ECG pretraining | Planned |
| Hybrid diagnostic architecture | Planned |

The frozen cohort and completed diagnostic experiments provide the current
supervised-learning reference. Subsequent research tracks must not modify the
existing test split or overwrite completed experiment artefacts.

## Collaboration

This project is open to methodological feedback, corrections and research
collaboration. Issues and pull requests are welcome, particularly those
addressing dataset provenance and annotation quality, signal calibration,
ECG feature detection and delineation, model evaluation and calibration,
external validation, and reproducibility.

Contributions should include sufficient methodological detail to reproduce and
independently assess the proposed changes.

## Training cohort

The frozen modelling cohort contains **80,691 ECG recordings** from seven source
datasets.

### Cohort inventory

| Source | Records |
|---|---:|
| Chapman-Shaoxing/Ningbo 1.0.0 | 43,913 |
| PTB-XL 1.0.3 (official) | 21,539 |
| Georgia / G12EC (Challenge 2020) | 9,359 |
| CPSC 2018 (Challenge 2020) | 4,787 |
| CPSC-Extra (Challenge 2020) | 964 |
| PTB Diagnostic 1.0.0 (official) | 97 |
| INCART 1.0.0 (official) | 32 |
| **Total** | **80,691** |

### Cohort manifests

Committed artefacts:

```text
results/tables/experiment_a/cohort_manifest.parquet
results/tables/experiment_a/cohort_manifest.sha256
results/tables/experiment_a/exclusion_manifest.csv
results/tables/experiment_a/cohort_summary.json
results/tables/experiment_a/candidates.parquet
results/tables/experiment_a/exclusions_pre_cache.csv
```

`cohort_manifest.csv` is the 53 MB canonical CSV emitted by the cohort builder.
It is kept local-only and is not committed. The builder computes the recorded
manifest hash over that CSV:

```text
5273cf010d7f6ce928c7bf141c4bfc21ad8c2e46ef270cd607fd0b3fd3585585
```

The committed Parquet projection used by the experiments has a different file
hash:

```text
d771c079bd3397191bd729d994c47dbbf2fd3928df84b188ae27ab2c9cf55b63
```

The two hashes are not interchangeable. The recorded hash identifies the
canonical CSV; the Parquet hash identifies the committed binary projection.
See **Limitations** for the unresolved metadata inconsistency.

These manifests define the cohort used for the completed supervised
experiments. Changes to cohort construction must produce a new version and must
not silently overwrite the frozen manifests.

### Exclusions

A total of **6,807 records** were excluded from the modelling cohort.

| Exclusion reason | Records |
|---|---:|
| No label in the 27-class target ontology | 6,035 |
| Unresolved duplicate-label conflict | 357 |
| Implausible amplitude | 153 |
| Non-finite signal | 104 |
| Chapman duplicate group with annotation discrepancy | 86 |
| Redundant exact duplicate | 34 |
| Not in Challenge projection | 34 |
| Not in official PTB-XL 1.0.3 release | 2 |
| Malformed header | 1 |
| Load error | 1 |
| **Total excluded** | **6,807** |

Excluded records and their provenance are retained in the exclusion and
reconciliation inventories. Exclusion from the frozen modelling cohort does not
imply deletion of the original data or loss of provenance.

No unresolved conflicting labels are automatically unioned. Records with
unresolved conflicts remain outside the current training cohort pending review.

### Split methodology

The split is deterministic. The SHA-256 digest is interpreted as an unsigned
256-bit integer before applying modulo 100:

$$
h = \text{hex2int}\left(
    \text{SHA256}\left(
        \text{seed} \parallel \text{source} \parallel \text{split group id}
    \right)
\right) \bmod 100
$$

Here `split group id` denotes the `split_group_id` field.

| Split | Hash range | Records |
|---|---:|---:|
| Training | 0–69 | 56,584 |
| Validation | 70–84 | 12,050 |
| Test | 85–99 | 12,057 |

Patient-level grouping is used where patient identifiers are available:

- PTB Diagnostic
- PTB-XL
- INCART

CPSC 2018, CPSC-Extra, Georgia and Chapman do not provide public patient
identifiers suitable for patient-level grouping. Patient-level separation
therefore cannot be verified for those sources.

Exact duplicate model inputs were removed globally. Thirty-four identical
signal groups were collapsed, and no duplicate conflict groups remained in the
final cohort.

The held-out test set is reserved for final evaluation. It is not used for model
selection or threshold tuning.

### Label ontology and evaluation

Three related label spaces are used. They must not be conflated.

| Space | Codes | Merges | Used by |
|---|---:|---|---|
| Training targets | **27** | None | Experiments A and B |
| Canonical reconciliation | **25** | VPB→PVC, SVPB→PAC; CRBBB/RBBB kept separate | `ecg_ml/reconciliation.py`, `experiments/15_reconciliation_v1.py` |
| Official Challenge scoring | **24** | CRBBB/RBBB, PAC/SVPB, PVC/VPB | `ecg_ml/evaluation.py`, official scorer |

The supervised models use the **27 scored SNOMED Challenge outputs** as targets.
The following equivalence relationships remain separate in the training space:

- CRBBB / RBBB
- PAC / SVPB
- PVC / VPB

The canonical **25-class** reconciliation representation merges only VPB→PVC and
SVPB→PAC; it keeps CRBBB and RBBB separate. It is used by the reconciliation
pipeline and review workbooks, not by the completed Experiments A and B.

The official scorer collapses all three synonym pairs, producing **24 effective
scored classes**. `ecg_ml/evaluation.py` adapts the 27-class training output to
that 24-class evaluator space. The canonical mapping and evaluator adapter are
implemented separately.

Original source labels, canonical mappings and evaluation projections remain
distinguishable. Label harmonisation preserves source provenance and does not
silently discard or union conflicting annotations.

## Experiment A — conventional Conv1D baseline

A conventional one-dimensional convolutional neural network was implemented as
the initial supervised diagnostic baseline.

**Architecture**

```text
Input: (12, 5000)
       |
Conv1D: 12 → 32, kernel 7, padding 3
MaxPool: 2
       |
Conv1D: 32 → 64, kernel 7, padding 3
MaxPool: 2
       |
Conv1D: 64 → 128, kernel 5, padding 2
       |
Flatten: 128 × 1250 = 160,000
       |
Linear: 160,000 → 27
       |
Multi-label logits
```

No grouped convolution, residual blocks, attention, dropout or data
augmentation.

| Property | Value |
|---|---:|
| Parameters | 4,378,683 |
| Loss | BCEWithLogitsLoss |
| Optimiser | Adam |
| Learning rate | 1e-3 |
| Batch size | 8 |
| Epochs | 30 |
| Threshold | 0.5 |
| Mean centering | Yes |
| Per-lead standardisation | No |
| Filtering | No |
| Training time | 50.15 min |
| Peak CUDA memory | 146.1 MB |

Validation macro AUROC peaked at **epoch 2** (0.8417, one-based epoch numbering
in `training_history.csv` and the report). The `best_epoch` field in
`run_config.json` is zero-based and reads `1`; this is an artifact metadata
inconsistency, not a different checkpoint.

**Held-out test results**

| Metric | Result |
|---|---:|
| Micro F1 | 0.5038 |
| Macro F1 | 0.2365 |
| Official macro AUROC (24 scored classes) | 0.8380 |
| Official macro AUPRC (24 scored classes) | 0.3503 |
| Official Challenge score | 0.0998 |
| Macro Brier score | 0.0347 |
| Macro ECE (10 bins) | 0.0109 |

**Interpretation**

Experiment A establishes a conventional convolutional reference. Its performance
and training behaviour indicate limitations in learning robust multi-label
representations from the available cohort. The selected checkpoint was used for
the single held-out test evaluation; no threshold tuning, calibration fitting or
model selection used the test split.

Artifacts:

```text
results/reports/experiment_a_baseline.md
results/reports/experiment_a_cohort.md
results/reports/experiment_a_model_architecture.md
results/tables/experiment_a/
results/figures/experiment_a/          # aggregate diagnostic plots
```

## Experiment B — factorised spatiotemporal Transformer

Experiment B investigates explicit temporal and inter-lead attention for 12-lead
ECG classification.

**Architecture**

Input:

$$
X \in \mathbb{R}^{B \times 12 \times 5000}
$$

At 500 Hz, each recording contains 10 seconds of data. Patch length is 100
samples (200 ms), producing 50 temporal patches per lead.

```text
Input: (B, 12, 5000)
       |
Patch length: 100 samples
       |
Shared patch projection: 100 → 256
       |
Learned temporal and lead embeddings
       |
2 temporal pre-LN Transformer blocks
       |
2 inter-lead pre-LN Transformer blocks
       |
Global average pooling
       |
Linear: 256 → 512 → 27
       |
Multi-label logits
```

Each attention block uses:

- 8 attention heads.
- Head dimension 32.
- Feed-forward dimension 256 → 1024 → 256.
- GELU activation.
- Pre-layer normalisation.
- Dropout 0.1.

The classification head uses hidden dimension 512, GELU and dropout 0.2.
Temporal attention operates across patches within each lead, with shared module
weights across leads. Inter-lead attention operates across the 12 leads at each
temporal patch, with separate module parameters shared across time.

| Property | Value |
|---|---:|
| Parameters | 3,346,203 |
| Loss | BCEWithLogitsLoss |
| Optimiser | AdamW |
| Learning rate | 1e-4 |
| Weight decay | 1e-4 |
| Batch size | 32 |
| Maximum epochs | 50 |
| Gradient clipping | 1.0 |
| Mixed precision | CUDA |
| Scheduler | ReduceLROnPlateau, factor 0.5, patience 2, min LR 1e-6 |
| Early stopping | Patience 5 on validation Challenge score, best-checkpoint restore |
| Threshold | 0.5 |
| Training and evaluation time | 122.54 min |
| Peak CUDA memory | 1,068.5 MB |

**Training results**

| Item | Result |
|---|---:|
| Epochs completed | 18 |
| Best epoch | 13 |
| Stopping epoch | 18 |
| Best validation Challenge score | 0.5105 |

**Held-out test results**

| Metric | Result |
|---|---:|
| Micro F1 | 0.7026 |
| Macro F1 | 0.4342 |
| Official macro AUROC (24 scored classes) | 0.9355 |
| Official macro AUPRC (24 scored classes) | 0.5342 |
| Official Challenge score | 0.5033 |
| Macro Brier score | 0.0244 |
| Macro ECE (10 bins) | 0.0096 |

**Interpretation**

Experiment B materially outperformed Experiment A on the held-out evaluation.

However, this is not a controlled architectural ablation. The experiments differ
in architecture, optimiser, batch size, mixed precision, scheduler and
early-stopping strategy. The observed improvement cannot be attributed solely to
the Transformer architecture.

Several rare classes continue to show weak thresholded performance at the fixed
0.5 threshold despite stronger ranking performance:

| Class | AUROC |
|---|---:|
| SVPB | 0.928 |
| Brady | 0.941 |
| LPR | 0.957 |

Threshold optimisation and calibration analysis are planned as separate
experiments. The held-out test set must not be used for threshold selection.

Artifacts:

```text
results/reports/experiment_b_transformer.md
results/tables/experiment_b/
results/figures/experiment_b/          # aggregate diagnostic plots
ecg_ml/transformer.py
experiments/24_experiment_b_transformer.py
experiments/25_experiment_b_smoke.py
tests/test_experiment_b_model.py
```

## ECG feature-detection benchmark

A reproducible benchmark of conventional and pretrained ECG feature detectors.
No model was trained or fine-tuned, and no reference annotation was modified.
Eight models were evaluated on LUDB, ISP, MIT-BIH, INCART and a 200-patient
MIMIC-IV-ECG feasibility cohort.

- LUDB uses the YOLO-1D fold-0 test split only: 477 lead examples from 40
  records. YOLO training and validation records are excluded.
- ISP is scored on lead II with annotations integrated across leads; the record
  key is `split:file_name` because train/test names collide.
- MIT-BIH and INCART contribute R-peak evidence only; their public annotations
  are beat labels, not P/QRS/T boundaries.
- MIMIC-IV-ECG is unlabelled and is used for runtime, agreement and
  physiological-plausibility QC only.

### Shortlist

| Rank | Model | Role | LUDB strict F1 | ISP strict F1 | R-peak F1 | Licence | Main caveat |
|---|---|---|---:|---:|---:|---|---|
| 1 | YOLO-1D | Delineation | 0.963 | 0.978 | n/a | Apache-2.0 | Trained on LUDB; no native R-peaks |
| 2 | OpenECG | Delineation + R-peaks | 0.950 | 0.970 | 0.975 | Apache-2.0 | LUDB/ISP results are in-domain |
| 3 | NeuroKit2 | Independent baseline | 0.678 | 0.798 | 0.965 | MIT | Weak strict QRS/T onsets |
| 4 | SemiSegECG ResNet-18 | Second deep delineator | 0.871 | 0.917 | n/a | Apache-2.0 | Systematic boundary bias; no R-peaks |
| 5 | WFDB XQRS | High-throughput R-peaks | n/a | n/a | 0.977 | MIT | R-peaks only |

Strict F1 is the mean over six P/QRS/T boundaries (P onset/offset 50 ms, QRS
onset/offset 40 ms, T onset 50 ms, T offset 100 ms). R-peak F1 uses a 100 ms
tolerance and is averaged over LUDB, MIT-BIH and INCART.

### Key findings

- **YOLO-1D** is the strongest delineator on the clean LUDB test split and on
  external ISP. It is the best choice for precise boundary work on LUDB-like
  500 Hz single-lead signals.
- **OpenECG** is the most complete single model: P/QRS/T boundaries plus native
  QRS detection. Its LUDB/ISP scores are in-domain because it trained on those
  corpora, so external evidence is weaker than YOLO-1D's.
- **NeuroKit2** is the best checkpoint-free reference. Its strict F1 is much
  lower than the deep models, but loose-tolerance F1 rises to 0.896 (LUDB) and
  0.947 (ISP), and its R-peak performance is competitive.
- **SemiSegECG** is fast and reaches high loose-tolerance F1, but its boundaries
  carry a systematic ~19–21 ms bias. It is better suited to agreement/QC than
  precise interval measurement.
- **WFDB XQRS** is the most consistent R-peak detector across LUDB, MIT-BIH and
  INCART and is the recommended high-throughput R-peak specialist.
- **HeartPy** is not recommended: it failed on 11 LUDB, 13 INCART and 2 MIMIC
  records and had PPV 0.69–0.73. GQRS is usable but has larger timing bias;
  BioSPPy has strong R-peaks but no delineation.

Artifacts:

- `results/reports/ecg_feature_benchmark.md` — full report with per-feature and
  per-lead results, MIMIC QC, agreement and limitations.
- `results/tables/ecg_feature_benchmark/` — aggregate metrics/audits and
  LUDB/MIT-BIH/INCART row-level metrics. ISP/MIMIC row-level tables are
  local-only.
- `results/figures/ecg_feature_benchmark/overlays/` — overlay PNGs are generated
  locally and are **not published**. The overlay index is local-only.
- `ecg_ml/feature_bench/`, `experiments/29_feature_benchmark.py`,
  `tests/test_feature_benchmark.py`.

```bash
# Full benchmark (CPU inference; model/checkpoint paths are configured below)
python experiments/29_feature_benchmark.py \
  --datasets ludb,isp,mitdb,incart,mimic \
  --models neurokit2,wfdb_xqrs,wfdb_gqrs,heartpy,biosppy,openecg,yolo1d,semiseg

# Rebuild the report from saved tables without rerunning inference.
# The committed report contains the full local-only MIMIC QC tables; a checkout
# without those tables rebuilds a reduced report.
python experiments/29_feature_benchmark.py --report-only
```

## QRS apex position and ventricular localisation

A series of read-only analyses extend the benchmark without training or fine-tuning.

- `experiments/39_qrs_rpeak_position.py` measures where the reference QRS apex
  sits inside annotated QRS intervals. Only LUDB pairs QRS boundaries with a
  reference peak; ISP has QRS intervals but no reference peak (the viewer `N`
  marker is a synthetic midpoint), and MIT-BIH/INCART annotate beats but not
  boundaries. Median alpha is **0.432** and lead-specific medians range from
  **0.250** (V1) to **0.477** (V6). Held-out per-beat MAE is **13.1 ms** for the
  midpoint, **11.3 ms** for the pooled median and **9.7 ms** for the
  lead-specific median. Report: `results/reports/qrs_rpeak_position.md`.
- `experiments/40_ventricular_localisation.py` harmonises R-peak detections and
  delineator QRS intervals into ventricular events, compares union, consensus
  and per-model strategies, and derives RR/heart-rate estimates. Consensus ≥2
  gives the best F1 on MIT-BIH (**0.986**) and INCART (**0.988**); model
  agreement predicts precision (**0.24–0.39** at one model, **0.998** at three).
  Report: `results/reports/ventricular_localisation.md`.
- Implementation details and a quantitative failure-mode analysis are in
  `results/reports/ventricular_localisation_implementation.md` and
  `results/reports/ventricular_localisation_failure_modes.md`.
- `experiments/42_consensus_ablation.py` compares consensus ≥2/≥3 with and
  without NeuroKit2. Removing NeuroKit2 improves LUDB F1 and HR slightly,
  slightly reduces MIT-BIH/INCART F1, and makes consensus ≥3 infeasible on
  those two-model datasets. Report: `results/reports/consensus_ablation.md`.
- `experiments/48_window_position_benchmark.py` measures detection sensitivity
  and boundary timing as the same beat moves through a 10 s window. YOLO-1D
  needs ~0.5 s of boundary context, OpenECG up to 1.25 s on tiled records, and
  SemiSeg boundary timing needs 3.5–4.0 s; a 3 s chunk overlap is a floor, not
  a substitute for the SemiSeg margin. Report:
  `results/reports/window_position_benchmark.md`.
- The full-record probe compares one continuous 5-minute call with overlapping
  10 s chunks. R-peak detectors handle long arrays; delineators return only a
  fixed prefix. Ten-second chunks with 3 s overlap and 100 ms timestamp
  deduplication are stable; a 50 ms merge creates 137–254 SemiSeg false
  positives. Report: `results/reports/full_record_probe.md`.
- PVC/VPB/VT sensitivity and QRS polarity on full MIT-BIH/INCART records:
  NeuroKit2 falls to 0.651 on VT beats and loses 37.5 pp on inverted VT, while
  YOLO-1D and SemiSeg remain ≈0.99 and polarity-invariant. Reports:
  `results/reports/pvc_polarity_sensitivity.md`.
- Filter ablation on 75 failure and 30 control records: a global 0.5–40 Hz
  prefilter does not improve consensus F1 and doubles HR on bradycardic INCART
  I26 through correlated NeuroKit2 + OpenECG T-wave oversensing. Per-model
  filtering (OpenECG gains most) and a T-wave guard remain options. Report:
  `results/reports/filter_benchmark.md`.
- All-lead fusion was benchmarked on 20 INCART and 20 MIT-BIH records. All-lead
  union raises sensitivity but collapses precision (XQRS PPV 0.754);
  validation-selected small lead subsets are strongest (SemiSeg V3 F1 0.997);
  all-lead consensus is worse than the single-lead core on INCART. Reports:
  `results/reports/alllead_fusion.md` and
  `results/reports/lead_fusion_and_weighted_consensus.md`.
- Weighted-consensus optimisation on existing event tables selects a stable
  two-detector rule (XQRS ∪ OpenECG; held-out Se 0.996, PPV 0.978) but degrades
  the LUDB subgroup and is confounded by missing delineators in MIT-BIH/INCART.
  No production policy change. Report:
  `results/reports/weighted_consensus.md`.
- `experiments/56_all_model_all_lead.py` is the data-generation benchmark for
  the five core models plus GQRS, HeartPy and BioSPPy on every lead of LUDB,
  ISP, MIT-BIH, INCART and 5,000 MIMIC records. The full inference run completed
  (72,156 lead-windows, 577,248 calls; zero core-model failures); per-lead and
  per-model tables are in `results/tables/all_model_all_lead/`.
- `experiments/58_build_event_level_evaluation.py` builds the reusable
  per-record × per-lead × per-model event dataset for ensemble-weight research:
  reference, predicted and matched events plus unit detection, timing, HR,
  lead-availability and signal-quality tables. It adds fresh 1,000-record MIMIC
  and 1,000-patient PTB-XL cohorts and uses the shared optimal 100 ms matcher;
  no consensus or weighting is applied. Report:
  `results/reports/per_unit_event_evaluation.md`; tables:
  `results/tables/per_unit_evaluation/` (ISP/MIMIC row-level local-only).
- `experiments/59_complementarity_analysis.py` quantifies record-level error
  complementarity across the six streams and twelve leads on LUDB, MIT-BIH,
  INCART and ISP. The streams share almost all true detections; NeuroKit2 and
  OpenECG/R add mostly independent false positives, YOLO-1D and SemiSeg
  duplicate theirs, and a uniform union trades 2–4 pp PPV for at most 1.2 pp
  sensitivity. Native-record bootstrap CIs use 2,000 replicates (seed 20261214).
  Report: `results/reports/complementarity_analysis.md`; tables:
  `results/tables/complementarity_analysis/` (ISP row-level local-only).

```bash
python experiments/39_qrs_rpeak_position.py
python experiments/40_ventricular_localisation.py --ikem-pilot 200 --overlays
```

ISP/MIMIC row-level tables and waveform overlays are local-only. Delineator timestamps
are labelled `qrs_estimate`, never R-peak annotations.

## External ECG datasets

Three external datasets have undergone structural, metadata and signal-quality
audits.

| Dataset | Records | Format | Licence |
|---|---:|---|---|
| IKEM 1.0.0 | 98,130 ECGs / 30,290 patients | HDF5, 4096 × 8 int16 | CC BY-NC-ND 4.0 |
| ISP ECG delineation | 475 current / 499 superseded | WFDB, 12 leads, 1000 Hz | CC BY-ND 4.0 |
| MIMIC-IV-ECG matched subset | 800,035 | WFDB, 12 leads, 500 Hz | ODbL 1.0 |

Detailed audit:

```text
results/reports/external_ecg_datasets_audit.md
results/tables/external_ecg_datasets_audit/
```

### IKEM 1.0.0

The IKEM dataset contains **98,130 ECGs** from **30,290 patients**.

**Data structure**

- Three HDF5 files: `exams_part_1.hdf5`, `exams_part_2.hdf5`,
  `exams_part_3.hdf5`.
- Metadata file: `exams.csv`.
- Eight reduced leads.
- Signal array shape: `(N, 4096, 8)`.
- Data type: int16.
- Release calibration description: **4.88 µV/LSB**.

The metadata contains demographics and ventricular/atrial rates, but no
diagnostic labels. Missing values are represented by `-1`.

Stored waveform lengths are 4096 samples (8.192 seconds at 500 Hz), although the
release description specifies 10 seconds. `real_lengths` contains 4096 for
98,082 records and 2500 for 48 records.

All five MD5 checksums match the Zenodo record.

**Data-quality observations**

- Missing age: 8,816.
- Missing sex: 376.
- Missing weight: 87,916.
- Missing height: 87,674.
- Missing ventricular rate: 6.
- Missing atrial rate: 410.
- One all-zero tracing.
- Five positive-rail samples.
- ADC range −32767 to 32767.
- Approximately 65,990,021 zero-valued samples.

The stated calibration implies an unusually large physical voltage range for
surface ECG. Calibration and saturation behaviour require further investigation
before the dataset is used for quantitative waveform modelling. IKEM is
therefore a candidate for unlabelled representation learning only after those
concerns are resolved.

### ISP ECG delineation

The current ISP release is Zenodo record **14679837**: **475** records (403
training, 72 test). The superseded release, record **11472366**, contains **499**
records and is retained for comparison.

**Data structure**

- WFDB format.
- 12 leads.
- 1000 Hz sampling frequency.
- Approximately 9998–9999 samples per recording.
- Units: `mkv` = **microvolts** (`1 mkv = 0.001 mV`); the Workbench and
  feature loader normalize to mV. 8-bit samples use `-127 … +127`.
- Annotation classes: `0=P`, `1=QRS`, `2=T`.
- Annotations: P **5,105**, QRS **5,948**, T **5,653**.

Both ZIP archive MD5 checksums match their corresponding Zenodo records.

**Annotation and identity considerations**

Train/test filenames overlap: all 72 test filenames also occur in the training
split. Record identity must therefore use the compound key
`(split, file_name)`.

The audit identified four invalid intervals and 187 coarse ordering flags. Some
ordering flags may reflect mid-beat annotation starts rather than erroneous
annotations and require careful interpretation.

The dataset is licensed under **CC BY-ND 4.0**. Adapted signals and annotations
must not be redistributed in violation of the licence.

### MIMIC-IV-ECG

The locally available matched subset contains **800,035** WFDB recordings
(approximately **96 GB**).

**Data structure**

- WFDB format.
- 12 leads.
- 500 Hz sampling frequency.
- 5000 samples per recording.
- 10-second recordings.
- Format 16.
- Gain: 200/mV.

Associated files include:

```text
record_list.csv
machine_measurements.csv
waveform_note_links.csv
SHA256SUMS.txt
```

Machine-generated reports and P/QRS/T measurements are available. These are not
equivalent to multi-reader human consensus annotations.

The measurement columns contain extreme or sentinel-like values, including:

```text
0, 29999, 32767, 65535, -32768
```

Their exact missing-value semantics are not fully documented in the supplied
data dictionary. These values require validation before use as numerical
targets.

The structural audit includes multiprocessing-based file counting, checksum
sampling and signal sampling. Checksum verification covered 204 sampled files
plus metadata; full SHA-256 verification of all 1,601,076 entries and the
approximately 96 GB waveform collection has not been performed.

The dataset is licensed under **ODbL 1.0**. Cite Gow et al. (2023),
DOI `10.13026/4nqg-sb35`.

### Data-use and release scope

- Public: aggregate audit tables/reports, aggregate benchmark metrics/audits,
  and LUDB/MIT-BIH/INCART row-level benchmark metrics.
- Local-only: IKEM/ISP/MIMIC row-level derived tables, ISP/MIMIC benchmark
  predictions and per-record QC, the full per-lead benchmark table, runtime
  rows, manual-review templates, overlay index and all overlay PNGs.
- No raw ECG recordings and no record-level waveform images are redistributed.
- Dataset-derived artefacts remain subject to the source dataset terms; the
  repository's MIT licence does not relicense them.

## Research directions

### Completed

- Frozen multi-source cohort construction, exclusion provenance and split
  assignment.
- Experiment A Conv1D and Experiment B factorised Transformer on the same
  80,691-record cohort.
- Conventional and pretrained feature-detection benchmark across LUDB, ISP,
  MIT-BIH, INCART and MIMIC-IV-ECG.
- Structural, metadata and signal-quality audits of IKEM, ISP and MIMIC-IV-ECG.
- Lead geometry, PCA/SVD reconstruction and structural-rank analyses.
- Multi-model ventricular localisation and HR validation across LUDB, MIT-BIH,
  INCART and the full MIMIC-IV-ECG cohort.
- Window-position, full-record overlap, PVC polarity, filter-ablation,
  all-lead-fusion and weighted-consensus investigations, with reports under
  `results/reports/`.

### Planned

These are planned research directions, not completed results.

1. **All-model/all-lead data run.** Run `experiments/56_all_model_all_lead.py`
   on the labelled datasets and the 5,000-record MIMIC sample, then refit the
   weighted-consensus study on five-model data for every dataset. This is
   planned work; the tooling is ready but the run has not been performed.
2. **Learned ECG delineation training.** The benchmark evaluates pretrained
   inference only. Training or fine-tuning delineation models remains planned;
   LUDB and ISP are candidate annotated datasets, subject to their annotation
   conventions, sampling frequencies and licence terms.
3. **Transformer ablations.** Patch/token size, temporal and inter-lead attention
   configurations, embedding dimensions, depth, pooling, positional/lead
   embeddings, thresholds and calibration.
4. **Self-supervised ECG representation learning.** Masked representation
   learning on eligible unlabelled ECG waveforms, with MIMIC-IV-ECG as an
   initial candidate after data-use review.
5. **Marker-assisted representation learning.** Investigate whether conventional
   QRS/R-peak timing, beat structure, RR intervals and delineation boundaries
   improve learned representations. Detector outputs must be treated as noisy
   supervision, not ground truth.
6. **Hybrid diagnostic architecture.** Evaluate incremental contributions of raw
   waveform representations, signal-processing features, delineation-derived
   features and self-supervised representations.
7. **External validation and robustness.** Cross-dataset generalisation,
   calibration, rare-class performance, noise robustness, missing-lead
   behaviour, acquisition differences and detector failure modes.

Each ablation should change a defined factor while keeping other experimental
conditions constant.
## Input convention

The completed supervised baselines use a fixed input convention:

$$
X \in \mathbb{R}^{B \times 12 \times 5000}
$$

Each input contains 12 leads and 5000 samples at 500 Hz, corresponding to 10
seconds.

**Lead order**

```text
I, II, III, aVR, aVL, aVF, V1, V2, V3, V4, V5, V6
```

**Preprocessing**

- Long recordings: 10-second centre crop at the native rate, followed by
  resampling where required.
- Short recordings: resample in full and apply symmetric zero-padding.
- Per-lead mean centering over the input window.
- No per-lead standardisation in the completed baselines.
- No filtering in the completed baselines.

Preprocessing is part of the experimental definition. Cropping and resampling
can remove temporal context or alter waveform characteristics and should be
considered when interpreting cross-dataset performance.

The feature-detection benchmark uses each model's native input pipeline instead:
OpenECG and YOLO-1D at 500 Hz, SemiSegECG at 250 Hz, and conventional detectors
at the dataset's native sampling rate. Those settings are documented in
`results/reports/ecg_feature_benchmark.md`.

## Repository structure

```text
ecg_machine_learning/
│
├── ecg_ml/                     # Analysis and pipeline modules
├── experiments/                # Runnable experiment scripts
├── results/
│   ├── tables/                 # Audit, cohort and experiment tables
│   ├── figures/                # Generated figures
│   └── reports/                # Research reports
│
├── third_party/
│   └── evaluation-2020/         # Official Challenge scoring code
│
├── tools/
│   ├── ecg-workbench/           # ECG viewer (Git submodule)
│   ├── setup-workbench.sh       # initialise the pinned viewer submodule
│   └── run-ecg-workbench.sh
│
├── tests/                       # Automated tests
├── datasets/                    # Local raw datasets (Git-ignored)
├── docs/                        # Dataset licences and documentation
│
├── LICENSE
├── THIRD_PARTY_NOTICES.md
├── DISCLAIMER.md
├── DATA_AVAILABILITY.md
├── requirements-cnn.txt
└── requirements-benchmark.txt
```

Experiment scripts are numbered; not every integer in the range is used.

### Key modules

| Module | Purpose |
|---|---|
| `ecg_ml/leads.py` | Limb-lead geometry and rank diagnostics |
| `ecg_ml/linear_algebra.py` | Linear algebra utilities |
| `ecg_ml/pca.py` | PCA and dimensionality-reduction analyses |
| `ecg_ml/calibration.py` | ADC quantisation and WFDB calibration helpers |
| `ecg_ml/io.py` | PTB-XL/MIT-BIH loading and metadata |
| `ecg_ml/challenge2020.py` | Challenge inventory, hashing, canonical mapping and preprocessing |
| `ecg_ml/reconciliation.py` | Canonical 25-class reconciliation and evaluator adapter |
| `ecg_ml/models.py` | `BaselineCNN1D` |
| `ecg_ml/transformer.py` | Factorised spatiotemporal Transformer |
| `ecg_ml/evaluation.py` | Official 24-class evaluator adapter, metrics and calibration |
| `ecg_ml/feature_bench/` | Dataset adapters, model wrappers and event-matching metrics for the feature benchmark |

## Setup

The project uses the Conda environment `medresearch` (Python 3.11, PyTorch,
NumPy, SciPy, WFDB, Matplotlib, scikit-learn, Polars, h5py, tqdm).

```bash
conda activate medresearch
python -m pip install -e .

# Optional pinned deep-learning dependencies
python -m pip install -r requirements-cnn.txt

# Optional feature-benchmark dependencies
python -m pip install -r requirements-benchmark.txt
```

Place locally accessible raw datasets under `datasets/`. Raw datasets are
excluded from Git. Dataset paths can be configured through `ECG_DATASETS_DIR`
and `PTBXL_DATABASE`.

The pretrained benchmark uses two source trees that are not on PyPI. Set
`ECG_FEATURE_MODEL_ROOT` to a local directory containing:

```text
YOLO1D/src/                 cloned YOLO-1D source
YOLO1D/weights/ecg/         best.pt, args, thresholds and fold-0 split
semi-seg-ecg/src/           cloned SemiSegECG source
semi-seg-ecg/checkpoints/   resnet18_supervised.pth
```

The default is `~/.cache/ecg_feature_models`. Model checkpoints are never
committed.

## Reproduction

```bash
# Challenge audit, deduplication and reconciliation
python experiments/09_audit_challenge_2020.py
python experiments/11_dedup_challenge2020.py
python experiments/15_reconciliation_v1.py

# Frozen cohort construction
python experiments/20_build_experiment_a_cohort.py

# Experiment A — Conv1D baseline and verification
python experiments/21_experiment_a_baseline.py
python experiments/23_verify_experiment_a.py

# Experiment B — factorised Transformer
python experiments/25_experiment_b_smoke.py
python experiments/24_experiment_b_transformer.py

# External dataset audits (IKEM, ISP, MIMIC-IV-ECG)
python experiments/27_audit_external_ecg_datasets.py

# ECG feature-detection benchmark (no training or fine-tuning)
python experiments/29_feature_benchmark.py \
  --datasets ludb,isp,mitdb,incart,mimic \
  --models neurokit2,wfdb_xqrs,wfdb_gqrs,heartpy,biosppy,openecg,yolo1d,semiseg
python experiments/29_feature_benchmark.py --report-only

# ECG viewer (initialise the pinned viewer submodule first)
tools/setup-workbench.sh
tools/run-ecg-workbench.sh

# Tests
python -m pytest -q
```

The ECG viewer is served locally at `http://127.0.0.1:5001`. It includes a
Challenge 2020 adapter supporting nested `g*` directories, MATLAB-v4
`.mat`/`.hea` records, NaN-safe JSON and SNOMED label mapping. The viewer is a
Git submodule pinned to the standalone
[ecg-workbench](https://github.com/blacxsnow/ecg-workbench) repository:

```bash
git clone --recurse-submodules <repository-url>
# or, after a normal clone:
tools/setup-workbench.sh
```

GitHub source tarballs do **not** include submodule contents. If you use a
tarball, clone the standalone workbench repository separately or obtain the
pinned commit manually. See `docs/references/ecg-workbench-integration.md`.

The viewer can open a signal-audit review queue directly. Build one from the
local audit tables with `experiments/33_build_review_queue.py`, then pass it
with `--review-queue` or `ECG_REVIEW_QUEUE`. Each flagged lead gets a binary
`INCLUDE` / `EXCLUDE` decision with an automated signal re-check and a manual
confirmation when the automation disagrees. `III`/`aVR`/`aVL`/`aVF` exclusions
can be marked `AUGMENTED` and reconstructed from clean `I`/`II`. Exact
flatline/no-signal leads are auto-screened out of the manual queue and recorded
as complete-drop or partial-record manifests. MIMIC `-32768`/NaN sentinels are
reclassified from `digital_rail` to `nonfinite`; the 10,554 NaN records and
1,950 all-zero-lead records match the independent public ECGBench counts. The
viewer opens the same 10 s window that produced the flag, including centre
windows for long cohort records and anomaly segments for MIT-BIH/INCART. Queue
outputs contain row-level ISP/MIMIC identifiers and are local-only.

Manual verdicts and split/zero-fill instructions are recorded in
`results/tables/manual_review/`. `experiments/37_apply_manual_review.py` applies
include/exclude decisions and record flags to the live Workbench;
`experiments/38_apply_signal_actions.py` writes backed-up, zero-filled WFDB
copies under `datasets/ecg-workbench-processed/`. Source waveforms are never
modified.

Training inclusion is opt-in for reviewed records: a record that appears in the
queue is used only after an explicit `INCLUDE`; queue records with no decision
stay evaluation-only until flagged. `experiments/34_lead_decision_manifests.py`
enforces this and marks them `awaiting_review`.

The ISP `digital_rail` rule requires a sustained run at the format limit:
**≥10 samples** for ISP (runs of 5–9 are `quantization_peak`) and ≥5 samples for
the other formats. ISP's 8-bit negative rail is `-127`, not `-128`. ISP's
non-standard `mkv` unit is resolved as microvolts (`1 mkv = 0.001 mV`) and
normalized to mV in the Workbench and feature loader. Findings for the
reviewed records, PTB-XL pacing/noise proportions and the recommended
noise-filter pipeline are in
`results/reports/manual_review_investigations.md`.

## Principal output locations

| Path | Contents |
|---|---|
| `results/tables/challenge_2020_audit/` | Challenge source inventory, checksums and signal validation |
| `results/tables/challenge2020_dedup/` | Canonical inventory, duplicate groups, mappings and conflicts |
| `results/tables/challenge2020_reconciliation_v1/` | Label mapping, PTB-XL resolution and review workbooks |
| `results/tables/experiment_a/` | Frozen cohort manifest, training history, predictions and metrics; checkpoints local-only |
| `results/tables/experiment_b/` | Transformer training history, predictions and metrics; checkpoints local-only |
| `results/tables/external_ecg_datasets_audit/` | IKEM/ISP/MIMIC integrity, structure and metadata tables |
| `results/tables/manual_review/` | Local-only manual verdicts, flags, processing manifest and backups |
| `results/tables/ecg_feature_benchmark/` | Aggregate benchmark metrics/audits and LUDB/MIT-BIH/INCART row-level metrics; ISP/MIMIC row-level tables local-only |
| `results/reports/manual_review_investigations.md` | Manual review findings, ISP rail correction, PTB-XL noise/pacing and filter recommendations |
| `results/figures/experiment_a/`, `experiment_b/` | Aggregate learning curves, per-class F1 and calibration plots |
| `results/reports/` | Cohort, experiment, audit and benchmark reports |

Large raw datasets, the float16 cache, model checkpoints, benchmark overlay PNGs,
processed/zero-filled waveform copies, manual-review backups and restricted
row-level tables remain local and are not included in Git.

## Data integrity and governance

The project maintains a distinction between original source data, derived
research artefacts and model inputs.

Core policies:

1. Original raw recordings are preserved unchanged.
2. Raw datasets are not redistributed through this repository.
3. Signal identity is based on exact raw-int16 SHA-256 hashing, not filenames or
   file checksums alone.
4. Original identifiers, source provenance and annotations are preserved.
5. Conflicting annotations are not automatically unioned.
6. Unresolved records are excluded from the current modelling cohort but
   retained in provenance and review inventories.
7. The frozen split is maintained through `split_group_id`.
8. Dataset-specific patient-level grouping limitations are documented.
9. The held-out test set is not used for model selection or threshold tuning.
10. Dataset-derived artefacts remain subject to the original dataset's terms,
    regardless of the repository's code licence.
11. Record-level waveform images and benchmark overlay PNGs are not published.

When a Challenge PTB-XL record matches a local PTB-XL 1.0.3 record exactly, the
local official-release record is treated as canonical.

Dataset reconciliation preserves the distinction between original source labels,
canonical mappings and evaluation projections.

## Limitations and research boundaries

- The frozen cohort excludes unresolved conflicts and records without a target
  in the selected 27-class ontology.
- Source annotations are not equivalent to multi-reader clinical consensus.
- Patient-level separation cannot be verified for datasets without public
  patient identifiers.
- Experiment A exhibits substantial overfitting.
- Experiment B improves on the supervised reference but retains weak thresholded
  performance for several rare classes.
- The two supervised experiments are not a controlled architectural comparison.
- The fixed 10-second preprocessing pipeline may remove temporal context from
  longer recordings.
- Resampling can alter waveform characteristics.
- External dataset audits are structural and metadata-focused; they do not
  constitute clinical validation.
- IKEM calibration requires further investigation before quantitative waveform
  modelling.
- MIMIC-IV-ECG machine-generated measurements must not be assumed to be
  human-consensus annotations.
- The feature-detection benchmark is in-domain for OpenECG on LUDB/ISP and for
  YOLO-1D on LUDB; ISP is external for YOLO-1D. MIMIC is unlabelled, so its QC
  flags and agreement scores are not accuracy.
- The builder-recorded manifest hash `5273…` is computed over the local-only
  `cohort_manifest.csv`; the committed Parquet projection has hash `d771…`.
  The `manifest_sha256` stored in `run_config.json` refers to the CSV, not the
  Parquet.
- `run_config.json` for Experiment A stores `best_epoch=1` (zero-based) while
  the report and `training_history.csv` use one-based epochs and identify epoch
  2 as the best validation epoch.
- External validation is required before drawing conclusions about performance
  across institutions or acquisition systems.

All models and analyses are intended for research and education. This repository
is not a medical device and is not intended for clinical diagnosis or treatment
decisions.

## Dataset licences and citations

Dataset terms apply independently of the repository's software licence.

| Dataset | Licence |
|---|---|
| Challenge 2020 / CPSC / Georgia / PTB-XL / Chapman | CC BY 4.0 |
| PTB Diagnostic / INCART / LUDB / MIT-BIH | ODC-By 1.0 |
| Brugada-HUCA | CC BY-SA 4.0 |
| IKEM | CC BY-NC-ND 4.0 |
| ISP ECG delineation | CC BY-ND 4.0 |
| MIMIC-IV-ECG | ODbL 1.0 |

For complete dataset terms, access conditions and citations, see:

```text
docs/dataset_licenses.md
THIRD_PARTY_NOTICES.md
DATA_AVAILABILITY.md
```

In particular:

- IKEM is distributed under CC BY-NC-ND 4.0 according to the included dataset
  licence.
- ISP ECG delineation is distributed under CC BY-ND 4.0. Adapted signals and
  annotations must not be redistributed contrary to those terms.
- MIMIC-IV-ECG is distributed under ODbL 1.0.
- Dataset-derived artefacts are not automatically covered by the repository's
  MIT licence.

### Core references

Wagner P, Strodthoff N, Bousseljot R-D, et al. PTB-XL, a large publicly
available electrocardiography dataset. *Scientific Data*, 2020.
<https://doi.org/10.1038/s41597-020-0495-6>

Perez Alday EA, Gu A, Shah AJ, et al. Classification of 12-lead ECGs: the
PhysioNet/Computing in Cardiology Challenge 2020. *Physiological Measurement*,
2021. <https://doi.org/10.1088/1361-6579/abc960>

Seják M, Sido J, Žahour D. IKEM dataset v1.0.0. Zenodo, 2023.
<https://doi.org/10.5281/zenodo.8393007>

Avetisyan A, Khachaturov N, Asatryan A, et al. ISP ECG delineation dataset.
Zenodo, 2025. <https://doi.org/10.5281/zenodo.14679837>

Gow B, Pollard T, Nathanson LA, et al. MIMIC-IV-ECG: Diagnostic
Electrocardiogram Matched Subset. PhysioNet, 2023.
<https://doi.org/10.13026/4nqg-sb35>

Moody GB, Mark RG. The impact of the MIT-BIH Arrhythmia Database. *IEEE
Engineering in Medicine and Biology Magazine*, 2001;20(3):45–50.
<https://doi.org/10.1109/51.932724>

## Licence

Original project code is licensed under the MIT License. See `LICENSE`.

Third-party code and dataset-derived artefacts retain their respective licences
and restrictions. See `THIRD_PARTY_NOTICES.md` and `docs/dataset_licenses.md`.
