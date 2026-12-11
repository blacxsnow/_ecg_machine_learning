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
| NeuroKit2 | benchmark dependency | **MIT** | https://github.com/neuropsychology/NeuroKit |
| WFDB Python (XQRS/GQRS) | benchmark dependency | **MIT** | https://github.com/MIT-LCP/wfdb-python |
| HeartPy | benchmark dependency | **MIT** | https://github.com/paulvangentcom/heartrate_analysis_python |
| BioSPPy | benchmark dependency | **BSD-3-Clause** | https://github.com/PIA-Group/BioSPPy |
| OpenECG | benchmark dependency | **Apache-2.0** | https://github.com/vitaldb/openecg; bundled model weights are not relicensed |
| YOLO-1D | benchmark source/weights | **Apache-2.0** | https://github.com/BystrovGladkov/YOLO1D; checkpoint `Nasochec/YOLO-1D_ECG_LUDB` |
| SemiSegECG | benchmark source/weights | **Apache-2.0** | https://github.com/vuno/semi-seg-ecg; ResNet-18 checkpoint |

The benchmark loads YOLO-1D and SemiSegECG from cloned source trees and local
checkpoints; model weights are **not** redistributed in this repository. |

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
| LUDB 1.0.1 | ODC-By 1.0 | Audit tables and aggregate benchmark metrics; LUDB/MIT-BIH/INCART row-level benchmark metrics |
| Brugada-HUCA 2.0.0 | CC BY-SA 4.0 | Audit tables and waveform figure; share-alike and attribution apply |
| IKEM 1.0.0 | CC BY-NC-ND 4.0 | Aggregate audit tables and report only; row-level derived tables are local-only |
| ISP ECG delineation | CC BY-ND 4.0 | Aggregate audit tables/report and aggregate benchmark metrics only; row-level benchmark tables and overlays are local-only |
| MIMIC-IV-ECG | ODbL 1.0 | Aggregate audit tables/report and aggregate benchmark metrics only; row-level benchmark tables, overlays and subject-level paths are local-only |

For **CC BY-SA 4.0** material (Brugada-HUCA), any shared adaptation must carry
the same license and attribution.  For **ODbL 1.0** material (MIMIC-IV-ECG),
derived databases are subject to ODbL attribution and share-alike obligations,
and users must also observe the parent MIMIC-IV access terms.

## Public-release scope

Row-level IKEM, ISP and MIMIC-IV-ECG-derived audit tables are intentionally
kept under `results/tables/external_ecg_datasets_audit/local_only/`, which is
excluded from Git.  Only aggregate audit tables are published.

The ECG feature-detection benchmark follows the same split:

- Public: aggregate metric/audit tables, the report, and LUDB/MIT-BIH/INCART
  row-level metrics; benchmark overlay PNGs remain local-only.
- Local-only: harmonised predictions/references, full per-lead tables
  containing ISP/MIMIC rows, per-record MIMIC QC/agreement, runtime rows,
  manual-review template, overlay PNGs and the MIMIC identity mapping.

If you reuse or redistribute any dataset-derived artifact, you are responsible
for complying with the corresponding source license and citation requirements.
