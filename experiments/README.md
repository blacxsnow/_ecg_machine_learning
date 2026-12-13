# Experiments

Runnable experiment scripts extracted from the exploratory notebooks. Record
protocols and provenance in the experiment tables and reports. The former
SQLite Recording Agent is retired and archived locally.

```bash
conda run -n medresearch python experiments/01_pca_reconstruction_100hz.py
```

Outputs go to `results/tables/` and `results/figures/`.

## Status

- `01_pca_reconstruction_100hz.py` — extracted from `ptb_full_pca.ipynb`.
  Trains on folds 1-8, evaluates fold 9. Supports `--max-train`,
  `--max-validation` and `--k` for smoke runs.
- A 100 Hz versus 500 Hz comparison is not implemented yet. It is recorded as
  an open question, not as a completed experiment.
- Paced versus non-paced analysis is not implemented yet. The archived notebook
  contains a single paced observation (ECG 21522) that is hypothesis-generating,
  not a finding.

- `30_amplitude_audit.py` — read-only cross-dataset amplitude and calibration
  audit (50 records/dataset, all leads, seed 20261210). Outputs:
  `results/tables/amplitude_audit/`,
  `results/figures/amplitude_audit/`, and
  `results/reports/amplitude_audit.md`.

- `31_remaining_amplitude_audit.py` — amplitude/calibration audit for LUDB,
  ISP, MIMIC, MIT-BIH, INCART, Brugada-HUCA and IKEM (50 records/dataset where
  available; seed 20261210). Outputs:
  `results/tables/amplitude_audit_remaining/`,
  `results/figures/amplitude_audit_remaining/`, and
  `results/reports/amplitude_audit_remaining.md`.

- `32_full_signal_audit.py` — full read-only signal audit over the frozen cohort
  and all remaining datasets (980,017 records), with a manual-review queue.
  MIMIC supports bounded multiprocessing (`--workers`). Outputs:
  `results/tables/full_signal_audit/` and
  `results/reports/full_signal_audit.md`.

- `39_qrs_rpeak_position.py` — read-only measurement of where the reference QRS
  apex sits inside annotated QRS intervals. LUDB is the only dataset with both
  annotation types. Outputs: `results/tables/qrs_rpeak_position/`,
  `results/figures/qrs_rpeak_position/` and
  `results/reports/qrs_rpeak_position.md`. Row-level tables and figures are
  local-only.

- `40_ventricular_localisation.py` — evaluation-only reconciliation of R-peak
  detections and delineator QRS intervals, with RR/heart-rate comparison and
  manual-review overlays. Reuses the completed benchmark predictions. Outputs:
  `results/tables/ventricular_localisation/`,
  `results/figures/ventricular_localisation/` and
  `results/reports/ventricular_localisation.md`. Row-level outputs and overlays
  are local-only.

- `41_failure_mode_analysis.py` — read-only sensitivity and failure-mode
  analysis: matching-tolerance sweep, alpha-transfer sensitivity, RR edge
  policy, patient-cluster F1 bootstrap, zone coverage and duration outliers.
  Outputs: `results/tables/ventricular_localisation/failure_*.csv`,
  `results/figures/ventricular_localisation/failure_*.png` and
  `results/reports/ventricular_localisation_failure_modes.md`.

- `42_consensus_ablation.py` — read-only comparison of consensus >=2 and >=3
  with and without NeuroKit2, using the existing fused events. Reports beat
  F1, HR error, coverage and infeasible two-model cases. Outputs:
  `results/tables/consensus_ablation/` and
  `results/reports/consensus_ablation.md`.

- `43_mimic_full_localisation.py` — resumable full-cohort MIMIC-IV-ECG lead-II
  ventricular localisation, consensus and HR evaluation. Uses a CPU inference
  path (NeuroKit2 R-peaks only), SQLite checkpointing, per-record manifest and
  aggregate reports. Outputs are local-only because they contain MIMIC
  identifiers: `results/tables/mimic_full_localisation/`,
  `results/figures/mimic_full_localisation/` and
  `results/reports/mimic_full_localisation.md`.

- `34_lead_decision_manifests.py` — builds training/evaluation manifests from
  Workbench lead decisions. The builder now fails closed on unknown record
  UIDs, duplicate or conflicting decisions, unsupported decision strings,
  empty fields and review-queue UIDs outside the frozen cohort.

- `45_build_task2_review_queue.py` — builds the `.queue` file and `index.json`
  for the 101 Task 2 review candidates, maps benchmark windows to Workbench
  record ids, and seeds the queue note with the candidate reason. Output is
  local-only under `results/tables/manual_review/queues/`.

- `48_window_position_benchmark.py` — read-only window-position benchmark for
  the delineating models (`yolo1d`, `semiseg`) and OpenECG: 20 records per
  dataset, 0.25 s start-position steps, two targets per record. Measures
  detection sensitivity versus distance from the window edge and the boundary
  timing margin, so overlap requirements are evidence-based. Outputs:
  `results/tables/window_position_benchmark/`,
  `results/figures/window_position_benchmark/` and
  `results/reports/window_position_benchmark.md`. Overlays are local-only.

- `49_pvc_polarity_sensitivity.py` — read-only PVC/VPB/VT sensitivity study on
  full 30-minute MIT-BIH and INCART records, splitting ventricular beats by
  polarity relative to each record's median normal-QRS template. Reports
  N/`V_same`/`V_inv`/`VT_same`/`VT_inv` sensitivity per model. Outputs:
  `results/tables/pvc_polarity_sensitivity/summary.csv` and
  `results/reports/pvc_polarity_sensitivity.md`. Aggregate tables only.

- `50_filter_benchmark.py` — filter ablation on the manual-review failure
  records plus sampled high-F1 controls. Applies five standard ECG filter
  chains (raw, 0.5–40 Hz monitor, 0.05 Hz–0.45 fs diagnostic, baseline-only,
  median-baseline) to the whole trace, then scores the core models and
  consensus >=2 on the same 10 s window. Outputs:
  `results/tables/filter_benchmark/` and
  `results/reports/filter_benchmark.md`.

- `51_filter_figures.py` — trace figures for the filter ablation: leads I, II
  and V1–V6 of selected INCART records, overlaying raw, 0.5–40 Hz monitor and
  median-baseline traces, with per-lead consensus events marked. Outputs
  local-only PNGs under `results/figures/filter_benchmark/`.

- `52_alllead_fusion_benchmark.py` — all-lead fusion benchmark for INCART
  (12 leads) and MIT-BIH (2 leads): 20 deterministic records per dataset, six
  10 s windows, five core models, per-lead metrics, within-model cross-lead
  fusion, validation-selected best-N subsets, lead-quality-weighted fusion and
  consensus >=2/>=3. Resumable inference cache, then analysis. Outputs:
  `results/tables/alllead_fusion/`.

- `58_build_event_level_evaluation.py` — builds the per-record × per-lead ×
  per-model evaluation dataset from the inference cache: one row per reference
  event, predicted event and match, with unit-level detection, timing and HR
  metrics, lead availability and signal quality. Predictions outside the
  annotated window are labelled, not counted as false positives. Uses the shared
  optimal matcher (100 ms, `optimal_assignment_v1`); no consensus or weighting.
  Adds fresh 1,000-record MIMIC and 1,000-patient PTB-XL cohorts. `validate`
  checks event invariants; `tools/reconcile_per_unit_evaluation.py` checks
  pooled TP/FP/FN against the 56 tables. Outputs:
  `results/tables/per_unit_evaluation/` (ISP/MIMIC row-level local-only).
  Report: `results/reports/per_unit_event_evaluation.md`.

- `59_complementarity_analysis.py` — record-level error complementarity across
  the six streams and twelve leads on LUDB, MIT-BIH, INCART and ISP. Pairwise
  missed-event overlap uses the existing 100 ms matching; false-positive overlap
  uses a separate documented 100 ms matcher. Leave-one-stream and
  leave-one-lead ablations use an analysis-only, unweighted union (no weights,
  no policy change). Native-record bootstrap (2,000 replicates, seed 20261214)
  gives 95% CIs. Outputs: `results/tables/complementarity_analysis/` (ISP
  row-level tables local-only); report:
  `results/reports/complementarity_analysis.md`.

- `56_all_model_all_lead.py` — all-model/all-lead data-generation benchmark:
  five core models plus GQRS/HeartPy/BioSPPy on every lead of LUDB (40 test
  records, 12 leads), ISP (475, 12 leads), MIT-BIH (48 × 6 windows, both
  leads), INCART (75 × 6 windows, 12 leads) and 5,000 MIMIC records with a
  valid machine RR (12 leads). Emits per-lead/per-model beat and HR tables
  (median-RR, trace-time, HR low from max RR, HR high from min RR), with
  reference-zone-clipped primary metrics plus full-window sensitivity, and a
  call-level audit table that keeps zero-detection and failed calls. Matching
  is optimal (maximum cardinality, minimum timing error); MIMIC uses one
  deterministic, hashed manifest and a single machine-HR comparison. Call rows
  carry task-level statuses plus a `config_id`; `provenance.json` records
  model/checkpoint/preprocessing identity, and a per-lead signal table records
  units, scaling, repair and QC. Resumable chunked parquet cache; ISP/MIMIC
  row-level outputs stay local-only.

- `55_integration_comparison.py` — Part C comparison of core single-lead
  consensus2, all-lead consensus2, the Part B weighted rule on the scored lead,
  and the same rule after all-lead fusion, on the Part A event cache. Outputs
  `results/tables/alllead_fusion/integration_comparison.csv`.

- `54_alllead_gap_figures.py` — eight gap-beat re-evaluation: all-lead inference
  on 10 s windows centred on each previously missed beat, per-lead and fused
  detection table plus local-only multi-lead PNGs. Outputs
  `results/tables/alllead_fusion/gap_beats.csv` and
  `results/figures/alllead_fusion/`.

- `53_weighted_consensus.py` — dataset-agnostic weighted-consensus search on
  the existing fused event tables (LUDB, MIT-BIH, INCART). Candidate clusters
  carry model support, cross-lead support, spread and edge distance; record-level
  fit/validation/test splits; constrained objective (max Se s.t. PPV >= 0.97,
  HR MAE <= 1.5 bpm) with Pareto frontier and ablations. Candidate clusters
  carry a span flag and `cluster_span_audit.csv`; matching uses the shared
  optimal matcher. Outputs: `results/tables/weighted_consensus/` and
  `results/reports/weighted_consensus.md`.
