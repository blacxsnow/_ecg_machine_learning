# Record-level error complementarity across leads and inference streams

## 1. Summary

This analysis asks which of the six inference streams and twelve ECG leads add
independent QRS-detection value, which make correlated errors, and which add
redundant false positives. It uses the existing per-unit evaluation tables only:
no inference was rerun, no model was changed, and no consensus or weighting
policy was introduced.

| Question | Main result |
|---|---|
| Do streams find different true beats? | Almost never uniquely: events found by only one of the six streams are ≤0.1% of detections (maximum 68 events on INCART). |
| Which streams are complementary on misses? | OpenECG/Q recovers 99.7% of XQRS misses on ISP (missed-event Jaccard 0.003); OpenECG/R and NeuroKit2 recover 67–86% of each other's misses on ISP/INCART. |
| Which streams share failures? | XQRS, NeuroKit2 and OpenECG/R share 1.3k–3.2k missed beats on ISP/INCART, indicating common failure modes. |
| Which streams duplicate false positives? | YOLO/Q and SemiSeg/Q share 72% of their ISP false positives (Jaccard 0.720), 54.5% on LUDB and 22.6% on INCART. |
| Which streams add mostly independent false positives? | NeuroKit2 and OpenECG/R: 58–64% of their ISP false positives have no counterpart within 100 ms in another stream. |
| What does uniform stream union buy? | Sensitivity 0.995–1.000 versus 0.983–1.000 for the best single stream, paid for with PPV 0.947–0.972 versus 0.986–0.996. Union F1 0.970–0.986 is below the best single stream (0.987–0.998). |
| Which leads are complementary? | INCART lead I has the most correlated stream errors (mean missed Jaccard 0.219); MIT-BIH V1 is the main shared-error lead; ISP lead II is the most complementary (0.028). |
| Record-level uncertainty | 2,000 native-record bootstrap replicates, seed 20261214; CIs are wide for LUDB (40 records) and MIT-BIH (48 records). |

## 2. Scope

Supervised detection complementarity uses the four annotated datasets. MIMIC and
PTB-XL are excluded because they have no human beat-level annotations.

| Dataset | Native records | Evaluation windows | Units | Reference events | Reference |
|---|---:|---:|---:|---:|---|
| LUDB | 40 | 40 | 2,880 | 25,110 | human QRS apex |
| MIT-BIH | 48 | 288 | 3,456 | 44,016 | human beat annotation |
| INCART | 75 | 450 | 32,400 | 419,976 | human beat annotation |
| ISP | 475 | 475 | 34,200 | 428,256 | derived QRS centre |

Streams evaluated separately:

```text
XQRS/R      wfdb_xqrs  rpeak
NeuroKit2/R neurokit2  rpeak
OpenECG/R   openecg    rpeak
OpenECG/Q   openecg    qrs_estimate
YOLO/Q      yolo1d     qrs_estimate
SemiSeg/Q   semiseg    qrs_estimate
```

## 3. Method

### Missed-reference events

Misses are taken from `reference_events.detected` in the per-unit dataset. That
flag was produced by the shared optimal one-to-one matcher at 100 ms
(`optimal_assignment_v1`). No matching rule was redefined. For a stream pair
(A, B) the reported quantities are:

- `missed_a`, `missed_b`: reference events not detected by each stream;
- `shared_missed`: events missed by both;
- `unique_missed_a`: events missed by A but detected by B;
- `recovered_a_by_b = unique_missed_a / missed_a`;
- `missed_jaccard = shared / (missed_a + missed_b - shared)`.

### False-positive overlap

False positives are `predicted_events.classification == "FP"`. Two false
positives are treated as shared only if their timestamps match within **100 ms**.
Matching is optimal one-to-one on the FP sets (`match_pairs`), applied separately
from reference matching. Shared FP is therefore temporal coincidence, not proof
of the same underlying error.

### Leave-one-out rule

The ablation needs an aggregation across streams/leads. The analysis uses an
explicitly **analysis-only, unweighted union**:

1. concatenate the selected streams' in-window events for a record × lead;
2. single-link cluster the times at 100 ms;
3. take the median of each cluster;
4. match the cluster medians to the reference with the shared 100 ms matcher.

No weights were fitted and no production detector or consensus policy was
changed. Deltas are reported as `full union − union without component`: a
negative F1 delta means removing the component improves the uniform union.

### Bootstrap

Records are resampled, not beats, lead-stream units or windows. The resampling
unit is the **native record**, so all six windows of a MIT-BIH/INCART record are
kept together. Replicates: 2,000; seed: 20261214; percentile 95% CI
(2.5–97.5). The effective record counts are 40 LUDB, 48 MIT-BIH, 75 INCART and
475 ISP.

## 4. Standalone record-level performance

Pooled over leads and records; the record-level matrices are retained in
`record_level_performance_ludb.parquet`, `_mitdb`, `_incart` and (local-only)
`_isp`.

| Dataset | Stream | TP | FP | FN | Se | PPV | F1 |
|---|---|---:|---:|---:|---:|---:|---:|
| LUDB | XQRS/R | 3,892 | 1 | 293 | 0.930 | 1.000 | 0.964 |
| LUDB | NeuroKit2/R | 4,076 | 80 | 109 | 0.974 | 0.981 | 0.977 |
| LUDB | OpenECG/R | 4,102 | 59 | 83 | 0.980 | 0.986 | 0.983 |
| LUDB | OpenECG/Q | 4,179 | 28 | 6 | 0.999 | 0.993 | 0.996 |
| LUDB | YOLO/Q | 4,183 | 18 | 2 | 1.000 | 0.996 | 0.998 |
| LUDB | SemiSeg/Q | 4,180 | 16 | 5 | 0.999 | 0.996 | 0.997 |
| MIT-BIH | XQRS/R | 6,986 | 116 | 350 | 0.952 | 0.984 | 0.968 |
| MIT-BIH | NeuroKit2/R | 6,597 | 172 | 739 | 0.899 | 0.975 | 0.935 |
| MIT-BIH | OpenECG/R | 6,872 | 95 | 464 | 0.937 | 0.986 | 0.961 |
| MIT-BIH | OpenECG/Q | 6,743 | 121 | 593 | 0.919 | 0.982 | 0.950 |
| MIT-BIH | YOLO/Q | 7,242 | 103 | 94 | 0.987 | 0.986 | 0.987 |
| MIT-BIH | SemiSeg/Q | 7,186 | 121 | 150 | 0.980 | 0.983 | 0.981 |
| INCART | XQRS/R | 68,116 | 1,779 | 1,880 | 0.973 | 0.975 | 0.974 |
| INCART | NeuroKit2/R | 64,164 | 1,234 | 5,832 | 0.917 | 0.981 | 0.948 |
| INCART | OpenECG/R | 64,317 | 1,051 | 5,679 | 0.919 | 0.984 | 0.950 |
| INCART | OpenECG/Q | 65,400 | 787 | 4,596 | 0.934 | 0.988 | 0.960 |
| INCART | YOLO/Q | 68,834 | 939 | 1,162 | 0.983 | 0.987 | 0.985 |
| INCART | SemiSeg/Q | 68,765 | 651 | 1,231 | 0.982 | 0.991 | 0.987 |
| ISP | XQRS/R | 58,490 | 874 | 12,886 | 0.819 | 0.985 | 0.895 |
| ISP | NeuroKit2/R | 68,187 | 1,302 | 3,189 | 0.955 | 0.981 | 0.968 |
| ISP | OpenECG/R | 65,323 | 1,495 | 6,053 | 0.915 | 0.978 | 0.945 |
| ISP | OpenECG/Q | 71,256 | 351 | 120 | 0.998 | 0.995 | 0.997 |
| ISP | YOLO/Q | 71,080 | 1,129 | 296 | 0.996 | 0.984 | 0.990 |
| ISP | SemiSeg/Q | 71,302 | 1,119 | 74 | 0.999 | 0.985 | 0.992 |

## 5. Missed-event complementarity

### Selected pairs

| Dataset | A | B | Missed A | Missed B | Shared | Recovered A by B | Recovered B by A | Jaccard |
|---|---|---|---:|---:|---:|---:|---:|---:|
| ISP | XQRS/R | OpenECG/Q | 12,886 | 120 | 38 | 0.997 | 0.683 | 0.003 |
| ISP | NeuroKit2/R | OpenECG/R | 3,189 | 6,053 | 877 | 0.725 | 0.855 | 0.105 |
| ISP | XQRS/R | NeuroKit2/R | 12,886 | 3,189 | 2,194 | — | — | 0.158 |
| INCART | NeuroKit2/R | OpenECG/R | 5,832 | 5,679 | 1,877 | 0.678 | 0.669 | 0.195 |
| INCART | XQRS/R | NeuroKit2/R | 1,880 | 5,832 | 1,341 | 0.714 | 0.770 | 0.210 |
| MIT-BIH | XQRS/R | NeuroKit2/R | 350 | 739 | 203 | 0.420 | 0.725 | 0.229 |
| LUDB | OpenECG/R | OpenECG/Q | 83 | 6 | 0 | 1.000 | 1.000 | 0.000 |

LUDB overlaps are near-zero because most streams miss only a handful of events.
The informative comparisons are ISP, INCART and MIT-BIH.

Key points:

- **Complementarity is asymmetric.** OpenECG/Q recovers almost every XQRS miss
  on ISP, but XQRS recovers only 68% of OpenECG/Q misses. The weak stream gains
  from the strong one, not vice versa.
- **Correlated failures exist.** On ISP, XQRS and NeuroKit2 share 2,194 missed
  beats; XQRS and OpenECG/R share 3,234. On INCART, NeuroKit2 and OpenECG/R
  share 1,877. These are concentrated failure modes, not independent noise.
- **Lead I is the INCART problem lead.** Mean missed-event Jaccard across stream
  pairs is 0.219 on lead I (recovery 0.637), versus 0.083 on V1 and 0.087 on
  aVF. On ISP, lead II is the most complementary (Jaccard 0.028) and aVF/V4 the
  least (0.094/0.096). On MIT-BIH, V1 has the largest shared-miss count (1,092)
  and V5 the lowest Jaccard (0.092).

### Unique detections

Events detected by exactly one of the six streams:

| Dataset | XQRS/R | NeuroKit2/R | OpenECG/R | OpenECG/Q | YOLO/Q | SemiSeg/Q |
|---|---:|---:|---:|---:|---:|---:|
| LUDB | 0 | 0 | 0 | 0 | 0 | 0 |
| MIT-BIH | 8 | 3 | 1 | 2 | 3 | 3 |
| INCART | 68 | 4 | 9 | 34 | 38 | 39 |
| ISP | 0 | 1 | 1 | 20 | 1 | 5 |

These are ≤0.1% of detected events. The streams are therefore **highly redundant
for true detections**; the practical differences are in which beats they miss
relative to each other and in their false-positive behaviour.

## 6. False-positive overlap

### Selected pairs

| Dataset | A | B | FP A | FP B | Shared | Unique A | Unique B | Shared frac A | Shared frac B | Jaccard |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| ISP | YOLO/Q | SemiSeg/Q | 1,129 | 1,119 | 941 | 188 | 178 | 0.833 | 0.841 | 0.720 |
| LUDB | YOLO/Q | SemiSeg/Q | 18 | 16 | 12 | 6 | 4 | 0.667 | 0.750 | 0.545 |
| INCART | YOLO/Q | SemiSeg/Q | 939 | 651 | 293 | 646 | 358 | 0.312 | 0.450 | 0.226 |
| MIT-BIH | YOLO/Q | SemiSeg/Q | 103 | 121 | 37 | 66 | 84 | 0.359 | 0.306 | 0.198 |
| ISP | XQRS/R | YOLO/Q | 874 | 1,129 | 628 | 246 | 501 | 0.719 | 0.556 | 0.457 |
| ISP | XQRS/R | NeuroKit2/R | 874 | 1,302 | 426 | 448 | 876 | 0.487 | 0.327 | 0.243 |
| LUDB | XQRS/R | NeuroKit2/R | 1 | 80 | 0 | 1 | 80 | 0.000 | 0.000 | 0.000 |

### False positives unique to a stream

Share of a stream's false positives with no other stream's FP within 100 ms:

| Dataset | XQRS/R | NeuroKit2/R | OpenECG/R | OpenECG/Q | YOLO/Q | SemiSeg/Q |
|---|---:|---:|---:|---:|---:|---:|
| LUDB | 0.000 | 0.725 | 0.508 | 0.393 | 0.000 | 0.250 |
| MIT-BIH | 0.534 | 0.709 | 0.495 | 0.645 | 0.301 | 0.479 |
| INCART | 0.564 | 0.573 | 0.605 | 0.465 | 0.298 | 0.313 |
| ISP | 0.105 | 0.578 | 0.639 | 0.382 | 0.066 | 0.126 |

- YOLO/Q and SemiSeg/Q are strongly redundant: on ISP, 83–84% of each one's
  false positives are shared and Jaccard is 0.720. Adding both adds little
  independent false-positive information.
- NeuroKit2 and OpenECG/R introduce the most independent false positives
  (58–64% unique on ISP). They are the main precision drags on the union.
- XQRS and YOLO produce few unique false positives on ISP (10.5% and 6.6%),
  despite very different detection behaviour.

## 7. Leave-one-stream-out

Deltas are `full union − union without stream`. Negative F1 means removal
improves the uniform union. Brackets are bootstrap 95% CIs.

### Delta F1

| Stream | LUDB | MIT-BIH | INCART | ISP |
|---|---:|---:|---:|---:|
| XQRS/R | +0.0000 [+0.0000,+0.0000] | -0.0025 [-0.0050,-0.0007] | -0.0055 [-0.0077,-0.0036] | -0.0006 [-0.0008,-0.0004] |
| NeuroKit2/R | -0.0067 [-0.0135,-0.0016] | -0.0068 [-0.0130,-0.0025] | -0.0043 [-0.0072,-0.0022] | -0.0046 [-0.0056,-0.0037] |
| OpenECG/R | -0.0027 [-0.0071,+0.0000] | -0.0021 [-0.0033,-0.0010] | -0.0039 [-0.0052,-0.0027] | -0.0057 [-0.0068,-0.0048] |
| OpenECG/Q | -0.0012 [-0.0033,+0.0000] | -0.0023 [-0.0054,-0.0003] | -0.0007 [-0.0011,-0.0003] | -0.0005 [-0.0010,-0.0000] |
| YOLO/Q | +0.0000 [+0.0000,+0.0000] | +0.0003 [-0.0017,+0.0030] | -0.0012 [-0.0018,-0.0007] | -0.0004 [-0.0006,-0.0002] |
| SemiSeg/Q | +0.0001 [+0.0000,+0.0004] | +0.0010 [-0.0007,+0.0029] | -0.0001 [-0.0010,+0.0006] | -0.0005 [-0.0009,-0.0002] |

### Delta sensitivity (positive = stream adds true detections)

| Stream | LUDB | MIT-BIH | INCART | ISP |
|---|---:|---:|---:|---:|
| XQRS/R | 0.0000 | +0.0011 | +0.0009 | -0.0000 |
| NeuroKit2/R | 0.0000 | +0.0004 | +0.0001 | -0.0000 |
| OpenECG/R | 0.0000 | +0.0001 | +0.0001 | -0.0000 |
| OpenECG/Q | 0.0000 | +0.0001 | +0.0006 | +0.0003 |
| YOLO/Q | 0.0000 | +0.0003 | +0.0006 | +0.0000 |
| SemiSeg/Q | 0.0000 | +0.0003 | +0.0005 | +0.0001 |

### Delta PPV (negative = stream lowers precision)

| Stream | LUDB | MIT-BIH | INCART | ISP |
|---|---:|---:|---:|---:|
| XQRS/R | 0.0000 | -0.0058 | -0.0113 | -0.0012 |
| NeuroKit2/R | -0.0131 | -0.0136 | -0.0083 | -0.0089 |
| OpenECG/R | -0.0052 | -0.0041 | -0.0075 | -0.0110 |
| OpenECG/Q | -0.0023 | -0.0046 | -0.0019 | -0.0012 |
| YOLO/Q | 0.0000 | +0.0004 | -0.0028 | -0.0007 |
| SemiSeg/Q | +0.0002 | +0.0016 | -0.0007 | -0.0011 |

Interpretation:

- **NeuroKit2 adds no measurable sensitivity** (≤0.0004 in every dataset) but
  costs the most precision; removing it improves union F1 in all four datasets.
  Its standalone recall deficit is already covered by other streams.
- **OpenECG/R** behaves similarly: negligible sensitivity gain, the largest PPV
  cost on ISP (-0.0110).
- **XQRS adds the most sensitivity on MIT-BIH (+0.0011) and INCART (+0.0009)**
  but also costs precision; on INCART removing it improves F1 by 0.0055.
- **OpenECG/Q and YOLO add sensitivity on INCART** (+0.0006 each), and
  OpenECG/Q adds +0.0003 on ISP, while costing little precision. They are the
  most useful streams in a uniform union.
- **SemiSeg** adds INCART sensitivity (+0.0005) at near-zero F1 cost; on
  MIT-BIH removing it slightly hurts (+0.0010 delta but the CI includes zero).

The uniform union itself is not a viable detector: it reaches Se 0.995–1.000
but PPV only 0.947–0.972. Its F1 (0.970–0.986) is below the best single stream
on every dataset (0.987–0.998). These deltas describe redundancy and precision
cost under equal weighting, **not** the value a fitted weighted ensemble could
extract.

## 8. Leave-one-lead-out

Deltas are `full union − union without lead`, so a negative F1 means removing
the lead improves the uniform union. Only leads present in a dataset are shown.

| Lead | LUDB | MIT-BIH | INCART | ISP |
|---|---:|---:|---:|---:|
| I | -0.0000 [-0.0010,+0.0010] | — | -0.0049 [-0.0069,-0.0031] | +0.0001 [-0.0002,+0.0003] |
| II | +0.0008 [-0.0000,+0.0017] | +0.0074 [-0.0014,+0.0164] | +0.0005 [-0.0002,+0.0011] | -0.0002 [-0.0005,+0.0001] |
| III | -0.0014 [-0.0038,+0.0005] | — | +0.0002 [-0.0008,+0.0010] | -0.0019 [-0.0025,-0.0013] |
| aVR | +0.0004 [-0.0006,+0.0013] | — | -0.0000 [-0.0012,+0.0008] | +0.0004 [+0.0002,+0.0006] |
| aVL | +0.0005 [-0.0005,+0.0015] | — | -0.0034 [-0.0055,-0.0017] | -0.0005 [-0.0008,-0.0002] |
| aVF | -0.0006 [-0.0023,+0.0006] | — | +0.0006 [-0.0003,+0.0013] | -0.0021 [-0.0027,-0.0015] |
| V1 | -0.0003 [-0.0018,+0.0009] | -0.0087 [-0.0175,-0.0003] | +0.0017 [+0.0012,+0.0023] | +0.0005 [+0.0003,+0.0007] |
| V2 | -0.0000 [-0.0014,+0.0012] | +0.0001 [-0.0005,+0.0009] | +0.0016 [+0.0010,+0.0022] | +0.0008 [+0.0006,+0.0010] |
| V3 | -0.0007 [-0.0021,+0.0003] | — | +0.0004 [-0.0011,+0.0016] | +0.0007 [+0.0006,+0.0009] |
| V4 | -0.0001 [-0.0012,+0.0006] | +0.0002 [+0.0000,+0.0007] | +0.0005 [-0.0010,+0.0016] | +0.0007 [+0.0006,+0.0008] |
| V5 | +0.0005 [-0.0002,+0.0013] | +0.0008 [+0.0000,+0.0018] | +0.0019 [+0.0014,+0.0025] | +0.0008 [+0.0006,+0.0009] |
| V6 | +0.0010 [+0.0002,+0.0021] | — | +0.0010 [-0.0007,+0.0022] | +0.0007 [+0.0005,+0.0009] |

Per-stream lead effects (`leave_one_lead_out_by_stream.csv`):

- **MIT-BIH:** removing lead II hurts every stream the most (+0.0077 to
  +0.0205 F1). Removing V1 helps five of six streams (-0.0067 to -0.0230), the
  exception being OpenECG/Q (+0.0090): its delineation stream depends on V1 more
  than the others. V1 is where the shared errors concentrate overall, and the
  union-level V1 delta (-0.0087) is consistent with that.
- **INCART:** removing lead I improves every stream (-0.0014 to -0.0079) and
  removing aVL improves every stream (-0.0013 to -0.0038). Removing V2 or V5
  hurts every stream (+0.0006 to +0.0024). This matches lead I's high
  missed-event overlap and low PPV.
- **ISP:** removing aVL or III improves every stream (-0.0002 to -0.0161 for
  aVL, -0.0002 to -0.0128 for III); removing V4/V5/V6 hurts. XQRS is the most
  sensitive stream to lead removal.
- **LUDB:** effects are small (<0.003); removing III or aVF helps slightly, and
  removing V3/V4 hurts slightly for some streams.

A negative union delta does **not** mean the lead is clinically uninformative.
It means the lead contributes more false positives than true detections *under
uniform cross-stream union*. The standalone per-lead tables in
`lead_stream_performance.csv` show the opposite ranking: V5/V6/V1 are among the
strongest leads for single-stream detection.

## 9. Bootstrap uncertainty

Record-level bootstrap, 2,000 replicates, seed 20261214. CIs for all analyses
are in `bootstrap_ci.csv` (711 rows).

| Dataset | Union Se | Union PPV | Union F1 | 95% CI F1 |
|---|---:|---:|---:|---|
| LUDB | 1.000 | 0.972 | 0.986 | 0.974–0.996 |
| MIT-BIH | 0.996 | 0.951 | 0.973 | 0.963–0.982 |
| INCART | 0.995 | 0.947 | 0.970 | 0.962–0.977 |
| ISP | 1.000 | 0.957 | 0.978 | 0.975–0.981 |

Example comparisons:

| Dataset | Comparison | Estimate | 95% CI |
|---|---|---:|---|
| MIT-BIH | Remove V1, delta F1 | -0.0087 | -0.0175 to -0.0003 |
| INCART | Remove lead I, delta F1 | -0.0049 | -0.0069 to -0.0031 |
| INCART | Remove XQRS, delta F1 | -0.0055 | -0.0077 to -0.0036 |
| ISP | Remove OpenECG/R, delta F1 | -0.0057 | -0.0068 to -0.0048 |
| ISP | YOLO/SemiSeg FP Jaccard | 0.720 | 0.655 to 0.776 |
| ISP | XQRS→OpenECG/Q recovered fraction | 0.997 | 0.994 to 0.999 |

LUDB and MIT-BIH CIs are wide because only 40 and 48 native records are
available. ISP (475 records) and INCART (75 records, 450 windows) are more
stable, but INCART still has only 75 independent patients.

## 10. Findings

1. **True-beat detection is highly redundant.** No stream contributes more than
   0.1% unique true detections. Choosing between streams is mainly about false
   positives and failure modes, not about finding different beats.
2. **Missed-event complementarity is real but asymmetric.** A strong stream
   recovers most of a weak stream's misses, while the reverse recovery is much
   smaller. OpenECG/Q vs XQRS on ISP is the clearest example (0.997 vs 0.683).
3. **Failures cluster by family.** XQRS, NeuroKit2 and OpenECG/R share thousands
   of missed beats on ISP/INCART. These are correlated failure modes, not
   independent errors, so summing their votes does not diversify risk.
4. **OpenECG's two streams are not interchangeable.** OpenECG/Q recovers 99.7%
   of XQRS misses with a missed-event Jaccard of 0.003; OpenECG/R is much closer
   to NeuroKit2/XQRS and shares their failures. Keeping both streams separate was
   necessary.
5. **YOLO/Q and SemiSeg/Q duplicate false positives** (72% shared on ISP),
   while NeuroKit2/OpenECG/R introduce mostly independent false positives.
6. **Uniform union is precision-limited.** It gains at most 1.2 pp sensitivity
   over the best single stream and loses 2–4 pp PPV. The useful signal for a
   later weighted ensemble is the complementarity structure, not the union F1.
7. **Lead value depends on the question.** Precordial leads are strongest for
   single-stream detection, but INCART lead I, MIT-BIH V1, and ISP aVL/III are
   the main sources of correlated errors in a uniform union.

## 11. Limitations

- The union ablation is unweighted and analysis-only. Its F1 is not a proposed
  detector, and removing a stream under equal weighting is not evidence that the
  stream is useless in a fitted ensemble.
- FP shared counts use temporal coincidence at 100 ms. They do not prove that
  two models made the same underlying error.
- Missed-event sets inherit the 100 ms matcher from the per-unit dataset. No
  independent reference matching was performed.
- Pooled counts weight every lead-window equally. The same physical beat can
  contribute up to 12 lead observations. Dataset-stratified results are reported,
  but lead-level pooling is not beat-independent.
- Bootstrap resamples native records and keeps all their windows/leads together,
  but pooled point estimates still treat lead-windows as the unit of analysis.
- ISP reference beats are derived from QRS intervals with the project alpha
  mapping, so ISP timing and HR are not independent of that mapping.
- MIMIC and PTB-XL are excluded: no human beat annotations.
- Unique-detection counts are very small, so stream-specific incremental value
  is estimated with wide uncertainty even when the pooled counts are large.
- No inference, model, checkpoint, consensus policy or production default was
  changed.

## 12. Artifacts and reproduction

Directory: `results/tables/complementarity_analysis/`

```text
record_level_performance.parquet          # all datasets (contains ISP; local-only)
record_level_performance_{ludb,mitdb,incart,isp}.parquet
stream_performance.csv
lead_stream_performance.csv
missed_overlap.csv                        # per lead and pooled per dataset
missed_overlap_by_record.parquet
missed_overlap_by_record_{dataset}.parquet
fp_overlap.csv
fp_overlap_by_record.parquet
fp_overlap_by_record_{dataset}.parquet
leave_one_stream_out.csv
leave_one_out_by_record.parquet
leave_one_out_by_record_{dataset}.parquet
leave_one_lead_out.csv
leave_one_lead_out_by_stream.csv
stream_unique_contribution.csv
bootstrap_ci.csv
configuration.json
```

ISP row-level outputs and the combined row-level tables that include ISP must
remain local-only (`results/tables/complementarity_analysis/*_isp.parquet` and
the combined `*_by_record.parquet` / `record_level_performance.parquet`).

Reproduce:

```bash
conda run -n medresearch python experiments/59_complementarity_analysis.py run \
  --datasets ludb,mitdb,incart,isp --bootstrap 2000
```

Configuration/provenance: `configuration.json` records the input paths, stream
definitions, 100 ms matching rules, union rule, bootstrap seed and replicate
count, and confirms that no weights or policy changes were applied.
