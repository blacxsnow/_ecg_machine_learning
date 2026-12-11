# Infrastructure Remediation Report — Release 2

## Completion decision

**ACCEPTED for the documented cooperative local deployment model.**

The two high-severity defects from the acceptance audit are remediated:
configuration isolation is enforced and authority no longer derives from a
caller-supplied `actor_type`. All 87 automated tests pass.

This is **not** a claim of strong isolation against a malicious process running
as the same unrestricted OS user. Such a process can read the researcher key or
a token file. Strong isolation requires the researcher key/token to be readable
only by the researcher identity (separate OS user, container or authenticated
service). The threat model is stated in Section 5.

No scientific experiment, finding or metric was created during remediation.

## 1. Original defects

The acceptance audit (`infrastructure_acceptance_audit_2026-12-09.md`) found:

1. **CLI ignored environment overrides.** `Config.from_env()` worked, but
   `recorder/cli.py` called `Config.create(...)` and silently used the default
   real database. This caused the accidental `DB_INITIALIZED` event 71.
2. **Authority was spoofable.** Any caller could pass
   `actor_type="RESEARCHER"` and create active scientific decisions or
   `FINDING` memory.
3. **Repeated `init` appended new `DB_INITIALIZED` events.**
4. **Observation/experiment lifecycle was undocumented and inconsistent**
   (`record_observation` accepted observations on `PLANNED` experiments while
   `record_result` rejected them).
5. **Test coverage gaps** in `recorder.py`, `cli.py` and `agent.py`.
6. **Documentation drift**, including the stale `61 passed` example.

## 2. Root cause

- Configuration was resolved in two different ways: `Config.from_env()` in the
  API and `Config.create(...)` in the CLI, with no shared precedence rule.
- Authority checks consumed the caller-provided `actor_type` directly. There
  was no independent credential, so the argument was the authorization.
- `Recorder.initialize()` unconditionally recorded `DB_INITIALIZED`, even when
  the database already existed.
- Observation policy was implicit: results had a status check, observations did
  not.
- The test suite exercised core paths but not the CLI isolation, spoofing or
  lifecycle boundaries.

## 3. Code changes

### Configuration

- `recorder/config.py`
  - Added `Config.resolve()` with precedence:
    1. explicit `project_root` / `database_path`,
    2. `ECG_PROJECT_ROOT` / `ECG_DATABASE_PATH`,
    3. repository defaults.
  - Relative `ECG_DATABASE_PATH` resolves against the resolved project root.
  - Empty, missing or directory-valued paths raise `ConfigurationError`.
  - `Config.from_env()` delegates to `Config.resolve()`.
  - Added `Config.effective()` for diagnostics.
- `recorder/cli.py`
  - `_run` now calls `Config.resolve(...)`.
  - Added `--authority-token-file`, `config`, and `authority` commands.
  - Configuration errors return exit code 2 with a clear message.
- `recorder/errors.py`
  - Added `ConfigurationError`.

### Trusted authority

- New `recorder/authority.py`.
  - HMAC-SHA256 signed capability tokens with subject, actor type,
    permissions, issue/expiry times and token id.
  - Researcher key at `ECG_AUTHORITY_KEY` (default
    `~/.config/ecg-research/authority.key`), created with mode `0600`.
  - Token files written with mode `0600`.
  - `ECG_AUTHORITY_TOKEN` and `ECG_AUTHORITY_TOKEN_FILE` are supported; setting
    both is rejected.
  - Expired, malformed, wrong-signature and over-privileged tokens are rejected.
  - `Identity.audit()` is embedded in every event payload under `authority`.
- `recorder/recorder.py`
  - `Recorder`/`RecordingAgent` accept a verified credential and optional
    authority key path.
  - `_actor` ignores caller `actor_type` for authority; a caller can only
    **down-scope**, never elevate, the verified role.
  - Permission checks replaced `actor_type` checks for decisions, experiments,
    approvals, interpretations, observations, results, memory, tasks, agent
    runs, datasets, artifacts, links, events, backup, export and checks.
- `recorder/memory_manager.py`
  - Scientific memory, promotion and archive operations require
    `memory.scientific`/`memory.promote`.
  - Mechanical memory uses `memory.mechanical`.
- `recorder/event_logger.py`
  - Records the verified identity as `actor`/`actor_type`.
  - Merges signed authority provenance into every event payload.
- Removed the unsafe `require_*` helpers that treated `actor_type` as proof.

### Initialization

- `recorder/database.py`
  - Added `is_initialized()`; `initialize()` returns applied migrations.
- `recorder/recorder.py`
  - First successful initialization: `DB_INITIALIZED`.
  - Existing database with applied migrations: `DB_MIGRATED`.
  - Already initialized and no migration: `SYSTEM_EVENT` with action
    `database_already_initialized`.
  - Repeated `init` no longer creates misleading initialization history.

### Observation lifecycle

- `recorder/validation.py`
  - `validate_observation_lifecycle()`:

| Experiment state | Observations allowed |
|---|---|
| `PLANNED`, `APPROVED` | `QUALITATIVE`, `TECHNICAL` design-stage observations |
| `RUNNING`, `COMPLETED`, `FAILED` | all observation types |
| `ABANDONED` | no new observations or results |

- `CANCELLED` is represented by the existing persisted `ABANDONED` state; no
  new state was invented.
- `record_result()` now requires `RUNNING`, `COMPLETED` or `FAILED`.
- Result metrics remain observations/results and never become findings
  automatically.
- `record_observation(experiment_id=None)` remains valid for general data and
  calibration observations.

## 4. Architectural decisions

- **Signed capability tokens, not actor_type arguments.** A token is evidence;
  an argument is not. The key is held outside call arguments.
- **Least privilege and down-scoping.** Researcher and coder tokens have
  explicit permission sets. A caller may request a lower role but never a
  higher one.
- **Default mechanical identity.** An unauthenticated process is treated as the
  Recording Agent: tasks, artifacts, observations, agent runs and infrastructure
  events are allowed; scientific decisions, approvals and findings are not.
- **Explicit precedence, one resolver.** CLI and API share `Config.resolve()`.
- **No schema change.** Authority provenance is stored in event payload JSON;
  historical rows and event 71 are untouched.
- **No automatic scientific conclusions.** The remediation only records
  infrastructure actions.

## 5. Threat model and limitations

### Protected

- Ordinary callers cannot obtain researcher authority by passing
  `actor_type="RESEARCHER"`.
- A coder token cannot approve experiments, interpret results, create active
  scientific decisions or findings, promote memory, or change objectives.
- Missing, expired, malformed and wrong-signature credentials fail before
  records are committed.
- Every accepted event carries the verified subject, role, token id,
  permissions and verification method.
- Unauthorized attempts leave no partial entity rows.
- Token/key files are created with owner-only permissions.

### Not protected

- A malicious process running as the same OS user as the researcher can read
  the authority key or a token file and impersonate the researcher.
- A process that can modify the recorder code or Python environment can bypass
  the checks entirely.
- There is no revocation list or online authority service; expiry is the only
  time bound.
- Strong isolation requires separate OS users/containers or an authenticated
  service with the researcher key unavailable to the coder.

### Required deployment for stronger enforcement

- Run the coder under a separate OS identity or container.
- Keep `authority.key` and researcher token files readable only by the
  researcher identity.
- Give the coder only a short-lived `CODER_AGENT` token.

## 6. Tests added

New files:

- `tests/test_config.py` — precedence, relative DB, invalid environment,
  CLI `init`/`status`/`check`/`backup`/`export`, explicit-over-env, API/CLI
  equality, and a sentinel-default negative test proving no fallback.
- `tests/test_authority.py` — missing credentials, coder self-promotion,
  forged actor types, researcher/coder positive paths, approval/interpretation
  denial, memory promotion/objective denial, invalid/expired/permission-limited
  tokens, both token env vars, observation interpretation, CLI boundaries, and
  CLI token issue/verify.
- `tests/test_lifecycle.py` — repeated initialization, PLANNED/APPROVED/
  RUNNING/FAILED/ABANDONED observation semantics, result timing, failed-run
  negative observations.
- `tests/test_api_coverage.py` — task, agent run, dataset, hypothesis, link,
  code/test/error/inconsistency helpers and agent run log files.
- Expanded `tests/test_cli.py` — task, artifact, agent-run commands and check.
- Updated existing fixtures/tests for token identities.

## 7. Commands executed

```bash
conda run -n medresearch python -m pytest -q
conda run -n medresearch python -m pytest -q \
  --cov=recorder --cov=ecg_ml --cov-report=term-missing

# Configuration isolation smoke
ECG_PROJECT_ROOT=/tmp/... ECG_DATABASE_PATH=/tmp/.../research.db \
  python -m recorder config
ECG_PROJECT_ROOT=... ECG_DATABASE_PATH=... python -m recorder init
ECG_PROJECT_ROOT=... ECG_DATABASE_PATH=... python -m recorder init   # already_initialized
ECG_PROJECT_ROOT=... ECG_DATABASE_PATH=... python -m recorder status --json
ECG_PROJECT_ROOT=... ECG_DATABASE_PATH=... python -m recorder check
ECG_PROJECT_ROOT=... ECG_DATABASE_PATH=... python -m recorder backup
ECG_PROJECT_ROOT=... ECG_DATABASE_PATH=... python -m recorder export --output ...

# Authority smoke
python -m recorder authority init-key
python -m recorder authority issue --subject researcher \
  --actor-type RESEARCHER --ttl-seconds 600 --output ...
ECG_AUTHORITY_TOKEN_FILE=... python -m recorder decisions add ...
ECG_AUTHORITY_TOKEN_FILE=... python -m recorder decisions add ...  # coder/forged: rejected
```

## 8. Test results

```text
87 passed in 1.43 s
```

Coverage run:

```text
87 passed in 2.31 s
TOTAL 3249 statements, 708 missed, 78%
recorder/recorder.py       87%
recorder/cli.py            76%
recorder/agent.py          86%
recorder/authority.py      84%
recorder/config.py         96%
recorder/memory_manager.py 90%
recorder/database.py       88%
recorder/validation.py     91%
```

Before remediation: 62 tests, 69% total; `recorder.py` 59%, `cli.py` 63%,
`agent.py` 39%. Coverage improvement is concentrated in the critical authority,
configuration, lifecycle and public API paths.

Remaining lower-coverage modules: `recorder/retrieval.py` 65%,
`recorder/event_logger.py` 61%, `ecg_ml/plotting.py` 0% and
`ecg_ml/reproducibility.py` 0% (not authority/database critical).

## 9. Database integrity and validation

Temporary isolated validation confirmed:

- SQLite WAL, foreign keys ON, schema version 1.
- `PRAGMA integrity_check` and `PRAGMA foreign_key_check` clean.
- Event and memory-revision append-only triggers reject update/delete.
- Decision, artifact, observation and memory content immutability triggers hold.
- Transaction rollback leaves event counts unchanged.
- Artifact SHA-256 match, modification detection and missing detection work.
- Backup is independent and passes `PRAGMA integrity_check`.
- Memory projection counts match the database after rebuild.
- Configuration isolation: environment-only CLI initialization creates only the
  temporary database; a sentinel default database remains absent.
- Authority: missing/expired/invalid/researcher-role-forged operations fail
  before commits; honest researcher, coder and recording-agent operations
  behave as defined.

Real database check before report registration:

```text
Integrity: ok
Inconsistencies: 0
Artifact issues: 0
```

## 10. Real database state comparison

Baseline immediately before remediation task registration:

```text
events 82, tasks 2, agent runs 2, artifacts 26, decisions 5,
experiments 0, hypotheses 0, observations 6, metrics 0,
memory entries 22 (22 active), memory revisions 0, findings 0
event 71: DB_INITIALIZED, actor recording_agent, actor_type RECORDING_AGENT,
timestamp 2026-12-09T00:43:09.461Z, payload {"schema_version":1}
```

Remediation records added:

- `event 71` explanatory `SYSTEM_EVENT` (event 87), linked to event 71 and
  remediation task 3.
- Code-change event 89 and test-result event 90.
- Remediation task 3 and agent run `remediation-2026-12-09`.
- Validation export artifact 27.
- This report is registered as a report artifact after writing.

State before report registration:

```text
events 93, tasks 3, agent runs 3, artifacts 27, record links 3,
decisions 5, experiments 0, hypotheses 0, observations 6,
metrics 0, memory entries 22 (22 active), memory revisions 0, findings 0
```

Event 71 was read before and after and its fields were not changed. No historical
record was deleted or edited. No scientific experiment, finding or metric was
created.

## 11. Remaining limitations

- Strong isolation is not claimed for a malicious same-OS-user process; see
  Section 5.
- No token revocation/rotation service; tokens expire.
- No online authenticated service boundary.
- Schema version remains 1; no new migration was needed. Migration upgrade from
  a hypothetical older schema remains untested because none exists.
- Retrieval and event-logger branch coverage remain lower than the critical
  authority/database paths.
- `ecg_ml` plotting/reproducibility modules remain outside infrastructure
  remediation scope.

## 12. Git

Code remediation commit: `c128643` (`feat: enforce trusted authority and
isolate recorder configuration`).

The report, updated memory projections and validation export are committed
separately after registration. The final commit hash is available from
`git log --oneline -1`.

## Simplification addendum (post-acceptance direction)

After the remediation report above, the project owner directed that the
capability-token layer was unnecessary for this research audit system. The
token implementation has been removed in code commit `dee1edd`.

What remains:

- configuration isolation via `Config.resolve()`;
- initialization idempotency;
- observation/experiment lifecycle semantics;
- Event 71 provenance and its explanatory event;
- ordinary, append-only coder/researcher provenance records.

What was removed:

- `recorder/authority.py`;
- signing keys, token files, expiry, permissions and `authority` CLI commands;
- token-specific tests and the associated documentation claims.

Current model: `actor` / `actor_type` are **declared provenance labels**, not
authentication. Simple cooperative guardrails prevent accidental coder
approval/scientific-memory writes, but a caller that deliberately forges the
label is not cryptographically prevented. The database is an audit trail of
what the coder did and when; it is not an identity provider.

Simplified validation:

```text
76 passed in 1.28 s
recorder package coverage: 81%
```

Historical events and reports that mention the removed token layer are
preserved as history. The current code and READMEs describe the simplified
model. Event 71 was not modified.
