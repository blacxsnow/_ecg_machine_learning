# Dataset-agnostic weighted consensus (Part B)

Read-only analysis of the existing localisation event tables. No model was
retrained and no inference was repeated.

Objective, fixed before fitting:

```text
maximise beat sensitivity subject to PPV >= 0.97 and HR MAE <= 1.5 bpm
```

## Data

| Source | Records | Duration per record | Lead(s) | Reference |
|---|---:|---|---|---|
| LUDB | 40 | 10 s | 12 leads, events fused across leads | QRS apex annotations |
| MIT-BIH | 288 windows | 10 s windows from full 1,805.56 s records | 2 leads (MLII, V5) fused by the benchmark | beat annotations |
| INCART | 450 windows | 10 s windows from full 1,800 s records | lead II | beat annotations |

Records with fewer than two reference beats were excluded. Dataset identity is
never a feature.

Splits are record-level, stratified by dataset, seed 20261213:

| Dataset | Fit | Validation | Test |
|---|---:|---:|---:|
| LUDB | 24 | 8 | 8 |
| MIT-BIH | 173 | 58 | 57 |
| INCART | 270 | 90 | 90 |

Patient identifiers are not available for every source, so patient-level
grouping could not be enforced. This is a documented limitation; the fit and
evaluation record sets are disjoint.

## Candidate construction

The fused per-model events of each record are clustered within 100 ms
(single-link). Each candidate carries measurable only features:

- supporting base models (OpenECG counted once, even when it emits both an
  R-peak and a QRS-boundary estimate),
- `n_models`,
- cross-lead support (`n_leads >= 2`),
- timestamp spread,
- QRS-estimate-only flag,
- distance from the window edge.

Candidates outside the annotated reference zone (first/last reference beat
±100 ms) are not scored, matching the benchmark convention. Without this
clipping, LUDB PPV is understated by ~21 pp because per-lead annotation zones
end before the 10 s window does.

Reference beats are matched one-to-one with a 100 ms tolerance.

## Candidate cluster span audit

Candidates are built with single-link 100 ms clustering across model events.
The span is recorded and flagged; membership is not silently split.

| Quantity | Value |
|---|---:|
| Candidates | 10,384 |
| Span > 100 ms | 20 (0.19 %) |
| Maximum span | 193 ms |
| Candidates bridging two reference beats | 0 |
| Candidates mixing matched and unmatched members | 8 |

Bounded-span clustering would not change the conclusion; the chaining rate is
negligible and no candidate joined two beats. Event matching is now the shared
optimal matcher (`ecg_ml/feature_bench/metrics.py`); re-evaluating all 778
records produced zero TP/FP/FN changes.

## Baselines on the held-out test split

| Method | TP | FP | FN | Se | PPV | F1 |
|---|---:|---:|---:|---:|---:|---:|
| union | 1,946 | 84 | 7 | 0.996 | 0.959 | 0.977 |
| consensus2 | 1,912 | 16 | 41 | 0.979 | 0.992 | 0.985 |
| consensus3 | 1,818 | 5 | 135 | 0.931 | 0.997 | 0.963 |

By dataset (test):

| Dataset | consensus2 Se / PPV / F1 | consensus3 Se / PPV / F1 |
|---|---|---|
| LUDB | 1.000 / 0.945 / 0.972 | 1.000 / 0.986 / 0.993 |
| MIT-BIH | 0.973 / 0.996 / 0.984 | 0.927 / 0.997 / 0.961 |
| INCART | 0.981 / 0.992 / 0.987 | 0.929 / 0.998 / 0.963 |

## Selected weighting

Grid search on the fit split over per-model weights in {0, 1, 2} and an
optional cross-lead bonus in {0, 1}. The feasible configuration maximizing
fit sensitivity was:

```text
weights: xqrs 1, neurokit2 0, openecg 1, yolo1d 0, semiseg 0
lead bonus: 0
threshold: 1
rule: accept a candidate supported by XQRS or OpenECG
```

| Split | TP | FP | FN | Se | PPV | F1 |
|---|---:|---:|---:|---:|---:|---:|
| fit | 5,879 | 93 | 24 | 0.996 | 0.984 | 0.990 |
| validation | 1,989 | 42 | 6 | 0.997 | 0.979 | 0.988 |
| test | 1,946 | 44 | 7 | 0.996 | 0.978 | 0.987 |

The operating point is stable across fit, validation and test (Se 0.996–0.997,
PPV 0.978–0.984), so this is not a split artefact.

Test by dataset:

| Dataset | Se | PPV | F1 |
|---|---:|---:|---:|
| LUDB | 1.000 | **0.896** | 0.945 |
| MIT-BIH | 1.000 | 0.983 | 0.991 |
| INCART | 0.994 | 0.980 | 0.987 |

## Pareto frontier (test)

| Method / threshold | Se | PPV | F1 |
|---|---:|---:|---:|
| weighted, threshold 0 (union) | 0.996 | 0.959 | 0.977 |
| **weighted, threshold 1 (XQRS ∪ OpenECG)** | **0.996** | **0.978** | **0.987** |
| weighted, threshold 2 (XQRS ∩ OpenECG) | 0.972 | 0.996 | 0.984 |
| consensus2 | 0.979 | 0.992 | 0.985 |
| consensus3 | 0.931 | 0.997 | 0.963 |

Pooled constraints are met at threshold 1: PPV 0.978 ≥ 0.97 and overall HR MAE
0.894 bpm ≤ 1.5. No point on the frontier dominates both consensus2 and
threshold 1: threshold 1 buys +1.7 pp sensitivity and +0.2 pp F1 for −1.4 pp
PPV.

## HR

Held-out test, median-RR HR:

| Method | Dataset | n | MAE | RMSE | Bias | 95% LoA |
|---|---|---:|---:|---:|---:|---|
| consensus2 | all | 155 | 0.58 | 2.57 | +0.31 | −4.7 to +5.3 |
| weighted | all | 155 | 0.89 | 6.15 | +0.71 | −11.3 to +12.7 |
| consensus2 | MIT-BIH | 57 | 0.25 | 0.53 | −0.04 | −1.1 to +1.0 |
| weighted | MIT-BIH | 57 | 0.20 | 0.68 | +0.09 | −1.2 to +1.4 |
| consensus2 | INCART | 90 | 0.58 | 2.43 | +0.32 | −4.4 to +5.1 |
| weighted | INCART | 90 | 0.57 | 2.09 | +0.33 | −3.7 to +4.4 |
| consensus2 | LUDB | 8 | 2.82 | 7.72 | +2.76 | −12.3 to +17.9 |
| weighted | LUDB | 8 | **9.46** | 26.10 | +9.41 | −41.6 to +60.4 |

The pooled HR constraint is met, but the LUDB subgroup is not: accepting single
XQRS/OpenECG events adds several extra events per record in the small LUDB
test split, moving the median RR. This is a real weakness of the pooled
objective, not a measurement artifact.

## Ablations (test, refit on fit)

| Configuration | Weights | Se | PPV | F1 |
|---|---|---:|---:|---:|
| all models | xqrs 1, openecg 1 | 0.996 | 0.978 | 0.987 |
| without NeuroKit2 | xqrs 1, openecg 1 | 0.996 | 0.978 | 0.987 |
| without OpenECG | xqrs 1, neurokit2 1 | 0.983 | 0.965 | 0.974 |

NeuroKit2 receives zero weight and removing it changes nothing: at this
operating point it is redundant with XQRS/OpenECG. OpenECG carries the
sensitivity gain; removing it costs 1.3 pp sensitivity and violates the PPV
constraint.

## Interpretation

1. The optimiser converges on a two-detector rule, **XQRS OR OpenECG**, not on
   a graded consensus. It is stable across splits and beats consensus2 on
   pooled Se and F1 while staying just above the PPV floor.
2. **The gain is concentrated in MIT-BIH and INCART.** LUDB loses precision
   (PPV 0.896) and HR stability, because single-model events in a 10 s
   multi-lead record can split RR intervals.
3. **NeuroKit2, YOLO-1D and SemiSeg receive zero weight in this fit.** This is
   partly a data-composition artefact: the MIT-BIH/INCART event tables contain
   only XQRS, NeuroKit2 and OpenECG, while YOLO and SemiSeg appear only in the
   40 LUDB records. The weights are therefore not identifiable across the full
   five-model set from these tables alone.
4. Threshold 2 (agreement between XQRS and OpenECG) reproduces consensus2
   behaviour: Se 0.972, PPV 0.996. The frontier is flat between the two rules.
5. Cross-lead support and the lead bonus were not selected (weight 0), because
   the rows where cross-lead information exists (LUDB) are the rows where it
   costs precision. Part A addresses this with proper multi-lead fusion.

## Recommendation for review

- **Do not change the production consensus policy on this evidence.** The
  pooled constraints are met, but the LUDB subgroup degrades on PPV and HR, and
  the model weights are confounded by the event-table composition.
- The defensible candidate is the two-detector rule **XQRS ∪ OpenECG** at
  PPV 0.978, conditional on re-fitting with all five models on all datasets
  (Part A) and adding the T-wave guard.
- If a strict per-dataset PPV ≥ 0.97 is required, the feasible choice is
  threshold 2 (XQRS ∩ OpenECG), which is statistically indistinguishable from
  consensus2.

## Artifacts

```text
results/tables/weighted_consensus/splits.csv
results/tables/weighted_consensus/baselines.csv
results/tables/weighted_consensus/weighted_metrics.csv
results/tables/weighted_consensus/ablations.csv
results/tables/weighted_consensus/pareto_test.csv
results/tables/weighted_consensus/hr_test.csv
```

Reproduce:

```bash
conda run -n medresearch python experiments/53_weighted_consensus.py run
conda run -n medresearch pytest -q tests/test_weighted_consensus.py
```

## Limitations

- Record-level splits only; patient-level grouping is not possible for every
  source.
- Candidate features are limited to what the event tables carry: no detector
  confidence, polarity or lead-quality terms were available at this stage.
- HR is computed per 10 s window, not on a reconstructed continuous record.
- LUDB test has only 8 records; subgroup metrics are noisy.
- Zone clipping approximates the benchmark's per-lead annotation zones with a
  record-level first/last reference interval.
