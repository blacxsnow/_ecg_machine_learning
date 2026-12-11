# Ventricular localisation: failure-mode analysis

Deep failure-mode analysis of the two read-only pipelines:
`experiments/39_qrs_rpeak_position.py` and
`experiments/40_ventricular_localisation.py`. The analysis quantifies
sensitivity to the main analytical choices and documents failure classes,
evidence, detection and mitigation. No data or model is modified.

## 1. Failure taxonomy and severity

| Class | Failure | Severity | Likelihood | Main detection |
|---|---|---|---|---|
| A | Reference peak is not an R wave in every lead | High | Certain | polarity split |
| B | QRS boundaries are not R peaks | High | Certain | `qrs_estimate` label |
| C | Alpha transfer from LUDB to other datasets | High | Likely | dataset-stratified validation |
| D | Onset/offset mispairing | High | Possible | duration/QC flags |
| E | Cross-lead fusion merges or splits beats | Medium | Possible | `n_leads`, `spread_ms` |
| F | Consensus counts correlated models as independent | High | Possible | base-model support |
| G | Greedy matching at window edges | Medium | Likely | tolerance sweep |
| H | Missed or extra beat halves/doubles HR | High | Possible | RR flags, agreement |
| I | Machine MIMIC RR is treated as ground truth | High | Certain | reference-type labels |
| J | Short 10 s windows make HR unstable | Medium | Certain | edge-policy comparison |
| K | Amplitude/unit errors suppress detections | High | Dataset-specific | unit audit, QC |
| L | Selection/leakage between fit and evaluation | High | Controlled | grouped split |

## 2. Reference and annotation failures

### 2.1 The reference peak is a QRS apex, not always an R wave

LUDB `N` is the manually determined QRS peak. Only 9,360 / 21,843 apexes
(42.9%) coincide with the largest absolute deflection in the interval, and
1,094 (5.0%) are negative. The lead gradient persists within positive
complexes (V1 0.255 → V6 0.477), so it is not only a polarity effect;
negative complexes shift earlier still:

| Lead | n | negative | median positive | median negative | median all |
|---|---:|---:|---:|---:|---:|
| i | 1829 | 1% | 0.467 | 0.467 | 0.467 |
| ii | 1817 | 2% | 0.471 | 0.190 | 0.469 |
| iii | 1815 | 11% | 0.468 | 0.410 | 0.464 |
| avr | 1820 | 8% | 0.377 | 0.376 | 0.377 |
| avl | 1831 | 3% | 0.450 | 0.333 | 0.448 |
| avf | 1815 | 6% | 0.468 | 0.310 | 0.463 |
| v1 | 1816 | 9% | 0.255 | 0.191 | 0.250 |
| v2 | 1817 | 7% | 0.312 | 0.217 | 0.310 |
| v3 | 1817 | 5% | 0.365 | 0.215 | 0.362 |
| v4 | 1824 | 4% | 0.432 | 0.157 | 0.429 |
| v5 | 1819 | 3% | 0.468 | 0.459 | 0.468 |
| v6 | 1823 | 3% | 0.477 | 0.489 | 0.477 |

Failure: treating alpha as the position of an R wave overstates the
physiological meaning in V1–V3 and in negative complexes. Mitigation: label
derived times `qrs_estimate` and stratify by lead/polarity.

### 2.2 ISP has no reference peak

The Workbench ISP adapter synthesises `N` at the interval midpoint:
`mid = (onset + offset) // 2`. That value is a display convenience, not an
annotation. Any analysis that reads the viewer's annotations as reference
peaks would estimate alpha ≈ 0.5 by construction. ISP is therefore excluded
from the alpha fit; only its QRS boundaries are used in the benchmark.

### 2.3 Zone clipping

LUDB annotations cover a sub-window of the 10 s record. Predictions outside
that window cannot be scored and are excluded, matching the benchmark. The
effect is large: without clipping, LUDB consensus PPV falls from 0.970 to
about 0.67 because edge detections become false positives. This is correct
for supervised scoring but hides edge behaviour. Failure: comparing
unclipped predictions with clipped references. Mitigation: always carry
`zone_start_ms`/`zone_end_ms` and report out-of-zone detections separately.

Out-of-zone event rates:

| Dataset | Strategy | Events | Outside zone | Fraction |
|---|---|---:|---:|---:|
| mitdb | consensus2 | 3,587 | 0 | 0.0% |
| mitdb | xqrs | 3,595 | 0 | 0.0% |
| mitdb | union | 3,792 | 0 | 0.0% |
| incart | consensus2 | 5,778 | 0 | 0.0% |
| incart | xqrs | 5,833 | 0 | 0.0% |
| incart | union | 6,073 | 0 | 0.0% |
| ludb | consensus2 | 462 | 101 | 21.9% |
| ludb | xqrs | 421 | 80 | 19.0% |
| ludb | yolo_est | 445 | 92 | 20.7% |
| ludb | union | 519 | 133 | 25.6% |

## 3. Alpha-transfer failure

Alpha is measured on LUDB and applied to ISP, MIT-BIH, INCART and MIMIC.
Recomputing delineator event times with midpoint (0.5), pooled (0.432) and
lead-specific alpha shows how much the choice matters:

| Dataset | Model | Alpha | F1 | MAE (ms) |
|---|---|---|---:|---:|
| ludb | yolo1d | midpoint | 0.996 | 6.4 |
| ludb | yolo1d | pooled | 0.996 | 4.5 |
| ludb | yolo1d | lead | 0.996 | 4.4 |
| ludb | semiseg | midpoint | 1.000 | 22.7 |
| ludb | semiseg | pooled | 1.000 | 22.6 |
| ludb | semiseg | lead | 1.000 | 22.5 |
| ludb | openecg | midpoint | 0.993 | 6.7 |
| ludb | openecg | pooled | 0.993 | 4.4 |
| ludb | openecg | lead | 0.993 | 4.3 |
| mitdb | openecg | midpoint | 0.952 | 6.1 |
| mitdb | openecg | pooled | 0.952 | 8.9 |
| mitdb | openecg | lead | 0.952 | 6.5 |
| incart | openecg | midpoint | 0.968 | 4.8 |
| incart | openecg | pooled | 0.969 | 7.6 |
| incart | openecg | lead | 0.968 | 5.2 |

The direction is **not uniform**. On LUDB the pooled/lead alpha reduces
YOLO and OpenECG timing MAE (6.4 → 4.4 ms), but on MIT-BIH and INCART
OpenECG the midpoint is better (6.1 vs 8.9 ms; 4.8 vs 7.6 ms). Alpha
depends on the delineator's boundary convention, not only on the patient.
Failure: transferring one alpha to every model/dataset silently shifts
timestamps (up to ~15 ms for a 100 ms QRS). Mitigation: fit alpha per
dataset and delineator when paired annotations exist; otherwise report the
midpoint and pooled alternatives and their sensitivity.

## 4. Matching-tolerance failure

Beat metrics depend on the matching tolerance. The sweep below shows F1 for
25–200 ms; a strategy that looks best at 100 ms can lose or gain at other
tolerances.

| Dataset | Strategy | 25 ms | 50 ms | 100 ms | 200 ms |
|---|---|---:|---:|---:|---:|
| mitdb | consensus2 | 0.965 | 0.984 | 0.986 | 0.986 |
| mitdb | xqrs | 0.919 | 0.975 | 0.984 | 0.985 |
| mitdb | openecg_est | 0.914 | 0.941 | 0.944 | 0.945 |
| incart | consensus2 | 0.952 | 0.985 | 0.988 | 0.989 |
| incart | xqrs | 0.882 | 0.952 | 0.981 | 0.986 |
| incart | openecg_est | 0.956 | 0.968 | 0.968 | 0.969 |
| ludb | consensus2 | 0.968 | 0.979 | 0.985 | 0.985 |
| ludb | xqrs | 0.970 | 0.984 | 0.984 | 0.984 |
| ludb | yolo_est | 0.976 | 0.993 | 0.996 | 0.996 |
| ludb | openecg_est | 0.973 | 0.993 | 0.993 | 0.993 |

The ranking is stable at 100–150 ms but not at 25 ms: strict tolerances
penalise wide-complex and boundary events. Failure: quoting a single
tolerance without a sweep. Mitigation: report the tolerance and the sweep.

## 5. Heart-rate failure modes

### 5.1 Edge policy

| Dataset | Strategy | Policy | n | MAE (bpm) | Bias |
|---|---|---|---:|---:|---:|
| mimic | consensus2 | all | 200 | 1.00 | +0.35 |
| mimic | consensus2 | drop_edges | 200 | 1.10 | +0.56 |
| mimic | consensus2 | trim_0_5s | 200 | 1.15 | +0.50 |
| mitdb | consensus2 | all | 288 | 0.74 | -0.45 |
| mitdb | consensus2 | drop_edges | 288 | 1.29 | -0.43 |
| mitdb | consensus2 | trim_0_5s | 288 | 1.17 | -0.48 |
| incart | consensus2 | all | 450 | 1.14 | -0.26 |
| incart | consensus2 | drop_edges | 450 | 2.59 | -0.66 |
| incart | consensus2 | trim_0_5s | 450 | 2.98 | +0.52 |
| ludb | consensus2 | all | 40 | 3.22 | +2.84 |
| ludb | consensus2 | drop_edges | 40 | 3.61 | +3.20 |
| ludb | consensus2 | trim_0_5s | 40 | 4.19 | +3.68 |

These rows use the **unclipped** record-level events. With benchmark zone
clipping, LUDB consensus ≥2 MAE is 1.94 bpm; the unclipped value is
3.22 bpm. Zone handling is therefore a first-order failure mode, not a
detail. The edge policy also changes the estimate: dropping the first and
last events removes genuine beats without replacing them and is not a
harmless cleaning step. Report all three policies.

### 5.2 Missed and extra beats

One missed beat doubles the local RR and halves the instantaneous HR; one
extra detection halves RR and doubles HR. On MIT-BIH the union strategy
adds ~3% predictions and widens the HR limits of agreement; on MIMIC the
union LoA reach −20 to +23 bpm while consensus ≥2 stays near −4 to +4.
A single MIMIC record produced a +145 bpm difference with union. These are
not random noise: they are duplicate or missed ventricular complexes.
Mitigation: RR plausibility flags (`RR < 0.30 s`, `RR > 2.0 s`), agreement
support and manual review of flagged records.

### 5.3 Physiological reality

Bradycardia, tachycardia, AF, ectopy and pacing produce genuine short/long
RR intervals. Automatic exclusion would delete true physiology. The pipeline
therefore flags but never drops them; the manual review queue separates
technical failures from real rhythm changes.

### 5.4 Tall P/T oversensing (`mimic_0189`)

A low-amplitude QRS can be smaller than its T wave. In `mimic_0189` the R
amplitude is ~0.24 mV and the T wave is also ~0.24 mV. NeuroKit2 detects
20 events: **1 QRS, 9 P waves and 10 T waves**. The delineators and the
consensus detect the 10 true QRS complexes.

| Strategy | Events | HR (bpm) | Reference |
|---|---:|---:|---:|
| consensus2 | 10 | 59.3 | 58.0 (machine `rr_interval`) |
| NeuroKit2 | 20 | 119.5 | |
| detector_union | 29 | 200.2 | |

`detector_union` is the union of R-peak detectors and inherits the P/T
events. The RR flag `frequent_rr_below_0.30s` catches the union, but
NeuroKit2 alone is not flagged because its median RR is ~0.50 s and looks
like sinus tachycardia. This case is why consensus ≥2 is the default and
why single-detector HR needs a P/T-oversensing check. The record is now a
high-priority manual-review candidate through the event-count disagreement
and isolated-P/T rules.

The focused overlay now windows from the T-end of the previous beat to the
P-onset of the next beat, so exactly one full P-QRS-T complex is shown; the
old median-of-events window could land between beats and hide the true QRS.

## 6. Model and fusion failure modes

### 6.1 Correlated models

OpenECG contributes both R peaks and boundaries. Counting both as
independent support would manufacture consensus. The implementation counts
base models (`openecg` once) and keeps the R-peak output when both exist.
Residual risk: all models share training data (LUDB/ISP/QTDB), so agreement
can reflect shared bias rather than independent evidence.

### 6.2 Cross-lead fusion

Single-linkage at 100 ms can chain across leads with late activation (wide
bundle-branch block, ventricular beats) and merge two complexes. It can also
split one complex when lead latencies exceed the tolerance. `n_leads` and
`spread_ms` are retained so suspicious clusters can be inspected. Mitigation:
per-record tolerance and review of low-support, high-spread events.

### 6.3 QRS pairing

Delineator onsets and offsets are paired greedily. A missed offset can pair
an onset with the next beat, producing a long interval. Duration outside
30–300 ms is flagged and excluded from fusion, but retained in the raw table.
Observed outlier rates:

| Dataset | Model | QRS events | Duration outliers | Fraction |
|---|---|---:|---:|---:|
| incart | openecg | 5,874 | 346 | 5.89% |
| isp | openecg | 6,029 | 62 | 1.03% |
| isp | semiseg | 6,044 | 0 | 0.00% |
| isp | yolo1d | 6,051 | 0 | 0.00% |
| ludb | openecg | 4,519 | 138 | 3.05% |
| ludb | semiseg | 5,187 | 1 | 0.02% |
| ludb | yolo1d | 5,191 | 0 | 0.00% |
| mimic | openecg | 2,672 | 133 | 4.98% |
| mimic | semiseg | 2,623 | 1 | 0.04% |
| mimic | yolo1d | 2,648 | 0 | 0.00% |
| mitdb | openecg | 3,512 | 201 | 5.72% |

## 7. Statistical uncertainty

Patient-cluster bootstrap of F1 (2,000 resamples of records):

| Dataset | Strategy | Records | F1 | 95% CI |
|---|---|---:|---:|---|
| mitdb | consensus2 | 288 | 0.986 | 0.983–0.989 |
| mitdb | xqrs | 288 | 0.984 | 0.979–0.988 |
| incart | consensus2 | 450 | 0.988 | 0.985–0.991 |
| incart | xqrs | 450 | 0.981 | 0.976–0.987 |
| ludb | consensus2 | 40 | 0.985 | 0.963–1.000 |
| ludb | xqrs | 40 | 0.984 | 0.955–1.000 |

LUDB has only 40 benchmark test records, so its narrow-looking intervals
still hide record-level heterogeneity; MIT-BIH/INCART have 288/450 windows
from 48/75 patients. Beats within a record are not independent; all CIs
resample records, not beats.

## 8. Data, unit and calibration failures

- ISP `mkv` is microvolts; reading it as millivolts would inflate amplitudes
  1000× and change amplitude-sensitive detectors.
- MIMIC `-32768`/NaN sentinels are missing data, not rails. They are
  reclassified as `nonfinite` and auto-screened.
- IKEM is int16 with 4.88 µV/LSB; the pilot converts to mV. XQRS remains
  amplitude-sensitive and produced a +12 bpm bias on IKEM.
- MIMIC `rr_interval` is a machine measurement. It is used only as a
  recording-level reference of its documented type, never as a beat label.

## 9. Visualisation failure modes

- Markers at the same timestamp overlap; the focused plots offset models
  vertically so agreement is visible.
- Full plots use a 0.2 s grid and focused plots 0.1 s; RR labels are printed
  so intervals can be read from coordinates rather than screen distance.
- Dense traces can show WebGL raster gaps at ~10 samples/pixel; Fast
  overview uses SVG min/max decimation.

## 10. What would change the conclusions

- A dataset with paired QRS boundaries and R peaks outside LUDB: would test
  whether alpha ≈ 0.43 and the V1–V3 gradient generalise.
- Beat-level adjudication of MIMIC: would replace the machine RR reference.
- Pacing/wide-QRS strata: may require a separate alpha and fusion tolerance.
- Full IKEM inference: the 200-exam pilot is not the 98k namespace.

## 11. Residual risk statement

The pipeline is reproducible and internally consistent, but it does not
establish clinical validity. The main residual risks are alpha transfer,
machine-only MIMIC references, short-window HR, correlated models and
unreviewed edge cases. The appropriate use is research-grade event
localisation with explicit uncertainty and manual review, not autonomous
rhythm interpretation.

