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

- `45_build_task2_review_queue.py` — builds the `.queue` file and `index.json`
  for the 101 Task 2 review candidates, maps benchmark windows to Workbench
  record ids, and seeds the queue note with the candidate reason. Output is
  local-only under `results/tables/manual_review/queues/`.
