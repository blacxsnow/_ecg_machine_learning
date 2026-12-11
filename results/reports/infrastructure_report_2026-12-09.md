# Recording Infrastructure Report — 2026-12-09

## Implemented architecture

Three layers are in place:

1. **SQLite research history** (`database/research.db`) — append-only events,
   immutable decisions and observations, versioned experiments, tasks,
   artifacts, metrics, agent runs, datasets, memory entries/revisions and
   generic record links.
2. **Persistent project memory** (`memory/`) — curated active knowledge plus
   generated decision, experiment and open-question indexes.
3. **Recording Agent** (`recorder/`) — validates and records entities and
   events atomically, maintains search/memory projections, retrieves context,
   checks integrity, and backs up the database.

SQLite is the historical source of truth. Markdown memory files are projections
that can be rebuilt from SQLite. The live database, WAL files, backups and logs
are local-only and excluded from Git; schema/migrations, memory projections,
JSON exports and reports are tracked.

## Directory tree

```text
_ecg_machine_learning/
├── ecg_ml/                 # reusable analysis modules
├── experiments/            # runnable experiment scripts
├── notebooks/archive/      # unmodified original notebooks
├── results/
│   ├── figures/archive/    # original notebook plots
│   ├── tables/             # CSV/Parquet/JSON outputs and export
│   └── reports/            # reports, including this one
├── recorder/               # agent, recorder, memory, retrieval, CLI
├── database/
│   ├── research.db         # local source of truth (ignored by Git)
│   ├── schema.sql
│   ├── migrations/0001_initial.sql
│   └── backups/
├── memory/                 # generated projections + memory_schema.json
├── logs/                   # local runtime logs
├── tests/                  # pytest suite
├── pyproject.toml
├── environment.yml
├── initialize.md
└── datasets/               # raw data, ignored by Git
```

## Database schema (version 1)

Tables: `schema_migrations`, `events`, `datasets`, `hypotheses`, `experiments`,
`decisions`, `tasks`, `artifacts`, `observations`, `memory_entries`,
`memory_revisions`, `agent_runs`, `metrics`, `record_links`, and the FTS5
`search_index`.

Key properties:

- SQLite WAL, foreign keys ON, `synchronous=FULL`, busy timeout and retrying
  `BEGIN IMMEDIATE` writes.
- UTC ISO-8601 timestamps.
- Events and memory revisions are append-only through abort triggers.
- Decision, artifact and observation content is immutable; changes are new
  records and supersession links.
- Memory content is versioned; one active version per `memory_key`; every
  content change writes `memory_revisions`.
- Experiment approval requires researcher authority; interpretation fields
  require researcher authority.
- JSON columns are validated; non-finite numbers are rejected.
- Indexes cover events, entity lookups, statuses, supersession, artifacts,
  observations, memory, metrics and links.

## Recording Agent API

```python
from recorder.agent import RecordingAgent

agent = RecordingAgent()
agent.record_event(...)
agent.record_decision(...)
agent.record_experiment(...)
agent.record_observation(...)
agent.record_result(...)
agent.record_task(...)
agent.record_agent_run(...)
agent.register_artifact(...)
agent.update_memory(...)
agent.retrieve_memory(...)
agent.get_project_state()
agent.get_experiment_history(...)
agent.get_decision_history(...)
agent.get_context(...)
```

Helper operations for the coder agent: `preflight`, `record_code_change`,
`record_test_result`, `record_error`, `record_inconsistency`.

## CLI

```bash
python -m recorder init
python -m recorder bootstrap
python -m recorder migrate
python -m recorder status
python -m recorder check
python -m recorder backup
python -m recorder export --output results/tables/research_export.json
python -m recorder log-event ...
python -m recorder decisions list|show|add|supersede
python -m recorder hypotheses list|add
python -m recorder experiments list|show|add|approve|status|result
python -m recorder observations add|interpret
python -m recorder tasks list|add|status
python -m recorder memory show|search|update|promote|rebuild
python -m recorder artifacts list|register|verify
python -m recorder datasets list|add
python -m recorder agent-runs list|start|finish
python -m recorder history --entity-type ... --entity-id ...
python -m recorder context --task "..."
python -m recorder link ...
```

All relevant commands support `--json` (before or after the subcommand).

## Tests executed

Command:

```bash
conda run -n medresearch python -m pytest -q
```

Actual result: **62 passed (latest run: 1.17 s)**.

Environment: `medresearch`, Python 3.11.15, SQLite 3.53.1, FTS5 available,
pytest 9.0.3.

Coverage includes database creation, migrations, WAL/foreign keys, event
immutability, decision supersession, experiment lifecycle and authority,
artifact hashing/versioning/missing detection, memory revisions and rebuild,
retrieval, concurrent writers, interrupted transactions, backups, restart
persistence, invalid input, CLI behaviour, and the extracted `ecg_ml` modules.

## Initial project memory

Seeded from documented sources only, with provenance:

- Primary objective from `initialize.md`.
- PTB-XL 1.0.3 and MIT-BIH 1.0.0 dataset records.
- 11 notebooks and 7 plots registered as hashed artifacts.
- Five infrastructure/scientific-policy decisions actually made on 2026-12-09.
- Six observations imported from notebook outputs:
  WFDB calibration, limb-lead identity residuals, single-record PCA,
  exploratory population PCA at 100 Hz, paced ECG 21522, and the invalid
  `corr_covar_pca` reconstruction output.
- 22 active memory entries: objective, foundations, methodology, three
  exploratory observations, limitations, three open questions, status,
  next-step note, datasets, artifact reference, decision and conventions.

No experiment records, hypotheses, findings or metrics were invented. The
paced ECG and 100 Hz vs 500 Hz questions are explicitly open.

## Known limitations

- Actor identity is declared by the caller; this is a local single-user tool,
  not an authenticated multi-user system.
- Git identifies the workspace repository, not the exact project tree. Artifact
  SHA-256 hashes remain authoritative.
- The archived notebooks are not modified and are not guaranteed to run.
- `corr_covar_pca.ipynb` final RMSE output is invalid.
- `ptb_pca_n+.ipynb` and `ptb_pca_n200.ipynb` are empty.
- No formal experiment protocol has been approved.
- The 500 Hz and paced-versus-non-paced analyses are not implemented.

## Coder-agent integration

Before new work:

```python
context = agent.preflight("describe the task")
```

Record meaningful work:

```python
run = agent.record_agent_run(agent_name="coder_agent", input_summary="...")
agent.record_task(title="...", description="...")
agent.record_code_change(["ecg_ml/pca.py"], change_type="modified")
agent.register_artifact("results/tables/x.csv", name="x", artifact_type="CSV")
agent.record_test_result(command="pytest -q", passed=True, summary="62 passed")
agent.finish_agent_run(run["run_id"], output_summary="...")
```

The coder agent cannot approve experiments, activate scientific facts/findings,
or supersede scientific decisions.

## Backup and recovery

```bash
python -m recorder backup
```

Backups are written to `database/backups/` using SQLite's online backup API and
verified with `PRAGMA integrity_check`.

Recovery: stop writers, restore the chosen backup file to
`database/research.db`, then run:

```bash
python -m recorder check
python -m recorder memory rebuild --yes
```

`memory rebuild` reconstructs `PROJECT_MEMORY.md`, `CURRENT_STATE.md`,
`DECISIONS.md`, `EXPERIMENT_INDEX.md` and `OPEN_QUESTIONS.md` from SQLite.
