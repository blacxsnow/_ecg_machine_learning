# Dataset Summary Comparison

[[index|Observatory index]] · [[dataset_observatory_report|Consolidated report]]

| Dataset | Records | Patients | FS (Hz) | Leads | Duration | 12-lead | Per-record PCA | Population PCA |
|---|---:|---:|---|---:|---|---|---|---|
| PTB-XL 1.0.3 | 21,799 | 18,869 | 100 and 500 | 12 | 10 s | Yes | Eligible | Eligible |
| PTB-XL+ comprehensive feature dataset 1.0.1 | 21,799 feature rows | inherited from PTB-XL (derived) | 500 for median beats; feature tables are sampled/no continuous rate | 12 median-beat leads | 1.2 s median beats; feature tables not time series | Conditional | Conditionally eligible | Not eligible as independent cohort |
| PTB Diagnostic ECG Database 1.0.0 | 549 | 290 patient directories | 1000 | 15 | 12 s | Yes | Eligible | Conditionally eligible |
| MIT-BIH Arrhythmia Database 1.0.0 | 48 primary records + 23 x_mitdb auxiliary records | patient count not encoded in local metadata | 360 | 2 | about 30 min (1,805.6 s) | No | Not eligible for 12-lead PCA | Not eligible for 12-lead PCA |
| MIT-BIH Long-Term ECG Database 1.0.0 | 7 | not encoded in local metadata | 128 | 2 or 3 | 50,160–85,920 s (13.9–23.9 h) | No | Not eligible for 12-lead PCA | Not eligible for 12-lead PCA |
| European ST-T Database 1.0.0 | 90 | 79 subjects | 250 | 2 | 2 h (7,200 s) | No | Not eligible for 12-lead PCA | Not eligible for 12-lead PCA |
| Lobachevsky University Electrocardiography Database (LUDB) 1.0.1 | 200 | 200 subjects | 500 | 12 | 10 s | Yes | Eligible | Conditionally eligible |
| Brugada-HUCA 12-lead ECG recordings 2.0.0 | 363 | 363 subjects | 100 | 12 | 12 s (1,200 samples) | Yes | Eligible | Conditionally eligible |
| Noise Holter Database 1.0.0 | 6,255 listed; 6,130 actual | README claims 258 subjects; local headers contain 310 subject prefixes | 200 actual; README also claims 256 | 1 or 2 | 4–349 s | No | Not eligible for 12-lead PCA | Not eligible for 12-lead PCA |

## Reading the table

- `Eligible` means the dataset can be used directly for the named analysis after ordinary validation.
- `Conditionally eligible` means it can be used for a restricted analysis after documented harmonisation or with a clear scope limitation.
- `Not eligible` means the dataset does not supply the required channel set or independent cohort for that analysis.
- Record counts are not patient counts. PTB-XL has multiple records per patient; Noise Holter has many segments per subject; PTB-XL+ is derived from PTB-XL.

## Status key

- **E** Eligible
- **CE** Conditionally eligible
- **NE** Not eligible
- **II** Insufficient information
