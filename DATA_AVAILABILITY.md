# Data availability and use

## Raw data

Raw ECG recordings are **not redistributed** in this repository.  The
`datasets/` tree is excluded from Git and remains subject to each provider's
license and access terms.  Users must obtain the data from the original
sources.

## Source datasets

| Dataset | Access | Citation / license |
|---|---|---|
| PhysioNet/Challenge 2020 (CPSC 2018, CPSC-Extra, Georgia) | PhysioNet Challenge 2020 | CC BY 4.0; Perez Alday et al. 2021 |
| PTB-XL 1.0.3 | PhysioNet | CC BY 4.0; Wagner et al. 2020 |
| PTB Diagnostic 1.0.0 | PhysioNet | ODC-By 1.0; Bousseljot et al. 1995 |
| INCART 1.0.0 | PhysioNet | ODC-By 1.0; Yakushenko |
| Chapman-Shaoxing/Ningbo 1.0.0 | PhysioNet `ecg-arrhythmia` | CC BY 4.0; Zheng et al. 2022 |
| LUDB 1.0.1 | PhysioNet | ODC-By 1.0; Kalyakulina et al. 2021 |
| MIT-BIH Arrhythmia 1.0.0 | PhysioNet | ODC-By 1.0; Moody and Mark 2001 |
| Brugada-HUCA 2.0.0 | PhysioNet | CC BY-SA 4.0; Costa Cortez and Garcia Iglesias 2026 |
| IKEM 1.0.0 | Zenodo | CC BY-NC-ND 4.0; Seják et al. 2023 |
| ISP ECG delineation | Zenodo | CC BY-ND 4.0; Avetisyan et al. 2025 |
| MIMIC-IV-ECG v1.0 | PhysioNet | ODbL 1.0; Gow et al. 2023; parent MIMIC-IV terms apply |

Full citations and license notes: `docs/dataset_licenses.md`.

## Derived artifacts

- Public aggregate audit tables and reports are provided for research use.
- The ECG feature-detection benchmark publishes aggregate metrics, the report,
  and LUDB/MIT-BIH/INCART row-level metrics.
- Row-level IKEM, ISP and MIMIC-IV-ECG-derived tables are kept local-only under
  `results/tables/external_ecg_datasets_audit/local_only/` and are not
  published.  This reflects the CC BY-NC-ND / CC BY-ND terms and the MIMIC-IV
  data-use context.
- Row-level benchmark predictions/references, full per-lead tables containing
  ISP/MIMIC rows, per-record MIMIC QC, runtime rows, manual-review templates and
  benchmark overlay PNGs are likewise kept local-only under
  `results/tables/ecg_feature_benchmark/local_only/` and adjacent ignored paths.
- Brugada-HUCA-derived figures and tables are subject to CC BY-SA 4.0
  attribution and share-alike.
- Training-cohort tables, predictions and figures derived from CC BY 4.0 and
  ODC-By 1.0 sources require attribution to those sources.

## Ethics and privacy

- The project uses public, de-identified research datasets.  No new human
  subjects data were collected.
- MIMIC-IV-ECG is derived from MIMIC-IV; users must comply with the applicable
  PhysioNet and parent MIMIC-IV access terms.  Subject-level paths are not
  published.
- IKEM and ISP row-level audit tables are not published because of their
  NoDerivatives licenses.
- No protected health information is intentionally included.  If you believe
  any identifier or restricted record has been exposed, open an issue
  immediately.

## Reproducibility

- Frozen cohort manifest: `results/tables/experiment_a/cohort_manifest.parquet`.
- Experiment A/B configurations and metrics: `results/tables/experiment_a/`,
  `results/tables/experiment_b/`.
- Audit tables and reports: `results/tables/external_ecg_datasets_audit/`,
  `results/reports/external_ecg_datasets_audit.md`.
- Feature-detection benchmark: `results/reports/ecg_feature_benchmark.md` and
  `results/tables/ecg_feature_benchmark/`. Overlay PNGs remain local-only.
- Raw data, the float16 cache, model checkpoints and row-level ISP/MIMIC
  benchmark outputs remain local and are not required for reading the published
  results.
