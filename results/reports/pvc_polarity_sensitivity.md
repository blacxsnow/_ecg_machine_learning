# PVC/VPB/VT detection sensitivity and QRS polarity

Evaluation-only analysis. No model weights were changed and no training was
run. The question is narrow: when a ventricular beat is annotated as a PVC/VPB
or falls inside a VT episode, which models detect it, and does the answer
depend on whether the ventricular complex is **inverted relative to the
record's normal QRS**?

## Datasets and analysed duration

| Dataset | Records | Duration analysed | Lead scored | Beat reference |
|---|---|---:|---|---|
| MIT-BIH Arrhythmia | 203, 223, 233, 200, 205 | full record, 1,805.56 s each (30 min) | MLII | AAMI beat symbols; `(VT` … `)` rhythm blocks |
| INCART | I42, I31, I43, I53, I19 | full record, 1,800 s each (30 min) | II | AAMI beat symbols |

Sample: two overlapping selections from the same records.

- Morphology table: 100 ten-second windows, up to four beats per class
  (`VT`, `V`, `N`) per record.
- Polarity table: 138 ten-second windows, up to four beats per polarity class
  (`V_same`, `V_inv`, `VT_same`, `VT_inv`, `N`) per record.

Both datasets carry human beat annotations only; neither has P/QRS/T boundary
annotations, so detection is scored at the R-peak with a 100 ms tolerance.

## Method

1. **Normal template.** Up to 120 annotated `N` beats per record are cut into
   fixed 241 ms windows (120 ms either side of the annotation) centred on the
   annotator's R-peak sample, median-filtered across beats, and stored as the
   record's normal QRS template.
2. **Polarity class.** Every annotated `N`/`V` beat is cut with the same fixed
   window and correlated with the template. `corr < 0` ⇒ the ventricular
   complex is inverted relative to normal (`V_inv` / `VT_inv`); otherwise
   `V_same` / `VT_same`. `V` beats inside a `(VT` block are labelled `VT_*`.
3. **Windowing.** Ten-second windows are centred on selected beats and
   restricted to records long enough to hold the window. Reference beats are
   deduplicated by annotation sample across overlapping windows.
4. **Detection.** A reference beat is detected when a model event lies within
   100 ms. For the delineating models (`yolo1d`, `semiseg`) the event is the
   paired QRS onset/offset converted to a beat centre with the project alpha
   mapping (`results/tables/qrs_rpeak_position/alpha_fit_excluding_benchmark_test.json`).

Aggregate outputs: `results/tables/pvc_polarity_sensitivity/summary.csv`.
Reproduce with:

```bash
conda run -n medresearch python experiments/49_pvc_polarity_sensitivity.py run
```

## Detection by morphology class

One window sample per beat, deduplicated per record. `n` counts reference
beats, not windows.

| Model | N (n=868) | PVC/VPB (n=414) | VT (n=126) |
|---|---:|---:|---:|
| XQRS | 0.986 | 0.973 | 0.968 |
| NeuroKit2 | 0.962 | 0.930 | **0.651** |
| OpenECG | 0.935 | 0.935 | 0.865 |
| YOLO-1D | 0.975 | 0.983 | **1.000** |
| SemiSeg | 0.986 | 0.995 | **1.000** |

VT here is MIT-BIH only; INCART contributes isolated PVCs.

## Detection by QRS polarity

| Model | V_same (n=387) | V_inv (n=162) | Δ (inv − same) | VT_same (n=91) | VT_inv (n=117) | Δ (inv − same) |
|---|---:|---:|---:|---:|---:|---:|
| XQRS | 0.966 | 0.963 | −0.3 pp | 0.978 | 0.949 | −2.9 pp |
| NeuroKit2 | 0.943 | **0.821** | **−12.2 pp** | 0.956 | **0.581** | **−37.5 pp** |
| OpenECG | 0.899 | 0.951 | +5.1 pp | 0.912 | 0.838 | −7.4 pp |
| YOLO-1D | 0.951 | 0.981 | +3.1 pp | 0.989 | 0.991 | +0.2 pp |
| SemiSeg | 0.990 | 0.994 | +0.4 pp | 0.989 | 0.983 | −0.6 pp |

`pp` = percentage points of sensitivity.

## Findings

1. **Polarity dependence is real but model-specific.** The claim "the models
   reject opposite-polarity QRS complexes" is accurate for NeuroKit2 and, on VT
   episodes, partly for OpenECG. It is false for YOLO-1D and SemiSeg, which
   detect inverted ventricular beats at least as well as same-polarity ones,
   and for XQRS, which is nearly flat.
2. **NeuroKit2 is the outlier.** Inverted PVCs cost 12 pp, and inverted VT
   beats cost 37 pp. That is the single largest morphology-dependent failure in
   the candidate set.
3. **OpenECG is directional in the opposite sense.** It prefers inverted
   isolated PVCs (+5 pp) but loses 7 pp on inverted VT beats. Its overall
   weakness is normal-beat coverage (0.942 across the sampled windows), not
   polarity.
4. **YOLO-1D and SemiSeg are polarity-invariant and are the best ventricular
   detectors.** Both reach ≥0.98 on inverted VT beats; SemiSeg is also the
   strongest on normal beats in this sample.
5. **Detection and boundary timing are separate problems.** This table scores
   detection only. SemiSeg's QRS boundary timing needs a wide context margin
   (~3.5–4.0 s, see `window_position_benchmark.md`); its detection is
   unaffected by polarity.

## Relation to the LUDB 45 / LUDB 88 misses

In the delineated LUDB benchmark, strict QRS matching (onset and offset within
50 ms) showed that no reference QRS is missed by all four delineators, but a
few individual complexes are missed by three of them:

| Record | Lead | Centre | Detected only by |
|---|---|---:|---|
| LUDB 45 | II | 1859 ms | YOLO-1D |
| LUDB 88 | aVF | 1714 ms | YOLO-1D |
| LUDB 88 | I | 8591 ms | YOLO-1D |
| LUDB 88 | V3 | 2377 ms | YOLO-1D |

In LUDB 45 the recurring aVF misses across beats are also NeuroKit2+OpenECG
pairs. This is consistent with the polarity result: YOLO-1D is the only
delineator that never rejects an odd-polarity complex in this sample. LUDB has
no beat-type labels, so these complexes cannot be confirmed as PVCs from
annotations; the polarity interpretation is a hypothesis supported by the
MIT-BIH/INCART measurements, not a label-verified fact.

## Implications for the core

- Do not apply a blanket "inverted morphology ⇒ downweight model" rule: it
  would penalise YOLO-1D and SemiSeg, the two strongest ventricular detectors.
- Polarity-conditioned weights, if introduced, must be per-model and must be
  estimated from labelled ventricular beats (MIT-BIH/INCART), not assumed.
- NeuroKit2 must not be a required consensus member for VT coverage; this is
  already visible in `consensus_ablation.md`, where consensus ≥3 collapses on
  VT-heavy records.

## Limitations

- Ten records, one scored lead per record; MIT-BIH MLII and INCART II only.
  Results are not a multi-lead ventricular study.
- Inverted PVC evidence is almost entirely MIT-BIH. INCART PVCs in this sample
  are overwhelmingly same-polarity (only five `V_inv` windows, from I31 and
  I42), so the polarity split should not be read as a cross-dataset result.
- Polarity is defined by correlation with a normal-beat template, not by
  annotation. A record with frequent aberrant conduction can pollute the
  template; the template uses a random fixed seed sample of normal beats.
- `VT_inv` and `VT_same` counts are small (117 and 91 beats).
- Matching is 100 ms at the R-peak; QRS onset/offset timing on ventricular
  beats is not assessed here.
- Detection credit requires only one event within 100 ms; a model that fires
  twice on one wide complex is not penalised.
