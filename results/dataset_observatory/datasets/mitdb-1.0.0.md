# MIT-BIH Arrhythmia Database 1.0.0

[[index|Observatory index]] · [[dataset_observatory_report|Consolidated report]] · [[summary_comparison|Comparison table]]

## Identity

- **Dataset:** MIT-BIH Arrhythmia Database
- **Version:** 1.0.0
- **Type:** raw WFDB + beat annotations
- **Source:** PhysioNet MIT-BIH Arrhythmia Database
- **DOI:** not recorded locally
- **Access:** extracted
- **Path:** `datasets/mit-bih-arrhythmia-database-1.0.0`
- **Archive:** `datasets/mitdb-1.0.0.zip`

## Inventory and metadata

| Field | Value |
|---|---|
| Records | 48 primary records + 23 x_mitdb auxiliary records |
| Patients / subjects | patient count not encoded in local metadata |
| Segments / records | 48 half-hour primary records; 23 auxiliary records |
| Sampling frequency | 360 Hz |
| Duration | about 30 min (1,805.6 s) |
| Channels | 2 |
| Leads | mostly MLII + V1; other combinations include MLII/V5, V5/V2, MLII/V2, V5/MLII |
| Units | mV |
| ADC / baseline | gain 200; baseline 1024; 11-bit |
| Annotations | beat-by-beat WFDB annotations; 48 primary .atr plus extra 102-0.atr; 23 x_mitdb annotations |
| Demographics | limited header comments; no structured demographic table |

## Signal and integrity audit

48 primary headers + 23 x_mitdb headers; all have .dat; 71 total headers/atr; representative record 100 has MLII/V5, finite, calibration exact.

## Research suitability

| Use | Status | Justification |
|---|---|---|
| Standard 12-lead analysis | Not eligible | Does not provide a standard 12-lead set. |
| Multichannel analysis | Conditionally eligible (2-channel) | 2 channels available. |
| Per-record PCA | Not eligible for 12-lead PCA | Not a standard continuous 12-lead matrix. |
| Population-level PCA | Not eligible for 12-lead PCA | Cohort size and independence must be respected. |
| Cross-dataset comparison | Not eligible for 12-lead PCA | Sampling, duration, channel set and cohort differences require harmonisation. |
| Reconstruction / dimensionality | Conditionally eligible (2-lead) | See signal audit and limitations. |

## Relationships and limitations

Same MIT-BIH family as LTDB, but distinct records/cohort; 23 x_mitdb records are auxiliary versions, not additional independent patients.

Useful for arrhythmia/signal-quality and 2-lead analyses, not standard 12-lead PCA.
