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
- `33_build_review_queue.py` — converts a full-signal audit CSV into the
  Workbench review-queue format (`db`, `record`, `lead`, `flagged_leads`,
  `priority`). Requires the local audit tables under
  `results/tables/full_signal_audit/` and the viewer dataset links; generated
  queues are local-only.
- `34_lead_decision_manifests.py` — joins exported Workbench lead decisions to
  the frozen cohort manifest and writes training-eligible, training-excluded,
  evaluation-only and augmented-lead manifests. Generated tables are
  local-only; the aggregate report is safe to publish.
- `35_auto_screen_flatlines.py` — auto-screens exact flatline/no-signal leads,
  writes complete-drop and partial-record manifests, and preserves human
  decisions. Generated tables are local-only.
- `36_auto_screen_nonfinite.py` — detects MIMIC `-32768`/NaN sentinels,
  reclassifies them from `digital_rail` to `nonfinite`, writes partial/complete
  manifests, and builds the combined queue drop list. Generated tables are
  local-only.
- `37_apply_manual_review.py` — applies the structured manual verdicts and
  record flags to the running Workbench.
- `38_apply_signal_actions.py` — writes backed-up, zero-filled WFDB copies for
  explicit split/cut actions. Source datasets are never modified; outputs are
  local-only.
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

- A 100 Hz versus 500 Hz comparison is not implemented yet. It is recorded as
  an open question, not as a completed experiment.
- Paced versus non-paced analysis is not implemented yet. The archived notebook
  contains a single paced observation (ECG 21522) that is hypothesis-generating,
  not a finding.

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
