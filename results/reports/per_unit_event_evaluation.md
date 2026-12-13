# Per-record × per-lead × per-model event evaluation dataset

## 1. Summary

This study builds a reusable event-level evaluation dataset for ensemble-weight
research. It evaluates five core QRS detectors on every available lead of six
datasets and stores reference events, predicted events and one-to-one matches
with unit-level detection, timing, heart-rate and signal-quality metrics.

| Item | Status |
|---|---|
| Per-unit event dataset (6 datasets, 5 models, 5 streams) | completed |
| Event tables: references, predictions, matches | completed |
| Unit detection/timing/HR metrics | completed |
| Lead availability and signal quality | completed |
| Validation and reconciliation with the 56 benchmark | completed |
| Consensus or ensemble weighting | not applied (out of scope) |

No production consensus policy was modified and no model was retrained,
reconfigured or reselected.

## 2. Exact scope

### Datasets

| Dataset | Evaluation records | Lead-windows per model | Leads per record | Analysed window | Reference |
|---|---:|---:|---:|---|---|
| LUDB 1.0.1 | 40 test records | 480 | 12 | annotated span, median 7.26 s (4.61–8.18) | human QRS apex |
| MIT-BIH 1.0.0 | 48 records × 6 windows | 576 | 2 | 10 s | human beat annotation |
| INCART 1.0.0 | 75 records × 6 windows | 5,400 | 12 | 10 s | human beat annotation |
| ISP (mkv) | 475 records | 5,700 | 12 | signal span, 9.998–9.999 s | derived QRS centre |
| MIMIC-IV-ECG | 1,000 fresh records | 12,000 | 12 | 10 s | machine RR |
| PTB-XL 1.0.3 | 1,000 records / 1,000 patients | 12,000 | 12 | 10 s (`records500`) | 12SL `HR__Global` |

- LUDB uses only the YOLO-1D fold-0 test split. The annotation span is the first
  QRS onset to the last QRS offset; predictions outside it are recorded but not
  scored.
- MIT-BIH and INCART are evaluated on six 10 s windows at 0, 300, 600, 900,
  1200 and 1500 s. Windows are not independent records.
- ISP annotations are intervals in `mkv`; the beat reference is the QRS centre
  obtained with the project alpha mapping. ISP HR is therefore not fully
  independent of that mapping.
- MIMIC is 1,000 records outside the existing 5,000-record cohort (zero subject
  overlap). MIMIC-IV-ECG has no human beat annotations; machine measurements
  only.
- PTB-XL is 1,000 distinct patients, one record each, stratified by 12SL HR band
  (169 / 763 / 62 / 6 across <60, 60–100, 100–140, ≥140 bpm) and spanning all
  ten `strat_fold` groups.

### Models and streams

| Model | Streams | Notes |
|---|---|---|
| WFDB XQRS | `rpeak` | amplitude-sensitive |
| NeuroKit2 | `rpeak` | — |
| OpenECG | `rpeak`, `qrs_estimate` | both kept, never merged; one marked primary |
| YOLO-1D | `qrs_estimate` | fold-0 checkpoint |
| SemiSeg | `qrs_estimate` | — |

OpenECG's primary stream is `qrs_estimate` on LUDB/ISP/MIMIC/PTB-XL and `rpeak`
on MIT-BIH/INCART. Non-primary streams remain in the tables with
`primary_stream = false`.

### Inference coverage

The 56 cache was verified before reuse: chunk counts 4/5/15/19/200 for
LUDB/MIT-BIH/INCART/ISP/MIMIC, all Parquet files readable, call/event/signal
counts consistent, and `run.json` scope matches the provenance `config_id`.
LUDB, MIT-BIH, INCART and ISP are recomputed from that cache without new
inference.

Fresh inference for MIMIC 1,000 and PTB-XL 1,000 used five models × 12,000
lead-windows = 60,000 calls per dataset.

| Dataset | Calls | Complete | Failed | Zero detections | Model runtime |
|---|---:|---:|---:|---:|---:|
| MIMIC 1,000 | 60,000 | 60,000 | 0 | 818 (XQRS 739, others ≤26) | 1,828 s |
| PTB-XL 1,000 | 60,000 | 60,000 | 0 | 556 (XQRS 542, others ≤11) | 1,768 s |

XQRS emits no events on 6.2% of MIMIC and 4.5% of PTB-XL lead-windows. This is
the documented amplitude sensitivity of XQRS, not a failure status; those units
have no HR estimate.

OpenECG delineation is partial on about 30–40% of lead-windows in MIT-BIH,
INCART, MIMIC and PTB-XL. Its `rpeak` stream is unaffected; the `qrs_estimate`
stream contains only events that received QRS boundaries. This is why the two
OpenECG streams differ in event counts.

## 3. Event dataset design

### Tables

Output root: `results/tables/per_unit_evaluation/`. Each dataset is
partitioned into Parquet parts.

| Table | Grain | Contents |
|---|---|---|
| `manifest` | record | record id, native id, patient id, window start, duration, lead count, split, reference type |
| `lead_availability` | record × 12 standard leads | original name, available flag; missing leads exist only here |
| `signal_quality` | record × lead | fs, samples, units, unit scale, repair, amplitude/RMS/percentiles, non-finite count, flatline fraction |
| `unit_metrics` | record × lead × model × stream | unit id, statuses, reference type, window, counts, Se/PPV/F1, timing stats, HR and error |
| `reference_events` | reference beat | ref id, sample, time, label, onset/offset, matched prediction, detected flag, signed/absolute error |
| `predicted_events` | predicted event | prediction id, unit id, sample, time, confidence, matched reference, TP/FP/unreferenced/outside-window, error |
| `matches` | matched pair | unit id, ref id, pred id, signed and absolute error |
| `hr_metrics` | unit | predicted median/trace/low/high HR, reference HR, error, reason |

`confidence` is null for every row: none of the five wrappers exposes a
calibrated event confidence. Predicted event ids are stable per unit
(`<unit_id>:p<index>` over all emitted events).

### Unit identity

`unit_id = sha1(dataset|record|lead|model|stream)[:16]`, so a unit survives
merging and re-runs. Dataset, record, lead, model and stream remain explicit
columns.

### Matching

One matcher is used for all datasets:

```json
{
  "algorithm": "optimal_assignment",
  "implementation": "ecg_ml.feature_bench.metrics.match_pairs",
  "version": "optimal_assignment_v1",
  "tolerance_ms": 100.0,
  "one_to_one": true
}
```

It maximises the number of pairs, then minimises total absolute timing error.
No greedy or nearest-neighbour fallback is used. `provenance.json` records the
matcher version and the cache `config_id` per dataset.

### Analysis window

Predictions are matched only inside the reference window. Events outside it are
kept with `classification = outside_reference_window` and counted in
`n_outside_window`; they are not false positives. This matters for LUDB, where
the annotated span is shorter than the 10 s record, and at window edges for the
other datasets. In total 5,153 of 2,646,155 emitted events fall outside the
scored window.

### Missing leads

Units exist only for leads present in the source record. All 12 standard leads
always appear in `lead_availability`, so downstream weighting can distinguish a
missing lead from a zero-detection unit.

## 4. Detection results

Counts are summed over lead-windows. Se = TP/(TP+FN), PPV = TP/(TP+FP),
F1 = 2TP/(2TP+FP+FN). MIMIC and PTB-XL have no reference beats, so detection
scores are not defined there.

### LUDB (annotated span)

| Model | Stream | Units | TP | FP | FN | Se | PPV | F1 |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| XQRS | rpeak | 480 | 3,892 | 1 | 293 | 0.930 | 1.000 | 0.964 |
| NeuroKit2 | rpeak | 480 | 4,076 | 80 | 109 | 0.974 | 0.981 | 0.977 |
| OpenECG | rpeak | 480 | 4,102 | 59 | 83 | 0.980 | 0.986 | 0.983 |
| OpenECG | qrs_estimate | 480 | 4,179 | 28 | 6 | 0.999 | 0.993 | 0.996 |
| YOLO-1D | qrs_estimate | 480 | 4,183 | 18 | 2 | 1.000 | 0.996 | 0.998 |
| SemiSeg | qrs_estimate | 480 | 4,180 | 16 | 5 | 0.999 | 0.996 | 0.997 |

### MIT-BIH (10 s windows)

| Model | Stream | Units | TP | FP | FN | Se | PPV | F1 |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| XQRS | rpeak | 576 | 6,986 | 116 | 350 | 0.952 | 0.984 | 0.968 |
| NeuroKit2 | rpeak | 576 | 6,597 | 172 | 739 | 0.899 | 0.975 | 0.935 |
| OpenECG | rpeak | 576 | 6,872 | 95 | 464 | 0.937 | 0.986 | 0.961 |
| OpenECG | qrs_estimate | 576 | 6,743 | 121 | 593 | 0.919 | 0.982 | 0.950 |
| YOLO-1D | qrs_estimate | 576 | 7,242 | 103 | 94 | 0.987 | 0.986 | 0.987 |
| SemiSeg | qrs_estimate | 576 | 7,186 | 121 | 150 | 0.980 | 0.983 | 0.981 |

### INCART (10 s windows)

| Model | Stream | Units | TP | FP | FN | Se | PPV | F1 |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| XQRS | rpeak | 5,400 | 68,116 | 1,779 | 1,880 | 0.973 | 0.975 | 0.974 |
| NeuroKit2 | rpeak | 5,400 | 64,164 | 1,234 | 5,832 | 0.917 | 0.981 | 0.948 |
| OpenECG | rpeak | 5,400 | 64,317 | 1,051 | 5,679 | 0.919 | 0.984 | 0.950 |
| OpenECG | qrs_estimate | 5,400 | 65,400 | 787 | 4,596 | 0.934 | 0.988 | 0.960 |
| YOLO-1D | qrs_estimate | 5,400 | 68,834 | 939 | 1,162 | 0.983 | 0.987 | 0.985 |
| SemiSeg | qrs_estimate | 5,400 | 68,765 | 651 | 1,231 | 0.982 | 0.991 | 0.987 |

### ISP (derived QRS centres)

| Model | Stream | Units | TP | FP | FN | Se | PPV | F1 |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| XQRS | rpeak | 5,700 | 58,490 | 874 | 12,886 | 0.819 | 0.985 | 0.895 |
| NeuroKit2 | rpeak | 5,700 | 68,187 | 1,302 | 3,189 | 0.955 | 0.981 | 0.968 |
| OpenECG | rpeak | 5,700 | 65,323 | 1,495 | 6,053 | 0.915 | 0.978 | 0.945 |
| OpenECG | qrs_estimate | 5,700 | 71,256 | 351 | 120 | 0.998 | 0.995 | 0.997 |
| YOLO-1D | qrs_estimate | 5,700 | 71,080 | 1,129 | 296 | 0.996 | 0.984 | 0.990 |
| SemiSeg | qrs_estimate | 5,700 | 71,302 | 1,119 | 74 | 0.999 | 0.985 | 0.992 |

### MIMIC and PTB-XL

No reference beats exist, so TP/FP/FN, Se, PPV and F1 are undefined. The tables
report emitted and in-window event counts and mark them `unreferenced`:

| Dataset | Model | Stream | Units | Emitted | In window | Outside |
|---|---|---|---:|---:|---:|---:|
| MIMIC | XQRS | rpeak | 12,000 | 143,496 | 143,496 | 0 |
| MIMIC | NeuroKit2 | rpeak | 12,000 | 151,663 | 151,663 | 0 |
| MIMIC | OpenECG | rpeak | 12,000 | 152,363 | 152,363 | 0 |
| MIMIC | OpenECG | qrs_estimate | 12,000 | 149,232 | 149,232 | 0 |
| MIMIC | YOLO-1D | qrs_estimate | 12,000 | 156,251 | 156,251 | 17 |
| MIMIC | SemiSeg | qrs_estimate | 12,000 | 155,754 | 155,754 | 0 |
| PTB-XL | XQRS | rpeak | 12,000 | 135,196 | 135,196 | 0 |
| PTB-XL | NeuroKit2 | rpeak | 12,000 | 142,316 | 142,316 | 0 |
| PTB-XL | OpenECG | rpeak | 12,000 | 145,326 | 145,326 | 0 |
| PTB-XL | OpenECG | qrs_estimate | 12,000 | 131,165 | 131,165 | 0 |
| PTB-XL | YOLO-1D | qrs_estimate | 12,000 | 146,584 | 146,584 | 97 |
| PTB-XL | SemiSeg | qrs_estimate | 12,000 | 146,543 | 146,543 | 0 |

## 5. Lead behaviour

All-model pooled F1 by lead:

| Dataset | Strongest leads | Weakest leads |
|---|---|---|
| LUDB | V5 0.993, V6 0.990, I 0.989 | V1 0.979, aVF 0.979, III 0.979 |
| MIT-BIH | V4 0.992, II 0.978, V5 0.950 | V5 0.950, V1 0.950, V2 0.948 |
| INCART | V5 0.983, V2 0.981, V1 0.978 | aVR 0.962, aVL 0.941, I 0.929 |
| ISP | V4 0.987, V5 0.986, V3 0.986 | aVF 0.931, III 0.930, aVL 0.927 |

The pattern is consistent with the 56 benchmark: precordial leads are strongest
and INCART lead I is weakest (F1 0.929, HR MAE 3.74 bpm). Full per-lead tables
are in `summary_by_dataset_lead.csv` and
`summary_by_dataset_model_lead.csv`.

## 6. Heart-rate results

HR is the median RR interval per lead-window converted to bpm. The reference is:

- LUDB/MIT-BIH/INCART: reference-beat RR;
- ISP: derived QRS-centre RR;
- MIMIC: machine measurement RR (the acquisition algorithm's HR);
- PTB-XL: 12SL `HR__Global`.

| Dataset | Reference HR median (range) | Best model | HR n | MAE | RMSE | Bias |
|---|---|---:|---:|---:|---:|---:|
| LUDB | 64.6 (17.1–95.2) | XQRS | 440 | 0.16 | 0.40 | -0.01 |
| MIT-BIH | 74.8 (35.8–175.6) | YOLO-1D | 576 | 0.88 | 3.36 | -0.02 |
| INCART | 76.1 (38.4–162.3) | YOLO-1D | 5,373 | 0.81 | 4.78 | -0.10 |
| ISP | 73.7 (42.4–157.3) | OpenECG QRS | 5,700 | 0.38 | 1.64 | 0.09 |
| MIMIC | 75.0 (21.0–165.3) | YOLO-1D | 11,974 | 1.05 | 2.82 | 0.55 |
| PTB-XL | 71.0 (35.0–182.0) | YOLO-1D | 11,998 | 0.94 | 2.52 | 0.16 |

Full per-model HR metrics, including trace-time mean HR and low/high HR from
maximum/minimum RR, are in `summary_by_dataset_model.csv` and the `hr_metrics`
tables. MAE is pooled over units with at least three events and a non-null
reference. XQRS has fewer HR units because of zero detections.

## 7. Timing results

Pooled over matched pairs, signed error = predicted − reference (ms):

| Dataset | Model | Matches | Mean signed | Median abs | SD | p90 abs | p95 abs | Max abs |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| LUDB | XQRS | 3,892 | 8.35 | 2.00 | 17.68 | 34.00 | 36.00 | 86.00 |
| LUDB | OpenECG QRS | 4,179 | 0.38 | 5.06 | 13.27 | 23.32 | 30.51 | 79.33 |
| LUDB | YOLO-1D | 4,183 | 0.59 | 5.35 | 14.65 | 24.25 | 32.83 | 83.98 |
| MIT-BIH | XQRS | 6,986 | -1.30 | 2.78 | 18.94 | 33.33 | 41.67 | 100.00 |
| MIT-BIH | YOLO-1D | 7,242 | -8.78 | 15.02 | 25.47 | 42.59 | 56.92 | 98.76 |
| INCART | SemiSeg | 68,765 | -14.35 | 20.78 | 26.49 | 49.90 | 58.16 | 99.79 |
| INCART | OpenECG R-peak | 64,317 | 1.68 | 5.84 | 11.20 | 18.33 | 22.94 | 98.72 |
| ISP | OpenECG QRS | 71,256 | -0.88 | 6.33 | 10.70 | 17.52 | 21.90 | 90.74 |

R-peak streams are closest to human annotations; QRS-estimate and
beat-annotation matches carry systematic offsets (YOLO-1D −8.8 ms on MIT-BIH,
SemiSeg −14.4 ms on INCART). Per-unit timing distributions, including mean,
median, SD, p90, p95 and maximum, are in `unit_metrics`.

## 8. Signal quality

| Dataset | Lead-windows | Flatline >50% | Non-finite samples | Unit-scaled |
|---|---:|---:|---:|---:|
| LUDB | 480 | 0 | 0 | 0 |
| MIT-BIH | 576 | 0 | 0 | 0 |
| INCART | 5,400 | 18 | 0 | 0 |
| ISP | 5,700 | 2 | 0 | 5,700 (`mkv`) |
| MIMIC | 12,000 | 619 | 24 | 0 |
| PTB-XL | 12,000 | 3 | 0 | 0 |

MIMIC contains 619 flatline lead-windows (5.2%) and 24 with non-finite samples.
These units remain in the dataset with their quality flags so weighting can
down-weight or exclude them; they are not silently dropped. ISP stays in `mkv`
and the per-lead mV scale is recorded in `signal_quality`.

## 9. Validation and reconciliation

`experiments/58_build_event_level_evaluation.py validate` checks, per dataset:

- reference-event count per unit equals `n_ref`;
- `detected` reference rows equal `tp`;
- TP/FP predicted rows equal unit TP/FP;
- in-window and outside-window prediction counts match;
- matched reference and prediction ids are unique within each unit.

All six datasets pass. `tools/reconcile_per_unit_evaluation.py` then compares
pooled TP/FP/FN with the 56 `beat_metrics_pooled.csv` for the 24
dataset/model/stream combinations that both studies cover. Every count matches.

Two deliberate differences from the 56 tables:

1. LUDB is scored on the annotated span (median 7.26 s), matching the 56
   reference-zone convention; the 10 s record length is not the analysed
   duration.
2. Predictions outside the reference window are labelled
   `outside_reference_window` rather than discarded or counted as FP, so they
   remain available for later analysis.

## 10. Limitations

- MIMIC and PTB-XL have no human beat annotations. Detection accuracy cannot be
  computed there; HR agreement is against machine/12SL output, not a human
  reference.
- MIMIC machine RR is produced by the acquisition algorithm, so MIMIC HR
  agreement measures model-versus-machine consistency, not clinical accuracy.
- ISP reference events are derived from QRS intervals with the project alpha
  mapping; ISP HR and timing are not independent of that mapping.
- LUDB, MIT-BIH and INCART HR use beat annotations, but the windowed MIT-BIH and
  INCART units are not independent records.
- Results are single-lead per unit. They do not represent multi-lead fusion or
  consensus performance.
- Event confidence is unavailable for all five wrappers.
- XQRS zero detections on 6.2% of MIMIC and 4.5% of PTB-XL lead-windows reduce
  its HR coverage and are not normalised away.
- IKEM and the Workbench were not part of this study.

## 11. Artifacts and reproduction

Public tables (LUDB, MIT-BIH, INCART, PTB-XL) are under
`results/tables/per_unit_evaluation/{ludb,mitdb,incart,ptbxl}/`. ISP and MIMIC
row-level tables are under
`results/tables/per_unit_evaluation/local_only/{isp,mimic_eval}/` and are
gitignored. Public summaries:

```text
dataset_summary.csv
summary_by_dataset_model.csv
summary_by_dataset_lead.csv
summary_by_dataset_model_lead.csv
matching_config.json
provenance.json
```

Reproduce:

```bash
# Fresh MIMIC 1,000 and PTB-XL 1,000 inference (five core models)
conda run -n medresearch python experiments/56_all_model_all_lead.py run \
  --datasets mimic_eval,ptbxl --max-models 5 --cache-tag per_unit

# Build event tables and unit metrics
conda run -n medresearch python experiments/58_build_event_level_evaluation.py run \
  --datasets ludb,mitdb,incart,isp,mimic_eval,ptbxl

# Invariants and cross-check against the 56 aggregates
conda run -n medresearch python experiments/58_build_event_level_evaluation.py \
  validate --datasets ludb,mitdb,incart,isp,mimic_eval,ptbxl
conda run -n medresearch python tools/reconcile_per_unit_evaluation.py
```

The dataset is ready for ensemble-weight fitting: each candidate weight applies
to a `(dataset, lead_standard, model, stream)` stratum with explicit detection,
timing, HR and signal-quality columns. No weights are fitted or applied in this
study.
