# Full-record inference probe: full-array versus overlapping chunks

Prototype probe, not a benchmark. The goal was to decide **how** the core
should be run on 30-minute records, not to produce headline metrics. Two
questions:

1. Can the models be called once on a long array?
2. If not, does 3 s chunk overlap change detection performance when overlap
   duplicates are merged by timestamp?

The scripts are local-only prototypes in `tmp/` (`full_array_probe.py`,
`overlap_mini.py`). Promotion into `ecg_ml` is planned work, not implemented
library API; none of the numbers below come from committed production code.

## Datasets and analysed duration

| Dataset | Record(s) | Duration analysed | Lead | Reference |
|---|---|---:|---|---|
| MIT-BIH | 205 | 300–600 s (300 s continuous trace) | MLII | 469 beat annotations (452 N, 16 V, 1 F) |
| MIT-BIH | 100, 205 | 10 min (300–900 s) and full 1,800 s | MLII | beat annotations |
| INCART | I01, I02 | 10 min (300–900 s) and full 1,800 s | II | beat annotations |

MIT-BIH nominal record duration is 1,805.56 s; INCART is 1,800 s. The 10-minute
segment is not the same signal portion as the full record, so the 10 min versus
30 min comparison mixes duration and content.

Matching tolerance is 100 ms at the R-peak. Delineator events are paired
QRS onset/offset converted to a beat centre with the project alpha mapping.

## Probe 1: one call on a continuous 5-minute array

Models were called once with the full 108,000-sample (360 Hz, 300 s) array,
one model per process.

| Model | Events | TP | FP | FN | F1 | MAE ms |
|---|---:|---:|---:|---:|---:|---:|
| wfdb_xqrs | 467 | 467 | 0 | 2 | 0.9979 | 1.15 |
| wfdb_gqrs | 463 | 463 | 0 | 6 | 0.9936 | 34.63 |
| heartpy | 465 | 453 | 12 | 16 | 0.9700 | 1.45 |
| biosppy | 464 | 464 | 0 | 5 | 0.9946 | 2.00 |
| neurokit2 (R-peak) | 454 | 454 | 0 | 15 | 0.9837 | 0.37 |
| openecg (R-peak) | 461 | 461 | 0 | 8 | 0.9914 | 1.23 |
| openecg (QRS estimate) | 9 | 9 | 0 | 460 | 0.0377 | 4.83 |
| yolo1d (QRS estimate) | 15 | 6 | 9 | 463 | 0.0248 | 68.61 |
| semiseg (QRS estimate) | 15 | 3 | 12 | 466 | 0.0124 | 49.61 |

Core-five consensus on the same trace:

| Strategy | Events | TP | FP | FN | F1 |
|---|---:|---:|---:|---:|---:|
| consensus2 | 470 | 462 | 8 | 7 | 0.9840 |
| consensus3 | 455 | 455 | 0 | 14 | 0.9848 |
| detector_union | 469 | 469 | 0 | 0 | 1.0000 |
| detector_plus_rescue | 477 | 469 | 8 | 0 | 0.9915 |

Findings:

- **R-peak models handle full long arrays.** XQRS, GQRS, HeartPy, BioSPPy,
  NeuroKit2 and OpenECG R-peak all return near-complete detections and run in
  ≤1.7 s.
- **QRS delineators do not scan a long array.** OpenECG QRS, YOLO-1D and
  SemiSeg each return 9–15 events on a trace containing 469 beats. They behave
  as fixed-window models and silently truncate.
- Peak RSS was 1.7 GB (YOLO-1D); no OOM.
- A full five-model core therefore requires chunking. R-peak-only inference
  and `detector_union` can run unchunked.

## Probe 2: 10 s chunks with 0 s versus 3 s overlap

Chunks are 10 s, merged by timestamp with a 100 ms duplicate tolerance. Ten
minute and full-record runs use the same settings. Micro-F1 over all beats:

| Model | 10 min / 0 s | 10 min / 3 s | 30 min / 0 s | 30 min / 3 s |
|---|---:|---:|---:|---:|
| YOLO-1D | 0.9789 | 0.9789 | **0.9887** | 0.9870 |
| OpenECG | 0.9311 | **0.9475** | 0.9516 | **0.9666** |
| SemiSeg | 0.9778 | 0.9752 | **0.9865** | 0.9857 |

Aggregate TP / FP / FN on the full records:

| Model | Overlap | TP | FP | FN |
|---|---:|---:|---:|---:|
| YOLO-1D | 0 s | 10,306 | 197 | 38 |
| YOLO-1D | 3 s | 10,293 | 221 | 51 |
| OpenECG | 0 s | 9,542 | 168 | 802 |
| OpenECG | 3 s | 9,844 | 181 | 500 |
| SemiSeg | 0 s | 10,262 | 198 | 82 |
| SemiSeg | 3 s | 10,252 | 206 | 92 |

Findings:

- **OpenECG benefits from overlap**, and the benefit persists on 30-minute
  records: F1 0.931 → 0.948 (10 min) and 0.952 → 0.967 (30 min), with 302
  fewer false negatives. OpenECG loses beats near chunk edges.
- **YOLO-1D is neutral to slightly worse with overlap** on full records
  (0.9887 → 0.9870) because extra chunk edges add a few false positives.
- **SemiSeg is neutral** with 100 ms merging (0.9865 → 0.9857). A 3 s overlap
  is not a substitute for the wide boundary-context margin reported in
  `window_position_benchmark.md`.
- OpenECG still under-estimates INCART HR because it misses beats
  (10 min 3 s overlap: 88.7 bpm versus 94.3 reference; full record: 86.1
  versus 94.3). Better overlap narrows but does not close that gap.

## Duplicate-merge tolerance

The merge tolerance is the load-bearing parameter. On the 10-minute records:

| Merge tolerance | SemiSeg behaviour |
|---|---|
| 50 ms | 137–254 false positives per record from duplicated edge detections |
| 100 ms | F1 returns to the no-overlap level |

SemiSeg timestamp jitter is ~24 ms on average with ranges up to ~100 ms, which
is why 50 ms is too tight. **Use 100 ms for overlap deduplication**, matching
the beat-matching tolerance.

## Conclusions

1. Chunking is mandatory for the delineating models; the R-peak models can run
   unchunked on at least 5-minute arrays.
2. Use 10 s chunks with 3 s overlap and 100 ms timestamp deduplication for the
   five-model core. Three seconds is a floor for the delineators' edge needs;
   SemiSeg boundary timing needs a much wider context margin that overlap alone
   does not provide.
3. Do not shrink the merge tolerance to 50 ms to "reduce duplicates"; it
   converts model timestamp jitter into false positives.
4. This probe used four records. It establishes feasibility and direction, not
   effect sizes for the full cohort.

## Limitations

- Four records, one lead each; MIT-BIH MLII and INCART II.
- The 10-minute window and full record are different signal portions.
- Prototype merge code is timestamp-only in this probe; a production merge must
  also use signal values and event labels, which is the planned overlap module.
- No confidence-weighted merge was tested here.
- Results are aggregated; per-model event dumps are local-only under `tmp/`.
