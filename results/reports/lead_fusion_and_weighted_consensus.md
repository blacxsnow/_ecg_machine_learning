# Lead fusion and weighted consensus: consolidated investigation report

Parts A (all-lead fusion), B (weighted consensus) and C (integration) were run
independently. No model was retrained. The production consensus policy was not
modified.

## 1. Summary

| Investigation | Main result | Status |
|---|---|---|
| A. All-lead fusion | All-lead union inflates sensitivity to ~1.0 but collapses precision; validation-selected small lead subsets are best; all-lead consensus is worse than the core single-lead consensus on INCART | completed |
| B. Weighted consensus | Fit/val/test-stable optimum is a two-detector rule, XQRS ∪ OpenECG (test Se 0.996, PPV 0.978, F1 0.987); it beats consensus2 on pooled Se/F1 but degrades LUDB PPV and HR | completed |
| C. Integration | The four configurations do not combine additively; on INCART the core single-lead consensus2 remains best (test F1 0.998, HR MAE 0.24 bpm) | completed |

## 2. Exact scope

### Part A

- INCART: 20 records (`I21, I12, I30, I24, I59, I42, I17, I71, I28, I65, I54,
  I52, I20, I69, I53, I39, I73, I34, I29, I31`), full 1,800 s records, all 12
  leads, six 10 s windows at 0/300/600/900/1200/1500 s.
- MIT-BIH: 20 records (`105, 230, 205, 111, 223, 232, 109, 104, 116, 202, 123,
  215, 212, 217, 115, 203, 102, 118, 113, 214`), full 1,805.56 s records, both
  leads per record (MLII + V1/V5/…), same six windows.
- Predictions: fresh inference with the frozen checkpoints (8,400 calls);
  existing benchmark predictions covered only lead II for INCART and no
  YOLO-1D/SemiSeg for MIT-BIH/INCART.
- Matching: 100 ms one-to-one; QRS-boundary estimates converted with the
  project alpha mapping and kept labelled `qrs_estimate`.

### Part B

- Existing event tables only: LUDB 40 records (12 leads fused), MIT-BIH 288
  windows, INCART 450 windows. 778 records with ≥2 reference beats.
- Record-level splits, seed 20261213: fit/validation/test = 24/8/8 LUDB,
  173/58/57 MIT-BIH, 270/90/90 INCART.
- Candidate features: supporting base models, cross-lead support, spread,
  QRS-estimate-only flag, edge distance. No dataset identity.
- Zone clipping to the first/last reference beat ±100 ms, matching the
  benchmark convention.

### Part C

- Four configurations applied to the Part A cache: core consensus2, all-lead
  consensus2, core weighted (Part B weights), all-lead weighted.
- The Part B weights were applied, not refitted.

## 3. Inference rerun and runtime

Part A required 8,400 fresh model calls on 1,680 lead-windows. Measured model
runtime was **265 s** (INCART 230.6 s, MIT-BIH 34.8 s); wall clock ~13 min
including WFDB reads and model loading. All calls completed (`ok`); 122,823
event rows were written to the cache. No inference was rerun for Part B.

Runtime per model (INCART, median over 1,440 lead-windows):

```text
xqrs       5.8 ms   openecg   15.7 ms   semiseg   3.8 ms
neurokit2 31.8 ms   yolo1d    81.6 ms
```

## 4. Lead-fusion performance

### Per-lead (INCART, 1,508 beats)

| Model | Best lead | F1 | Worst lead | F1 |
|---|---|---|---:|---|---:|
| XQRS | V3 | 0.991 | I | 0.866 |
| NeuroKit2 | V3 | 0.977 | I | 0.889 |
| OpenECG rpeak | V5 | 0.971 | I | 0.775 |
| YOLO-1D | V1 | 0.993 | I | 0.876 |
| SemiSeg | V3 | 0.998 | I | 0.914 |

Lead I is the worst lead for every model; it also carries 563 of the 1,324
lead-level T-wave false events.

### Fusion strategies (INCART test)

| Model | All-lead union F1 | Cross-lead ≥2 F1 | Best-N F1 (subset) |
|---|---:|---:|---|
| XQRS | 0.858 | 0.941 | 0.987 (V4, V3) |
| NeuroKit2 | 0.945 | 0.964 | 0.971 (V3) |
| OpenECG qrs | 0.937 | 0.988 | 0.980 (6 leads) |
| OpenECG rpeak | 0.925 | 0.965 | 0.983 (4 leads) |
| YOLO-1D | 0.955 | 0.982 | 0.983 (V4, aVF) |
| SemiSeg | 0.965 | 0.988 | **0.997 (V3)** |

All-lead union sensitivity is 0.99–1.00 but PPV falls to 0.75–0.93. Best-N was
selected on 4 validation records per dataset, so these are optimistic upper
bounds, not a deployable rule.

### Consensus and HR (Part A, all 120 windows per dataset)

| Dataset | Strategy | F1 | HR MAE |
|---|---|---:|---:|
| INCART | core-lead consensus2 | **0.989** | **0.49 bpm** |
| INCART | all-lead consensus2 | 0.940 | 3.74 |
| INCART | all-lead consensus3 | 0.963 | 2.12 |
| MIT-BIH | core-lead consensus2 | 0.996 | 0.49 |
| MIT-BIH | all-lead consensus2 | 0.991 | 1.37 |

### Recovered and introduced events

- 8 reference beats recovered by all-lead consensus2 that the core lead
  missed: INCART I54 (4 at 600 s), I20 (1), MIT-BIH 203 (2).
- 215 false events introduced; 148 are T-wave timed. Fifteen are supported by
  ≥6 leads, so cross-lead agreement does not imply correctness.
- Cross-lead fragmentation is negligible (≤4 of 1,508 beats per model).
- All eight historical gap beats are recovered by all-lead consensus2; XQRS
  alone misses INCART I54 at 606.689 s.

## 5. Weighted consensus (Part B)

Selected on the fit split and stable across splits:

```text
weights: xqrs 1, neurokit2 0, openecg 1, yolo1d 0, semiseg 0
lead bonus: 0
threshold: 1   -> accept an event supported by XQRS or OpenECG
```

| Split | Se | PPV | F1 |
|---|---:|---:|---:|
| fit | 0.996 | 0.984 | 0.990 |
| validation | 0.997 | 0.979 | 0.988 |
| test | 0.996 | 0.978 | 0.987 |

Held-out comparison:

| Method | Se | PPV | F1 | HR MAE (all) |
|---|---:|---:|---:|---:|
| union | 0.996 | 0.959 | 0.977 | 11.80* |
| consensus2 | 0.979 | 0.992 | 0.985 | 0.58 |
| consensus3 | 0.931 | 0.997 | 0.963 | — |
| weighted (XQRS ∪ OpenECG) | 0.996 | 0.978 | **0.987** | 0.89 |

\*Part A union HR; the Part B table reports HR only for consensus2 and the
weighted rule.

Per-dataset test:

| Dataset | Weighted Se / PPV / F1 | consensus2 Se / PPV / F1 |
|---|---|---|
| LUDB | 1.000 / **0.896** / 0.945 | 1.000 / 0.945 / 0.972 |
| MIT-BIH | 1.000 / 0.983 / 0.991 | 0.973 / 0.996 / 0.984 |
| INCART | 0.994 / 0.980 / 0.987 | 0.981 / 0.992 / 0.987 |

The pooled constraints are met at threshold 1 (PPV 0.978, HR MAE 0.89), but
LUDB precision and HR degrade badly (HR MAE 9.46 bpm on 8 records). If a strict
per-dataset PPV ≥ 0.97 is required, the feasible point is threshold 2
(XQRS ∩ OpenECG): Se 0.972, PPV 0.996, indistinguishable from consensus2.

Ablations: removing NeuroKit2 changes nothing (weight 0); removing OpenECG
costs 1.3 pp sensitivity and violates the PPV floor.

## 6. Comparison with the production baseline

Part C applied all four configurations to the same Part A test windows:

| Dataset | Configuration | Se | PPV | F1 | HR MAE |
|---|---|---:|---:|---:|---:|
| INCART | core consensus2 | 1.000 | 0.997 | **0.998** | **0.24** |
| INCART | all-lead consensus2 | 1.000 | 0.872 | 0.932 | 9.12 |
| INCART | core weighted | 0.991 | 0.985 | 0.988 | 0.48 |
| INCART | all-lead weighted | 0.997 | 0.705 | 0.826 | 27.43 |
| MIT-BIH | core consensus2 | 1.000 | 1.000 | **1.000** | **0.20** |
| MIT-BIH | all-lead consensus2 | 1.000 | 1.000 | 1.000 | 0.35 |
| MIT-BIH | core weighted | 1.000 | 0.996 | 0.998 | 0.21 |
| MIT-BIH | all-lead weighted | 1.000 | 0.989 | 0.995 | 0.35 |

Combining lead fusion with weighted consensus is **not** additive: on INCART it
is the worst configuration. The two components do not provide independent
benefit on this evidence.

## 7. Failure modes and unresolved risks

1. **T-wave oversensing becomes a consensus failure when leads are fused.**
   Lead I alone produces 563 T-wave events; multi-lead agreement lets some T
   waves through even a ≥2-model or ≥6-lead requirement.
2. **All-lead union is not fusion.** It is a per-lead OR and multiplies false
   events; precision must be restored by a lead-support rule.
3. **Best-N selection is dataset- and split-specific.** It is an upper bound,
   not a production rule; a deployable rule needs measurable lead-quality
   gating.
4. **Weighted weights are confounded by event-table composition.** MIT-BIH and
   INCART tables contain only three models, so YOLO/SemiSeg weights are not
   identifiable. A refit on Part A all-lead data (five models everywhere) is
   required before any weight is used.
5. **Pooled constraints hide subgroup failures.** The weighted rule meets the
   pooled PPV/HR floor but fails LUDB precision and HR.
6. **The core HR is strong**: 0.24–0.49 bpm MAE on the Part A sample; lead
   fusion and weighting both worsen it.
7. No patient-level grouping was possible for every source; record-level splits
   were used and documented.

## 8. Tests and reproducibility

```text
tests/test_alllead_fusion.py        8 tests  (selection, clustering, matching,
                                              consensus semantics, alpha, quality)
tests/test_weighted_consensus.py    6 tests  (splits, candidate features,
                                              PPV-constrained threshold, matching)
```

Full suite: **95 passed** (`conda run -n medresearch python -m pytest -q`).

Reproduce:

```bash
conda run -n medresearch python experiments/52_alllead_fusion_benchmark.py run
conda run -n medresearch python experiments/52_alllead_fusion_benchmark.py analyze
conda run -n medresearch python experiments/54_alllead_gap_figures.py
conda run -n medresearch python experiments/53_weighted_consensus.py run
conda run -n medresearch python experiments/55_integration_comparison.py
```

## 9. Artifacts

```text
results/reports/alllead_fusion.md
results/reports/weighted_consensus.md
results/reports/lead_fusion_and_weighted_consensus.md   (this file)

results/tables/alllead_fusion/
  records.csv events_raw.csv per_lead_metrics.csv strategy_metrics.csv
  consensus_metrics.csv hr_windows.csv hr_summary.csv recovered_beats.csv
  introduced_fp.csv twave_events.csv fragmentation.csv runtime.csv gap_beats.csv
  integration_comparison.csv
results/tables/weighted_consensus/
  splits.csv baselines.csv weighted_metrics.csv ablations.csv pareto_test.csv
  hr_test.csv

results/figures/alllead_fusion/gap_*.png     (local-only)
```

## 10. Recommendation

**The evidence does not support changing the dataset-agnostic core at this
stage.**

- Do not adopt all-lead fusion for INCART: it recovers 8 beats but adds 215
  false events and worsens HR from 0.49 to 3.7 bpm (all windows).
- Do not adopt the weighted two-detector rule in production: it is stable and
  improves pooled sensitivity, but it degrades LUDB precision/HR and its model
  weights are confounded by the event-table composition.
- Keep `consensus2` on the scored lead as the audited default.
- The defensible next step is a **measured lead-quality gate plus T-wave
  guard**, followed by a refit of the weighted rule on five-model all-lead data
  with per-dataset constraints. MIT-BIH may keep both leads; INCART should not
  fuse all 12 without a guard.

These are recommendations for review, not production decisions.
