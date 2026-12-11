# Infrastructure Acceptance Audit — 2026-12-09

## Verdict

**CONDITIONALLY ACCEPTED**

The recording infrastructure is operational and its core data-integrity,
memory, backup, export and retrieval behaviour passed independent execution
tests. Two material conditions remain before unconditional acceptance:

1. The CLI ignores `ECG_PROJECT_ROOT` and `ECG_DATABASE_PATH`; environment-only
   invocation silently targets the default real database. This caused an
   accidental append to the real research database during this audit.
2. Authority is enforced only against a caller-declared `actor_type`. A coder
   can declare `actor_type="RESEARCHER"` and create active scientific decisions
   or findings. The infrastructure report discloses that identity is not
   authenticated, but the acceptance criterion "the coder cannot ... make
   researcher-level decisions where prohibited" is therefore only conditionally
   satisfied.

No scientific finding was created in the real database during this audit. No
ECG analysis code, archived notebook or dataset file was modified.

## Environment and commit

| Item | Value |
|---|---|
| Project | `/home/raptor/workspace/sandbox/main-projects/portfolio-projects/_ecg_machine_learning` |
| Git commit | `9779929956eebf51a74390d2836cc9a57ee7cfaced3ff6c17197c786ab9d8c27` (`9779929`) |
| Branch | `main` |
| Working tree at audit start | clean |
| Python | 3.11.15 (`/home/raptor/.miniconda/envs/medresearch/bin/python`) |
| Conda environment | `medresearch` |
| SQLite | 3.53.1 |
| FTS5 | available |
| pytest | 9.0.3 |
| `ecg-ml` | 0.1.0, editable install pointing at this repository |

Isolated audit root: `/tmp/opencode/ecg_infra_audit/`.
Temporary database: `/tmp/opencode/ecg_infra_audit/project/database/research.db`.
No command in the isolated workflow used the real `database/research.db` except
the accidental environment-only command described in Finding 1.

## Commands executed

```bash
conda run -n medresearch python -m recorder --help
conda run -n medresearch python -m recorder init --help
conda run -n medresearch python -m recorder bootstrap --help
conda run -n medresearch python -m recorder status --help
conda run -n medresearch python -m recorder check --help
conda run -n medresearch python -m recorder backup --help
conda run -n medresearch python -m recorder export --help

# Isolated CLI workflow, with explicit --project-root and --database
python -m recorder ... init
python -m recorder ... bootstrap
python -m recorder ... status
python -m recorder ... check
python -m recorder ... log-event ...
python -m recorder ... decisions add ...
python -m recorder ... artifacts register ...
python -m recorder ... observations add ...
python -m recorder ... experiments add ...
python -m recorder ... experiments approve ...   # coder: expected reject
python -m recorder ... experiments approve ...   # researcher: pass
python -m recorder ... experiments status ... RUNNING
python -m recorder ... experiments result ...
python -m recorder ... experiments status ... COMPLETED
python -m recorder ... link ...
python -m recorder ... context ...
python -m recorder ... memory search ...
python -m recorder ... experiments show ...
python -m recorder ... decisions show ...
python -m recorder ... history ...
python -m recorder ... backup
python -m recorder ... export --output ...
python -m recorder ... memory rebuild --yes
python -m recorder ... migrate
python -m recorder ... check

conda run -n medresearch python -m pytest -q
conda run -n medresearch python -m pytest -q \
  --cov=recorder --cov=ecg_ml --cov-report=term-missing
```

The full command transcripts and JSON evidence are retained in the audit
workspace until cleanup. Key outputs are quoted below.

## Acceptance matrix

| Criterion | Status | Evidence |
|---|---|---|
| Report, schema, migrations and Git state inspected | PASS | commit and tree recorded; schema and migration checksum match |
| CLI help exposes documented commands | PASS | `init`, `bootstrap`, `status`, `check`, `backup`, `export` present |
| `init` on a fresh isolated database | PASS | schema version 1, event id 1 |
| `bootstrap` imports documented state | PASS | 22 memory keys, 18 archived artifacts, 5 decisions, 6 observations |
| `bootstrap` is idempotent | PASS | second call returned `already_seeded` |
| `status` reports schema, integrity and counts | PASS | integrity `ok` |
| `check` passes on clean database | PASS | integrity ok, 0 inconsistencies, 0 artifact issues |
| `check` fails on a missing artifact | PASS | exit 1, 1 artifact issue |
| CLI event recording | PASS | event id 55 |
| CLI decision with rationale and authority | PASS | decision id 6 |
| Artifact registration and SHA-256 | PASS | artifact id 19; stored hash equals independent `sha256sum` |
| Observation with provenance | PASS | observation id 7, evidence artifact 19 |
| Experiment registration and event/artifact association | PASS | experiment 1, observations 7/8, links 1 and 2 |
| Coder experiment approval rejected | PASS | exit 1, `Only the researcher may approve an experiment` |
| Researcher experiment approval | PASS | experiment 1 became `APPROVED` |
| Result recording and completion | PASS | observation 8, metric 1, experiment `COMPLETED` |
| Retrieval through API and CLI | PASS | context, FTS, experiment history, decision history returned audit records |
| Integrity and consistency checks | PASS | final temporary-database check `ok` |
| Online backup and independent verification | PASS | independent `PRAGMA integrity_check` returned `ok` |
| Export of research history | PASS | 14 tables; audit decision/experiment present |
| Memory rebuild from database | PASS | 5 projection files regenerated |
| Projections represent database state | PASS | header counts and active-row counts matched exactly |
| Persistence across close/reopen | PASS | event 55 and decision 6 retrieved in a new connection |
| Foreign-key enforcement | PASS | invalid experiment reference rejected |
| Append-only/immutability triggers | PASS | 10 prohibited update/delete operations rejected |
| Decision supersession preserves history | PASS | decision 6 `SUPERSEDED`, decision 9 active, old rationale intact |
| One active memory version per key | PASS | memory ids 23/24; 23 `SUPERSEDED`, 24 `ACTIVE`, one revision |
| FTS5 retrieval | PASS | marker returned MEMORY, DECISION, EXPERIMENT, OBSERVATION, ARTIFACT, TASK, HYPOTHESIS and DATASET hits |
| Artifact modification and deletion detection | PASS | statuses `MODIFIED` and `MISSING`; recovered cleanly |
| Transaction rollback | PASS | event count 80 before and after deliberate failure |
| Automated test suite | PASS | 62 passed in 1.39 s |
| Test coverage sufficient for acceptance | PARTIAL | 69% total; important recorder paths remain untested |
| Authority boundaries with honest actor types | PASS | researcher/coder/recording-agent cases behaved as designed |
| Authority resistance to spoofed actor types | FAIL | coder can declare `RESEARCHER` and create active scientific decision/finding |
| Existing real database untouched by audit | FAIL | accidental `DB_INITIALIZED` event 71 added via env-only CLI call |
| No ECG code/notebook/dataset modification | PASS | no such files touched |
| No scientific findings created in real database | PASS | real DB still has 0 experiments and 0 findings |

## Isolated workflow evidence

Temporary CLI records:

```text
event_id=55
decision_id=6
artifact_id=19
artifact sha256=d0fdc690e494d0f1b904db42785add004048a85ff6e21910ed383db38dc780cb
observation_id=7
experiment_id=1
coder approve exit=1: Only the researcher may approve an experiment
researcher approve: status APPROVED
run: status RUNNING
result: observation_id=8, metric_count=1
complete: status COMPLETED
links: link_id=1 (EXPERIMENT→ARTIFACT), link_id=2 (EXPERIMENT→OBSERVATION)
```

Final temporary database state:

```text
events 95
decisions 10
observations 9
experiments 2
hypotheses 1
tasks 1
agent_runs 1
artifacts 24
datasets 1
metrics 1
record_links 2
memory_entries 25 (24 active)
memory_revisions 1
integrity ok
```

The temporary database contains only synthetic audit data. It is not the real
research database.

## Integrity and persistence evidence

- SQLite `journal_mode=wal`, `foreign_keys=1`, `user_version=1`,
  `integrity_check=ok`.
- Migration `0001_initial.sql` checksum:
  `c07a318278b0d8959377750b3129741e9edcc2b3762f4590f23c9f2c6f0d6973`,
  identical to `database/schema.sql`.
- 18 triggers present, including event and memory-revision append-only triggers,
  decision/artifact/observation/memory immutable-field triggers, and no-delete
  triggers for historical tables.
- 10 prohibited operations rejected with `sqlite3.IntegrityError`.
- Foreign-key insertion with `related_experiment_id=999999` was rejected with
  `FOREIGN KEY constraint failed` when `PRAGMA foreign_keys=ON`.
- Deliberate rollback test: event count 80 before and 80 after.
- Backup created at `/tmp/opencode/ecg_infra_audit/cli_backup.db`; independent
  connection reported `integrity ok`. The backup had 85 events while the source
  had 86 because the backup event is recorded after the backup snapshot is
  taken. This is expected.
- Memory projection check after final render:

```json
{
  "header_matches_db": true,
  "active_memory_db": 24,
  "active_memory_projection": 24,
  "decisions_db": 10,
  "decisions_projection": 10,
  "experiments_db": 2,
  "experiments_projection": 2,
  "open_questions_db": 3,
  "open_questions_projection": 3
}
```

## Authority evidence

With honest `actor_type` values:

| Operation | Result |
|---|---|
| Researcher active scientific decision | accepted, decision 7 |
| Coder active scientific decision | rejected: `Only the researcher may make an active SCIENTIFIC decision` |
| Recording agent active scientific decision | rejected |
| Coder technical/software decision | accepted, decision 8 |
| Coder approved experiment | rejected: `Only the researcher may approve an experiment` |
| Coder result on `PLANNED` experiment | rejected: `Results can only be recorded for an approved or running experiment` |
| Coder active `FINDING` memory | rejected: `Only the researcher may activate FINDING memory` |
| Coder update of primary objective memory | rejected |
| Coder promotion of memory to `FINDING` | rejected |
| Coder observation on `PLANNED` experiment | accepted; see Finding 6 |

With a spoofed actor type:

```json
{
  "spoofed_decision": {"status": "SUCCEEDED", "decision_id": 10},
  "spoofed_finding": {"status": "SUCCEEDED", "memory_id": 25}
}
```

The coder process declared `actor_type="RESEARCHER"` and successfully created
an active scientific decision and an active `FINDING`. This is a fundamental
limitation of the current identity model, not a database bug.

## Automated test review

Command:

```bash
conda run -n medresearch python -m pytest -q
```

Actual result:

```text
62 passed in 1.39 s
```

Coverage:

```text
TOTAL 2908 statements, 890 missed, 69%
recorder/recorder.py   59%
recorder/cli.py        63%
recorder/agent.py      39%
recorder/event_logger.py 65%
recorder/retrieval.py  65%
recorder/artifact_registry.py 77%
recorder/memory_manager.py 86%
recorder/database.py   81%
ecg_ml/plotting.py      0%
ecg_ml/reproducibility.py 0%
```

Important untested behaviours:

- CLI `backup`, `export`, `check`, `bootstrap`, `migrate` end-to-end.
- `record_hypothesis`, `record_task` lifecycle, `record_agent_run` completion,
  `record_dataset` and `link_records`.
- `set_observation_interpretation` transitions and authority.
- `MemoryManager.archive_memory` authority for scientific memory.
- Actor spoofing and declared-identity boundaries.
- Migration upgrade beyond schema version 1.
- FTS5 fallback and malformed query handling.
- Full backup restoration into a live path.
- CLI environment-variable isolation.

Passing tests alone are therefore not sufficient for acceptance; the manual
audit above exercised several of these paths, but they are not regression
protected.

## Discrepancies with the infrastructure report

1. **Stale test count in example.** The report's coder-integration example says
   `record_test_result(..., summary="61 passed")`; the actual suite has 62
   tests. Minor documentation defect.
2. **Artifact count understatement.** The report says 11 notebooks and 7 plots
   were registered initially. The real database currently has 24 artifact rows
   because later report/export/schema revisions were added. The initial
   statement is historically accurate but can mislead a reader comparing it to
   current `status` output.
3. **Coverage claim is broad.** The report says tests cover "CLI behaviour" and
   many recorder paths. The suite does exercise some CLI and many core paths,
   but not the full CLI or the task/agent-run/dataset/link APIs. The claim is
   not false, but should be read as partial.
4. **Authority limitation is disclosed but not reflected in the CLI defaults.**
   Several CLI subcommands default to `--actor-type RESEARCHER`, making it easy
   for an arbitrary caller to act as the researcher unless flags are supplied.
   This is consistent with the disclosed "declared identity" limitation but
   should be documented at each privileged command.
5. **No claim of environment-variable support appears in the report**, but
   `Config.from_env()` exists. The CLI does not use it; see Finding 1.

## Bugs and incidents

### Finding 1 — CLI ignores environment path overrides (High)

`Config.from_env()` correctly reads `ECG_PROJECT_ROOT` and
`ECG_DATABASE_PATH`, but `recorder/cli.py::_run` builds
`Config.create(project_root=args.project_root, database_path=args.database)`
and never calls `Config.from_env()`. Environment-only invocation therefore
uses the default real database.

Reproduction:

```bash
export ECG_PROJECT_ROOT=/tmp/opencode/ecg_infra_audit/project
export ECG_DATABASE_PATH=/tmp/opencode/ecg_infra_audit/project/database/research.db
conda run -n medresearch python -m recorder init
```

Observed:

```json
{
  "database": ".../portfolio-projects/_ecg_machine_learning/database/research.db",
  "schema_version": 1,
  "event_id": 71
}
```

Expected for an isolated run: the temporary database. The command appended a
`DB_INITIALIZED` event to the real database and re-rendered the real memory
projections. No rows were removed and no scientific data changed, but the audit
did modify the real database, contrary to the audit restriction.

Recommended correction:

```python
config = Config.from_env()
if args.project_root is not None or args.database is not None:
    config = Config.create(
        project_root=args.project_root or config.project_root,
        database_path=args.database or config.database_path,
    )
```

Add a regression test that sets both environment variables and asserts that
`python -m recorder status` reports the environment database path.

### Finding 2 — Authority is spoofable (High / design limitation)

`actor_type` is part of the call arguments. A coder can pass
`actor_type="RESEARCHER"` and satisfy every authority check. Reproduction:

```python
agent.record_decision(..., category="SCIENTIFIC", actor="coder_agent",
                      actor_type="RESEARCHER")
agent.create_memory(..., category="finding", knowledge_type="FINDING",
                    actor="coder_agent", actor_type="RESEARCHER")
```

Both succeeded in the temporary database. The infrastructure report already
states that actor identity is declared, but the acceptance criterion says the
coder must not be able to make researcher-level decisions. The current design
cannot distinguish a cooperative coder from a coder that lies.

Recommended correction options:

- Require a trusted per-process identity, set outside the call arguments, and
  remove `actor_type` from privileged public methods; or
- Add signed/authenticated agent actions or separate OS/container identities;
- At minimum, make privileged CLI commands explicit about the declared identity
  and prevent an agent from setting `actor_type` through the public API.

### Finding 3 — Audit incident: real database was appended to (High process impact)

The accidental `init` in Finding 1 added:

```text
event_id = 71
timestamp = 2026-12-09T00:43:09.461Z
event_type = DB_INITIALIZED
action = initialize_database
description = Initialized research database and applied migrations
payload = {"schema_version": 1}
```

Real database event count changed from 70 to 71. The pre-audit SHA-256 was
`4534de075a16c027c1f14e19548e8d307a3a6ad3d0127c073782b81a53319d1e`; the
immediate post-incident hash was
`76bb14b09a5f85b0264ac4b93cb5d0bee88f676164df6702ad76a2fe8f164e90`.
No revert was attempted because events are append-only and no pre-audit database
backup existed. The real memory projections were mechanically re-rendered to
reflect the added event.

### Finding 4 — Stale report example (Low)

The integration example in the infrastructure report says `61 passed`; the
current suite has 62 tests. Update the example or replace it with a generic
placeholder.

### Finding 5 — Significant test gaps (Medium)

Coverage is 69% overall and 59% in `recorder/recorder.py`. The suite does not
regression-protect the CLI path that caused Finding 1, the authority spoofing
path, hypothesis/task/agent-run/dataset/link operations, or most CLI commands.

### Finding 6 — Observations can target unapproved experiments (Low/ambiguous)

`record_observation(experiment_id=planned_id, ...)` succeeds while
`record_result(...)` on the same `PLANNED` experiment is correctly rejected.
This may be intentional for exploratory observations, but it is not documented.
If observations are meant to require an approved experiment, enforce the same
approval check; otherwise document the exception.

### Finding 7 — `init` appends a new initialization event on an existing DB (Low)

`Recorder.initialize()` always writes `DB_INITIALIZED` and re-renders memory,
even when the schema is already present. This made the accidental env-only call
more damaging. Consider logging `DB_INITIALIZED` only when a database is first
created, or emit `SYSTEM_EVENT`/`DB_ALREADY_INITIALIZED` on subsequent calls.

## Unverified claims and limitations

- Only schema version 1 exists; no migration upgrade from an older version was
  available to test.
- No power-loss or process-kill WAL recovery test was performed; only an
  explicit rollback and a clean restart were tested.
- Backups were verified independently but not restored over a live database.
- FTS5 was available; the non-FTS fallback path was not exercised.
- Datasets were deliberately not read or verified, per audit restrictions.
- No authenticated multi-user identity exists; Finding 2 is the consequence.
- Concurrency is covered by the automated suite (four workers, 40 events), but
  no long-running multi-process stress test was performed.
- No ECG algorithm, archived notebook or dataset file was modified.
- No scientific finding was created in the real database. The spoofed `FINDING`
  exists only in the temporary audit database.

## Recommended corrective actions

| Priority | Action |
|---|---|
| P1 | Fix CLI environment merging (`Config.from_env()` + explicit overrides) and add isolated-path regression test. |
| P1 | Replace caller-declared `actor_type` for privileged operations with a trusted identity mechanism, or explicitly scope the product as a cooperative single-user tool and remove privileged authority claims from acceptance criteria. |
| P1 | Decide how to handle the real-database event 71. Do not edit it in place; if the researcher requires a pre-audit state, restore from the committed export only with explicit approval and a new audit trail. |
| P2 | Add tests for CLI `backup`, `export`, `check`, `bootstrap`, `migrate`; hypothesis/task/agent-run/dataset/link APIs; observation interpretation; archive authority; and spoofing. |
| P2 | Update the infrastructure report's stale `61 passed` example and make the artifact-count statement time-qualified. |
| P3 | Document or enforce the observation-on-`PLANNED`-experiment behaviour. |
| P3 | Make repeated `init` idempotent at the event level or log an explicit already-initialized event. |

## Audit registration

The audit was registered in the real research database as:

- Agent run: `audit-2026-12-09`
- Task: `[AUDIT] Infrastructure acceptance audit 2026-12-09` (task id 2)
- Test result event: 62 tests passed
- This report is registered as an artifact after writing

No scientific experiment, hypothesis or finding was created in the real
database by this audit.

## Cleanup

The isolated audit workspace is `/tmp/opencode/ecg_infra_audit/`. Its temporary
database, artifacts, backups and exports contain only synthetic audit data and
will be removed after the report and records are finalized. The real database
was not used for the isolated workflow.
