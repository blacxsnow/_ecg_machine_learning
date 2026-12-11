-- ECG research database schema (SQLite 3, WAL, foreign keys).
-- UTC timestamps are ISO-8601 strings with a trailing Z.

CREATE TABLE IF NOT EXISTS schema_migrations (
    version INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    checksum TEXT NOT NULL,
    applied_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS datasets (
    dataset_id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    name TEXT NOT NULL,
    version TEXT NOT NULL,
    path TEXT NOT NULL,
    checksum_manifest_path TEXT,
    checksum_manifest_sha256 TEXT
        CHECK (checksum_manifest_sha256 IS NULL OR length(checksum_manifest_sha256) = 64),
    source TEXT,
    license TEXT,
    metadata_json TEXT CHECK (metadata_json IS NULL OR json_valid(metadata_json)),
    UNIQUE (name, version, path)
);

CREATE TABLE IF NOT EXISTS events (
    event_id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    event_type TEXT NOT NULL CHECK (event_type IN (
        'USER_DECISION', 'HYPOTHESIS_CREATED', 'HYPOTHESIS_UPDATED',
        'DECISION_CREATED', 'DECISION_SUPERSEDED',
        'EXPERIMENT_CREATED', 'EXPERIMENT_APPROVED', 'EXPERIMENT_STARTED',
        'EXPERIMENT_COMPLETED', 'EXPERIMENT_FAILED', 'EXPERIMENT_ABANDONED',
        'CODE_CREATED', 'CODE_MODIFIED', 'TEST_EXECUTED', 'TEST_FAILED',
        'RESULT_GENERATED', 'OBSERVATION_CREATED',
        'ARTIFACT_REGISTERED', 'ARTIFACT_CHANGED', 'ARTIFACT_MISSING',
        'MEMORY_CREATED', 'MEMORY_UPDATED', 'MEMORY_RENDERED',
        'TASK_CREATED', 'TASK_STARTED', 'TASK_COMPLETED', 'TASK_FAILED',
        'AGENT_RUN_STARTED', 'AGENT_RUN_COMPLETED', 'AGENT_RUN_FAILED',
        'DATASET_REGISTERED', 'INCONSISTENCY_DETECTED', 'ERROR_OCCURRED',
        'DB_INITIALIZED', 'DB_MIGRATED', 'DB_BACKUP_CREATED', 'SYSTEM_EVENT'
    )),
    actor TEXT NOT NULL,
    actor_type TEXT NOT NULL CHECK (actor_type IN (
        'RESEARCHER', 'CODER_AGENT', 'RECORDING_AGENT', 'SYSTEM', 'EXTERNAL_TOOL'
    )),
    entity_type TEXT,
    entity_id TEXT,
    action TEXT,
    description TEXT NOT NULL CHECK (length(trim(description)) > 0),
    payload_json TEXT CHECK (payload_json IS NULL OR json_valid(payload_json)),
    session_id TEXT,
    run_id TEXT,
    parent_event_id INTEGER REFERENCES events(event_id) ON DELETE RESTRICT,
    status TEXT NOT NULL DEFAULT 'SUCCESS'
        CHECK (status IN ('SUCCESS', 'FAILURE', 'PARTIAL', 'INFO'))
);

CREATE TABLE IF NOT EXISTS hypotheses (
    hypothesis_id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    statement TEXT NOT NULL CHECK (length(trim(statement)) > 0),
    rationale TEXT,
    status TEXT NOT NULL DEFAULT 'PROPOSED'
        CHECK (status IN ('PROPOSED', 'UNDER_TEST', 'SUPPORTED', 'REJECTED', 'SUPERSEDED')),
    proposed_by TEXT NOT NULL,
    supersedes_hypothesis_id INTEGER REFERENCES hypotheses(hypothesis_id) ON DELETE RESTRICT,
    source_event_id INTEGER REFERENCES events(event_id) ON DELETE RESTRICT,
    CHECK (supersedes_hypothesis_id IS NULL OR supersedes_hypothesis_id <> hypothesis_id)
);

CREATE TABLE IF NOT EXISTS experiments (
    experiment_id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    name TEXT NOT NULL CHECK (length(trim(name)) > 0),
    objective TEXT NOT NULL,
    hypothesis TEXT,
    hypothesis_id INTEGER REFERENCES hypotheses(hypothesis_id) ON DELETE RESTRICT,
    null_hypothesis TEXT,
    methodology TEXT NOT NULL,
    dataset TEXT,
    dataset_id INTEGER REFERENCES datasets(dataset_id) ON DELETE RESTRICT,
    cohort_definition TEXT,
    independent_variables TEXT,
    dependent_variables TEXT,
    controlled_variables TEXT,
    inclusion_criteria TEXT,
    exclusion_criteria TEXT,
    status TEXT NOT NULL DEFAULT 'PLANNED' CHECK (status IN (
        'PLANNED', 'APPROVED', 'RUNNING', 'COMPLETED', 'FAILED', 'ABANDONED'
    )),
    approved_by TEXT,
    approved_at TEXT,
    started_at TEXT,
    completed_at TEXT,
    result_summary TEXT,
    interpretation TEXT,
    limitations TEXT,
    reproducibility_metadata_json TEXT
        CHECK (reproducibility_metadata_json IS NULL
               OR json_valid(reproducibility_metadata_json)),
    CHECK (status <> 'APPROVED' OR (approved_by IS NOT NULL AND approved_at IS NOT NULL)),
    CHECK (status NOT IN ('RUNNING', 'COMPLETED', 'FAILED')
           OR (approved_by IS NOT NULL AND approved_at IS NOT NULL))
);

CREATE TABLE IF NOT EXISTS decisions (
    decision_id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    title TEXT NOT NULL CHECK (length(trim(title)) > 0),
    category TEXT NOT NULL CHECK (category IN (
        'SCIENTIFIC', 'MATHEMATICAL', 'STATISTICAL', 'EXPERIMENTAL',
        'DATASET', 'ARCHITECTURE', 'SOFTWARE', 'INFRASTRUCTURE'
    )),
    decision TEXT NOT NULL CHECK (length(trim(decision)) > 0),
    rationale TEXT NOT NULL CHECK (length(trim(rationale)) > 0),
    alternatives_considered TEXT,
    evidence TEXT,
    status TEXT NOT NULL DEFAULT 'ACTIVE'
        CHECK (status IN ('PROPOSED', 'ACTIVE', 'SUPERSEDED', 'REJECTED', 'WITHDRAWN')),
    decided_by TEXT NOT NULL,
    supersedes_decision_id INTEGER REFERENCES decisions(decision_id) ON DELETE RESTRICT,
    related_experiment_id INTEGER REFERENCES experiments(experiment_id) ON DELETE RESTRICT,
    CHECK (supersedes_decision_id IS NULL OR supersedes_decision_id <> decision_id)
);

CREATE TABLE IF NOT EXISTS tasks (
    task_id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    title TEXT NOT NULL CHECK (length(trim(title)) > 0),
    description TEXT NOT NULL,
    assigned_agent TEXT,
    status TEXT NOT NULL DEFAULT 'PENDING'
        CHECK (status IN ('PENDING', 'IN_PROGRESS', 'BLOCKED', 'COMPLETED', 'FAILED', 'CANCELLED')),
    priority INTEGER NOT NULL DEFAULT 0 CHECK (priority >= 0),
    related_experiment_id INTEGER REFERENCES experiments(experiment_id) ON DELETE RESTRICT,
    parent_task_id INTEGER REFERENCES tasks(task_id) ON DELETE RESTRICT,
    result TEXT,
    error TEXT
);

CREATE TABLE IF NOT EXISTS artifacts (
    artifact_id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    artifact_type TEXT NOT NULL CHECK (artifact_type IN (
        'SCRIPT', 'NOTEBOOK', 'PLOT', 'CSV', 'PARQUET', 'REPORT',
        'CONFIG', 'MODEL_CHECKPOINT', 'DATASET', 'OTHER'
    )),
    name TEXT NOT NULL CHECK (length(trim(name)) > 0),
    path TEXT NOT NULL CHECK (length(trim(path)) > 0),
    sha256 TEXT NOT NULL CHECK (length(sha256) = 64),
    file_size INTEGER NOT NULL CHECK (file_size >= 0),
    description TEXT,
    related_experiment_id INTEGER REFERENCES experiments(experiment_id) ON DELETE RESTRICT,
    related_task_id INTEGER REFERENCES tasks(task_id) ON DELETE RESTRICT,
    status TEXT NOT NULL DEFAULT 'ACTIVE'
        CHECK (status IN ('ACTIVE', 'SUPERSEDED', 'MISSING', 'MODIFIED')),
    supersedes_artifact_id INTEGER REFERENCES artifacts(artifact_id) ON DELETE RESTRICT,
    metadata_json TEXT CHECK (metadata_json IS NULL OR json_valid(metadata_json)),
    UNIQUE (path, sha256)
);

CREATE TABLE IF NOT EXISTS observations (
    observation_id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    experiment_id INTEGER REFERENCES experiments(experiment_id) ON DELETE RESTRICT,
    description TEXT NOT NULL CHECK (length(trim(description)) > 0),
    observation_type TEXT NOT NULL CHECK (observation_type IN (
        'QUANTITATIVE', 'QUALITATIVE', 'STATISTICAL', 'TECHNICAL',
        'UNEXPECTED', 'NEGATIVE'
    )),
    measurement_json TEXT CHECK (measurement_json IS NULL OR json_valid(measurement_json)),
    evidence_artifact_id INTEGER REFERENCES artifacts(artifact_id) ON DELETE RESTRICT,
    confidence REAL CHECK (confidence IS NULL OR (confidence >= 0 AND confidence <= 1)),
    interpretation_status TEXT NOT NULL DEFAULT 'PENDING'
        CHECK (interpretation_status IN ('PENDING', 'ACCEPTED', 'REJECTED', 'SUPERSEDED'))
);

CREATE TABLE IF NOT EXISTS memory_entries (
    memory_id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    memory_key TEXT NOT NULL,
    version INTEGER NOT NULL CHECK (version >= 1),
    category TEXT NOT NULL CHECK (category IN (
        'objective', 'hypothesis', 'mathematical_foundation',
        'scientific_understanding', 'methodology', 'finding',
        'rejected_hypothesis', 'decision', 'limitation', 'open_question',
        'project_status', 'next_experiment', 'dataset', 'artifact_reference',
        'convention'
    )),
    title TEXT NOT NULL CHECK (length(trim(title)) > 0),
    content TEXT NOT NULL CHECK (length(trim(content)) > 0),
    knowledge_type TEXT NOT NULL CHECK (knowledge_type IN (
        'FACT', 'DEFINITION', 'METHOD', 'OBSERVATION', 'FINDING',
        'HYPOTHESIS', 'ASSUMPTION', 'LIMITATION', 'OPEN_QUESTION', 'DECISION'
    )),
    confidence REAL CHECK (confidence IS NULL OR (confidence >= 0 AND confidence <= 1)),
    source_event_id INTEGER REFERENCES events(event_id) ON DELETE RESTRICT,
    source_experiment_id INTEGER REFERENCES experiments(experiment_id) ON DELETE RESTRICT,
    status TEXT NOT NULL DEFAULT 'ACTIVE'
        CHECK (status IN ('PROPOSED', 'ACTIVE', 'SUPERSEDED', 'ARCHIVED', 'REJECTED')),
    supersedes_memory_id INTEGER REFERENCES memory_entries(memory_id) ON DELETE RESTRICT,
    provenance_json TEXT CHECK (provenance_json IS NULL OR json_valid(provenance_json)),
    UNIQUE (memory_key, version),
    CHECK (supersedes_memory_id IS NULL OR supersedes_memory_id <> memory_id)
);

CREATE UNIQUE INDEX IF NOT EXISTS ux_memory_entries_active_key
    ON memory_entries(memory_key) WHERE status = 'ACTIVE';

CREATE TABLE IF NOT EXISTS memory_revisions (
    revision_id INTEGER PRIMARY KEY AUTOINCREMENT,
    memory_id INTEGER NOT NULL REFERENCES memory_entries(memory_id) ON DELETE RESTRICT,
    previous_memory_id INTEGER REFERENCES memory_entries(memory_id) ON DELETE RESTRICT,
    timestamp TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    previous_content TEXT NOT NULL,
    new_content TEXT NOT NULL,
    change_reason TEXT NOT NULL CHECK (length(trim(change_reason)) > 0),
    source_event_id INTEGER REFERENCES events(event_id) ON DELETE RESTRICT,
    changed_by TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS agent_runs (
    run_id TEXT PRIMARY KEY,
    agent_name TEXT NOT NULL,
    started_at TEXT NOT NULL,
    finished_at TEXT,
    task_id INTEGER REFERENCES tasks(task_id) ON DELETE RESTRICT,
    input_summary TEXT,
    output_summary TEXT,
    status TEXT NOT NULL DEFAULT 'RUNNING'
        CHECK (status IN ('RUNNING', 'COMPLETED', 'FAILED', 'ABANDONED')),
    error TEXT,
    metadata_json TEXT CHECK (metadata_json IS NULL OR json_valid(metadata_json))
);

CREATE TABLE IF NOT EXISTS metrics (
    metric_id INTEGER PRIMARY KEY AUTOINCREMENT,
    experiment_id INTEGER REFERENCES experiments(experiment_id) ON DELETE RESTRICT,
    run_id TEXT REFERENCES agent_runs(run_id) ON DELETE RESTRICT,
    metric_name TEXT NOT NULL CHECK (length(trim(metric_name)) > 0),
    metric_value REAL NOT NULL CHECK (metric_value IS NOT NULL),
    unit TEXT,
    group_name TEXT,
    recording_id TEXT,
    patient_id TEXT,
    metadata_json TEXT CHECK (metadata_json IS NULL OR json_valid(metadata_json))
);

CREATE TABLE IF NOT EXISTS record_links (
    link_id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_type TEXT NOT NULL,
    source_id TEXT NOT NULL,
    target_type TEXT NOT NULL,
    target_id TEXT NOT NULL,
    relation TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    event_id INTEGER REFERENCES events(event_id) ON DELETE RESTRICT,
    UNIQUE (source_type, source_id, target_type, target_id, relation)
);

CREATE VIRTUAL TABLE IF NOT EXISTS search_index USING fts5(
    entity_type UNINDEXED,
    entity_id UNINDEXED,
    title,
    body,
    tokenize = 'unicode61 remove_diacritics 2'
);

CREATE INDEX IF NOT EXISTS ix_events_timestamp ON events(timestamp);
CREATE INDEX IF NOT EXISTS ix_events_type ON events(event_type);
CREATE INDEX IF NOT EXISTS ix_events_entity ON events(entity_type, entity_id);
CREATE INDEX IF NOT EXISTS ix_events_session ON events(session_id);
CREATE INDEX IF NOT EXISTS ix_events_run ON events(run_id);
CREATE INDEX IF NOT EXISTS ix_events_parent ON events(parent_event_id);
CREATE INDEX IF NOT EXISTS ix_decisions_status ON decisions(status);
CREATE INDEX IF NOT EXISTS ix_decisions_category ON decisions(category);
CREATE INDEX IF NOT EXISTS ix_decisions_supersedes ON decisions(supersedes_decision_id);
CREATE INDEX IF NOT EXISTS ix_hypotheses_status ON hypotheses(status);
CREATE INDEX IF NOT EXISTS ix_experiments_status ON experiments(status);
CREATE INDEX IF NOT EXISTS ix_experiments_hypothesis ON experiments(hypothesis_id);
CREATE INDEX IF NOT EXISTS ix_tasks_status ON tasks(status);
CREATE INDEX IF NOT EXISTS ix_tasks_experiment ON tasks(related_experiment_id);
CREATE INDEX IF NOT EXISTS ix_artifacts_path ON artifacts(path);
CREATE INDEX IF NOT EXISTS ix_artifacts_sha ON artifacts(sha256);
CREATE INDEX IF NOT EXISTS ix_artifacts_experiment ON artifacts(related_experiment_id);
CREATE INDEX IF NOT EXISTS ix_observations_experiment ON observations(experiment_id);
CREATE INDEX IF NOT EXISTS ix_observations_status ON observations(interpretation_status);
CREATE INDEX IF NOT EXISTS ix_memory_entries_key ON memory_entries(memory_key);
CREATE INDEX IF NOT EXISTS ix_memory_entries_category ON memory_entries(category, status);
CREATE INDEX IF NOT EXISTS ix_memory_entries_status ON memory_entries(status);
CREATE INDEX IF NOT EXISTS ix_memory_revisions_memory ON memory_revisions(memory_id, timestamp);
CREATE INDEX IF NOT EXISTS ix_agent_runs_agent ON agent_runs(agent_name, started_at);
CREATE INDEX IF NOT EXISTS ix_metrics_experiment ON metrics(experiment_id, metric_name);
CREATE INDEX IF NOT EXISTS ix_metrics_run ON metrics(run_id);
CREATE INDEX IF NOT EXISTS ix_record_links_source ON record_links(source_type, source_id);
CREATE INDEX IF NOT EXISTS ix_record_links_target ON record_links(target_type, target_id);

CREATE TRIGGER IF NOT EXISTS events_no_update
BEFORE UPDATE ON events
BEGIN
    SELECT RAISE(ABORT, 'events are append-only');
END;

CREATE TRIGGER IF NOT EXISTS events_no_delete
BEFORE DELETE ON events
BEGIN
    SELECT RAISE(ABORT, 'events are append-only');
END;

CREATE TRIGGER IF NOT EXISTS memory_revisions_no_update
BEFORE UPDATE ON memory_revisions
BEGIN
    SELECT RAISE(ABORT, 'memory revisions are append-only');
END;

CREATE TRIGGER IF NOT EXISTS memory_revisions_no_delete
BEFORE DELETE ON memory_revisions
BEGIN
    SELECT RAISE(ABORT, 'memory revisions are append-only');
END;

CREATE TRIGGER IF NOT EXISTS decisions_no_delete
BEFORE DELETE ON decisions
BEGIN
    SELECT RAISE(ABORT, 'decisions are historical records');
END;

CREATE TRIGGER IF NOT EXISTS decisions_immutable_fields
BEFORE UPDATE OF created_at, title, category, decision, rationale,
    alternatives_considered, evidence, decided_by, supersedes_decision_id
ON decisions
BEGIN
    SELECT RAISE(ABORT, 'decision content is immutable; create a superseding decision');
END;

CREATE TRIGGER IF NOT EXISTS artifacts_no_delete
BEFORE DELETE ON artifacts
BEGIN
    SELECT RAISE(ABORT, 'artifacts are historical records');
END;

CREATE TRIGGER IF NOT EXISTS artifacts_immutable_fields
BEFORE UPDATE OF created_at, artifact_type, name, path, sha256, file_size,
    description, related_experiment_id, related_task_id, supersedes_artifact_id,
    metadata_json
ON artifacts
BEGIN
    SELECT RAISE(ABORT, 'artifact content is immutable; register a new version');
END;

CREATE TRIGGER IF NOT EXISTS observations_no_delete
BEFORE DELETE ON observations
BEGIN
    SELECT RAISE(ABORT, 'observations are historical records');
END;

CREATE TRIGGER IF NOT EXISTS observations_immutable_fields
BEFORE UPDATE OF created_at, experiment_id, description, observation_type,
    measurement_json, evidence_artifact_id, confidence
ON observations
BEGIN
    SELECT RAISE(ABORT, 'observation content is immutable');
END;

CREATE TRIGGER IF NOT EXISTS memory_entries_no_delete
BEFORE DELETE ON memory_entries
BEGIN
    SELECT RAISE(ABORT, 'memory entries are historical records');
END;

CREATE TRIGGER IF NOT EXISTS memory_entries_immutable_fields
BEFORE UPDATE OF created_at, memory_key, version, category, title, content,
    knowledge_type, confidence, source_event_id, source_experiment_id,
    supersedes_memory_id, provenance_json
ON memory_entries
BEGIN
    SELECT RAISE(ABORT, 'memory content is immutable; create a new version');
END;

CREATE TRIGGER IF NOT EXISTS experiments_no_delete
BEFORE DELETE ON experiments
BEGIN
    SELECT RAISE(ABORT, 'experiments are historical records');
END;

CREATE TRIGGER IF NOT EXISTS hypotheses_no_delete
BEFORE DELETE ON hypotheses
BEGIN
    SELECT RAISE(ABORT, 'hypotheses are historical records');
END;

CREATE TRIGGER IF NOT EXISTS datasets_no_delete
BEFORE DELETE ON datasets
BEGIN
    SELECT RAISE(ABORT, 'datasets are historical records');
END;

CREATE TRIGGER IF NOT EXISTS tasks_no_delete
BEFORE DELETE ON tasks
BEGIN
    SELECT RAISE(ABORT, 'tasks are historical records');
END;

CREATE TRIGGER IF NOT EXISTS metrics_no_delete
BEFORE DELETE ON metrics
BEGIN
    SELECT RAISE(ABORT, 'metrics are historical records');
END;

CREATE TRIGGER IF NOT EXISTS agent_runs_no_delete
BEFORE DELETE ON agent_runs
BEGIN
    SELECT RAISE(ABORT, 'agent runs are historical records');
END;
