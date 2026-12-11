# Results

- `tables/` — CSV, Parquet and JSON result tables.
- `tables/ecg_feature_benchmark/` — aggregate feature-detection benchmark
  metrics/audits and LUDB-only row-level metrics; ISP/MIMIC row-level outputs
  are local-only.
- `figures/` — generated plots.
- `figures/archive/` — plots produced by the original exploratory notebooks.
- `reports/` — experiment reports and summaries.

Result files are artifacts. Register them with the Recording Agent so their
paths and SHA-256 hashes are traceable:

```bash
python -m recorder artifacts register results/tables/example.csv \
  --name "example result" --type CSV --experiment-id 1
```
