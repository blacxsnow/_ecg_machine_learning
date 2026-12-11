# Decision History

> Generated from SQLite. Do not edit by hand: update the database through
> the Recording Agent or its CLI, then rebuild the projection.

- Generated at: 2026-12-09T03:17:33.397Z
- Database: `database/research.db`
- Schema version: 1
- Counts: {"artifacts": 113, "decisions": 5, "events": 244, "experiments": 3, "memory_entries": 22, "observations": 9}

## 1. Adopt SQLite as historical source of truth

- Category: `ARCHITECTURE`
- Status: `ACTIVE`
- Decided by: researcher
- Created: 2026-12-08T23:40:58.634Z

**Decision**

Adopt three layers: a SQLite append-only research history, curated persistent project memory, and a Recording Agent that maintains the relationship between them.

**Rationale**

The project needs durable, auditable records of decisions, experiments, observations, artifacts and memory revisions.

**Evidence**

User task specification, 2026-12-09.

## 2. Use Polars rather than pandas for new analysis code

- Category: `SOFTWARE`
- Status: `ACTIVE`
- Decided by: researcher
- Created: 2026-12-08T23:40:58.636Z

**Decision**

Use Polars for new tabular analysis and metadata handling.

**Rationale**

User instruction; most recent exploratory code already uses Polars.

**Evidence**

Session instruction, 2026-12-09.

## 3. Use the medresearch Conda environment

- Category: `INFRASTRUCTURE`
- Status: `ACTIVE`
- Decided by: researcher
- Created: 2026-12-08T23:40:58.637Z

**Decision**

Run analysis and tests in the medresearch Conda environment.

**Rationale**

The environment contains Python 3.11, WFDB, Polars, pytest and the scientific stack used by the notebooks.

**Evidence**

Session instruction, 2026-12-09.

## 4. Do not implement new ECG experiments during infrastructure work

- Category: `EXPERIMENTAL`
- Status: `ACTIVE`
- Decided by: researcher
- Created: 2026-12-08T23:40:58.639Z

**Decision**

Infrastructure work must not add new ECG scientific experiments; only existing exploratory code may be reorganised.

**Rationale**

Separates engineering changes from scientific evidence.

**Evidence**

User task specification, 2026-12-09.

## 5. Treat imported notebook outputs as provisional observations

- Category: `SCIENTIFIC`
- Status: `ACTIVE`
- Decided by: researcher
- Created: 2026-12-08T23:40:58.640Z

**Decision**

Import existing notebook outputs as OBSERVATION records with provenance; do not create retrospective experiments or findings.

**Rationale**

The notebooks are exploratory, some are defective, and no formal protocol or researcher interpretation exists.

**Evidence**

Repository inspection and user instruction, 2026-12-09.
