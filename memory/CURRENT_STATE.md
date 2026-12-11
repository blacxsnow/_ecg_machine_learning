# Current Project State

> Generated from SQLite. Do not edit by hand: update the database through
> the Recording Agent or its CLI, then rebuild the projection.

- Generated at: 2026-12-09T03:17:33.397Z
- Database: `database/research.db`
- Schema version: 1
- Counts: {"artifacts": 113, "decisions": 5, "events": 244, "experiments": 3, "memory_entries": 22, "observations": 9}

## Next Planned Experiments: Define a formal protocol before the next ECG experiment

The next scientific step requires a researcher-defined protocol with objective, hypothesis, cohort, folds, sampling rates, metrics, tolerances and stopping rules. This planning note is not an approved experiment.

## Current Project Status: Infrastructure initialised; experiments remain exploratory

The SQLite research database, Recording Agent and persistent memory were initialised on 2026-12-09. Existing notebooks were archived and their reusable code was extracted into ecg_ml/. No formal experiment has been designed or approved, and no finding has been established.

## Experiment Status
| ID | Experiment | Status | Updated |
|---:|---|---|---|
| 3 | Full-cohort PCA sampling rate × filtering — PTB-XL | COMPLETED | 2026-12-09T03:17:33.373Z |
| 2 | Structural rank-8 lead geometry versus empirical PCA rank — PTB-XL 100 records | COMPLETED | 2026-12-09T02:28:31.273Z |
| 1 | Filtered vs unfiltered individual-record PCA — PTB-XL 100 records | COMPLETED | 2026-12-09T02:08:13.917Z |

## Open Tasks
_No open tasks._

## Recent Events
- `2026-12-09T03:17:33.393Z` ARTIFACT_CHANGED [RECORDING_AGENT:recording_agent] ARTIFACT:113 — Registered OTHER artifact: Research database JSON export
- `2026-12-09T03:17:33.385Z` AGENT_RUN_COMPLETED [RECORDING_AGENT:recording_agent] AGENT_RUN:full-cohort-pca-2026-12-09 — Agent run full-cohort-pca-2026-12-09 finished as COMPLETED
- `2026-12-09T03:17:33.381Z` TASK_COMPLETED [RECORDING_AGENT:recording_agent] TASK:9 — Task 9 is now COMPLETED
- `2026-12-09T03:17:33.380Z` SYSTEM_EVENT [RECORDING_AGENT:recording_agent] TASK:9 — Linked TASK:9 to EXPERIMENT:3 (executes_experiment)
- `2026-12-09T03:17:33.373Z` EXPERIMENT_COMPLETED [RECORDING_AGENT:recording_agent] EXPERIMENT:3 — Experiment 3 is now COMPLETED
- `2026-12-09T03:17:33.370Z` RESULT_GENERATED [RECORDING_AGENT:recording_agent] EXPERIMENT:3 — Recorded result for experiment 3
- `2026-12-09T03:17:33.366Z` ARTIFACT_REGISTERED [RECORDING_AGENT:recording_agent] ARTIFACT:112 — Registered REPORT artifact: Full-cohort PCA sampling/filter report
- `2026-12-09T03:17:33.362Z` ARTIFACT_REGISTERED [RECORDING_AGENT:recording_agent] ARTIFACT:111 — Registered PLOT artifact: structural_vs_pca8
- `2026-12-09T03:17:33.359Z` ARTIFACT_REGISTERED [RECORDING_AGENT:recording_agent] ARTIFACT:110 — Registered PLOT artifact: split_performance
- `2026-12-09T03:17:33.355Z` ARTIFACT_REGISTERED [RECORDING_AGENT:recording_agent] ARTIFACT:109 — Registered PLOT artifact: sampling_rate_paired_rmse
- `2026-12-09T03:17:33.350Z` ARTIFACT_REGISTERED [RECORDING_AGENT:recording_agent] ARTIFACT:108 — Registered PLOT artifact: rmse_vs_components
- `2026-12-09T03:17:33.346Z` ARTIFACT_REGISTERED [RECORDING_AGENT:recording_agent] ARTIFACT:107 — Registered PLOT artifact: patient_level_rmse
- `2026-12-09T03:17:33.342Z` ARTIFACT_REGISTERED [RECORDING_AGENT:recording_agent] ARTIFACT:106 — Registered PLOT artifact: filtering_paired_rmse
- `2026-12-09T03:17:33.337Z` ARTIFACT_REGISTERED [RECORDING_AGENT:recording_agent] ARTIFACT:105 — Registered PLOT artifact: filter_alteration_full_cohort
- `2026-12-09T03:17:33.332Z` ARTIFACT_REGISTERED [RECORDING_AGENT:recording_agent] ARTIFACT:104 — Registered PLOT artifact: explained_variance
- `2026-12-09T03:17:33.327Z` ARTIFACT_REGISTERED [RECORDING_AGENT:recording_agent] ARTIFACT:103 — Registered OTHER artifact: filter_paired_rate
- `2026-12-09T03:17:33.321Z` ARTIFACT_REGISTERED [RECORDING_AGENT:recording_agent] ARTIFACT:102 — Registered OTHER artifact: filter_metrics
- `2026-12-09T03:17:33.310Z` ARTIFACT_REGISTERED [RECORDING_AGENT:recording_agent] ARTIFACT:101 — Registered OTHER artifact: paired_filter_records
- `2026-12-09T03:17:33.295Z` ARTIFACT_REGISTERED [RECORDING_AGENT:recording_agent] ARTIFACT:100 — Registered OTHER artifact: paired_rate_records
- `2026-12-09T03:17:33.281Z` ARTIFACT_REGISTERED [RECORDING_AGENT:recording_agent] ARTIFACT:99 — Registered OTHER artifact: patient_metrics
