# Dataset licenses and citations

This repository does not redistribute raw ECG recordings.  All datasets are
kept outside Git under `datasets/` and remain subject to their original
licenses and access terms.  The table below records the license and preferred
citation for every dataset currently used or audited by the project.

## Core training cohort

| Dataset | Version | Source / DOI | License | Citation |
|---|---|---|---|---|
| PhysioNet/Challenge 2020 (CPSC 2018, CPSC-Extra, Georgia) | 1.0.2 | PhysioNet Challenge 2020; `10.13026/...` Challenge collection | **CC BY 4.0** | Perez Alday EA, Gu A, Shah AJ, et al. Classification of 12-lead ECGs: the PhysioNet/Computing in Cardiology Challenge 2020. *Physiol Meas.* 2021;42(12):124003. doi:10.1088/1361-6579/abc960 |
| CPSC 2018 source | 2018 | CPSC | **CC BY 4.0** via Challenge 2020 | Liu F, Liu C, Zhao L, et al. An open access database for evaluating the algorithms of electrocardiogram rhythm and morphology abnormality detection. *J Med Imaging Health Inform.* 2018;8(7):1368-1373. doi:10.1166/jmihi.2018.2442 |
| PTB-XL | 1.0.3 | PhysioNet; doi:10.13026/kfzx-aw45 | **CC BY 4.0** | Wagner P, Strodthoff N, Bousseljot R-D, et al. PTB-XL, a large publicly available electrocardiography dataset. *Sci Data.* 2020;7:154. doi:10.1038/s41597-020-0495-6 |
| PTB Diagnostic ECG Database | 1.0.0 | PhysioNet; doi:10.13026/C28C71 | **ODC-By 1.0** | Bousseljot R, Kreiseler D, Schnabel A. Nutzung der EKG-Signaldatenbank CARDIODAT der PTB über das Internet. *Biomed Tech.* 1995;40(S1):317. |
| St Petersburg INCART 12-lead Arrhythmia Database | 1.0.0 | PhysioNet; doi:10.13026/C2V88N | **ODC-By 1.0** | Yakushenko E. St Petersburg INCART 12-lead Arrhythmia Database. PhysioNet. doi:10.13026/C2V88N. Also cite the PhysioNet resource: Pollard T, Moody BE, Lehman L, et al. PhysioNet as a global platform for biomedical research. *Nature Health.* 2026. doi:10.1038/s44360-026-00096-z |
| Chapman-Shaoxing/Ningbo (PhysioNet `ecg-arrhythmia`) | 1.0.0 | PhysioNet; doi:10.13026/wgex-er52 | **CC BY 4.0** | Zheng J, Guo H, Chu H. A large scale 12-lead electrocardiogram database for arrhythmia study (version 1.0.0). PhysioNet. 2022. doi:10.13026/wgex-er52 |

## External validation and audit-only datasets

| Dataset | Version | Source / DOI | License | Citation |
|---|---|---|---|---|
| LUDB (Lobachevsky University Electrocardiography Database) | 1.0.1 | PhysioNet; doi:10.13026/eegm-h675 | **ODC-By 1.0** | Kalyakulina A, Yusipov I, Moskalenko V, et al. Lobachevsky University Electrocardiography Database (version 1.0.1). PhysioNet. 2021. doi:10.13026/eegm-h675 |
| MIT-BIH Arrhythmia Database | 1.0.0 | PhysioNet; doi:10.13026/C2F305 | **ODC-By 1.0** | Moody GB, Mark RG. The impact of the MIT-BIH Arrhythmia Database. *IEEE Eng Med Biol Mag.* 2001;20(3):45-50. doi:10.1109/51.932724 |
| Brugada-HUCA | 2.0.0 | PhysioNet; doi:10.13026/9gvk-m592 | **CC BY-SA 4.0** | Costa Cortez N, Garcia Iglesias D. Brugada-HUCA: 12-Lead ECG Recordings for the Study of Brugada Syndrome (version 2.0.0). PhysioNet. 2026. doi:10.13026/9gvk-m592 |
| IKEM dataset | 1.0.0 | Zenodo; doi:10.5281/zenodo.8393007 | **CC BY-NC-ND 4.0** (included LICENSE) | Seják M, Sido J, Žahour D. IKEM dataset v1.0.0 [Data set]. Zenodo. 2023. doi:10.5281/zenodo.8393007. Original paper: Seják M, Sido J, Žahour D. ElectroCardioGuard: Preventing Patient Misidentification in Electrocardiogram Databases through Neural Networks. arXiv:2306.06196 (2023); *Knowledge-Based Systems*. |
| ISP ECG delineation dataset | current: 14679837 | Zenodo; doi:10.5281/zenodo.14679837 | **CC BY-ND 4.0** | Avetisyan A, Khachaturov N, Asatryan A, Tigranyan S, Markin Y. ISP ECG delineation dataset. Zenodo. 2025. doi:10.5281/zenodo.14679837. Paper: Avetisyan A, et al. Self-Trained Model for ECG Complex Delineation. arXiv:2406.02711 (2024). Superseded: doi:10.5281/zenodo.11472366 (499 records). |
| MIMIC-IV-ECG matched subset | 1.0 | PhysioNet; doi:10.13026/4nqg-sb35 | **ODbL 1.0** | Gow B, Pollard T, Nathanson LA, et al. MIMIC-IV-ECG: Diagnostic Electrocardiogram Matched Subset (version 1.0). PhysioNet. 2023. doi:10.13026/4nqg-sb35. Derived from MIMIC-IV v2.2. |

## License notes and obligations

- **CC BY 4.0** (Challenge 2020, CPSC, PTB-XL, Chapman/Ningbo): attribution is
  required.  Redistribution and adaptation are permitted with attribution.
- **CC BY-SA 4.0** (Brugada-HUCA): attribution and share-alike are required for
  adapted material.
- **CC BY-ND 4.0** (ISP): attribution is required; modified material may not be
  shared.  Do not redistribute adapted signals or annotation files.
- **CC BY-NC-ND 4.0** (IKEM): attribution is required; **non-commercial** use
  only; modified material may not be shared.  The included LICENSE file is
  authoritative.  The Zenodo API labels the record `other-at`, but the file
  distributed with the record is CC BY-NC-ND 4.0.  Confirm terms before any
  commercial use.
- **ODC-By 1.0** (PTB Diagnostic, INCART, LUDB): attribution is required for
  the database.
- **ODbL 1.0** (MIMIC-IV-ECG): attribution and share-alike obligations apply to
  derived databases.  Check the parent MIMIC-IV v2.2 access terms and cite the
  parent dataset where required.
- **No redistribution of raw data.**  The `datasets/` tree is excluded from Git.
  Derived tables, model weights and reports may still be subject to the
  source licenses; review before publishing.

## Code license and published artifact scope

- Original repository code is licensed under **MIT** (`LICENSE`).  The MIT
  license does not relicense third-party code or dataset-derived artifacts.
- Third-party code notices are in `THIRD_PARTY_NOTICES.md`.
- Public dataset-derived artifacts are aggregate audit tables, reports,
  figures and training-cohort/prediction tables.  They remain subject to the
  source dataset licenses.
- Row-level IKEM, ISP and MIMIC-IV-ECG-derived tables are **local-only** under
  `results/tables/external_ecg_datasets_audit/local_only/` and are excluded
  from Git because of CC BY-NC-ND / CC BY-ND and MIMIC data-use terms.
- Brugada-HUCA-derived figures/tables remain **CC BY-SA 4.0**.
- See `DATA_AVAILABILITY.md` and `DISCLAIMER.md` for access and clinical-use
  statements.

## Dataset-specific audit notes

- **IKEM**: 98,130 records, 30,290 patients, 8 reduced leads, 4096×8 int16
  tracings, 4.88 µV/LSB.  `exams.csv` contains demographics and ventricular/
  atrial rates but **no diagnostic labels**.  Missing values are encoded as
  `-1` (age 8,816; sex 376; weight 87,916; height 87,674; ventricular rate 6;
  atrial rate 410).  Signal-quality flags: one all-zero tracing, five
  positive-rail samples, ±32767 ADC extremes and 65.99M zeros; the implied
  ±159.9 mV range is implausible and needs calibration/saturation review.
- **ISP**: current release has 475 records (403 train / 72 test), 12 leads,
  1000 Hz, **9998–9999 samples**.  Delineation targets are stored in the CSV
  `target` column as `(class, start, end)` tuples with class `0=P`, `1=QRS`,
  `2=T`.  Train/test file names collide; key records on `(split, file_name)`.
  The superseded release has 499 records.  Four invalid intervals and 187
  coarse ordering flags were found; review the latter before adjudication.
- **MIMIC-IV-ECG**: 800,035 records, 96 GB, 12 leads, 500 Hz, 5000 samples
  (10 s).  `machine_measurements.csv` provides machine-generated reports and
  interval/axis measurements, not a multi-reader human consensus.  Measurement
  columns contain extreme codes (`0`, `29999`, `32767`, `65535`, `-32768`) that
  are likely missing/sentinel values; the data dictionary does not document
  missing codes.
