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
- A 100 Hz versus 500 Hz comparison is not implemented yet. It is recorded as
  an open question, not as a completed experiment.
- Paced versus non-paced analysis is not implemented yet. The archived notebook
  contains a single paced observation (ECG 21522) that is hypothesis-generating,
  not a finding.
