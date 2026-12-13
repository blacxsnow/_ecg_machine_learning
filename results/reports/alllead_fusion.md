# All-lead fusion benchmark: INCART and MIT-BIH (Part A)

Evaluation-only. No model was retrained; frozen checkpoints were run read-only.

## Selection and scope

Deterministic selection (seed 20261213): 20 records per dataset from
`ds.incart_records()` (75) and `ds.mit_records()` (48), sorted then shuffled.
Records were split 12 fit / 4 validation / 4 test for lead-subset selection.

| Dataset | Records | Duration per record | Windows | Leads | Reference |
|---|---:|---|---:|---|---|
| INCART | 20 | full 1,800 s | 6 × 10 s at 0/300/600/900/1200/1500 s | 12 | beat annotations |
| MIT-BIH | 20 | full 1,805.56 s | 6 × 10 s at 0/300/600/900/1200/1500 s | 2 per record (MLII + V1/V5/…) | beat annotations |

Totals: 240 record-windows, 1,680 lead-windows, 8,400 model calls. All calls
returned `ok` (122,823 event rows). Measured model runtime was 265 s
(INCART 230.6 s, MIT-BIH 34.8 s); wall clock was about 13 min including WFDB
reads and model loading.

Models: XQRS, NeuroKit2, OpenECG (R-peak and QRS-boundary estimate),
YOLO-1D, SemiSeg (QRS-boundary estimate). Boundary estimates are converted to
beat centres with the project alpha mapping; they are reported as
`qrs_estimate`, never as validated R-peaks. Matching tolerance is 100 ms
one-to-one.

## Per-lead performance (INCART, 1,508 reference beats)

Best and worst lead per model by F1:

| Model | Stream | Best lead | F1 | Worst lead | F1 |
|---|---|---|---:|---|---:|
| XQRS | rpeak | V3 | 0.991 | I | 0.866 |
| NeuroKit2 | rpeak | V3 | 0.977 | I | 0.889 |
| OpenECG | rpeak | V5 | 0.971 | I | 0.775 |
| YOLO-1D | qrs_estimate | V1 | 0.993 | I | 0.876 |
| SemiSeg | qrs_estimate | V3 | 0.998 | I | 0.914 |

Precordial leads V1–V5 are consistently the strongest; **lead I is the worst
lead for every model**. The mechanism is T-wave oversensing: across the 20
records, lead-level T-wave events (150–500 ms after a reference beat, >100 ms
from any beat) are concentrated in lead I:

| Model | Lead-level T-wave events |
|---|---:|
| XQRS | 444 |
| OpenECG | 324 |
| YOLO-1D | 206 |
| NeuroKit2 | 110 |
| SemiSeg | 108 |

563 of the 1,324 lead-level T-wave events occur on lead I, 194 on aVR and 178
on aVL. This directly confirms the earlier V4-like concern: adding leads adds
T-wave false events, and it is worst in the limb leads.

## Within-model cross-lead fusion (test split)

| Model | Stream | All-lead union F1 | Cross-lead ≥2 F1 | Best-N F1 (N, leads) |
|---|---|---:|---:|---|
| XQRS | rpeak | 0.858 | 0.941 | **0.987** (2: V4, V3) |
| NeuroKit2 | rpeak | 0.945 | 0.964 | **0.971** (1: V3) |
| OpenECG | qrs_estimate | 0.937 | 0.988 | **0.980** (6: V3, aVF, III, V4, V1, II) |
| OpenECG | rpeak | 0.925 | 0.965 | **0.983** (4: V4, V5, aVF, V1) |
| YOLO-1D | qrs_estimate | 0.955 | 0.982 | **0.983** (2: V4, aVF) |
| SemiSeg | qrs_estimate | 0.965 | 0.988 | **0.997** (1: V3) |

All-lead union reaches sensitivity 0.99–1.00 but precision collapses (XQRS PPV
0.754; YOLO 0.915; SemiSeg 0.933). Requiring agreement in at least two leads
restores most of the precision. Selecting a small lead subset on validation is
best for every model; **SemiSeg reaches 0.997 on V3 alone**, XQRS 0.987 on
{V4, V3}, YOLO 0.983 on {V4, aVF}.

MIT-BIH (two leads, no precordial choice):

| Model | All-lead F1 | Best-N F1 |
|---|---:|---:|
| XQRS | 0.987 | 0.986 (MLII) |
| NeuroKit2 | 0.913 | 0.913 (V5) |
| OpenECG rpeak | 0.986 | 0.989 (3) |
| OpenECG qrs | 0.926 | 0.926 (2) |
| YOLO-1D | 1.000 | 1.000 (MLII) |
| SemiSeg | 1.000 | 1.000 (2) |

## Consensus and HR (test split)

| Dataset | Strategy | Se | PPV | F1 | HR MAE (all windows) |
|---|---|---:|---:|---:|---:|
| INCART | core lead (II) consensus2 | 1.000 | 0.997 | **0.998** | **0.48 bpm** |
| INCART | all-lead consensus2 | 1.000 | 0.897 | 0.946 | 3.74 |
| INCART | all-lead consensus2, ≥2 leads | 1.000 | 0.912 | 0.954 | 2.52 |
| INCART | all-lead consensus3 | 0.997 | 0.941 | 0.968 | 2.12 |
| INCART | all-lead consensus3, ≥2 leads | 0.997 | 0.947 | 0.971 | — |
| MIT-BIH | core lead consensus2 | 1.000 | 1.000 | 1.000 | 0.49 |
| MIT-BIH | all-lead consensus2 | 1.000 | 1.000 | 1.000 | 1.37 |

**All-lead fusion as implemented degrades the consensus on INCART.** The core
single-lead consensus2 reaches F1 0.998 and HR MAE 0.48 bpm; the all-lead
variant reaches F1 0.946 and HR MAE 3.74 bpm. MIT-BIH is unaffected because it
has only two leads.

## Recovered beats and introduced false events

Comparing all-lead consensus2 against core-lead consensus2 on the same 1,680
lead-windows:

- **8 reference beats recovered** (all missed on the scored lead): INCART I54
  four beats at 600 s, I20 one beat at 9.992 s, MIT-BIH 203 two beats.
- **215 consensus2 events introduced** that match no reference beat.
  148 of the 215 are T-wave-timed.

Introduced false events by cross-lead support:

| Leads | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Events | 49 | 56 | 29 | 19 | 11 | 3 | 6 | 3 | 1 | 1 | 4 | 6 |

Fifteen false events are supported by **six or more leads**: cross-lead
agreement is not proof of a ventricular beat when the event is a T wave.

Cross-lead fragmentation is negligible: at most 4 of 1,508 beats produce more
than one cluster per model (SemiSeg), so duplicate beats do not explain the
false events.

## The eight previously missed beats

All eight are recovered by all-lead fusion (consensus2 and consensus3):

| Beat | XQRS | NK2 | OpenECG | YOLO-1D | SemiSeg | Consensus2 |
|---|---|---|---|---|---|---|
| MIT-BIH 205 303.200 | 1 | 1 | 1 | 1 | 1 | 1 |
| INCART I05 904.988 | 1 | 1 | 1 | 1 | 1 | 1 |
| INCART I63 1.837 | 1 | 1 | 1 | 1 | 1 | 1 |
| INCART I54 8.027 | 1 | 1 | 1 | 1 | 1 | 1 |
| INCART I08 1206.451 | 1 | 1 | 1 | 1 | 1 | 1 |
| INCART I31 309.058 | 1 | 1 | 1 | 1 | 1 | 1 |
| INCART I43 606.658 | 1 | 1 | 1 | 1 | 1 | 1 |
| INCART I54 606.689 | 0 | 1 | 1 | 1 | 1 | 1 |

(1 = fused or consensus event within 100 ms of the beat, using all leads.)

## Clustering span audit and matching

Cross-lead fusion retains single-link clustering with a 100 ms timestamp
tolerance. That is a de-duplication mechanism, not a claim that all members
belong to one physiological event, so every cluster now records its span and a
`span_flagged` bit.

Measured on this benchmark (19,445 clusters):

| Quantity | Value |
|---|---:|
| Clusters with span > 100 ms | 322 (1.66 %) |
| Maximum span | 626.5 ms |
| Clusters bridging two reference beats | 0 |
| Clusters mixing matched and unmatched members | 128 |

A bounded-span alternative (split when max-min > 100 ms) adds 333 clusters and
lowers INCART precision/F1 because it stops absorbing duplicate lead detections:

| Model | Single-link F1 | Bounded F1 | Extra FP |
|---|---:|---:|---:|
| XQRS | 0.8890 | 0.8543 | +138 |
| NeuroKit2 | 0.9433 | 0.9184 | +85 |
| SemiSeg | 0.9642 | 0.9569 | +25 |
| YOLO-1D | 0.9396 | 0.9314 | +28 |

Single-link is therefore retained, with the span audit written to
`cluster_span_audit.csv`. No cluster bridged two annotated beats in this sample.

Event matching now uses the shared optimal matcher from
`ecg_ml/feature_bench/metrics.py` (maximum cardinality, then minimum total
timing error). Re-evaluation of these 1,440 streams produced zero TP/FP/FN
changes, so the published metrics are unchanged.

## Findings

1. **Precordial leads are the best single leads**; lead I is the worst and
   drives most T-wave false events.
2. **All-lead union is not fusion**: it inflates sensitivity to ~1.0 and PPV
   down to 0.75–0.93. Requiring ≥2-lead agreement recovers most precision.
3. **Validation-selected small lead subsets beat all leads** for every model:
   SemiSeg V3 (0.997), XQRS {V4,V3} (0.987), YOLO {V4,aVF} (0.983).
4. **The core single-lead consensus2 remains the best consensus** on INCART
   (F1 0.998, HR 0.48 bpm); all-lead consensus is worse on both.
5. The eight historical misses are all recoverable, but the cost is 215 false
   events, 148 of them T waves, some supported by up to 12 leads.
6. MIT-BIH gains little from its second lead; both-lead and MLII-only results
   are within 0.01 F1 for the R-peak models.

## Recommendation for review

- **Do not adopt all-lead fusion in the core on this evidence.** It recovers
  8 beats but adds 215 false events and worsens HR fourfold on INCART.
- A dataset-agnostic next step is a **measured lead-quality/consistency gate**
  (exclude leads whose T-wave rate and noise proxy are high, e.g. lead I) plus
  the T-wave guard from the filter study, rather than fusing every lead.
- The validation-selected best-N results are an upper bound, not a deployable
  rule: N and the lead subset were chosen per dataset. Any production rule must
  select leads from measurable signal properties, not dataset identity.
- MIT-BIH can keep both leads; INCART should not fuse all 12 without a guard.

## Artifacts

```text
results/tables/alllead_fusion/records.csv
results/tables/alllead_fusion/events_raw.csv
results/tables/alllead_fusion/per_lead_metrics.csv
results/tables/alllead_fusion/strategy_metrics.csv
results/tables/alllead_fusion/consensus_metrics.csv
results/tables/alllead_fusion/hr_windows.csv
results/tables/alllead_fusion/hr_summary.csv
results/tables/alllead_fusion/recovered_beats.csv
results/tables/alllead_fusion/introduced_fp.csv
results/tables/alllead_fusion/twave_events.csv
results/tables/alllead_fusion/fragmentation.csv
results/tables/alllead_fusion/runtime.csv
results/tables/alllead_fusion/gap_beats.csv
results/figures/alllead_fusion/gap_*.png        (local-only)
```

Reproduce:

```bash
conda run -n medresearch python experiments/52_alllead_fusion_benchmark.py run
conda run -n medresearch python experiments/52_alllead_fusion_benchmark.py analyze
conda run -n medresearch python experiments/54_alllead_gap_figures.py
conda run -n medresearch pytest -q tests/test_alllead_fusion.py
```

## Limitations

- 20 records per dataset; the deterministic sample is small relative to the
  48 MIT-BIH and 75 INCART records.
- Best-N and lead-quality thresholds were selected on 4 validation records per
  dataset, so the subset estimates are optimistic.
- MIT-BIH records have different second leads (V1/V5/…); the dataset-level lead
  ranking is intersected with each record's available leads.
- Lead quality is a first-difference noise proxy, not a clinical signal-quality
  index.
- Consensus on all leads can double-count a physiological event (T wave) that
  several leads agree on; cross-lead agreement is not correctness.
- Gap-beat windows are centred (record start used when the beat is <5 s), and
  were run outside the benchmark protocol.
