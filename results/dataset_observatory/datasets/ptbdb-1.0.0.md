# PTB Diagnostic ECG Database 1.0.0

[[index|Observatory index]] · [[dataset_observatory_report|Consolidated report]] · [[summary_comparison|Comparison table]]

## Identity

- **Dataset:** PTB Diagnostic ECG Database
- **Version:** 1.0.0
- **Type:** raw WFDB + header text
- **Source:** PhysioNet PTB Diagnostic ECG Database
- **DOI:** not recorded locally
- **Access:** extracted
- **Path:** `datasets/ptb-diagnostic-ecg-database-1.0.0`
- **Archive:** `datasets/ptbdb-1.0.0.zip`

## Inventory and metadata

| Field | Value |
|---|---|
| Records | 549 |
| Patients / subjects | 290 patient directories |
| Segments / records | 549 12-second records; follow-up records possible |
| Sampling frequency | 1000 Hz |
| Duration | 12 s |
| Channels | 15 |
| Leads | i, ii, iii, avr, avl, avf, v1–v6, vx, vy, vz |
| Units | mV |
| ADC / baseline | 0.5 µV/LSB; 16-bit; representative gain 2000; baseline 0 |
| Annotations | no WFDB beat annotations in this package; diagnosis, age/sex and clinical history in header comments; CONTROLS file |
| Demographics | age, sex, diagnosis, history/medications/interventions in header comments |

## Signal and integrity audit

549 headers, 549 .dat and 549 .xyz files present in the extracted directory; 290 patient directories; representative 15-channel record 12,000 samples at 1000 Hz, finite, physical reconstruction exact. The original archive is preserved.

## Research suitability

| Use | Status | Justification |
|---|---|---|
| Standard 12-lead analysis | Eligible | i, ii, iii, avr, avl, avf, v1–v6, vx, vy, vz |
| Multichannel analysis | Eligible | 15 channels available. |
| Per-record PCA | Eligible | Continuous 12-lead records are available. |
| Population-level PCA | Conditionally eligible | Cohort size and independence must be respected. |
| Cross-dataset comparison | Conditionally eligible | Sampling, duration, channel set and cohort differences require harmonisation. |
| Reconstruction / dimensionality | Eligible | See signal audit and limitations. |

## Relationships and limitations

Same PTB institution/source lineage as PTB-XL is plausible; exact patient overlap is not verifiable locally. Do not assume independence.

Extracted after the initial audit. The archive remains as the preserved original; the extracted tree is the working copy.
