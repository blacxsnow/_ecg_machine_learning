# PTB-XL 1.0.3

[[index|Observatory index]] · [[dataset_observatory_report|Consolidated report]] · [[summary_comparison|Comparison table]]

## Identity

- **Dataset:** PTB-XL
- **Version:** 1.0.3
- **Type:** raw WFDB + metadata
- **Source:** PhysioNet PTB-XL
- **DOI:** not recorded locally
- **Access:** extracted
- **Path:** `datasets/ptb-xl-a-large-publicly-available-electrocardiography-dataset-1.0.3`
- **Archive:** `datasets/ptb-xl-1.0.3.zip`

## Inventory and metadata

| Field | Value |
|---|---|
| Records | 21,799 |
| Patients / subjects | 18,869 |
| Segments / records | 21,799 ten-second records |
| Sampling frequency | 100 and 500 Hz |
| Duration | 10 s |
| Channels | 12 |
| Leads | I, II, III, AVR, AVL, AVF, V1–V6 |
| Units | mV |
| ADC / baseline | gain 1000; baseline 0; 16-bit |
| Annotations | SCP diagnostic/form/rhythm statements (71 codes); human validation flag; noise/device fields |
| Demographics | age, sex, height, weight, device, site, report, folds |

## Signal and integrity audit

All 21,799 metadata paths resolve to headers; 21,799 headers at each rate; representative 100/500 Hz signals finite; physical reconstruction exact in sampled headers.

## Research suitability

| Use | Status | Justification |
|---|---|---|
| Standard 12-lead analysis | Eligible | I, II, III, AVR, AVL, AVF, V1–V6 |
| Multichannel analysis | Eligible | 12 channels available. |
| Per-record PCA | Eligible | Continuous 12-lead records are available. |
| Population-level PCA | Eligible | Cohort size and independence must be respected. |
| Cross-dataset comparison | Eligible with harmonisation | Sampling, duration, channel set and cohort differences require harmonisation. |
| Reconstruction / dimensionality | Eligible | See signal audit and limitations. |

## Relationships and limitations

PTB-XL+ is derived from this dataset; 100/500 Hz are paired representations of the same records.

Primary cohort. Use patient-level splits; do not treat records from the same patient as independent.
