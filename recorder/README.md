# Recorder

The Recording Agent maintains the SQLite research history and the curated
Markdown memory projection. It is an audit system for coder and researcher
actions, not an authentication service.

## Modules

- `database.py` — connections, WAL/foreign keys, migrations, integrity, backup.
- `event_logger.py` — append-only events.
- `validation.py` — enums, validation, lifecycle and status transitions.
- `recorder.py` — entity operations and atomic entity+event transactions.
- `memory_manager.py` — versioned memory, revisions and projections.
- `artifact_registry.py` — SHA-256 registration and missing/changed detection.
- `retrieval.py` — FTS5 search, histories and context bundles.
- `agent.py` — high-level façade and coder-agent helpers.
- `cli.py` — `python -m recorder`.
- `bootstrap.py` — idempotent import of the documented initial state.
- `config.py` — explicit/environment/default path resolution.

## Minimal API

```python
from recorder.agent import RecordingAgent

# The role label is provenance, not authentication.
coder = RecordingAgent(actor="coder_agent", actor_type="CODER_AGENT")
coder.record_code_change(["recorder/recorder.py"], change_type="modified")
coder.record_test_result(command="pytest -q", passed=True)
coder.record_task(title="...", description="...")

researcher = RecordingAgent(actor="researcher", actor_type="RESEARCHER")
researcher.record_decision(...)
researcher.approve_experiment(...)
researcher.promote_memory(...)
```

No signing keys, tokens or credential files are required. The recorder records
the declared actor, role, timestamp and linked task/run/artifact.

## Cooperative role guardrails

- Coder role: implementation actions, tests, errors, artifacts, tasks,
  observations and technical decisions.
- Researcher role: scientific decisions, experiment approval, interpretation,
  objective/scientific memory changes and promotion to findings.
- Recording role: mechanical bookkeeping, indexes, integrity, backups.

These are accidental-misuse guardrails. A caller that forges `actor_type` is not
cryptographically prevented. Strong isolation requires separate OS identities
or an authenticated service.

## Configuration

CLI and API use the same resolver: explicit arguments > environment >
repository defaults. `ECG_PROJECT_ROOT` and `ECG_DATABASE_PATH` are honoured by
all CLI commands. `python -m recorder config` prints the effective paths.

## Lifecycle

- `PLANNED`/`APPROVED`: design-stage `QUALITATIVE`/`TECHNICAL` observations.
- `RUNNING`/`COMPLETED`/`FAILED`: execution observations and results.
- `ABANDONED`: persisted cancellation state; no new observations/results.
- Observations never become findings automatically.

## Initialization

First `init` records `DB_INITIALIZED`; repeated `init` records a
`SYSTEM_EVENT`/`database_already_initialized`. Migrations record `DB_MIGRATED`
only when something was applied.

## Test

```bash
conda run -n medresearch python -m pytest -q
```
