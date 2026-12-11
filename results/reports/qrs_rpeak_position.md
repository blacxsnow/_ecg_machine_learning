# Empirical QRS-to-R-peak position

Read-only analysis of datasets that pair QRS onset/offset annotations with a
reference QRS fiducial. No raw signal, annotation, frozen cohort or
Experiment B artifact was modified.

## Dataset/reference compatibility

| Dataset | Records | QRS on/off | Reference peak | Peak semantics | Used for alpha |
|---|---:|---|---|---|---|
| LUDB | 200 | yes (per-lead manual annotations) | yes: QRS apex marker 'N' | QRS peak, R when positive, S/QS when negative | yes |
| ISP | 475 | yes (CSV intervals) | no | viewer 'N' is a synthetic interval midpoint; not an annotation | no |
| MIT-BIH Arrhythmia | 48 | no | yes (beat annotations) | annotator fiducial; verified here against the dominant QRS extremum | no |
| INCART | 75 | no | yes (beat annotations) | annotator fiducial; verified here against the dominant QRS extremum | no |
| MIMIC-IV-ECG (200-record pilot) | 200 | machine qrs_onset/qrs_end only | no (machine rr_interval) | machine measurement, not a human annotation | no |
| IKEM | 98,130 | no | no | ventricular_rate metadata only | no |

Only **LUDB** supports this analysis. ISP has QRS intervals but no reference
peak: the Workbench's `N` marker for ISP is a synthetic interval midpoint and
must not be treated as an annotation. MIT-BIH and INCART annotate beats but
not QRS boundaries. MIMIC supplies machine measurements, not human beat
labels. IKEM has no annotations.

### Beat-annotation semantics check

| Dataset | Records | Beats | Median |offset| | p95 |offset| | within 20 ms |
|---|---:|---:|---:|---:|---:|
| MIT-BIH | 12 | 26,332 | 2.8 ms | 11.1 ms | 96% |
| INCART | 12 | 31,007 | 7.8 ms | 27.2 ms | 82% |

The beat annotation coincides with the dominant QRS extremum within a few
milliseconds, so it is a QRS fiducial rather than an onset/offset.

## Matching audit

- LUDB records with per-lead annotations: **200**
- QRS intervals: **21,843**
- Malformed annotation triples: **141** (extra or
  incomplete annotation-stream markers; no complete QRS triple was lost)
- Peaks without an interval: **0**
- Intervals without a peak: **0**
- Intervals with more than one peak: **0**
- Apex outside its interval or non-positive duration: **0**
- Unmatched/ambiguous event table: `unmatched_ambiguous_events.csv`
  (header-only; no unmatched or ambiguous QRS events were found)
- Apex equal to the dominant QRS extremum: **9,360 / 21,843**
  (the manual QRS peak is often not the largest absolute deflection, so it
  is not safe to substitute a simple extremum detector for the annotation)

## Alpha distribution

| Statistic | Value |
|---|---:|
| n | 21,843 |
| mean | 0.419 |
| median | 0.432 |
| SD | 0.146 |
| IQR | 0.185 |
| p05 | 0.164 |
| p25 | 0.326 |
| p75 | 0.511 |
| p95 | 0.650 |

Cluster bootstrap by patient (n=200 records, 2000 replicates): median alpha **0.432** (95% CI 0.426–0.440).

Between-patient ICC(1): **0.111**.

### By lead

| Lead | n | median | mean | IQR |
|---|---:|---:|---:|---:|
| i | 1,829 | 0.467 | 0.469 | 0.100 |
| ii | 1,817 | 0.469 | 0.464 | 0.103 |
| iii | 1,815 | 0.464 | 0.444 | 0.193 |
| avr | 1,820 | 0.377 | 0.435 | 0.498 |
| avl | 1,831 | 0.448 | 0.439 | 0.159 |
| avf | 1,815 | 0.463 | 0.449 | 0.134 |
| v1 | 1,816 | 0.250 | 0.281 | 0.116 |
| v2 | 1,817 | 0.310 | 0.321 | 0.128 |
| v3 | 1,817 | 0.362 | 0.356 | 0.134 |
| v4 | 1,824 | 0.429 | 0.423 | 0.118 |
| v5 | 1,819 | 0.468 | 0.468 | 0.106 |
| v6 | 1,823 | 0.477 | 0.478 | 0.093 |

### By apex polarity

| Polarity | n | median | mean | IQR |
|---|---:|---:|---:|---:|
| positive | 20,749 | 0.436 | 0.424 | 0.178 |
| negative | 1,094 | 0.281 | 0.321 | 0.305 |

### By QRS duration

| Duration bin (ms) | n | median alpha |
|---|---:|---:|
| 36–74 | 1,713 | 0.500 |
| 74–82 | 2,522 | 0.487 |
| 82–86 | 1,786 | 0.463 |
| 86–90 | 2,170 | 0.455 |
| 90–94 | 2,308 | 0.444 |
| 94–98 | 2,070 | 0.438 |
| 98–104 | 2,595 | 0.420 |
| 104–110 | 1,895 | 0.396 |
| 110–124 | 2,545 | 0.393 |
| 124–260 | 2,239 | 0.365 |

The lead pattern is systematic: limb leads cluster near 0.46–0.47, while
V1–V3 fall to **0.25, 0.31 and 0.36**. In the right precordial leads the
annotated QRS peak is frequently an S/QS nadir, which sits earlier in the
interval. Negative-apex complexes have a median alpha of
**0.281** versus **0.436** for positive complexes. aVR is the most variable lead (IQR ≈ 0.50).
A single pooled alpha therefore hides a clinically meaningful lead effect;
lead-specific estimates are justified wherever the lead is known.

## Relation between alpha and QRS duration

Spearman correlation (beat-level): **-0.230**. Slope of the least-squares fit: **-0.00133 alpha/ms**.
The relation is weak-to-moderate and negative: wider complexes place the apex
slightly earlier in normalised terms. Duration adjustment gives only a small
MAE gain over the pooled median (11.0 vs 11.3 ms) and does not replace a
lead-specific fit.

## Estimator validation (grouped 5-fold cross-validation by patient)

| Method | n | MAE (ms) | 95% CI | Median AE | p95 AE | Bias | Within 20/40/60/80 ms |
|---|---:|---:|---|---:|---:|---:|---|
| midpoint | 21,843 | 13.1 | 12.3–13.9 | 9.0 | 35.0 | +8.6 | 77/97/99/100% |
| pooled | 21,843 | 11.3 | 10.6–12.2 | 8.3 | 31.0 | +2.0 | 84/97/99/100% |
| lead | 21,843 | 9.7 | 9.0–10.5 | 6.3 | 31.1 | +0.3 | 88/97/99/100% |
| polarity | 21,843 | 11.1 | 10.5–11.8 | 8.2 | 30.2 | +1.5 | 84/98/100/100% |
| duration | 21,843 | 11.0 | 10.3–11.8 | 8.0 | 30.5 | +0.0 | 85/98/100/100% |

The empirical median (0.432) is earlier than the midpoint, so a fixed
midpoint is systematically late: bias **+8.6 ms**, MAE **13.1 ms**.
The pooled median removes most of the bias (bias **+2.0 ms**, MAE
**11.3 ms**). Lead-specific medians give the best timing accuracy
(MAE **9.7 ms**); the gain is concentrated in V1–V3, where pooled MAE
is 20/15/12 ms but lead-specific MAE is 10/9/9 ms. Within 20 ms, the
lead-specific estimator reaches **88%** of beats versus 84% pooled and
77% midpoint.

## Figures

Local-only PNGs under `results/figures/qrs_rpeak_position/`:

- `alpha_histogram.png`
- `alpha_by_lead.png`
- `alpha_vs_duration.png`
- `alpha_by_polarity.png`
- `record_medians.png`
- `estimator_error_cdf.png`
- `example_qrs_annotations.png`

## Limitations

- Alpha is estimated on **LUDB only**. ISP, MIT-BIH and INCART cannot
  contribute because they lack one side of the pair; external validity of
  the alpha value is therefore an assumption, not a measurement.
- The LUDB `N` marker is the QRS peak, not an R wave in every lead. Negative
  complexes contribute an S/QS nadir. Results are therefore reported by
  polarity, and alpha should be read as a QRS-apex position.
- LUDB annotations are per lead and were produced by cardiologists;
  inter-annotator agreement is not available in the released data.
- Estimator validation uses grouped 5-fold cross-validation by patient: a
  held-out record is never in its fold's fit set. The downstream localisation
  task uses a separate fit on the 160 LUDB records outside the 40-record
  benchmark test split.

## Recommendation

- Use **lead-specific median alpha** where the lead is known (especially
  V1–V3); use the pooled median (0.432) for single-lead datasets such as
  ISP or MIMIC lead II, and the midpoint only as a fallback.
- Report the estimator as a **QRS-apex estimate**, not an R-peak
  annotation: in negative complexes the reference marker is an S/QS nadir.
- Do not claim dataset-independent validity beyond LUDB; the alpha value is
  measured on LUDB and applied externally as an assumption.
- Label every derived timestamp as `estimated_from_qrs`, never as an
  R-peak annotation.

