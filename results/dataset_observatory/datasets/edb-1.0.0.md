# European ST-T Database 1.0.0

[[index|Observatory index]] · [[dataset_observatory_report|Consolidated report]] · [[summary_comparison|Comparison table]]

## Identity

- **Dataset:** European ST-T Database
- **Version:** 1.0.0
- **Type:** raw WFDB + ST/T annotations
- **Source:** PhysioNet European ST-T Database; European Society of Cardiology, 1991
- **DOI:** not recorded locally
- **Access:** extracted
- **Path:** `datasets/european-st-t-database-1.0.0`
- **Archive:** `datasets/edb-1.0.0.zip`

## Inventory and metadata

| Field | Value |
|---|---|
| Records | 90 |
| Patients / subjects | 79 subjects |
| Segments / records | 90 two-hour ambulatory excerpts |
| Sampling frequency | 250 Hz |
| Duration | 2 h (7,200 s) |
| Channels | 2 |
| Leads | variable pairs; e.g. V4/MLIII, V5/MLI, V5/V1, MLIII/V4 |
| Units | mV |
| ADC / baseline | 200 ADC units/mV; 12-bit; baseline 0 |
| Annotations | beat-by-beat and ST/T-change annotations; 802,866 annotations; 367 ST episodes and 401 T-wave episodes |
| Demographics | age, sex, medications and clinical findings in headers |

## Signal and integrity audit

90 headers, 90 .dat, 90 .atr; all headers same 2-channel/250 Hz configuration; representative signal finite; calibration exact.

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

Independent European multicentre cohort; not a PTB or MIT-BIH subset.

Valuable for ST/T morphology and 2-lead temporal analysis; no 12-lead geometry.
