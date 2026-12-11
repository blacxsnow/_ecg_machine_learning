# Multi-model ventricular beat localisation and heart-rate validation

Evaluation-only pipeline built on the completed feature-detection benchmark.
No model was trained or fine-tuned; raw signals, annotations, the frozen
Experiment B split and the benchmark tables were read-only.

## Dataset and reference inventory

| Dataset | Records | Leads | fs | R-peak reference | QRS boundaries | RR/HR reference | Type |
|---|---:|---|---:|---|---|---|---|
| LUDB | 200 | 12 (per-lead annotations) | 500 | yes: manual QRS apex marker | yes | derived from apexes | human annotation |
| ISP | 475 | 12 (scored on II) | 1000 | no | yes | no | human QRS boundaries only |
| MIT-BIH | 48 records x 6 windows (evaluated 288 windows) | 2 per record | 360 | yes: beat annotations | no | derived from beats | human beat annotations |
| INCART | 75 records x 6 windows (evaluated 450 windows) | 12 (scored on II) | 257 | yes: beat annotations | no | derived from beats | human beat annotations |
| MIMIC-IV-ECG | 200 | 12 (scored on II) | 500 | no | machine qrs_onset/qrs_end | 60000/rr_interval | machine measurement, not human consensus |
| IKEM | 98,130 exams | 8 (HDF5) | 500 | no | no | ventricular_rate metadata | machine/clinical metadata |

MIMIC measurements are **machine-generated** (`rr_interval`, msec), not a
human consensus; they are used only as a recording-level reference of their
documented type. IKEM contributes metadata context and, when requested, a
small evaluation-only detector pilot; it has no beat annotations.

## Event representation

- R-peak detections: 61,530 raw rows.
- Delineator QRS intervals: 50,350 paired intervals.
- Events per model after cross-lead fusion: 83,947.
- Reconciled event-strategy rows: 178,193 (not unique events).
- Cross-lead fusion tolerance: 100 ms; beat-matching tolerance: 100 ms.

| Strategy | Definition |
|---|---|
| `union` | any model detection |
| `consensus2` / `consensus3` | supported by at least 2 / 3 independent base models |
| `detector_union` | any R-peak detector (XQRS, NeuroKit2, OpenECG) |
| `detector_plus_rescue` | detector union plus delineator-only events >100 ms away |
| `xqrs`, `neurokit2`, `openecg_rpeak`, `openecg_est`, `yolo_est`, `semiseg_est` | single-model baselines |

Delineator events are labelled **`qrs_estimate`**: time is
`onset + alpha * duration` with alpha from LUDB. They are never treated as
R-peak annotations.

## Reference comparison (annotated datasets)

| Dataset | Strategy | n ref | Se | PPV | F1 | Bias (ms) | MAE (ms) | p95 |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| mitdb | consensus2 | 3,668 | 0.975 | 0.997 | 0.986 | -0.8 | 2.6 | 13.9 |
| mitdb | consensus3 | 3,668 | 0.930 | 0.999 | 0.963 | -0.8 | 2.5 | 13.3 |
| mitdb | detector_plus_rescue | 3,668 | 0.997 | 0.964 | 0.980 | -0.9 | 2.7 | 15.2 |
| mitdb | detector_union | 3,668 | 0.997 | 0.964 | 0.980 | -0.9 | 2.7 | 15.2 |
| mitdb | neurokit2 | 3,668 | 0.941 | 0.973 | 0.957 | -1.9 | 3.7 | 22.2 |
| mitdb | openecg_est | 3,668 | 0.897 | 0.996 | 0.944 | -3.0 | 6.5 | 22.0 |
| mitdb | openecg_rpeak | 3,668 | 0.969 | 0.993 | 0.981 | +0.6 | 3.7 | 11.3 |
| mitdb | union | 3,668 | 0.997 | 0.964 | 0.980 | -0.9 | 2.7 | 15.2 |
| mitdb | xqrs | 3,668 | 0.974 | 0.994 | 0.984 | +0.1 | 3.8 | 36.1 |
| incart | consensus2 | 5,837 | 0.983 | 0.993 | 0.988 | -1.3 | 7.6 | 23.3 |
| incart | consensus3 | 5,837 | 0.933 | 0.998 | 0.965 | -1.4 | 7.5 | 23.2 |
| incart | detector_plus_rescue | 5,837 | 0.995 | 0.957 | 0.975 | -1.3 | 7.7 | 23.3 |
| incart | detector_union | 5,837 | 0.995 | 0.957 | 0.975 | -1.3 | 7.7 | 23.3 |
| incart | neurokit2 | 5,837 | 0.943 | 0.979 | 0.961 | -2.7 | 8.3 | 27.2 |
| incart | openecg_est | 5,837 | 0.942 | 0.996 | 0.968 | -2.4 | 5.2 | 14.8 |
| incart | openecg_rpeak | 5,837 | 0.933 | 0.987 | 0.959 | +0.0 | 7.4 | 23.3 |
| incart | union | 5,837 | 0.995 | 0.957 | 0.975 | -1.3 | 7.7 | 23.3 |
| incart | xqrs | 5,837 | 0.981 | 0.982 | 0.981 | -1.0 | 11.0 | 31.1 |
| ludb | consensus2 | 350 | 1.000 | 0.970 | 0.985 | +2.9 | 4.1 | 9.1 |
| ludb | consensus3 | 350 | 1.000 | 0.997 | 0.999 | +2.9 | 4.1 | 9.1 |
| ludb | detector_plus_rescue | 350 | 1.000 | 0.907 | 0.951 | +2.9 | 4.1 | 9.1 |
| ludb | detector_union | 350 | 1.000 | 0.907 | 0.951 | +2.9 | 4.1 | 9.1 |
| ludb | neurokit2 | 350 | 1.000 | 0.926 | 0.962 | +0.4 | 2.7 | 6.0 |
| ludb | openecg_est | 350 | 1.000 | 0.986 | 0.993 | -0.0 | 4.3 | 11.2 |
| ludb | openecg_rpeak | 350 | 0.997 | 0.956 | 0.976 | +5.1 | 8.1 | 13.0 |
| ludb | semiseg_est | 350 | 1.000 | 1.000 | 1.000 | -2.9 | 22.5 | 45.0 |
| ludb | union | 350 | 1.000 | 0.907 | 0.951 | +2.9 | 4.1 | 9.1 |
| ludb | xqrs | 350 | 0.971 | 0.997 | 0.984 | +3.9 | 5.2 | 11.0 |
| ludb | yolo_est | 350 | 1.000 | 0.992 | 0.996 | -0.4 | 4.4 | 9.6 |

## Heart-rate estimates

Recording-level HR uses `60 / median(RR)`; instantaneous HR is the mean of
`60/RR_i`. The two are reported separately because they answer different
questions.

| Dataset | Strategy | n records | MAE (bpm) | RMSE | Bias | 95% LoA | r |
|---|---|---:|---:|---:|---:|---|---:|
| mimic | consensus2 | 200 | 1.00 | 2.08 | +0.35 | -3.7 to +4.4 | 0.994 |
| mimic | consensus3 | 200 | 0.99 | 2.08 | +0.32 | -3.7 to +4.4 | 0.994 |
| mimic | detector_plus_rescue | 200 | 2.09 | 11.19 | +1.43 | -20.4 to +23.2 | 0.851 |
| mimic | detector_union | 200 | 2.03 | 11.03 | +1.41 | -20.1 to +22.9 | 0.854 |
| mimic | neurokit2 | 199 | 1.42 | 5.55 | +0.54 | -10.3 to +11.4 | 0.958 |
| mimic | openecg_est | 200 | 0.96 | 1.85 | +0.23 | -3.4 to +3.8 | 0.995 |
| mimic | openecg_rpeak | 200 | 1.57 | 5.89 | -0.02 | -11.6 to +11.6 | 0.953 |
| mimic | semiseg_est | 200 | 1.11 | 1.75 | +0.64 | -2.6 to +3.8 | 0.996 |
| mimic | union | 200 | 2.09 | 11.19 | +1.43 | -20.4 to +23.2 | 0.851 |
| mimic | xqrs | 193 | 1.04 | 2.94 | +0.38 | -5.4 to +6.1 | 0.988 |
| mimic | yolo_est | 200 | 0.97 | 1.78 | +0.28 | -3.2 to +3.7 | 0.996 |
| mitdb | consensus2 | 288 | 0.74 | 5.03 | -0.45 | -10.3 to +9.4 | 0.964 |
| mitdb | consensus3 | 287 | 1.61 | 7.79 | -1.37 | -16.4 to +13.7 | 0.913 |
| mitdb | detector_plus_rescue | 288 | 1.78 | 7.20 | +1.59 | -12.2 to +15.4 | 0.931 |
| mitdb | detector_union | 288 | 1.78 | 7.20 | +1.59 | -12.2 to +15.4 | 0.931 |
| mitdb | neurokit2 | 288 | 1.83 | 8.12 | +0.34 | -15.6 to +16.3 | 0.902 |
| mitdb | openecg_est | 280 | 2.76 | 10.37 | -2.43 | -22.2 to +17.4 | 0.856 |
| mitdb | openecg_rpeak | 288 | 0.82 | 5.19 | -0.49 | -10.6 to +9.7 | 0.961 |
| mitdb | union | 288 | 1.78 | 7.20 | +1.59 | -12.2 to +15.4 | 0.931 |
| mitdb | xqrs | 288 | 0.92 | 4.46 | -0.41 | -9.1 to +8.3 | 0.972 |
| incart | consensus2 | 450 | 1.14 | 5.86 | -0.26 | -11.7 to +11.2 | 0.963 |
| incart | consensus3 | 450 | 2.38 | 9.48 | -1.61 | -19.9 to +16.7 | 0.908 |
| incart | detector_plus_rescue | 450 | 2.78 | 13.95 | +2.05 | -25.0 to +29.1 | 0.825 |
| incart | detector_union | 450 | 2.78 | 13.95 | +2.05 | -25.0 to +29.1 | 0.825 |
| incart | neurokit2 | 450 | 2.60 | 10.36 | -0.70 | -21.0 to +19.6 | 0.886 |
| incart | openecg_est | 450 | 2.17 | 9.25 | -0.94 | -19.0 to +17.1 | 0.909 |
| incart | openecg_rpeak | 450 | 1.84 | 8.07 | -1.13 | -16.8 to +14.5 | 0.931 |
| incart | union | 450 | 2.78 | 13.95 | +2.05 | -25.0 to +29.1 | 0.825 |
| incart | xqrs | 450 | 1.48 | 7.52 | +0.19 | -14.6 to +14.9 | 0.941 |
| ludb | consensus2 | 40 | 1.94 | 7.89 | +1.90 | -13.3 to +17.1 | 0.776 |
| ludb | consensus3 | 40 | 0.10 | 0.14 | +0.06 | -0.2 to +0.3 | 1.000 |
| ludb | detector_plus_rescue | 40 | 8.15 | 24.13 | +8.13 | -37.0 to +53.2 | 0.210 |
| ludb | detector_union | 40 | 8.15 | 24.13 | +8.13 | -37.0 to +53.2 | 0.210 |
| ludb | neurokit2 | 40 | 5.99 | 19.84 | +5.95 | -31.6 to +43.5 | 0.335 |
| ludb | openecg_est | 40 | 0.61 | 2.92 | +0.53 | -5.2 to +6.2 | 0.959 |
| ludb | openecg_rpeak | 40 | 3.48 | 13.95 | +3.40 | -23.5 to +30.3 | 0.519 |
| ludb | semiseg_est | 40 | 0.67 | 0.74 | +0.65 | -0.0 to +1.4 | 0.999 |
| ludb | union | 40 | 8.15 | 24.13 | +8.13 | -37.0 to +53.2 | 0.210 |
| ludb | xqrs | 39 | 0.07 | 0.13 | +0.03 | -0.2 to +0.3 | 1.000 |
| ludb | yolo_est | 40 | 0.71 | 3.88 | +0.64 | -7.0 to +8.2 | 0.930 |
| ikem_pilot | consensus2 | 200 | 2.97 | 7.52 | +1.62 | -12.8 to +16.0 | 0.943 |
| ikem_pilot | detector_union | 200 | 15.31 | 41.06 | +14.42 | -61.1 to +90.0 | 0.450 |
| ikem_pilot | xqrs | 200 | 13.15 | 45.76 | +12.21 | -74.4 to +98.9 | 0.420 |
| ikem_pilot | neurokit2 | 200 | 4.74 | 10.78 | +3.58 | -16.4 to +23.6 | 0.886 |

## Consensus and failure modes

- mitdb: 1 model(s): 0.385 (79/205), 2 model(s): 0.976 (166/170), 3 model(s): 0.999 (3412/3417)
- incart: 1 model(s): 0.244 (72/295), 2 model(s): 0.915 (291/318), 3 model(s): 0.998 (5448/5460)
- ludb: 1 model(s): 0.000 (0/25), 2 model(s): 0.000 (0/10), 4 model(s): 0.909 (10/11), 5 model(s): 1.000 (340/340)

Agreement is highly informative: single-model events have precision
0.24–0.39, while events supported by three independent models reach
0.998. The failure mode of consensus is recall: requiring three models
drops beats to Se ≈ 0.93. The union over-detects (PPV ≈ 0.96) and gives
the widest HR limits of agreement. Detector-plus-rescue is identical to
the detector union here because delineators almost never fire alone.

## Physiological QC and boundaries

- Records with frequent RR < 0.30 s: **32**
- Records with frequent RR > 2.0 s: **56**
- Records with fewer than two events (no RR): **8**
- Physiological flags identify suspicious sequences; they never drop a
  genuine bradycardia, tachycardia or arrhythmia automatically.
- Edge policies are compared in `record_rr_hr.csv`: `all`, `drop_edges`
  (drop first and last events) and `trim_0_5s` (drop events within 0.5 s of
  the window edges).

## IKEM

`ventricular_rate` is present for 98,121 exams with a plausible value: median **74.0 bpm**, p05–p95 **54.0–112.0 bpm**.

An evaluation-only pilot (XQRS and NeuroKit2, 8 leads fused, sampled exams)
was compared with the `ventricular_rate` metadata:

| Strategy | n | MAE (bpm) | RMSE | Bias | 95% LoA | r |
|---|---:|---:|---:|---:|---|---:|
| consensus2 | 200 | 2.97 | 7.52 | +1.62 | -12.8 to +16.0 | 0.943 |
| detector_union | 200 | 15.31 | 41.06 | +14.42 | -61.1 to +90.0 | 0.450 |
| xqrs | 200 | 13.15 | 45.76 | +12.21 | -74.4 to +98.9 | 0.420 |
| neurokit2 | 200 | 4.74 | 10.78 | +3.58 | -16.4 to +23.6 | 0.886 |

This is a pilot on a sampled subset, not the full 98k exams. The reference
is metadata, not a human beat annotation, and only two detectors were run.

## Visualisation

- MIMIC pilot and selected annotated overlays: **211** figures under
  `results/figures/ventricular_localisation/overlays/` (local-only).
- Each record has a full-recording plot (0.2 s grid) and a focused beat
  plot (0.1 s grid). The focus window runs from the T-end of the previous
  beat to the P-onset of the next beat (RR-midpoint fallback, 0.5-2.5 s
  clamp), so exactly one full P-QRS-T complex is shown.
- Focused plots draw one narrow lane per model at coincident event times
  and add a model-by-time strip below the waveform, so overlapped
  detections remain distinguishable.
- `manual_review_candidates.csv` lists records with low consensus F1,
  large machine-HR disagreement, missing RR or physiology flags.
- `strategy_f1.png`, `agreement_precision.png`, `hr_error_by_dataset.png`
  and `hr_bland_altman.png` summarise model comparison and agreement.

## Recommendation

- Use **consensus ≥2** as the default when at least two independent models
  are available. It gives the best F1 on MIT-BIH (0.986) and INCART (0.988),
  the best HR agreement on MIT-BIH (0.74 bpm) and INCART (1.14 bpm), and is
  within 0.05 bpm of the best on MIMIC. On LUDB, consensus ≥3 is best.
- Use **consensus ≥3** only for high-precision work on multi-lead data; it
  reaches F1 0.999 on LUDB but recall falls to 0.93 on MIT-BIH/INCART.
- If only one detector is available, use **XQRS**: it is the strongest
  single detector (F1 0.984/0.981 on MIT-BIH/INCART).
- Delineator-only localisation (YOLO/OpenECG/SemiSeg) is a useful fallback
  when R detectors fail, but its timing is worse (SemiSeg MAE 22.5 ms on
  LUDB) and it must stay labelled `qrs_estimate`.
- Do **not** use the detector union for HR: it over-detects and widens the
  limits of agreement (MIMIC LoA −20 to +23 bpm versus −4 to +4 for
  consensus).
- Validate on annotated datasets before applying to MIMIC/IKEM; MIMIC
  provides only a machine RR reference.

## Limitations

- The benchmark predictions are 10 s windows (MIT-BIH/INCART: six windows
  per record), so recording-level HR is estimated from short strips.
- Only three datasets provide beat references; ISP and MIMIC do not.
- LUDB predictions outside the annotated zone are excluded, matching the
  benchmark; edge behaviour is therefore not scored on LUDB.
- Alpha is fitted on the 160 LUDB records outside the benchmark test split;
  its external application to ISP/MIT-BIH/INCART/MIMIC/IKEM is an assumption.
- MIMIC `rr_interval` is a machine measurement, not a human consensus.
- Delineator timing inherits the LUDB alpha assumption and its uncertainty.
- Overlay PNGs and row-level tables contain MIMIC/ISP identifiers; keep them
  local-only.

