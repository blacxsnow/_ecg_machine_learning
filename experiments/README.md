# Experiments

Runnable experiment scripts extracted from the exploratory notebooks. They do
not create formal experiment records automatically; use the Recording Agent to
record a protocol before running a formal experiment.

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
