# Filter ablation on failure and control records

Read-only evaluation. No model was retrained and no benchmark prediction was
replaced. The question: do standard ECG pre-filters rescue the records the core
already flags as failures, without damaging typical records?

## Datasets and analysed duration

| Dataset | Records | Duration per unit | Lead scored | Reference |
|---|---:|---|---|---|
| MIT-BIH Arrhythmia | 29 failure + 10 control windows | 10 s window from full 1,805.56 s record | MLII | beat annotations |
| INCART | 42 failure + 10 control windows | 10 s window from full 1,800 s record | II | beat annotations |
| LUDB | 4 failure + 10 control records | 10 s (whole record) | II | QRS apex annotations |

Failure set: the scored rows of
`results/tables/ventricular_localisation/manual_review_candidates.csv`
(75 records; ISP and MIMIC excluded because they have no R-peak/beat reference).
Control set: 10 records per dataset with consensus2 F1 ≥ 0.97, seed 20261213.

## Filters tested

Standard chains, all zero-phase and applied to the whole trace before cropping
the 10 s window:

| Name | Chain | Rationale |
|---|---|---|
| `raw` | none | reference |
| `monitor` | 0.5 Hz HP + 40 Hz LP + mains notch (50/60 Hz) | AHA/GE monitoring bandwidth; removes baseline and muscle noise |
| `diagnostic` | 0.05 Hz HP + 0.45·fs LP + notch | AHA/IEC diagnostic bandwidth (150 Hz capped by sampling rate) |
| `baseline` | 0.5 Hz HP + notch, no low-pass | baseline-only removal |
| `median` | running 200/600 ms median baseline removal + 40 Hz LP + notch | classic median-filter baseline removal |

Sources for the parameter choices: AHA `Circulation` 2007 ECG standardisation
recommendations (0.05–150 Hz diagnostic, 0.67 Hz zero-phase high-pass allowed),
ANMCO/AIIC/SIT consensus, GE Healthcare ECG filtering guide, MEDTEQ and
`ecgdatakit` filter API (0.5–40 Hz monitoring, 0.45·fs cap). Artifact spectra:
baseline/respiratory 0.12–0.5 Hz, muscle 5–50 Hz, mains 50/60 Hz.

## Per-model result on the 75 failure records

Micro beat metrics, all three datasets pooled:

| Model | raw F1 | monitor F1 | diagnostic F1 | baseline F1 | median F1 |
|---|---:|---:|---:|---:|---:|
| XQRS | 0.900 | 0.902 | 0.900 | 0.901 | **0.907** |
| NeuroKit2 | 0.779 | 0.782 | 0.781 | 0.783 | **0.784** |
| OpenECG | 0.895 | 0.904 | 0.901 | **0.910** | 0.909 |
| YOLO-1D | 0.952 | **0.955** | 0.954 | 0.954 | 0.951 |
| SemiSeg | 0.955 | 0.956 | 0.955 | **0.957** | 0.959 |

Sensitivity and PPV move in opposite directions. Monitoring filter on OpenECG:
Se 0.867 → 0.909 (+4.2 pp), PPV 0.925 → 0.900. On YOLO: Se 0.977 → 0.989,
PPV 0.928 → 0.923. SemiSeg and XQRS barely move.

## Consensus ≥2 result

| Dataset | Filter | Se | PPV | F1 | HR MAE |
|---|---|---:|---:|---:|---:|
| INCART failure | raw | 0.983 | 0.928 | 0.955 | **1.62** |
| INCART failure | monitor | 0.983 | 0.885 | 0.932 | 7.41 |
| INCART failure | diagnostic | 0.986 | 0.928 | **0.956** | **1.50** |
| INCART failure | baseline | 0.986 | 0.919 | 0.951 | 2.22 |
| INCART failure | median | 0.986 | 0.883 | 0.932 | 7.94 |
| MIT-BIH failure | raw | 0.995 | 0.961 | 0.978 | 1.96 |
| MIT-BIH failure | monitor | 0.995 | 0.925 | 0.959 | 3.52 |
| MIT-BIH failure | diagnostic | 0.995 | 0.959 | 0.976 | 2.01 |
| MIT-BIH failure | baseline | 0.997 | 0.964 | **0.980** | 2.10 |
| MIT-BIH failure | median | 0.995 | 0.954 | 0.974 | 2.43 |
| LUDB failure | raw | 1.000 | 0.763 | **0.866** | 0.21 |
| LUDB failure | monitor | 1.000 | 0.744 | 0.853 | 0.16 |
| LUDB failure | diagnostic | 1.000 | 0.744 | 0.853 | **0.14** |
| LUDB failure | baseline | 1.000 | 0.744 | 0.853 | 0.15 |
| LUDB failure | median | 1.000 | 0.707 | 0.829 | 4.71 |

No filter improves consensus F1 on the failure set. `diagnostic` is the closest
to neutral (INCART F1 +0.001, HR −0.12 bpm) and `baseline` matches MIT-BIH raw.
`monitor` and `median` degrade both F1 and HR.

Controls are unaffected: consensus F1, Se and PPV are identical to three
decimals for every filter, and HR MAE stays below 0.8 bpm.

## Record-level outcome

| Filter | Failure records improved (>0.01 F1) | Worsened (<−0.01) | Mean ΔF1 | HR improved / worsened |
|---|---:|---:|---:|---:|
| monitor | 4 | 15 | −0.0227 | 7 / 15 |
| diagnostic | 4 | 5 | −0.0011 | 3 / 4 |
| baseline | 6 | 6 | −0.0014 | 3 / 7 |
| median | 9 | 9 | −0.0163 | 6 / 11 |

No failure record with raw F1 < 0.90 reached F1 ≥ 0.95 under any filter. The
best individual gains are modest (`INCART I54@0s` 0.828 → 0.929 with median,
`MIT-BIH 228@1500s` 0.957 → 1.000 with monitor); the largest losses are much
bigger (`INCART I26@0s` 1.000 → 0.667).

## Mechanism: filtering can create correlated T-wave oversensing

`INCART I26` is bradycardic (reference HR ≈ 42–53 bpm, RR ≈ 1.2–1.4 s).

| Window | Filter | Reference HR | Consensus HR | TP | FP |
|---|---|---:|---:|---:|---:|
| I26@0s | raw | 44.3 | 44.4 | 7 | 0 |
| I26@0s | monitor | 44.3 | **162.3** | 7 | **7** |
| I26@1200s | raw | 42.5 | 42.4 | 8 | 0 |
| I26@1200s | monitor | 42.5 | **88.2** | 8 | 7 |
| I26@1500s | raw | 44.8 | 45.0 | 7 | 1 |
| I26@1500s | monitor | 44.8 | **96.6** | 7 | 8 |

Event trace for I26@0s: NeuroKit2 fires on the T wave at every beat both before
and after filtering (events at 1436, 2770, 4082, 5459, 6852, 8230, 9553 ms, i.e.
~360 ms after each R peak). OpenECG is clean on raw but starts firing on the same
T waves after monitoring/median filtering. The consensus ≥2 rule then accepts
them because two models now agree, splitting every RR interval and doubling the
median-RR heart rate.

So the failure mechanism is not noise that filtering removes; it is a
physiological structure that filtering makes **more** detectable, and it
becomes dangerous only when two models oversense it together.

## Why the eight-beat test looked better

The earlier all-lead test on eight consensus gaps showed YOLO F1 0.906 → 0.943
with the monitoring filter. Those windows were mostly PVC/fusion beats near
chunk edges in tachyarrhythmic segments. The present failure set is dominated by
event-count disagreements in normal or bradycardic rhythm, where filtering
mostly adds T-wave and edge events. Both results are real; they apply to
different failure populations.

## Recommendation

1. **Do not adopt a global monitoring prefilter in the core.** It does not
   improve consensus F1 on failures and it can double HR in bradycardia through
   correlated T-wave oversensing.
2. If a single filter is required, `diagnostic` (0.05–0.45·fs + notch) is the
   safest: neutral F1, best failure-set HR on INCART, no control change.
3. **Per-model filtering is more promising than global filtering**: OpenECG
   gained +4.2 pp sensitivity and +1.4 pp F1 with `monitor` or `median`, while
   SemiSeg and XQRS did not need it.
4. Filtering is not a substitute for the real fix: multi-lead fusion plus a
   T-wave/P-wave guard. A simple guard (suppress a consensus event 200–450 ms
   after the previous consensus beat when RR > ~1.0 s) would have prevented the
   I26 regressions.
5. Keep `raw` as the audited default until a filter is validated on the full
   all-lead cohort.

## Reproduction and artifacts

```bash
conda run -n medresearch python experiments/50_filter_benchmark.py run
conda run -n medresearch python experiments/50_filter_benchmark.py report
```

- `results/tables/filter_benchmark/windows.csv` — selected records and references.
- `results/tables/filter_benchmark/metrics_by_filter_model.csv` — per model, dataset, split.
- `results/tables/filter_benchmark/consensus_by_filter.csv` — consensus ≥2 metrics and HR.
- `results/tables/filter_benchmark/per_record.csv` — per-record filter deltas.

## Limitations

- Consensus ≥2 is reconstructed from the five models on one scored lead; the
  production INCART/MIT-BIH core used three models (`xqrs`, `neurokit2`,
  `openecg`) on one lead. Numbers are comparable across filters, not to the
  published core table.
- One lead per record (MLII / II / LUDB II), not multi-lead fusion.
- LUDB records are 10 s and are filtered whole; MIT-BIH/INCART windows are
  filtered over the full 30 min trace.
- Only 75 failure records, selected by low F1 or event-count disagreement; not a
  random sample.
- HR uses median RR with a two-event minimum, so a handful of extra events can
  move it sharply in short windows.
