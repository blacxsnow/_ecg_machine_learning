# Manual review investigations

## 1. ISP digital-rail correction

ISP has **475 records** (12 leads, 1000 Hz, 8-bit format `80`, units `mkv`).
The original audit used the nominal 8-bit range `-128/127` and flagged
**461 / 475** records because any single sample at `+127` (or `-128`) counted
as a rail. The stored signals never reach `-128`: the symmetric ADC floor is
`-127`.

Run-length analysis at ±127:

| Consecutive samples at rail | Records |
|---:|---:|
| ≥1 | 475 |
| ≥2 | 469 |
| ≥3 | 253 |
| ≥4 | 114 |
| ≥5 | 57 |
| ≥6 | 26 |
| ≥10 | 4 |

Only 1–2 samples at ±127 are common for normal 8-bit R peaks. The queue now
uses a **sustained run of ≥10 samples** for ISP `digital_rail`; runs of 5–9
samples are labelled **`quantization_peak`** and are not priority. Treating
`-127` as the negative rail also exposes plateaus the old `-128` limit missed,
including `train_data/113` V1: **752 consecutive samples at `-127`** (0.75 s
starting at 1.526 s).

After the correction the queue holds **76 ISP rows**:

```text
digital_rail (priority)      4
quantization_peak           52
manual_review retained       3
other outlier flags only    20
```

The four priority rails are `test_data/65` V6 (14 samples at 0.020 s),
`train_data/44` V5 (11 at 0.000 s), `train_data/385` V5 (10 at 9.840 s) and
`train_data/113` V1 (752 at 1.526 s). One further record (`train_data/323`,
5-sample `-127` plateau) has no audit row, so the queue transform cannot add
it; it is non-priority.

The same run rule keeps the three MIT-BIH format-212 rails (runs of 62, 143 and
265 samples pass; a 3-sample run does not).

## ISP unit resolution: `mkv` = microvolts

The ISP headers use the non-standard unit string `mkv`; it is **microvolts**.
Across 5,700 leads:

- The header gain is `0.0036–0.87` ADC counts per `mkv` (median `0.0675`),
  i.e. an 8-bit full-scale span of **0.29–70 mV** per lead (median **3.8 mV**).
- Lead II peak-to-peak is **1.6–4.3 mV** in sampled records — physiological.
  Reading `mkv` as millivolts would make the same records **1.6–4.3 V**.
- The median record maximum peak-to-peak is **7.2 mV** (p10 4.7 mV,
  p90 13.2 mV).
- The audit thresholds `50 mkv = 0.05 mV` and `50,000 mkv = 50 mV` are
  physiological only under the microvolt interpretation.

Consequently:

```text
1 mkv = 1 µV = 0.001 mV
```

The Workbench ISP adapter, queue metrics and
`ecg_ml.feature_bench.datasets.isp_signal` now default to **mV**. The published
benchmark table is kept on `units="native"` because it was produced before the
unit was resolved, and NeuroKit2 boundary positions can shift by a sample when
the scale changes; rerun the benchmark before comparing ISP with the other
datasets. The audit tables retain the source `mkv` values for traceability.

## IKEM single-sample rails

Five IKEM records were tagged `digital_rail` from a single `+32767` sample:
`100942`, `26578`, `71011`, `85289`, `85638`. None has a run ≥5, so they are
single full-scale spikes, not sustained saturation. The queue now recomputes
rails from the IKEM HDF5 source with the shared run rule and drops
`digital_rail` from all five. They remain in the queue via `extreme_amplitude`
(≈320 mV peak-to-peak) and are **not priority**.

## ISP display gaps are rendering, not data

All 12 leads of `test_data/2` return **9,998 samples and 0 nulls**. The small
gaps visible in regular view are Plotly `scattergl` rasterization artifacts at
~10 samples/pixel; Fast overview uses SVG min/max decimation and looks
continuous. No missing values or API downsampling are involved.

## 2. INCART

INCART is not missing in the backend:

```text
/api/records?db=incart  -> 75 records
/api/leads_info         -> 12 leads, 30 min, 257 Hz, atr annotations
/api/segment            -> valid segment data
```

All 35 INCART queue rows are **non-priority**. With **Priority only** enabled,
the INCART filter shows zero rows, which can look like a loading failure.
Uncheck **Priority only** to see them.

## 3. PTB-XL pacing proportion

From `ptbxl_database.csv` (21,799 records):

```text
pacemaker field non-empty:  291  (1.33%)
PACE in scp_codes:           294  (1.35%)
report contains pacing:       74  (0.34%)
```

PTB-XL does **not** have a high overall paced proportion. The cluster
`21168`–`21172` is exceptional: all five are the same 77-year-old patient,
`pacemaker = "ja, pacemaker"`, report `schrittmacher ekg`, and `PACE = 100%`.
Those five are confirmed paced. `01399` is also a pacemaker record. Decide
whether your cohort should retain paced records with a PACE label or exclude
them from a non-paced training set.

## 4. PTB-XL signal-quality metadata

```text
baseline_drift:      1,598 / 21,799  (7.33%)
static_noise:        3,260 / 21,799  (14.95%)
burst_noise:           613 / 21,799  (2.81%)
electrode_problems:     30 / 21,799  (0.14%)
```

This matches the published PTB-XL quality summary. The named noisy records
mostly carry the corresponding metadata flag.

## 5. Targeted record findings

| Record | Finding | Suggested action |
|---|---|---|
| PTB-XL `00180_hr` | Narrow spike at **5.122 s**, max derivative 2.19 mV; metadata `electrodes_problems = V4`. Likely electrode/signal artifact, not a broad defibrillation waveform. | Flag; verify visually; likely keep if only the spike is removed. |
| PTB-XL `21601_hr` | Negative deflection **−0.851 mV in V2 at 1.398 s**; report lists PVC, AFIB, ILBBB, LVH. Likely a ventricular ectopic/artifact, not a technical flatline. | Flag/investigate; do not call it noise solely from the deflection. |
| PTB-XL `20583_hr` | All 12 leads have p2p > 2.5 mV; not a single-lead/single-beat record. Report: PVC, sinus rhythm, IRBBB; metadata baseline drift all. | Re-check the lead/segment where the single beat was seen; otherwise keep and flag the drift. |
| PTB-XL `14369_hr` | Report: sinus rhythm, CLBBB, LVH, ischaemia. No CPR or pacemaker mention. | CPR suspicion is not supported by metadata; inspect only if the waveform shows resuscitation artifact. |
| PTB-XL `21168`–`21172` | Confirmed paced: pacemaker field, PACE 100%, `schrittmacher ekg`, same patient. | Exclude from non-paced training or retain with PACE label. |
| CPSC `A1509` | p2p median 36.7 mV, high-frequency ratio 0.507, 2,893 spike events. High-amplitude artifact/spike record. | Exclude; inspect whether broad spikes are defibrillation or electrode artifact. |
| Chapman `JS02055` | p2p median 10.7 mV, high-frequency ratio 0.36, baseline ratio 0.37, 3,220 spike events; noisy and large-amplitude. | Investigate pacing/defibrillation visually; otherwise exclude. |
| ISP `18`, `28`, `3` | High-frequency ratios 0.12–0.18 and baseline ratios 0.22–0.41; genuinely noisy, not rail. | Keep as `manual_review`; test noise filters. |

## 6. Noise-filter consensus

Public PTB-XL/ECG pipelines commonly use:

```text
50/60 Hz notch (Q≈30)
0.5–40 Hz Butterworth bandpass, order 4, zero-phase sosfiltfilt
per-lead z-score, std floor 1e-6
```

Other established defaults:

- NeuroKit2 `ecg_clean`: 0.5 Hz high-pass Butterworth order 5 + 50 Hz notch.
- BioSPPy: 0.67–45 Hz FIR.
- Baseline wander: 0.5 Hz high-pass or wavelet reconstruction.
- Higher cutoffs (e.g. 45 Hz) are common for PTB-XL; diagnostic morphology may
  favor 0.05–150 Hz when ST/T detail is critical.

Recommended test pass for every noise-marked lead:

```text
raw -> 50 Hz notch -> 0.5–40 Hz bandpass -> per-lead centering
```

Compare QRS, P and T visibility before accepting or excluding.

## 7. Processed/zero-filled copies

Twelve explicit split/cut actions were applied to **copies**, not sources:

```text
brugada/3118448            zero 0–4.2 s
ludb/133                   zero 9.8 s–end
mitdb/116                  zero 0–3.5 s
mitdb/223                  zero 0–3.8 s
georgia/E00006             zero 9.6 s–end
georgia/E01735             zero 8.3 s–end
georgia/E05379             zero 8.5 s–end
georgia/E06398             zero 9.5 s–end
cpsc_2018/A5427            zero 0–1.8 s + baseline removal
cpsc_2018/A5895            zero 7.2 s–end
cpsc_2018/A6398            zero 8.0 s–end
cpsc_2018/A6620            zero 0–0.5 s
```

Outputs:

```text
datasets/ecg-workbench-processed/<db>/<record>
results/tables/manual_review/backups/<db>/
results/tables/manual_review/processed.csv
```

The source datasets were not modified.

## 8. Decisions and flags

The structured manifest is:

```text
results/tables/manual_review/decisions.csv
```

Applied results:

```text
record flags applied: 40
queue: 36,216 total / 7 priority
priority composition: ISP 4, MIT-BIH 3 (all decided)
```

The Workbench decision store is the live source of truth
(`~/.config/ecg-workbench/lead_decisions.json`); the queue header shows
**auto-saved**, and existing marks are retained and displayed after changing
dataset filters.

### Training inclusion is opt-in

A record that appears in the review queue enters training **only after an
explicit `INCLUDE`**. Queue records with no decision are `awaiting_review`:
excluded from training, but kept evaluation-eligible until flagged. This is
enforced by `experiments/34_lead_decision_manifests.py`, which accepts
`--review-queue` and writes `in_review_queue` plus
`training_eligible = false` for undecided queue rows.

Current cohort-manifest effect:

```text
queue records in the cohort:        1,794
explicitly included for training:     376
excluded after review:                 24
awaiting review (training-excluded): 1,394
```

Records outside the queue keep the previous rule: training-eligible unless a
lead is confirmed excluded.
