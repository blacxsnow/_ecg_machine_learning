# Top Structural Outlier Patients

Ranked by maximum exact structural rank-8 residual across all four full-cohort conditions.
One worst record per patient is used for waveform inspection.

| Rank | Patient | ECG | Worst condition | Max structural8 (µV) | Max limb (µV) | Max PCA8 (µV) | Min PCA8/struct8 |
|---:|---:|---:|---|---:|---:|---:|---:|
| 1 | 17505 | 10565 | 500_unfiltered | 2753.617 | 9584.842 | 3.811 | 0.0014 |
| 2 | 2694 | 6017 | 100_filtered | 145.969 | 274.738 | 4.958 | 0.0300 |
| 3 | 10099 | 21171 | 100_unfiltered | 64.577 | 207.428 | 14.934 | 0.1220 |
| 4 | 14251 | 8989 | 100_unfiltered | 61.787 | 136.603 | 16.741 | 0.1308 |
| 5 | 8649 | 18767 | 100_unfiltered | 54.913 | 179.014 | 4.811 | 0.0876 |
| 6 | 9941 | 21522 | 100_unfiltered | 40.683 | 121.597 | 12.968 | 0.3185 |
| 7 | 12414 | 2166 | 100_filtered | 39.017 | 73.395 | 4.704 | 0.0777 |
| 8 | 20615 | 21601 | 100_unfiltered | 29.624 | 97.883 | 5.910 | 0.1995 |
| 9 | 18624 | 14854 | 100_unfiltered | 28.054 | 97.708 | 4.679 | 0.1668 |
| 10 | 5411 | 6965 | 100_filtered | 22.863 | 43.035 | 7.798 | 0.1545 |

## Figures

### Rank 1: patient 17505, ECG 10565

- [Raw vs filtered](../figures/outlier_patients_structural/rank01_patient_17505_ecg_10565_raw_filtered.png)
- [Structural rank-8 residual](../figures/outlier_patients_structural/rank01_patient_17505_ecg_10565_structural_residual.png)
- [Limb identity residuals](../figures/outlier_patients_structural/rank01_patient_17505_ecg_10565_limb_residuals.png)

### Rank 2: patient 2694, ECG 6017

- [Raw vs filtered](../figures/outlier_patients_structural/rank02_patient_2694_ecg_6017_raw_filtered.png)
- [Structural rank-8 residual](../figures/outlier_patients_structural/rank02_patient_2694_ecg_6017_structural_residual.png)
- [Limb identity residuals](../figures/outlier_patients_structural/rank02_patient_2694_ecg_6017_limb_residuals.png)

### Rank 3: patient 10099, ECG 21171

- [Raw vs filtered](../figures/outlier_patients_structural/rank03_patient_10099_ecg_21171_raw_filtered.png)
- [Structural rank-8 residual](../figures/outlier_patients_structural/rank03_patient_10099_ecg_21171_structural_residual.png)
- [Limb identity residuals](../figures/outlier_patients_structural/rank03_patient_10099_ecg_21171_limb_residuals.png)

### Rank 4: patient 14251, ECG 8989

- [Raw vs filtered](../figures/outlier_patients_structural/rank04_patient_14251_ecg_8989_raw_filtered.png)
- [Structural rank-8 residual](../figures/outlier_patients_structural/rank04_patient_14251_ecg_8989_structural_residual.png)
- [Limb identity residuals](../figures/outlier_patients_structural/rank04_patient_14251_ecg_8989_limb_residuals.png)

### Rank 5: patient 8649, ECG 18767

- [Raw vs filtered](../figures/outlier_patients_structural/rank05_patient_8649_ecg_18767_raw_filtered.png)
- [Structural rank-8 residual](../figures/outlier_patients_structural/rank05_patient_8649_ecg_18767_structural_residual.png)
- [Limb identity residuals](../figures/outlier_patients_structural/rank05_patient_8649_ecg_18767_limb_residuals.png)

### Rank 6: patient 9941, ECG 21522

- [Raw vs filtered](../figures/outlier_patients_structural/rank06_patient_9941_ecg_21522_raw_filtered.png)
- [Structural rank-8 residual](../figures/outlier_patients_structural/rank06_patient_9941_ecg_21522_structural_residual.png)
- [Limb identity residuals](../figures/outlier_patients_structural/rank06_patient_9941_ecg_21522_limb_residuals.png)

### Rank 7: patient 12414, ECG 2166

- [Raw vs filtered](../figures/outlier_patients_structural/rank07_patient_12414_ecg_2166_raw_filtered.png)
- [Structural rank-8 residual](../figures/outlier_patients_structural/rank07_patient_12414_ecg_2166_structural_residual.png)
- [Limb identity residuals](../figures/outlier_patients_structural/rank07_patient_12414_ecg_2166_limb_residuals.png)

### Rank 8: patient 20615, ECG 21601

- [Raw vs filtered](../figures/outlier_patients_structural/rank08_patient_20615_ecg_21601_raw_filtered.png)
- [Structural rank-8 residual](../figures/outlier_patients_structural/rank08_patient_20615_ecg_21601_structural_residual.png)
- [Limb identity residuals](../figures/outlier_patients_structural/rank08_patient_20615_ecg_21601_limb_residuals.png)

### Rank 9: patient 18624, ECG 14854

- [Raw vs filtered](../figures/outlier_patients_structural/rank09_patient_18624_ecg_14854_raw_filtered.png)
- [Structural rank-8 residual](../figures/outlier_patients_structural/rank09_patient_18624_ecg_14854_structural_residual.png)
- [Limb identity residuals](../figures/outlier_patients_structural/rank09_patient_18624_ecg_14854_limb_residuals.png)

### Rank 10: patient 5411, ECG 6965

- [Raw vs filtered](../figures/outlier_patients_structural/rank10_patient_5411_ecg_6965_raw_filtered.png)
- [Structural rank-8 residual](../figures/outlier_patients_structural/rank10_patient_5411_ecg_6965_structural_residual.png)
- [Limb identity residuals](../figures/outlier_patients_structural/rank10_patient_5411_ecg_6965_limb_residuals.png)

## Interpretation caution

These are infrastructure/structural diagnostics, not clinical findings. Large limb residuals may reflect lead inconsistency, artifact, or calibration/derivation issues. No diagnostic interpretation should be made without reviewing the raw waveforms and source metadata.
