# Implementation consistency fixes

Read-only benchmark outputs are preserved. These changes make the active
pipeline internally consistent and auditable; they do not change the reported
scientific conclusions or the production consensus policy.

## 1. Shared optimal event matching

`ecg_ml/feature_bench/metrics.py::match_times` now solves a one-to-one
assignment that maximises matched pairs first and minimises total absolute
timing error second. Experiments 52, 53 and 56 call this shared implementation;
the earlier greedy copies were removed from 52 and 53.

Measured impact of replacing greedy with optimal on existing data:

```text
Part A streams (52)                 1,440 compared   0 TP differences
Part B records (53)                   778 compared   0 TP differences
LUDB feature groups (metrics.py)   14,648 compared   0 TP differences
```

The adversarial case (`refs 0,10`, `preds -9,1`, tolerance 10) now returns two
matches instead of one, and is covered by tests.

## 2. Clustering semantics

Single-link 100 ms clustering is retained as the de-duplication mechanism.
Every cluster records `spread_ms` and `span_flagged`; 52 and 53 write
`cluster_span_audit.csv` per dataset, model and kind.

Part A: 322 of 19,445 clusters (1.66 %) span >100 ms; none bridge two reference
beats. Part B: 20 of 10,384 candidates (0.19 %) span >100 ms; none bridge two
beats. A bounded-span alternative adds clusters and reduces INCART precision,
so it is not adopted. The 0/90/180 ms chaining case is tested.

## 3. ISP per-lead units

`isp_signal()` now converts using the selected lead's own header unit
(`isp_lead_scale`), rejects missing or unsupported units, and no longer assumes
the first lead's unit. The 56 runner uses the same helper. Current ISP headers
are uniform, so existing tables are unchanged.

## 4. Lead-decision validation (Experiment 34)

The manifest builder now fails closed before writing outputs when the decision
export contains:

- an unsupported decision string or an empty `record_uid`/`lead`;
- a duplicate `(record_uid, lead)` decision;
- a record UID outside the frozen cohort;
- a review-queue UID outside the frozen cohort;
- a missing required column.

## 5. Experiment 56 provenance and status

Each run writes `provenance.json` containing the configuration hash, package
versions, device, and per-model checkpoint and preprocessing identity. Call rows
carry `config_id` and task-level states:

```text
inference_status    complete | failed
detection_status    events | zero_detection | failed
delineation_status  complete | partial | zero_detection | failed | not_applicable
```

Signal provenance is a separate per-lead table: units, unit scale, source
split, repair action, non-finite sample count and flatline-run fraction. This
avoids duplicating large payloads in every call row.

MIMIC HR is compared once: median-RR vs `machine_hr` (MAE 1.00 bpm on the
200-record cohort). Trace-time, slowest and fastest estimators remain
descriptive columns; they are not presented as four validated references.

## 6. Not changed

- Experiment 38 is inactive (no processed outputs) and was left untouched.
- Challenge 2020 deduplication and the frozen cohort were not rerun or modified.
- The Workbench queue-path fix is deferred to the standalone workbench repo.
- Experiment 29 and the frozen feature-benchmark tables were not regenerated.
