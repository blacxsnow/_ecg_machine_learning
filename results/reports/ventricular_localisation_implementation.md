# Ventricular localisation: technical implementation report

This document describes how the two read-only pipelines are implemented:
`experiments/39_qrs_rpeak_position.py` (empirical QRS-to-R-peak position) and
`experiments/40_ventricular_localisation.py` (multi-model ventricular beat
localisation and heart-rate validation), with the supporting sensitivity
analysis in `experiments/41_failure_mode_analysis.py`.

No model is trained or fine-tuned. No raw signal, source annotation, frozen
cohort, Experiment B split or completed benchmark table is modified.

---

## 1. Scope and design constraints

The implementation is an evaluation and signal-analysis pipeline, not a
clinical algorithm. Four constraints shaped every decision:

1. **Reference semantics first.** A beat annotation is not automatically an
   R-peak annotation, and a QRS boundary is not a beat. Each reference type is
   audited before use.
2. **No event inflation.** The same ventricular complex must not be counted
   once per lead or once per model. Fusion and reconciliation are explicit
   stages with retained provenance.
3. **Uncertainty is preserved.** Unmatched, ambiguous, out-of-zone and
   duration-invalid events are written to separate tables, never silently
   removed.
4. **No training.** The pipeline consumes the completed benchmark predictions.
   The only new inference is the IKEM pilot, which uses the same pretrained
   models and is explicitly labelled as evaluation-only.

Data governance: row-level MIMIC/ISP outputs and all waveform overlays are
local-only. Public artifacts are aggregate reports and LUDB-derived summaries.

---

## 2. Repository and artifact map

```text
experiments/39_qrs_rpeak_position.py          Task 1 pipeline
experiments/40_ventricular_localisation.py    Task 2 pipeline
experiments/41_failure_mode_analysis.py       sensitivity / FMEA support

results/tables/qrs_rpeak_position/            Task 1 tables (local-only)
results/tables/ventricular_localisation/      Task 2 tables (local-only)
results/figures/qrs_rpeak_position/           Task 1 figures (local-only)
results/figures/ventricular_localisation/     Task 2 figures and overlays
results/reports/qrs_rpeak_position.md         Task 1 report
results/reports/ventricular_localisation.md   Task 2 report
results/reports/ventricular_localisation_failure_modes.md
results/reports/ventricular_localisation_implementation.md  (this file)

tests/test_qrs_rpeak_position.py
tests/test_ventricular_localisation.py
```

Environment used for the recorded run:

```text
Python 3.11.15, numpy 2.4.6, scipy 1.17.1, polars 2.2.0, wfdb 4.3.1,
matplotlib 3.10.9, h5py 3.16.0, neurokit2 0.2.13, torch 2.12.0+cu130
Conda environment: medresearch
```

---

## 3. Task 1 — empirical QRS-to-R-peak position

### 3.1 Dataset audit

The audit asks which local datasets contain **both** an annotated QRS interval
and a reference peak or beat fiducial.

| Dataset | QRS on/off | Reference peak | Usable for alpha |
|---|---|---|---|
| LUDB (200 records) | per-lead manual `(`, `)`, wave markers | QRS apex marker `N` | yes |
| ISP (475 records) | CSV intervals | none | no |
| MIT-BIH (48 records) | no | beat annotations | no |
| INCART (75 records) | no | beat annotations | no |
| MIMIC-IV-ECG (200 pilot) | machine `qrs_onset`/`qrs_end` | machine `rr_interval` | no |
| IKEM (98,130 exams) | no | `ventricular_rate` metadata | no |

The ISP decision is deliberate. The Workbench ISP adapter synthesises an `N`
annotation at `(onset + offset) // 2` for display. That is not a reference
peak; using it would force alpha ≈ 0.5 by construction. The adapter remains
unchanged, but the analysis ignores the synthetic marker.

### 3.2 Annotation parsing

`parse_annotation(symbols, samples)` is a small state machine:

```text
"("           -> start a new wave, reset label/peak
"p" / "N" / "t" -> label and peak sample
")"           -> emit (label, onset, peak, offset)
```

Incomplete or doubled markers increment `malformed_triples`; completed triples
are never fabricated. The audit found 141 annotation-stream irregularities
across 2,400 lead files, with **0** unmatched peaks, **0** unmatched intervals,
**0** multi-peak intervals and **0** apexes outside their interval. The 21,843
complete QRS triples are internally consistent.

### 3.3 Beat-annotation semantics check

MIT-BIH and INCART have beat annotations but no boundaries. To verify that
their annotations are QRS fiducials rather than onsets, the pipeline compares
each beat annotation with the dominant absolute extremum in a ±60 ms window:

| Dataset | Records | Beats | Median |offset| | p95 |offset| | Within 20 ms |
|---|---:|---:|---:|---:|---:|
| MIT-BIH | 12 | 26,332 | 2.8 ms | 11.1 ms | 96% |
| INCART | 12 | 31,007 | 7.8 ms | 27.2 ms | 82% |

This supports using them as beat references, but it does **not** make them QRS
boundaries. They are never used to estimate alpha.

### 3.4 Event construction

For each LUDB record/lead/beat:

```text
D_QRS   = t_off - t_on
alpha   = (t_apex - t_on) / D_QRS
d_on    = t_apex - t_on
d_mid   = t_apex - (t_on + t_off)/2
```

Additional fields: record, patient (= record), lead, polarity
(`signal[t_apex] >= median(signal)`), apex amplitude in mV, and the offset
between the annotated apex and the largest absolute deflection in the interval.

Only **42.9%** of apexes coincide with the largest absolute deflection. The
manual marker is therefore not reproducible by a simple extremum rule, which is
why the report calls it a QRS apex rather than an R peak.

### 3.5 Descriptive statistics

- Percentiles: 5, 25, 50, 75, 95; mean, SD, IQR.
- Patient-cluster bootstrap: 2,000 resamples of the 200 records; the CI is over
  records, not beats.
- ICC(1) from a one-way random-effects decomposition to quantify between-patient
  variance.
- Spearman correlation and least-squares slope of alpha against QRS duration.
- Stratification by lead, apex polarity and duration decile.

Headline: median **0.432** (95% CI 0.426–0.440), mean 0.419, SD 0.146.
Lead medians: V1 **0.250**, V2 0.310, V3 0.362, V6 0.477. Negative apexes 0.281
versus positive 0.436.

### 3.6 Estimator validation

Five estimators are compared:

```text
midpoint        alpha = 0.5
pooled          alpha = median of training alphas
lead            alpha = per-lead median (fallback pooled)
polarity        alpha = per-polarity median (fallback pooled)
duration        alpha = clipped least-squares fit on QRS duration
```

Validation uses **grouped 5-fold cross-validation by patient**: all beats from a
record are in exactly one fold, so no patient appears in both fit and test. For
each held-out beat:

```text
t_hat = t_on + alpha_hat * D_QRS
error = t_hat - t_apex
```

Metrics: MAE, median absolute error, p95 absolute error, bias, SD and the
fraction within 20/40/60/80 ms. MAE confidence intervals use a record-level
bootstrap of the held-out errors.

Results: midpoint 13.1 ms (bias +8.6), pooled 11.3 ms (+2.0), lead-specific
9.7 ms (+0.3), polarity 11.1 ms, duration 11.0 ms. The gain from lead-specific
alpha is concentrated in V1–V3 (pooled 20/15/12 ms → lead-specific 10/9/9 ms).

### 3.7 Frozen alpha fit for Task 2

Task 2 must not fit and evaluate on the same records. A second fit is written to
`results/tables/qrs_rpeak_position/alpha_fit_excluding_benchmark_test.json`
using the **160 LUDB records outside the 40-record benchmark test split**.
Task 2 evaluates LUDB on the 40 held-out records and applies the same fit to
ISP, MIT-BIH, INCART, MIMIC and IKEM.

### 3.8 Figures

`alpha_histogram.png`, `alpha_by_lead.png`, `alpha_vs_duration.png`,
`alpha_by_polarity.png`, `record_medians.png`, `estimator_error_cdf.png`,
`example_qrs_annotations.png`.

---

## 4. Task 2 — multi-model ventricular localisation

### 4.1 Inputs and filtering

`read_predictions()` loads
`results/tables/ecg_feature_benchmark/predictions.csv` with Polars and keeps:

```text
status == "ok"
feature in {R_peak, QRS_onset, QRS_offset}
dataset in {ludb, isp, mitdb, incart, mimic}
model in {wfdb_xqrs, neurokit2, openecg, yolo1d, semiseg}
```

The baseline detectors (BioSPPy, HeartPy, GQRS) remain in the benchmark but are
excluded from the task-specific reconciliation set; they are documented as
available baselines.

### 4.2 Model families and independence

Each prediction is assigned a **family** and a **base model**:

| Model | Family (event type) | Base model |
|---|---|---|
| WFDB XQRS | `wfdb_xqrs` (R peak) | `xqrs` |
| NeuroKit2 | `neurokit2` (R peak) | `neurokit2` |
| OpenECG | `openecg_rpeak` / `openecg_est` | `openecg` |
| YOLO-1D | `yolo1d_est` (QRS estimate) | `yolo1d` |
| SemiSeg | `semiseg_est` (QRS estimate) | `semiseg` |

OpenECG's two outputs are kept separately but count **once** in consensus
support, preventing the same model from manufacturing agreement with itself.

### 4.3 Per-lead R-peak events

Every `R_peak` row becomes:

```text
kind = "rpeak"
time_ms = model timestamp
provenance = model, lead, dataset, record
```

No adjustment is applied to detector outputs; this preserves the original
timing of each model.

### 4.4 Per-lead QRS estimates

For each dataset/record/lead/model, onsets and offsets are sorted and paired
greedily:

```text
for each onset in ascending order:
    take the first unused offset > onset
    pair them
unpaired onsets/offsets are counted and written to unpaired_boundaries.csv
```

Each pair becomes:

```text
duration = offset - onset
t_est    = onset + alpha_lead * duration
kind     = "qrs_estimate"
```

`alpha_lead` is the LUDB fit for that lead (`MLII` → `ii`, `V5` → `v5`) with
the pooled median as fallback. Durations outside 30–300 ms receive
`duration_out_of_range`; they stay in `events_raw.csv` and are excluded only
from fusion. Delineator timestamps are never labelled as R peaks.

### 4.5 Cross-lead fusion

For each `(dataset, record, family)`, all lead events are clustered by
single-linkage with a 100 ms tolerance:

```text
sort events by time
start a cluster; add the next event while (t - last_t) <= 100 ms
```

Each cluster produces one fused event:

```text
time_ms  = median of member times
n_leads  = number of distinct leads
spread_ms = max(time) - min(time)
leads    = "|".join(sorted leads)
```

This is the step that prevents a 12-lead LUDB beat from becoming 12 events. It
also preserves support and spread for review.

### 4.6 Cross-model reconciliation

Fused events from different families are clustered again at 100 ms. For each
cluster, support is counted by **base model**; if OpenECG provides both an R
peak and a QRS estimate in the same cluster, the R peak is used for timing and
OpenECG counts once.

Strategies written to `events_reconciled.csv`:

| Strategy | Definition |
|---|---|
| `union` | any model |
| `consensus2` | ≥2 independent base models |
| `consensus3` | ≥3 independent base models |
| `detector_union` | any R-peak detector (XQRS, NeuroKit2, OpenECG R peak) |
| `detector_plus_rescue` | detector union + delineator-only events >100 ms from any detector event |
| `xqrs`, `neurokit2`, `openecg_rpeak`, `openecg_est`, `yolo_est`, `semiseg_est` | single-model baselines |

Per-model strategies use the fused events directly. They are **not** derived
from cross-model clusters, because that would hide every event that another
model also detected — a bug found and fixed during validation.

Every row retains `n_models`, `models`, `n_leads`, `spread_ms` and `kind`.

### 4.7 Reference matching

References are read from `references.csv` (`kind == "rpeak"`), grouped by
dataset/record/lead, and clustered across leads at 60 ms to form one reference
event per beat. Predictions are clipped to the reference annotation zone
(`zone_start_ms`, `zone_end_ms`).

Matching is one-to-one greedy nearest-neighbour within 100 ms:

```text
for each reference beat:
    choose the nearest unused prediction within tolerance
    matched -> TP with signed timing error
unmatched references -> FN
unmatched predictions -> FP
```

No prediction is reused, and no ambiguous match is forced beyond the tolerance.
Metrics: sensitivity, PPV, F1, bias, MAE, median absolute error, p95. Per-record
rows are retained for bootstrap and review.

### 4.8 Heart-rate estimation

For sorted ventricular event times:

```text
RR_i = t_{i+1} - t_i
HR_i = 60 / RR_i
recording HR = 60 / median(RR)
instantaneous mean HR = mean(60 / RR_i)
```

The two recording-level definitions are reported separately. Three edge
policies are computed from the same event list:

```text
all          all events
drop_edges   drop the first and last event
trim_0_5s    drop events within 0.5 s of the window edges
```

Physiological flags are assigned, never applied as exclusions:

```text
frequent_rr_below_0.30s
frequent_rr_above_2.0s
no RR (fewer than two events)
```

### 4.9 Reference HR

- **MIMIC**: `machine_measurements.csv` `rr_interval` (msec) joined by
  `study_id` through the local-only cohort map; `HR = 60000 / rr_interval`.
  This is a machine measurement, not a human consensus.
- **MIT-BIH / INCART / LUDB**: HR derived from reference beat/apex times.
- **IKEM**: `ventricular_rate` metadata plus a 200-exam pilot.

Agreement is reported as MAE, RMSE, bias and 95% limits of agreement
(`bias ± 1.96 SD`); Pearson r is supplementary.

### 4.10 IKEM pilot

The completed benchmark has no IKEM predictions. To avoid a new benchmark, the
pilot samples 200 exams with a plausible `ventricular_rate`, reads their int16
tracings lazily from HDF5, converts to mV with 4.88 µV/LSB, and runs XQRS and
NeuroKit2 on all 8 leads. Events are fused across leads and reconciled with the
same code path. The reference is metadata only; the pilot is not the full
98,130-exam namespace.

### 4.11 Consensus analysis

For annotated datasets, every `union` event is matched to the reference and
precision is computed by support level. This tests whether agreement predicts
reliability instead of assuming majority voting is optimal.

### 4.12 Visualisation

For the 200-record MIMIC pilot and selected annotated records:

- **Full-recording plot**: 0.2 s grid, waveform, QRS shading (YOLO), model
  markers, RR labels, HR in the title, fs and duration.
- **Focused-beat plot**: 0.1 s grid. The target is a real interior consensus
  beat nearest the recording midpoint, never the median of an even event list.
  The window runs from the **T-end of the previous beat** to the **P-onset of
  the next beat** (YOLO boundaries), with RR-midpoint fallback and a 0.5–2.5 s
  clamp. It therefore contains exactly one full P–QRS–T complex.
- Coincident detections are drawn as **one narrow vertical lane per model**
  (`draw_strategy_sticks`), and a model-by-time strip below the waveform lists
  every strategy as a separate row. This replaces vertically offset markers,
  which hid models that agreed at the same sample.

`manual_review_candidates.csv` lists records with low consensus F1, large
machine-HR disagreement, missing RR, physiology flags, cross-strategy event
count disagreement, or isolated NeuroKit2 P/T events.

---

## 5. Parameters

| Parameter | Value | Rationale |
|---|---:|---|
| Beat matching tolerance | 100 ms | benchmark convention; supports wide QRS |
| Cross-lead fusion tolerance | 100 ms | covers inter-lead latency; swept in failure analysis |
| Reference cross-lead clustering | 60 ms | LUDB per-lead apex jitter |
| QRS duration valid range | 30–300 ms | excludes pairing errors without dropping wide complexes |
| Alpha fit | LUDB 160 records | excludes 40 benchmark test records |
| Bootstrap replicates | 2,000 | record-level uncertainty |
| CV folds | 5, grouped by patient | no patient leakage |
| Physiological RR limits | 0.30–2.0 s | flags, not exclusions |
| Seed | 20261211 | reproducibility |

---

## 6. Output inventory

Task 1:

```text
ludb_qrs_alpha_events.csv          one row per annotated QRS
annotation_matching_audit.json     unmatched/ambiguous/invariant counts
stats_overall.json                 percentiles, bootstrap, ICC, correlation
alpha_by_lead.csv / _polarity / _duration
record_medians.csv
estimator_validation.csv           per-beat held-out errors
estimator_summary.csv              MAE/p95/bias/within-tolerance
alpha_fit_excluding_benchmark_test.json
alpha_split_manifest.csv
beat_annotation_semantics.csv
```

Task 2:

```text
dataset_reference_matrix.csv
events_raw.csv                     111,880 model-lead events
events_fused.csv                   83,947 cross-lead events
events_reconciled.csv              178,193 event-strategy rows
unpaired_boundaries.csv
record_rr_hr.csv                   RR/HR per record/strategy/policy
rpeak_detection_metrics.csv        aggregate reference metrics
rpeak_metrics_by_record.csv        per-record TP/FP/FN/timing
hr_reference_comparison.csv        MAE/RMSE/bias/LoA/r
consensus_agreement.csv            support vs precision
physiological_qc.json
manual_review_template.csv
manual_review_candidates.csv
overlay_index.csv
failure_*.csv                      sensitivity analyses (script 41)
```

Figures: seven Task 1 figures; Task 2 strategy F1, agreement precision, HR
error by dataset, Bland–Altman, and 211 record overlays (422 PNGs, full and
focused).

---

## 7. Validation performed

- **Unit tests**: 10 tests for annotation parsing, percentiles, ICC, alpha
  fitting/prediction, interval pairing, clustering, matching, RR/HR, edge
  policies, fusion, reconciliation and lead mapping.
- **End-to-end row counts**: 111,880 raw events → 83,947 fused → 178,193
  event-strategy rows; 29 aggregate detection rows; 44 HR comparison rows.
- **Reference sanity**: zone clipping, one-to-one matching, no forced matches.
- **Independent checks**: clinical/physiological amplitudes, LUDB QRS durations,
  MIMIC unit/sentinel audit, ISP `mkv` resolution.
- **Failure analysis**: tolerance sweep, alpha sensitivity, edge policy,
  record bootstrap, zone coverage, lead/polarity confounding, duration
  outliers.

Bugs found and fixed during validation:

1. **Per-model strategies were derived from cross-model clusters**, hiding
   every event also detected by another model (XQRS appeared to have 89/3,668
   detections on MIT-BIH instead of 3,595). Fixed by emitting per-model
   strategies from the fused per-model events.
2. **LUDB PPV was computed without the reference zone**, so detections outside
   the annotated window were false positives (PPV ≈ 0.67). Fixed with
   benchmark-consistent zone clipping (PPV 0.95–1.00).
3. **XQRS family naming mismatch** (`wfdb_xqrs` vs `xqrs`) removed XQRS from the
   comparison. Fixed with an explicit family-to-strategy map.
4. **Overlay marker overlap** hid agreement; fixed with model lanes and a
   model-by-time strip.
5. **Focus window centred between beats** when the consensus list had an even
   length (median of two beats), hiding the true QRS. Fixed by selecting an
   actual interior beat and using T-end→P-onset boundaries.
6. **Single-detector P/T oversensing** was invisible in the candidate list;
   `mimic_0189` is now flagged via event-count disagreement and isolated-P/T
   rules.

---

## 8. Reproducibility

```bash
conda run -n medresearch python experiments/39_qrs_rpeak_position.py
conda run -n medresearch python experiments/40_ventricular_localisation.py \
  --ikem-pilot 200 --overlays
conda run -n medresearch python experiments/41_failure_mode_analysis.py
conda run -n medresearch python -m pytest -q \
  tests/test_qrs_rpeak_position.py tests/test_ventricular_localisation.py
```

Inputs are the completed benchmark tables, the local datasets and the frozen
alpha fit. No command writes to a dataset, annotation file, cohort manifest or
Experiment B artifact.

---

## 9. Limitations

The implementation measures what the references and models allow. It does not
establish clinical validity. The principal limitations — QRS apex semantics,
LUDB-only alpha, machine-only MIMIC reference, short windows, correlated
models and edge cases — are analysed quantitatively in
`results/reports/ventricular_localisation_failure_modes.md`.
