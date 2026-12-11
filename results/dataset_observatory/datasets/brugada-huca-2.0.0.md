# Brugada-HUCA 12-lead ECG recordings 2.0.0

[[index|Observatory index]] · [[dataset_observatory_report|Consolidated report]] · [[summary_comparison|Comparison table]]

## Identity

- **Dataset:** Brugada-HUCA 12-lead ECG recordings
- **Version:** 2.0.0
- **Type:** raw WFDB + tabular labels
- **Source:** Hospital Universitario Central de Asturias (HUCA); PhysioNet/Zenodo release
- **DOI:** not recorded locally
- **Access:** extracted
- **Path:** `datasets/brugada-huca-12-lead-ecg-recordings-for-the-study-of-brugada-syndrome-2.0.0`
- **Archive:** `datasets/brugada-huca-2.0.0.zip`

## Inventory and metadata

| Field | Value |
|---|---|
| Records | 363 |
| Patients / subjects | 363 subjects |
| Segments / records | one 12-lead recording per subject |
| Sampling frequency | 100 Hz |
| Duration | 12 s (1,200 samples) |
| Channels | 12 |
| Leads | I, II, III, aVR, aVL, aVF, V1–V6 |
| Units | mV |
| ADC / baseline | gain 1000; baseline 0; 16-bit |
| Annotations | tabular labels only: Brugada diagnosis, basal pattern, any basal pattern, sudden death; no waveform beat annotations |
| Demographics | no age/sex in metadata; subject IDs pseudonymous |

## Signal and integrity audit

363 metadata rows match 363 records; 363 headers, 363 .dat; all 12-lead/100 Hz/12 s; representative signal finite; calibration exact. Labels: Brugada 162/201; basal pattern 329/27/7; sudden death 11/352.

## Research suitability

| Use | Status | Justification |
|---|---|---|
| Standard 12-lead analysis | Eligible | I, II, III, aVR, aVL, aVF, V1–V6 |
| Multichannel analysis | Eligible | 12 channels available. |
| Per-record PCA | Eligible | Continuous 12-lead records are available. |
| Population-level PCA | Conditionally eligible | Cohort size and independence must be respected. |
| Cross-dataset comparison | Conditionally eligible | Sampling, duration, channel set and cohort differences require harmonisation. |
| Reconstruction / dimensionality | Eligible | See signal audit and limitations. |

## Relationships and limitations

Independent Brugada-enriched cohort; not a PTB or MIT-BIH subset.

Useful for Brugada-specific 12-lead analysis and 100 Hz sensitivity; selected cohort, not a general population sample.
