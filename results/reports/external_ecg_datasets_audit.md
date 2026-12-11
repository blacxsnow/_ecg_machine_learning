# External ECG dataset audit — IKEM, ISP, MIMIC-IV-ECG

This audit is read-only with respect to the source datasets. Raw datasets are not redistributed by this repository.

## Summary

| Dataset | Version | Records | Format | License |
|---|---|---:|---|---|
| IKEM | 1.0.0 | 98,130 | HDF5, 4096×8 int16, 8 reduced leads | CC BY-NC-ND 4.0 |
| ISP delineation | current 14679837 | 475 | WFDB, 12 leads, 1000 Hz, 9998–9999 samples | CC BY-ND 4.0 |
| MIMIC-IV-ECG | 1.0 matched subset | 800,035 | WFDB, 12 leads, 500 Hz, 5000 samples | ODbL 1.0 |

## IKEM dataset v1.0.0

- Files verified: **5/5**
- HDF5 rows: **98,130**; unique exam IDs: **98,130**
- Unique SHA-1 hashes: **98,130** (no duplicate signals detected)
- Patients in `exams.csv`: **30,290**
- Acquisition range: **01-01-2018 → 12-31-2021**
- Tracings: fixed **4096×8 int16**; `real_lengths` = 4096 for **98,082** records and 2500 for **48** records.
- Metadata: `exam_id`, `acquisition_date`, `patient_id`, `age`, `is_male`, `weight`, `height`, `ventricular_rate`, `atrial_rate`. **No diagnostic labels** are present.
- Missing/sentinel values (`-1`): weight **87,916**, height **87,674**, ventricular rate **6**, atrial rate **410**, sex **376**, age **8816**.
- Physical scale: **4.88 µV/LSB** (int16); 8 reduced leads need expansion to 12 for 12-lead models.
- Signal-quality flags: zero values **65,990,021**, flat/all-zero records **1**, positive-rail 32767 **5**, ADC range **-32767 … 32767**. The implied physical range is ±159.9 mV, which is implausible for surface ECG and suggests raw ADC saturation/scale; verify calibration before modelling.
- License: **CC BY-NC-ND 4.0** in the included LICENSE file. The Zenodo API states `other-at`; the included LICENSE is authoritative. Non-commercial, no-derivatives use; cite the dataset DOI and the ElectroCardioGuard paper.

## ISP ECG delineation dataset

- Current version **14679837**: **475** records (403 train / 72 test).
- Superseded version **11472366**: **499** records.
- Archive MD5 verification: **2/2**
- Annotations: P **5,105**, QRS **5,948**, T **5,653**.
- Invalid intervals: **4**; ordering violations: **187**; records with no annotations: **0**.
- Signal format: WFDB, 12 leads, 1000 Hz, **9998–9999 samples**, format 80, units `mkv`; annotation classes are 0=P, 1=QRS, 2=T.
- Train/test record names collide: all 72 test names also occur in the train split. Use `(split, file_name)` as the unique key.
- The **187** ordering flags use a coarse first-onset rule; target lists may begin mid-beat, so not all flags are annotation errors.
- Annotation CSVs: `train_isp_delineation_data.csv` and `test_isp_delineation_data.csv`; fields `file_name`, `age`, `sex`, `target`.
- License: **CC BY-ND 4.0**. No redistribution of adapted material; cite Zenodo DOI 10.5281/zenodo.14679837 and the Self-Trained Model for ECG Complex Delineation paper.
- Note: the paper describes 499/530 records; the current release has 475 and the superseded release has 499. Use the current release and document the version.

## MIMIC-IV-ECG matched subset v1.0

- Record list rows: **800,035**; machine-measurement rows: **800,035**; waveform-note links: **609,272**.
- Unique subjects: **161,352**; subjects with multiple records: **104,008**; max records per subject: **260**.
- Signals: 12 leads, 500 Hz, 5000 samples (10 s), WFDB format 16, gain 200/mV, units mV.
- Parallel audit: file counting, checksum sampling and signal sampling used up to **8** worker processes.
- Checksum verification: **204/204** sampled files plus metadata; full SHA-256 verification of all 1,601,076 entries and ~96 GB was not performed.
- Labels: `machine_measurements.csv` contains machine-generated `report_0..report_17` text and interval/axis measurements. These are **not** a multi-reader human consensus label set.
- Measurement columns contain extreme codes (e.g., `0`, `29999`, `32767`, `65535`, `-32768`) that are likely missing/sentinel values; the data dictionary does not document missing codes. Treat them as suspect before computing intervals or axes.
- Signal sample: **50** records read; errors: **0**; all sampled waveforms were finite.
- License: **ODbL 1.0**; cite Gow et al. (2023), `MIMIC-IV-ECG: Diagnostic Electrocardiogram Matched Subset`, PhysioNet, DOI 10.13026/4nqg-sb35. Derived from MIMIC-IV v2.2.

## License and citation policy

See `docs/dataset_licenses.md` for the complete dataset/license/citation table, including the datasets used in the training cohort. Raw data are kept outside Git under `datasets/`; this repository does not redistribute the recordings.

## Artifacts

Row-level IKEM/ISP/MIMIC-derived tables are written to `results/tables/external_ecg_datasets_audit/local_only/` and are **not** part of the public artifact set.  Only aggregate tables are published.

- `results/tables/external_ecg_datasets_audit/ikem_duplicate_summary.csv`
- `results/tables/external_ecg_datasets_audit/ikem_file_integrity.csv`
- `results/tables/external_ecg_datasets_audit/ikem_hdf5_structure.csv`
- `results/tables/external_ecg_datasets_audit/ikem_metadata_summary.csv`
- `results/tables/external_ecg_datasets_audit/ikem_signal_quality.csv`
- `results/tables/external_ecg_datasets_audit/isp_annotation_summary.csv`
- `results/tables/external_ecg_datasets_audit/isp_archive_integrity.csv`
- `results/tables/external_ecg_datasets_audit/isp_version_comparison.csv`
- `results/tables/external_ecg_datasets_audit/mimic_dataset_counts.csv`
- `results/tables/external_ecg_datasets_audit/mimic_measurement_summary.csv`
- `results/tables/external_ecg_datasets_audit/mimic_patient_summary.csv`
- `results/tables/external_ecg_datasets_audit/mimic_report_distribution.csv`
