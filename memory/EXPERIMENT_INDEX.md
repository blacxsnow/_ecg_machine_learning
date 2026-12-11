# Experiment Index

> Generated from SQLite. Do not edit by hand: update the database through
> the Recording Agent or its CLI, then rebuild the projection.

- Generated at: 2026-12-09T03:17:33.397Z
- Database: `database/research.db`
- Schema version: 1
- Counts: {"artifacts": 113, "decisions": 5, "events": 244, "experiments": 3, "memory_entries": 22, "observations": 9}

## 1. Filtered vs unfiltered individual-record PCA — PTB-XL 100 records

- Status: `COMPLETED`
- Created: 2026-12-09T02:08:13.805Z
- Approved by: researcher at 2026-12-09T02:08:13.805Z
- Dataset: PTB-XL 1.0.3
- Observations: 1 | Metrics: 13 | Artifacts: 20

**Objective**

Compare individual-record PCA reconstruction under original and zero-phase 0.5–40 Hz filtered conditions for the same 100 PTB-XL records.

**Methodology**

Same 100 PTB-XL 1.0.3 100 Hz records, 100 distinct patients. Per-record centring, SVD, reconstruction for k=2,3,5,6,8,12. Butterworth order 4 bandpass 0.5–40 Hz via SOS zero-phase sosfiltfilt, odd padding, padlen 60. No population basis.

**Result summary**

Descriptive paired comparison completed; lower filtered PCA error is against a different filtered target and does not establish physiological fidelity.

## 2. Structural rank-8 lead geometry versus empirical PCA rank — PTB-XL 100 records

- Status: `COMPLETED`
- Created: 2026-12-09T02:28:31.181Z
- Approved by: researcher at 2026-12-09T02:28:31.181Z
- Dataset: PTB-XL 1.0.3
- Observations: 1 | Metrics: 11 | Artifacts: 16

**Objective**

Determine whether near-perfect individual-record PCA8 reconstruction is predominantly explained by exact 12-lead construction.

**Methodology**

On the fixed 100-record, 100-patient cohort, project each centred 12-lead record onto the exact rank-8 structural basis (I, II, V1..V6 with limb transform). Compare this residual with the best rank-8 SVD residual and with limb identity residuals. Both unfiltered and 0.5–40 Hz filtered conditions are reported.

**Result summary**

Exact structural rank-8 and empirical PCA8 residuals are close (mean ratio 0.906 unfiltered); the k=8 result is predominantly explained by lead geometry, not additional low-dimensional physiology.

## 3. Full-cohort PCA sampling rate × filtering — PTB-XL

- Status: `COMPLETED`
- Created: 2026-12-09T03:17:33.049Z
- Approved by: researcher at 2026-12-09T03:17:33.049Z
- Dataset: PTB-XL 1.0.3
- Observations: 1 | Metrics: 17 | Artifacts: 34

**Objective**

Determine whether the pilot structural rank-8 result generalises across all eligible PTB-XL records and whether sampling rate or filtering materially changes individual-record PCA reconstruction.

**Methodology**

All 21,799 paired PTB-XL 100/500 Hz records. Per-record centring, SVD and reconstruction at k=2,3,5,6,8,12. Butterworth order 4 bandpass 0.5–40 Hz, zero-phase sosfiltfilt, odd padding, padlen 0.6 s at both rates. Exact structural rank-8 projection from I, II, V1–V6. No population PCA. Official folds 1–8/9/10 held patient-disjoint.

**Result summary**

Full-cohort structural rank-8 result generalises; PCA8/struct8 medians 0.903/0.914/0.895/0.807; filtering alteration ~77 µV mean dwarfs k=8 PCA residual; no fidelity claim.
