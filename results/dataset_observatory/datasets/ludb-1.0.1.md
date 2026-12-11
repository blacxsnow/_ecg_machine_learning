# Lobachevsky University Electrocardiography Database (LUDB) 1.0.1

[[index|Observatory index]] · [[dataset_observatory_report|Consolidated report]] · [[summary_comparison|Comparison table]]

## Identity

- **Dataset:** Lobachevsky University Electrocardiography Database (LUDB)
- **Version:** 1.0.1
- **Type:** raw WFDB + per-lead delineation annotations
- **Source:** LUDB / Lobachevsky University; DOI 10.1109/ACCESS.2020.3029211
- **DOI:** 10.1109/ACCESS.2020.3029211 (local README)
- **Access:** extracted
- **Path:** `datasets/lobachevsky-university-electrocardiography-database-1.0.1`
- **Archive:** `datasets/ludb-1.0.1.zip`

## Inventory and metadata

| Field | Value |
|---|---|
| Records | 200 |
| Patients / subjects | 200 subjects |
| Segments / records | 200 ten-second 12-lead records |
| Sampling frequency | 500 Hz |
| Duration | 10 s |
| Channels | 12 |
| Leads | i, ii, iii, avr, avl, avf, v1–v6 |
| Units | mV |
| ADC / baseline | per-lead gain (approx. 484–3980); baseline near 0; adc_res field reports 0 |
| Annotations | manual P/QRS/T boundaries and peaks; 2,400 per-lead annotation files; 58,429 waves total |
| Demographics | age, sex and clinical categories; age 11–90 |

## Signal and integrity audit

200 headers, 200 .dat, 2,400 per-lead annotation files; all 12-lead/500 Hz; no .atr aggregate files; representative signal finite; calibration exact; adc_res is 0 and should not be interpreted as zero-bit.

## Research suitability

| Use | Status | Justification |
|---|---|---|
| Standard 12-lead analysis | Eligible | i, ii, iii, avr, avl, avf, v1–v6 |
| Multichannel analysis | Eligible | 12 channels available. |
| Per-record PCA | Eligible | Continuous 12-lead records are available. |
| Population-level PCA | Conditionally eligible | Cohort size and independence must be respected. |
| Cross-dataset comparison | Conditionally eligible | Sampling, duration, channel set and cohort differences require harmonisation. |
| Reconstruction / dimensionality | Eligible | See signal audit and limitations. |

## Relationships and limitations

Independent Russian cohort; not a PTB or MIT-BIH subset.

Strong 12-lead morphology/delineation set; smaller population than PTB-XL; 500 Hz duration 10 s.
