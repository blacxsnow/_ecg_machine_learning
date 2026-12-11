# PTB-XL+ comprehensive feature dataset 1.0.1

[[index|Observatory index]] · [[dataset_observatory_report|Consolidated report]] · [[summary_comparison|Comparison table]]

## Identity

- **Dataset:** PTB-XL+ comprehensive feature dataset
- **Version:** 1.0.1
- **Type:** derived features/median beats/fiducial points
- **Source:** PhysioNet PTB-XL+
- **DOI:** not recorded locally
- **Access:** extracted
- **Path:** `datasets/ptb-xl-a-comprehensive-electrocardiographic-feature-dataset-1.0.1`
- **Archive:** `datasets/ptb-xl-plus-1.0.1.zip`

## Inventory and metadata

| Field | Value |
|---|---|
| Records | 21,799 feature rows |
| Patients / subjects | inherited from PTB-XL (derived) |
| Segments / records | 21,799 feature rows; 20,914 12SL median beats; 21,794 UNIG median beats; 283,332 fiducial annotation files |
| Sampling frequency | 500 for median beats; feature tables are sampled/no continuous rate Hz |
| Duration | 1.2 s median beats; feature tables not time series |
| Channels | 12 median-beat leads |
| Leads | I, II, III, aVR, aVL, aVF, V1–V6 |
| Units | declared mV for median beats; feature units documented per feature |
| ADC / baseline | median-beat headers use variable 32-bit gains; feature tables are derived values |
| Annotations | 12SL, UNIG and ECGdeli features; 12SL/PTB-XL statements; SNOMED mapping; fiducial points |
| Demographics | inherited via ecg_id from PTB-XL metadata |

## Signal and integrity audit

Feature CSV rows: 12SL 21,799; ECGdeli 21,799; UNIG 21,795; feature description 195; labels 21,799; 12SL median beats 20,914; UNIG 21,794. Median-beat WFDB headers declare mV but sampled values are physically implausible (about -1361 to 602 mV).

## Research suitability

| Use | Status | Justification |
|---|---|---|
| Standard 12-lead analysis | Conditionally eligible | I, II, III, aVR, aVL, aVF, V1–V6 |
| Multichannel analysis | Conditionally eligible | 12 median-beat leads channels available. |
| Per-record PCA | Conditionally eligible | Not a standard continuous 12-lead matrix. |
| Population-level PCA | Not eligible as independent cohort | Cohort size and independence must be respected. |
| Cross-dataset comparison | Conditionally eligible | Sampling, duration, channel set and cohort differences require harmonisation. |
| Reconstruction / dimensionality | Conditionally eligible | See signal audit and limitations. |

## Relationships and limitations

Derived from PTB-XL 1.0.3. Do not treat as an independent cohort or independent raw signals.

Use only as a derived feature source after validating units and missing rows. Never count its records as additional independent ECGs.
