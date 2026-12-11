# Third-party notices

This repository combines original code with third-party software and
dataset-derived artifacts.  The MIT license in `LICENSE` applies to the
original code in this repository.  It does **not** relicense third-party code,
raw datasets, or dataset-derived artifacts.

## Third-party code

| Component | Location | License | Notice |
|---|---|---|---|
| PhysioNet/Computing in Cardiology Challenge 2020 scorer | `third_party/evaluation-2020/` | **BSD 2-Clause** | Copyright (c) 2020, PhysioNet/Computing in Cardiology Challenges. Full text: `third_party/evaluation-2020/LICENSE`. |
| ECG Workbench | `tools/ecg-workbench/` | **MIT** | Copyright (c) 2026 ECG Workbench Contributors. Full text: `tools/ecg-workbench/LICENSE`. |
| Plotly.js | frontend bundle | **MIT** | `plotly.js-dist-min`; see `tools/ecg-workbench/frontend/package-lock.json`. |
| Svelte | frontend source/build | **MIT** | See `tools/ecg-workbench/frontend/package-lock.json`. |
| Vite | frontend build | **MIT** | See `tools/ecg-workbench/frontend/package-lock.json`. |

The built frontend bundle contains minified third-party JavaScript.  Its
original notices are retained in `tools/ecg-workbench/NOTICE.md`,
`tools/ecg-workbench/frontend/package-lock.json`, and the dependency licenses.

## Dataset-derived artifacts

Derived tables, figures and predictions in `results/` remain subject to the
terms of the source datasets.  They are **not** relicensed under MIT.  See
`docs/dataset_licenses.md` for the full license and citation table.

| Source | License | Committed derived artifacts |
|---|---|---|
| Challenge 2020 / CPSC 2018 / CPSC-Extra / Georgia | CC BY 4.0 | Cohort tables, predictions, figures, audit tables |
| PTB-XL 1.0.3 | CC BY 4.0 | Cohort tables, predictions, figures, audit tables |
| Chapman-Shaoxing/Ningbo | CC BY 4.0 | Cohort tables, predictions, figures, audit tables |
| PTB Diagnostic 1.0.0 | ODC-By 1.0 | Cohort tables, figures, audit tables |
| INCART 1.0.0 | ODC-By 1.0 | Cohort tables, figures, audit tables |
| LUDB 1.0.1 | ODC-By 1.0 | Audit tables, figures |
| Brugada-HUCA 2.0.0 | CC BY-SA 4.0 | Audit tables and waveform figure; share-alike and attribution apply |
| IKEM 1.0.0 | CC BY-NC-ND 4.0 | Aggregate audit tables and report only; row-level derived tables are local-only |
| ISP ECG delineation | CC BY-ND 4.0 | Aggregate audit tables and report only; row-level derived tables are local-only |
| MIMIC-IV-ECG | ODbL 1.0 | Aggregate audit tables and report only; subject-level paths are local-only |

For **CC BY-SA 4.0** material (Brugada-HUCA), any shared adaptation must carry
the same license and attribution.  For **ODbL 1.0** material (MIMIC-IV-ECG),
derived databases are subject to ODbL attribution and share-alike obligations,
and users must also observe the parent MIMIC-IV access terms.

## Public-release scope

Row-level IKEM, ISP and MIMIC-IV-ECG-derived audit tables are intentionally
kept under `results/tables/external_ecg_datasets_audit/local_only/`, which is
excluded from Git.  Only aggregate audit tables are published.

If you reuse or redistribute any dataset-derived artifact, you are responsible
for complying with the corresponding source license and citation requirements.
