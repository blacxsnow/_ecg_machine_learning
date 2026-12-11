# Noise Holter Database 1.0.0

[[index|Observatory index]] · [[dataset_observatory_report|Consolidated report]] · [[summary_comparison|Comparison table]]

## Identity

- **Dataset:** Noise Holter Database
- **Version:** 1.0.0
- **Type:** raw WFDB segments + quality/event annotations
- **Source:** PhysioNet Noise Holter Database
- **DOI:** not recorded locally
- **Access:** extracted (incomplete)
- **Path:** `datasets/noise-holter-database-a-multi-device-multi-arrhythmia-real-world-clinical-ecg-signal-quality-benchmark-1.0.0`
- **Archive:** `datasets/noise-holter-database-1.0.0.zip`

## Inventory and metadata

| Field | Value |
|---|---|
| Records | 6,255 listed; 6,130 actual |
| Patients / subjects | README claims 258 subjects; local headers contain 310 subject prefixes |
| Segments / records | 6,130 actual segments; 4–349 s |
| Sampling frequency | 200 actual; README also claims 256 Hz |
| Duration | 4–349 s |
| Channels | 1 or 2 |
| Leads | A; B; or A+B (not standard 12-lead names) |
| Units | mV |
| ADC / baseline | 16-bit; per-record gain/baseline vary widely; representative gain 14,277 and 4,334 |
| Annotations | expert quality labels (Clean/N1/N2), noise type and clinical events in header comments; 6,130 .atr files |
| Demographics | not present in local segment headers beyond subject prefix |

## Signal and integrity audit

RECORDS lists 6,255 but only 6,130 .hea/.dat/.atr/.qrs files exist; 125 records missing. Subjects 234–239 absent entirely; subject 233 partial. All present headers have matching .dat/.atr/.qrs. Actual headers are 200 Hz only (no 256 Hz).

## Research suitability

| Use | Status | Justification |
|---|---|---|
| Standard 12-lead analysis | Not eligible | Does not provide a standard 12-lead set. |
| Multichannel analysis | Conditionally eligible (1–2 channels) | 1 or 2 channels available. |
| Per-record PCA | Not eligible for 12-lead PCA | Not a standard continuous 12-lead matrix. |
| Population-level PCA | Not eligible for 12-lead PCA | Cohort size and independence must be respected. |
| Cross-dataset comparison | Not eligible for 12-lead PCA | Sampling, duration, channel set and cohort differences require harmonisation. |
| Reconstruction / dimensionality | Conditionally eligible for noise robustness | See signal audit and limitations. |

## Relationships and limitations

Independent ambulatory multi-device quality benchmark; segments from the same subject prefix are not independent records. Do not treat 6,130 segments as 6,130 patients.

Useful for signal-quality filtering and robustness tests; incomplete packaging must be resolved before any cohort-level use.
