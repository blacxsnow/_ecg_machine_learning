# ECG feature-detection benchmark

No models were trained or fine-tuned. Reference annotations were not modified. This is a research benchmark, not a medical device or a clinical validation.

## Scope and guardrails

- Eight runnable models were audited: five conventional detectors and three pretrained delineators.
- LUDB uses the YOLO-1D fold-0 test split only, so YOLO is never scored on its own training records.
- MIT-BIH and INCART are scored for R-peaks only because their public annotations are beat labels, not P/QRS/T boundaries.
- MIMIC-IV-ECG is an unlabelled feasibility/QC cohort; no accuracy is claimed for it.
- Predictions are reported separately by dataset, feature and lead; poor results are not hidden in aggregates.
- Physiological plausibility is used only as configurable QC flags, never as ground truth or automatic exclusion.

## Recommended shortlist

Five models are recommended for downstream ECG research. The ranking favours clean or external validation, feature coverage, boundary accuracy, runtime and permissive licensing; it does not claim clinical validity.

| Rank | Model | Role | LUDB strict F1 | ISP strict F1 | R-peak F1 | License | CPU cost | Main caveat |
|---|---|---|---:|---:|---:|---|---:|---|
| 1 | YOLO-1D | Delineation | 0.963 | 0.978 | n/a | Apache-2.0 | 125 ms/record | Trained on LUDB; no native R-peaks; 10 s, 500 Hz windows. |
| 2 | OpenECG | Delineation + R-peaks | 0.950 | 0.970 | 0.975 | Apache-2.0 | 15-38 ms/record | Trained on LUDB/QTDB/ISP, so LUDB/ISP results are in-domain. |
| 3 | NeuroKit2 | Independent baseline | 0.678 | 0.798 | 0.965 | MIT | 30-42 ms/record | Weak strict QRS/T onsets; not a substitute for a trained delineator. |
| 4 | SemiSegECG ResNet-18 | Second deep delineator | 0.871 | 0.917 | n/a | Apache-2.0 | 5.5-6.1 ms/record | Systematic boundary bias (MAE ~19-21 ms); no R-peaks. |
| 5 | WFDB XQRS | High-throughput R-peaks | n/a | n/a | 0.977 | MIT | 7-15 ms/record | R-peaks only; no P/QRS/T boundaries. |

Why this shortlist:

- **YOLO-1D** is the strongest delineator on the clean LUDB test split and on external ISP; its main risk is domain shift beyond LUDB-like signals.
- **OpenECG** is the most complete single model (boundaries plus native R-peaks) and is the best choice when one model must cover both tasks; its LUDB/ISP scores are in-domain.
- **NeuroKit2** is the best checkpoint-free reference. Its loose-tolerance scores recover substantially, so it is useful for coarse delineation and independent R-peak checks.
- **SemiSegECG** is a fast second deep delineator. Its boundaries are systematically shifted, so it is better for agreement/QC than for precise interval measurement.
- **WFDB XQRS** is the R-peak specialist for high-throughput screening and cross-checking; it is not a delineator.
- **Excluded from the shortlist:** HeartPy (11 LUDB, 13 INCART and 2 MIMIC failures; PPV 0.69-0.73), GQRS (usable but larger timing bias), BioSPPy (strong R-peaks but no delineation), and the unauditable ECG-CODE/ckjoung models (no public weights).

## Model audit

| Model | Kind | License | Features | Input | Weights | Limitations |
|---|---|---|---|---|---|---|
| neurokit2 | conventional | MIT | R-peaks; P/QRS/T onsets, peaks, offsets | any, single lead | not applicable | DWT delineation can be unstable on noise, pacing and some arrhythmias |
| wfdb_xqrs | conventional | MIT | R-peaks / QRS detection | any, single lead | not applicable | R-peaks only; no P/T delineation |
| wfdb_gqrs | conventional | MIT | R-peaks / QRS detection | any, single lead | not applicable | R-peaks only; no P/T delineation |
| heartpy | conventional | MIT | R-peaks, RR intervals, heart rate | any, single lead | not applicable | R-peaks only; can fail on severe arrhythmia/noise |
| biosppy | conventional | BSD-3-Clause | R-peaks, heart rate | any, single lead | not applicable | R-peaks only; no P/T delineation |
| openecg | pretrained_dl | Apache-2.0 | P/QRS/T onsets/offsets; R-peaks via QRS detector | 500 Hz native, single lead | bundled ONNX codec + TFLite boundary model | Trained on LUDB+QTDB+ISP; in-domain on those datasets |
| yolo1d | pretrained_dl | Apache-2.0 | P/QRS/T onsets/offsets with confidence | 500 Hz, single lead | Hugging Face Nasochec/YOLO-1D_ECG_LUDB (best.pt) | Trained on LUDB only; not validated on other databases |
| semiseg | pretrained_dl | Apache-2.0 | P/QRS/T segmentation boundaries | 250 Hz, single lead | ResNet-18 supervised cross-domain checkpoint (Google Drive) | Cross-domain checkpoint; class mapping inferred; 250 Hz pipeline |
| ecg-code | pretrained_dl | not audited | P/QRS/T intervals (paper) | mel spectrogram, 12-lead, 12 / variable | not publicly available at audit time | Excluded: no public code/weights found |
| ecg-segmentation (ckjoung) | pretrained_dl | MIT | P/QRS/T segmentation (code) | configurable, single lead | not found in repository | Excluded: training code only, no public checkpoint |

## Dataset compatibility

| Dataset | Records | Leads | fs | Delineation | R-peaks | Notes |
|---|---:|---:|---:|---|---|---|
| LUDB | 200 | 12 | 500 | yes, per lead | yes (QRS peak N) | P/QRS/T boundaries and peaks; 43,000+ annotated waves; per-lead annotation files |
| ISP ECG delineation (14679837) | 475 | 12 | 1000 | yes, integrated across leads | no explicit R-peak | P/QRS/T intervals in CSV target; train/test names collide |
| MIT-BIH Arrhythmia | 48 | 2 | 360 | no | yes, beat annotations | Use beat symbols only; no P/QRS/T boundaries |
| INCART | 75 | 12 | 257 | no | yes, beat annotations | 30-minute records; use beat annotations only |
| MIMIC-IV-ECG | 200 sampled | 12 | 500 | no | no | Feasibility/QC cohort; distinct patients; native WFDB on demand |

## Evaluation protocol

- Strict boundaries: P onset/offset 50 ms, QRS onset/offset 40 ms, T onset 50 ms, T offset 100 ms.
- Loose boundaries: 150 ms for every P/QRS/T boundary; reported separately, never substituted for strict results.
- R-peaks: 100 ms tolerance. MIT-BIH/INCART use non-overlapping 10 s windows every 300 s, because their annotations are beat labels.
- LUDB is restricted to the YOLO fold-0 test split (477 lead examples, 40 records). YOLO train/validation records are excluded.
- LUDB/ISP predictions are filtered to each lead's expert annotation zone; models are not penalised for waves outside that zone.
- ISP is scored on lead II with annotations integrated across leads; the record key is `split:file_name` to avoid train/test collisions.
- In-domain caveat: OpenECG trained on LUDB/QTDB/ISP and SemiSeg is a cross-domain checkpoint. YOLO trained on LUDB only and is therefore external on ISP. Do not read LUDB/ISP leaderboard rows as independent external validation for every model.

## Delineation leaderboard — mean over P/QRS/T boundaries

| Dataset | Model | Features | Strict F1 | Loose F1 | Strict MAE ms | Runs | Failures |
|---|---|---:|---:|---:|---:|---:|---:|
| ludb | neurokit2 | 6 | 0.678 | 0.896 | 15.5 | 477 | 0 |
| ludb | openecg | 6 | 0.950 | 0.973 | 9.5 | 477 | 0 |
| ludb | semiseg | 6 | 0.871 | 0.989 | 21.2 | 477 | 0 |
| ludb | yolo1d | 6 | 0.963 | 0.976 | 6.9 | 477 | 0 |
| isp | neurokit2 | 6 | 0.798 | 0.947 | 14.7 | 475 | 0 |
| isp | openecg | 6 | 0.970 | 0.989 | 8.4 | 475 | 0 |
| isp | semiseg | 6 | 0.917 | 0.986 | 19.2 | 475 | 0 |
| isp | yolo1d | 6 | 0.978 | 0.984 | 11.3 | 475 | 0 |

Strict F1 is the headline number; loose F1 shows whether a model is directionally correct but imprecisely timed. SemiSegECG and NeuroKit2 gain the most under loose tolerance, which indicates boundary-timing bias rather than missed events.

## Per-lead robustness

| Dataset | Model | Leads | Mean lead F1 | Worst lead | Worst lead F1 |
|---|---|---:|---:|---|---:|
| ludb | neurokit2 | 12 | 0.651 | avr | 0.367 |
| ludb | openecg | 12 | 0.950 | iii | 0.928 |
| ludb | semiseg | 12 | 0.870 | iii | 0.839 |
| ludb | yolo1d | 12 | 0.962 | iii | 0.933 |
| isp | neurokit2 | 1 | 0.786 | ii | 0.786 |
| isp | openecg | 1 | 0.972 | ii | 0.972 |
| isp | semiseg | 1 | 0.915 | ii | 0.915 |
| isp | yolo1d | 1 | 0.976 | ii | 0.976 |

Lead-level spread matters: a model that is excellent on lead II but poor on aVR/V1 is not interchangeable with a model that is uniformly good. The per-lead CSV retains every lead/record/feature row for audit.

## Delineation results — strict tolerance, per feature

| Dataset | Model | Feature | Records | Se | PPV | F1 | MAE ms | Median abs ms |
|---|---|---|---:|---:|---:|---:|---:|---:|
| isp | neurokit2 | P_offset | 424 | 0.890 | 0.896 | 0.893 | 11.1 | 7.0 |
| isp | neurokit2 | P_onset | 424 | 0.911 | 0.922 | 0.917 | 8.4 | 4.0 |
| isp | neurokit2 | QRS_offset | 475 | 0.811 | 0.875 | 0.842 | 10.5 | 7.0 |
| isp | neurokit2 | QRS_onset | 475 | 0.495 | 0.529 | 0.511 | 9.3 | 5.0 |
| isp | neurokit2 | T_offset | 462 | 0.911 | 0.955 | 0.933 | 23.5 | 19.0 |
| isp | neurokit2 | T_onset | 462 | 0.679 | 0.706 | 0.693 | 25.5 | 26.0 |
| isp | openecg | P_offset | 424 | 0.998 | 0.987 | 0.993 | 6.3 | 4.0 |
| isp | openecg | P_onset | 424 | 0.997 | 0.986 | 0.992 | 5.7 | 4.0 |
| isp | openecg | QRS_offset | 475 | 0.950 | 0.937 | 0.943 | 7.4 | 4.0 |
| isp | openecg | QRS_onset | 475 | 0.985 | 0.971 | 0.978 | 6.4 | 4.0 |
| isp | openecg | T_offset | 462 | 0.992 | 0.963 | 0.977 | 13.2 | 8.0 |
| isp | openecg | T_onset | 462 | 0.951 | 0.924 | 0.937 | 11.3 | 8.0 |
| isp | semiseg | P_offset | 424 | 0.931 | 0.926 | 0.929 | 19.4 | 18.0 |
| isp | semiseg | P_onset | 424 | 0.941 | 0.922 | 0.932 | 19.9 | 18.0 |
| isp | semiseg | QRS_offset | 475 | 0.894 | 0.891 | 0.892 | 17.1 | 16.0 |
| isp | semiseg | QRS_onset | 475 | 0.873 | 0.860 | 0.866 | 16.5 | 14.0 |
| isp | semiseg | T_offset | 462 | 0.985 | 0.976 | 0.981 | 22.2 | 20.0 |
| isp | semiseg | T_onset | 462 | 0.916 | 0.893 | 0.904 | 20.0 | 18.0 |
| isp | yolo1d | P_offset | 424 | 0.983 | 0.974 | 0.978 | 11.1 | 9.7 |
| isp | yolo1d | P_onset | 424 | 0.982 | 0.977 | 0.980 | 6.5 | 4.7 |
| isp | yolo1d | QRS_offset | 475 | 0.988 | 0.974 | 0.981 | 12.5 | 11.6 |
| isp | yolo1d | QRS_onset | 475 | 0.995 | 0.982 | 0.988 | 10.2 | 9.5 |
| isp | yolo1d | T_offset | 462 | 0.996 | 0.963 | 0.979 | 14.8 | 12.1 |
| isp | yolo1d | T_onset | 462 | 0.975 | 0.944 | 0.960 | 12.5 | 9.8 |
| ludb | neurokit2 | P_offset | 420 | 0.766 | 0.768 | 0.767 | 12.8 | 8.0 |
| ludb | neurokit2 | P_onset | 420 | 0.780 | 0.787 | 0.784 | 10.9 | 6.0 |
| ludb | neurokit2 | QRS_offset | 477 | 0.747 | 0.862 | 0.801 | 10.2 | 8.0 |
| ludb | neurokit2 | QRS_onset | 477 | 0.385 | 0.461 | 0.420 | 13.2 | 10.0 |
| ludb | neurokit2 | T_offset | 477 | 0.739 | 0.785 | 0.761 | 18.4 | 12.0 |
| ludb | neurokit2 | T_onset | 477 | 0.524 | 0.546 | 0.535 | 27.2 | 28.0 |
| ludb | openecg | P_offset | 420 | 0.993 | 0.962 | 0.977 | 7.7 | 6.0 |
| ludb | openecg | P_onset | 420 | 0.986 | 0.959 | 0.972 | 7.4 | 6.0 |
| ludb | openecg | QRS_offset | 477 | 0.901 | 0.955 | 0.927 | 8.7 | 6.0 |
| ludb | openecg | QRS_onset | 477 | 0.906 | 0.958 | 0.932 | 7.4 | 4.0 |
| ludb | openecg | T_offset | 477 | 0.979 | 0.952 | 0.965 | 13.2 | 6.0 |
| ludb | openecg | T_onset | 477 | 0.940 | 0.911 | 0.925 | 12.8 | 10.0 |
| ludb | semiseg | P_offset | 420 | 0.854 | 0.811 | 0.832 | 21.3 | 20.0 |
| ludb | semiseg | P_onset | 420 | 0.914 | 0.930 | 0.921 | 20.9 | 20.0 |
| ludb | semiseg | QRS_offset | 477 | 0.808 | 0.811 | 0.810 | 18.6 | 18.0 |
| ludb | semiseg | QRS_onset | 477 | 0.790 | 0.796 | 0.793 | 18.5 | 18.0 |
| ludb | semiseg | T_offset | 477 | 0.980 | 0.990 | 0.985 | 26.7 | 22.0 |
| ludb | semiseg | T_onset | 477 | 0.886 | 0.889 | 0.887 | 21.2 | 20.0 |
| ludb | yolo1d | P_offset | 420 | 0.981 | 0.967 | 0.974 | 6.3 | 3.9 |
| ludb | yolo1d | P_onset | 420 | 0.967 | 0.958 | 0.962 | 6.0 | 3.7 |
| ludb | yolo1d | QRS_offset | 477 | 0.934 | 0.993 | 0.963 | 6.0 | 4.1 |
| ludb | yolo1d | QRS_onset | 477 | 0.940 | 0.997 | 0.968 | 4.9 | 3.4 |
| ludb | yolo1d | T_offset | 477 | 0.979 | 0.953 | 0.966 | 8.3 | 4.6 |
| ludb | yolo1d | T_onset | 477 | 0.963 | 0.933 | 0.948 | 9.8 | 7.0 |

## R-peak results (100 ms tolerance; 10 s windows for MIT-BIH/INCART)

| Dataset | Model | Windows | Se | PPV | F1 | MAE ms | Median abs ms |
|---|---|---:|---:|---:|---:|---:|---:|
| incart | biosppy | 450 | 0.930 | 0.990 | 0.959 | 8.3 | 3.9 |
| incart | heartpy | 450 | 0.863 | 0.702 | 0.774 | 6.4 | 3.9 |
| incart | neurokit2 | 450 | 0.943 | 0.979 | 0.961 | 8.3 | 3.9 |
| incart | openecg | 450 | 0.933 | 0.987 | 0.959 | 7.4 | 4.7 |
| incart | wfdb_gqrs | 450 | 0.894 | 0.981 | 0.936 | 32.3 | 35.0 |
| incart | wfdb_xqrs | 450 | 0.981 | 0.982 | 0.981 | 11.0 | 7.8 |
| ludb | biosppy | 477 | 0.990 | 0.994 | 0.992 | 4.9 | 2.0 |
| ludb | heartpy | 477 | 0.881 | 0.694 | 0.777 | 3.7 | 2.0 |
| ludb | neurokit2 | 477 | 0.974 | 0.984 | 0.979 | 4.7 | 2.0 |
| ludb | openecg | 477 | 0.980 | 0.989 | 0.984 | 15.0 | 4.0 |
| ludb | wfdb_gqrs | 477 | 0.961 | 0.996 | 0.978 | 24.8 | 30.0 |
| ludb | wfdb_xqrs | 477 | 0.932 | 1.000 | 0.965 | 12.9 | 2.0 |
| mitdb | biosppy | 288 | 0.928 | 0.996 | 0.960 | 5.2 | 2.8 |
| mitdb | heartpy | 288 | 0.934 | 0.732 | 0.821 | 3.8 | 2.8 |
| mitdb | neurokit2 | 288 | 0.941 | 0.973 | 0.957 | 3.7 | 0.0 |
| mitdb | openecg | 288 | 0.969 | 0.993 | 0.981 | 3.7 | 2.2 |
| mitdb | wfdb_gqrs | 288 | 0.900 | 0.993 | 0.945 | 34.8 | 33.3 |
| mitdb | wfdb_xqrs | 288 | 0.974 | 0.994 | 0.984 | 3.8 | 0.0 |

XQRS is the most consistent R-peak detector across LUDB, MIT-BIH and INCART. HeartPy's low PPV reflects extra detections and its runtime failures; it is not recommended as a primary detector.

## MIMIC-IV-ECG unlabelled cohort

- 200 distinct patients were sampled with seed 20261210; native WFDB records are loaded on demand and are not converted or duplicated.
- QC rows: 1989; total flags: 863.
- No ground-truth accuracy is reported for MIMIC; results are feasibility, runtime and physiological-plausibility QC only.
- QC flags are prompts for review, not exclusions. They must not be treated as labels.

| Model | QC rows | QC rows with any flag | Most frequent flags |
|---|---:|---:|---|
| biosppy | 200 | 31 | abrupt_rr_change (31), rr_outside_physiological_limits (1), hr_outside_physiological_limits (1) |
| heartpy | 198 | 57 | abrupt_rr_change (57), rr_outside_physiological_limits (35), hr_outside_physiological_limits (35), duplicate_or_near_duplicate (33) |
| neurokit2 | 398 | 196 | unpaired_qrs (95), qrs_duration_outside_limits (73), unpaired_p (59), t_duration_outside_limits (50) |
| openecg | 400 | 153 | t_duration_outside_limits (69), qrs_duration_outside_limits (62), p_duration_outside_limits (59), abrupt_rr_change (38) |
| semiseg | 200 | 25 | t_duration_outside_limits (16), p_duration_outside_limits (14), qrs_duration_outside_limits (1) |
| wfdb_gqrs | 199 | 31 | abrupt_rr_change (31) |
| wfdb_xqrs | 194 | 27 | abrupt_rr_change (26), rr_outside_physiological_limits (1), hr_outside_physiological_limits (1), insufficient_peaks (1) |
| yolo1d | 200 | 4 | p_duration_outside_limits (2), qrs_duration_outside_limits (2) |

Delineation-derived duration medians on MIMIC (median of per-record medians; QC only, not reference values):

| Model | QRS ms | P ms | T ms |
|---|---:|---:|---:|
| neurokit2 | 177.0 | 104.5 | 136.0 |
| openecg | 106.0 | 112.0 | 184.0 |
| semiseg | 120.0 | 124.0 | 192.0 |
| yolo1d | 89.5 | 107.7 | 176.9 |

## Inter-model agreement on MIMIC

| Model A | Model B | R-peak records | Mean R-peak F1 | QRS records | Mean QRS-onset F1 |
|---|---|---:|---:|---:|---:|
| neurokit2 | wfdb_xqrs | 194 | 0.976 | 0 | n/a |
| neurokit2 | wfdb_gqrs | 198 | 0.937 | 0 | n/a |
| wfdb_xqrs | wfdb_gqrs | 194 | 0.943 | 0 | n/a |
| heartpy | biosppy | 198 | 0.900 | 0 | n/a |
| openecg | yolo1d | 0 | n/a | 200 | 0.954 |
| openecg | semiseg | 0 | n/a | 200 | 0.873 |
| yolo1d | semiseg | 0 | n/a | 200 | 0.879 |

Agreement is not accuracy: two models can agree and both be wrong. It is used here to detect implausible divergence before manual review.

## Operational performance

| Dataset | Model | Runs | Mean ms | P95 ms | Failures |
|---|---|---:|---:|---:|---:|
| incart | biosppy | 450 | 10.1 | 21.7 | 0 |
| incart | heartpy | 437 | 3.1 | 4.5 | 13 |
| incart | neurokit2 | 450 | 42.4 | 58.3 | 0 |
| incart | openecg | 450 | 40.2 | 67.6 | 0 |
| incart | wfdb_gqrs | 450 | 8.1 | 10.2 | 0 |
| incart | wfdb_xqrs | 450 | 6.7 | 8.5 | 0 |
| isp | neurokit2 | 475 | 33.9 | 41.6 | 0 |
| isp | openecg | 475 | 15.2 | 17.7 | 0 |
| isp | semiseg | 475 | 6.1 | 10.9 | 0 |
| isp | yolo1d | 475 | 114.8 | 123.2 | 0 |
| ludb | biosppy | 477 | 17.2 | 19.9 | 0 |
| ludb | heartpy | 466 | 3.6 | 4.8 | 11 |
| ludb | neurokit2 | 477 | 30.3 | 36.6 | 0 |
| ludb | openecg | 477 | 36.9 | 57.8 | 0 |
| ludb | semiseg | 477 | 6.0 | 11.0 | 0 |
| ludb | wfdb_gqrs | 477 | 13.7 | 15.3 | 0 |
| ludb | wfdb_xqrs | 477 | 15.2 | 17.3 | 0 |
| ludb | yolo1d | 477 | 125.2 | 134.7 | 0 |
| mimic | biosppy | 200 | 12.0 | 19.9 | 0 |
| mimic | heartpy | 198 | 4.1 | 5.2 | 2 |
| mimic | neurokit2 | 200 | 33.2 | 40.0 | 0 |
| mimic | openecg | 200 | 38.1 | 57.7 | 0 |
| mimic | semiseg | 200 | 5.5 | 10.8 | 0 |
| mimic | wfdb_gqrs | 200 | 13.7 | 15.5 | 0 |
| mimic | wfdb_xqrs | 200 | 15.0 | 16.6 | 0 |
| mimic | yolo1d | 200 | 125.3 | 134.8 | 0 |
| mitdb | biosppy | 288 | 12.6 | 20.3 | 0 |
| mitdb | heartpy | 288 | 3.7 | 4.7 | 0 |
| mitdb | neurokit2 | 288 | 39.6 | 50.7 | 0 |
| mitdb | openecg | 288 | 36.5 | 59.5 | 0 |
| mitdb | wfdb_gqrs | 288 | 10.8 | 13.3 | 0 |
| mitdb | wfdb_xqrs | 288 | 11.0 | 13.9 | 0 |

All timings are CPU inference per record on this workstation and exclude one-off model loading. YOLO-1D is the slowest because it runs a PyTorch forward pass per record; SemiSegECG and OpenECG are much cheaper.

## Visual overlays and manual review

- Overlay images: 70 generated locally under `results/figures/ecg_feature_benchmark/overlays/`.
- No overlay PNGs are published: waveform images are dataset-derived and remain local-only.
- Manual review template: `results/tables/ecg_feature_benchmark/manual_review_template.csv` (local-only).
- Overlay index: `results/tables/ecg_feature_benchmark/overlay_index.csv` (local-only).
- Manual findings must be recorded separately from model predictions and QC flags; the template is initially empty.
- Overlay titles and files use opaque MIMIC cohort IDs (`mimic_0001` ... `mimic_0200`); the subject/path mapping is local-only and gitignored.

## Data-use and release scope

- Public: benchmark code, this aggregate report, aggregate metric/audit tables and LUDB/MIT-BIH/INCART row-level metrics.
- Local-only: overlay PNGs and overlay index, harmonised predictions/references, full per-lead tables containing ISP/MIMIC rows, per-record MIMIC QC/agreement, runtime rows, manual-review template and the MIMIC identity mapping.
- LUDB is ODC-By 1.0; MIT-BIH and INCART are ODC-By 1.0; ISP is CC BY-ND 4.0; MIMIC-IV-ECG is ODbL 1.0 with parent MIMIC-IV terms. The release split follows the same policy as the existing external-dataset audit.
- MIMIC record identifiers are replaced by opaque cohort IDs before any table or overlay is written.

## Limitations

- LUDB has only 40 test records (477 lead examples); ISP has 475 records. Confidence intervals are not reported and subgroup power is limited.
- OpenECG and SemiSegECG have seen LUDB/ISP-like data during training; their in-domain scores overstate external performance.
- YOLO-1D is evaluated on a clean LUDB test split but was trained only on LUDB; ISP is a genuine external test for it.
- MIT-BIH and INCART contribute R-peak evidence only; they cannot validate P/QRS/T boundaries.
- MIMIC is unlabelled and has no adjudicated boundaries; QC flags and inter-model agreement are not accuracy.
- SemiSegECG's class mapping was inferred as background/P/QRS/T. The observed feature-level F1 (not near zero) empirically confirms the mapping, but the checkpoint's training corpus is not fully documented.
- ISP labels its header units `mkv`; the scale is microvolts, so 1 mkv = 0.001 mV. These tables were produced on ISP's native `mkv` input, while the Workbench and the default `isp_signal` path now return mV. NeuroKit2 boundary positions can shift by about one sample between the two scales, so rerun the benchmark before mixing ISP with the other datasets at feature-level granularity.
- Pacing, severe arrhythmia, paediatric ECGs, non-standard lead placement and sample rates outside each model's native pipeline are not separately validated.

## Reproduction

```bash
conda run -n medresearch python experiments/29_feature_benchmark.py \
  --datasets ludb,isp,mitdb,incart,mimic \
  --models neurokit2,wfdb_xqrs,wfdb_gqrs,heartpy,biosppy,openecg,yolo1d,semiseg
conda run -n medresearch python experiments/29_feature_benchmark.py --report-only
```

Raw datasets, model checkpoints and the MIMIC identity mapping are not committed. See `DATA_AVAILABILITY.md` and `THIRD_PARTY_NOTICES.md`.

## Output artifacts

- `results/tables/ecg_feature_benchmark/delineation_metrics_overall.csv` — strict per-dataset/model/feature summary (public).
- `results/tables/ecg_feature_benchmark/delineation_metrics_150ms_overall.csv` — loose 150 ms summary (public).
- `results/tables/ecg_feature_benchmark/delineation_metrics_by_lead_ludb.csv` — LUDB record/lead/feature rows (public).
- `results/tables/ecg_feature_benchmark/delineation_metrics_by_lead.csv` — full per-lead rows including ISP (local-only).
- `results/tables/ecg_feature_benchmark/rpeak_metrics_overall.csv` and `rpeak_metrics_by_record.csv` — R-peak results (public; LUDB/MIT-BIH/INCART).
- `results/tables/ecg_feature_benchmark/mimic_agreement.csv` — aggregate MIMIC agreement (public); `mimic_qc.csv` is local-only.
- `results/tables/ecg_feature_benchmark/operational_metrics.csv` — runtime summary (public); `inference_runs.csv` is local-only.
- `results/tables/ecg_feature_benchmark/model_audit.csv` and `dataset_audit.csv` — machine-readable audits (public).
- `results/tables/ecg_feature_benchmark/predictions.csv`, `references.csv`, `overlay_index.csv` and `manual_review_template.csv` — local-only.
