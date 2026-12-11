# MIT-BIH Long-Term ECG Database 1.0.0

[[index|Observatory index]] · [[dataset_observatory_report|Consolidated report]] · [[summary_comparison|Comparison table]]

## Identity

- **Dataset:** MIT-BIH Long-Term ECG Database
- **Version:** 1.0.0
- **Type:** raw WFDB + annotations
- **Source:** PhysioNet MIT-BIH Long-Term ECG Database
- **DOI:** not recorded locally
- **Access:** extracted
- **Path:** `datasets/mit-bih-long-term-ecg-database-1.0.0`
- **Archive:** `datasets/ltdb-1.0.0.zip`

## Inventory and metadata

| Field | Value |
|---|---|
| Records | 7 |
| Patients / subjects | not encoded in local metadata |
| Segments / records | 7 long-term records |
| Sampling frequency | 128 Hz |
| Duration | 50,160–85,920 s (13.9–23.9 h) |
| Channels | 2 or 3 |
| Leads | ECG1, ECG2, optional ECG3 (generic, not standard 12-lead names) |
| Units | mV |
| ADC / baseline | gain 200; baseline 0; 12-bit (one 10-bit record) |
| Annotations | WFDB .atr for all 7 records |
| Demographics | limited header comments; not structured |

## Signal and integrity audit

7 headers, 7 .dat, 7 .atr; one 3-channel record and six 2-channel records; representative signal finite; calibration exact.

## Research suitability

| Use | Status | Justification |
|---|---|---|
| Standard 12-lead analysis | Not eligible | Does not provide a standard 12-lead set. |
| Multichannel analysis | Conditionally eligible (2–3 channels) | 2 or 3 channels available. |
| Per-record PCA | Not eligible for 12-lead PCA | Not a standard continuous 12-lead matrix. |
| Population-level PCA | Not eligible for 12-lead PCA | Cohort size and independence must be respected. |
| Cross-dataset comparison | Not eligible for 12-lead PCA | Sampling, duration, channel set and cohort differences require harmonisation. |
| Reconstruction / dimensionality | Conditionally eligible (low-channel) | See signal audit and limitations. |

## Relationships and limitations

Same MIT-BIH family as MITDB; distinct long-term records; not a 12-lead substitute.

Long-duration/low-channel; suitable for temporal or rhythm work, not standard multilead PCA.
