# Consensus ablation: with and without NeuroKit2

Read-only ablation of the consensus >=2 and >=3 strategies. The fused
event table, matching tolerance (100 ms), reference-zone clipping, HR
definitions and edge policies are unchanged. The production consensus
policy is not modified; this report is a side analysis.

## Available independent models

| Dataset | Base models | Without NeuroKit2 |
|---|---|---|
| ludb | neurokit2, openecg, semiseg, xqrs, yolo1d | 4 (openecg, semiseg, xqrs, yolo1d) |
| mitdb | neurokit2, openecg, xqrs | 2 (openecg, xqrs) |
| incart | neurokit2, openecg, xqrs | 2 (openecg, xqrs) |
| mimic | neurokit2, openecg, semiseg, xqrs, yolo1d | 4 (openecg, semiseg, xqrs, yolo1d) |

`openecg` is counted once even though it provides both an R peak and a
QRS estimate. A consensus >=3 needs at least three independent base
models; a dataset with two remaining models cannot support it.

## Beat-level comparison

| Dataset | Strategy | Feasible | Records | Se | PPV | F1 | Timing MAE (ms) |
|---|---|---|---:|---:|---:|---:|---:|
| ludb | consensus2_with_neurokit2 | yes | 40 | 1.000 | 0.970 | 0.985 | 4.1 |
| mitdb | consensus2_with_neurokit2 | yes | 288 | 0.975 | 0.997 | 0.986 | 2.6 |
| incart | consensus2_with_neurokit2 | yes | 450 | 0.983 | 0.993 | 0.988 | 7.6 |
| ludb | consensus2_without_neurokit2 | yes | 40 | 1.000 | 0.992 | 0.996 | 4.6 |
| mitdb | consensus2_without_neurokit2 | yes | 288 | 0.964 | 0.998 | 0.981 | 3.5 |
| incart | consensus2_without_neurokit2 | yes | 450 | 0.974 | 0.997 | 0.985 | 8.7 |
| ludb | consensus3_with_neurokit2 | yes | 40 | 1.000 | 0.997 | 0.999 | 4.1 |
| mitdb | consensus3_with_neurokit2 | yes | 288 | 0.930 | 0.999 | 0.963 | 2.5 |
| incart | consensus3_with_neurokit2 | yes | 450 | 0.933 | 0.998 | 0.965 | 7.5 |
| ludb | consensus3_without_neurokit2 | yes | 40 | 1.000 | 0.997 | 0.999 | 4.6 |
| mitdb | consensus3_without_neurokit2 | no | 288 | infeasible | infeasible | infeasible | infeasible |
| incart | consensus3_without_neurokit2 | no | 450 | infeasible | infeasible | infeasible | infeasible |

MIMIC has no beat-level reference, so it contributes HR and coverage only.

## Heart-rate comparison (policy `all`)

| Dataset | Strategy | Records with HR | MAE (bpm) | RMSE | Bias | 95% LoA | r |
|---|---|---:|---:|---:|---:|---|---:|
| ludb | consensus2_with_neurokit2 | 40/40 | 1.94 | 7.89 | +1.90 | -13.3 to +17.1 | 0.776 |
| mitdb | consensus2_with_neurokit2 | 288/288 | 0.74 | 5.03 | -0.45 | -10.3 to +9.4 | 0.964 |
| incart | consensus2_with_neurokit2 | 450/450 | 1.14 | 5.86 | -0.26 | -11.7 to +11.2 | 0.963 |
| mimic | consensus2_with_neurokit2 | 200/200 | 1.00 | 2.08 | +0.35 | -3.7 to +4.4 | 0.994 |
| ludb | consensus2_without_neurokit2 | 40/40 | 0.66 | 3.58 | +0.63 | -6.4 to +7.6 | 0.940 |
| mitdb | consensus2_without_neurokit2 | 288/288 | 1.07 | 6.08 | -0.77 | -12.6 to +11.1 | 0.946 |
| incart | consensus2_without_neurokit2 | 450/450 | 1.18 | 6.18 | -0.54 | -12.6 to +11.5 | 0.959 |
| mimic | consensus2_without_neurokit2 | 200/200 | 1.00 | 2.10 | +0.35 | -3.7 to +4.4 | 0.994 |
| ludb | consensus3_with_neurokit2 | 40/40 | 0.10 | 0.14 | +0.06 | -0.2 to +0.3 | 1.000 |
| mitdb | consensus3_with_neurokit2 | 287/288 | 1.61 | 7.79 | -1.37 | -16.4 to +13.7 | 0.913 |
| incart | consensus3_with_neurokit2 | 450/450 | 2.38 | 9.48 | -1.61 | -19.9 to +16.7 | 0.908 |
| mimic | consensus3_with_neurokit2 | 200/200 | 0.99 | 2.08 | +0.32 | -3.7 to +4.4 | 0.994 |
| ludb | consensus3_without_neurokit2 | 40/40 | 0.10 | 0.13 | +0.07 | -0.2 to +0.3 | 1.000 |
| mitdb | consensus3_without_neurokit2 | 0/288 | n/a | n/a | n/a | n/a | n/a |
| incart | consensus3_without_neurokit2 | 0/450 | n/a | n/a | n/a | n/a | n/a |
| mimic | consensus3_without_neurokit2 | 200/200 | 0.92 | 1.68 | +0.24 | -3.0 to +3.5 | 0.996 |

All three edge policies (`all`, `drop_edges`, `trim_0_5s`) are in
`hr_metrics.csv`. The table above uses `all` because it is the primary
production definition.

## Coverage and feasibility

| Dataset | Strategy | Events | Records with events | Records with HR |
|---|---|---:|---:|---:|
| ludb | consensus2_with_neurokit2 | 462 | 40/40 | 40/40 |
| mitdb | consensus2_with_neurokit2 | 3,587 | 288/288 | 288/288 |
| incart | consensus2_with_neurokit2 | 5,778 | 450/450 | 450/450 |
| mimic | consensus2_with_neurokit2 | 2,633 | 200/200 | 200/200 |
| ludb | consensus2_without_neurokit2 | 448 | 40/40 | 40/40 |
| mitdb | consensus2_without_neurokit2 | 3,545 | 288/288 | 288/288 |
| incart | consensus2_without_neurokit2 | 5,702 | 450/450 | 450/450 |
| mimic | consensus2_without_neurokit2 | 2,632 | 200/200 | 200/200 |
| ludb | consensus3_with_neurokit2 | 437 | 40/40 | 40/40 |
| mitdb | consensus3_with_neurokit2 | 3,417 | 288/288 | 287/288 |
| incart | consensus3_with_neurokit2 | 5,460 | 450/450 | 450/450 |
| mimic | consensus3_with_neurokit2 | 2,623 | 200/200 | 200/200 |
| ludb | consensus3_without_neurokit2 | 434 | 40/40 | 40/40 |
| mitdb | consensus3_without_neurokit2 | 0 | 0/288 | 0/288 |
| incart | consensus3_without_neurokit2 | 0 | 0/450 | 0/450 |
| mimic | consensus3_without_neurokit2 | 2,617 | 200/200 | 200/200 |

### Infeasible strategies

- mitdb: consensus >=3 without NeuroKit2 is infeasible (2 independent models: openecg, xqrs)
- incart: consensus >=3 without NeuroKit2 is infeasible (2 independent models: openecg, xqrs)

## Sanity check against the production consensus

| Dataset | Strategy | Production events | Ablation events | Match |
|---|---|---:|---:|---:|
| ludb | consensus2 | 462 | 462 | yes |
| ludb | consensus3 | 437 | 437 | yes |
| mitdb | consensus2 | 3,587 | 3,587 | yes |
| mitdb | consensus3 | 3,417 | 3,417 | yes |
| incart | consensus2 | 5,778 | 5,778 | yes |
| incart | consensus3 | 5,460 | 5,460 | yes |
| mimic | consensus2 | 2,633 | 2,633 | yes |
| mimic | consensus3 | 2,623 | 2,623 | yes |

The with-NeuroKit2 variants reproduce the production consensus counts.
The without-NeuroKit2 variants are the new comparison.

## Findings

- ludb: consensus >=2 without NeuroKit2 changes F1 by +0.011 and HR MAE by -1.28 bpm.
- mitdb: consensus >=2 without NeuroKit2 changes F1 by -0.006 and HR MAE by +0.33 bpm.
- incart: consensus >=2 without NeuroKit2 changes F1 by -0.003 and HR MAE by +0.04 bpm.
- mimic: consensus >=2 without NeuroKit2 changes HR MAE by +0.01 bpm (machine rr_interval reference).
- On MIT-BIH and INCART only XQRS and OpenECG remain without
  NeuroKit2, so **consensus >=3 is infeasible**; consensus >=2 remains
  feasible.
- NeuroKit2 is therefore not uniformly harmful or uniformly useful: it
  improves recall where it supplies a reliable second vote, and adds P/T
  false positives where the QRS is low amplitude.
- MIMIC has no beat reference; the HR comparison there uses the machine
  `rr_interval`, not a human consensus.
- The production policy remains unchanged. If a downstream application
  wants to drop NeuroKit2, use the without-NeuroKit2 consensus >=2 and
  accept that consensus >=3 is unavailable on two-model datasets.

## Limitations

- The ablation reuses the existing fused events; it does not rerun
  inference or alter any detector output.
- Records are short 10 s windows (MIT-BIH/INCART: six windows per
  record), so HR is a short-strip estimate.
- Removing a model cannot add detections; it can only change consensus
  support. Lower F1 does not prove the model is harmful outside these
  references.

