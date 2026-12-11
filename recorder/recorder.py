"""Core Recording Agent operations.

Every write is atomic: the entity, its event and its search projection are
written in one database transaction.  Markdown memory is a deterministic
projection refreshed after significant events.
"""

from __future__ import annotations

import json
import logging
import math
import sqlite3
import uuid
from pathlib import Path
from typing import Any, Iterable

from recorder.artifact_registry import ArtifactRegistry, sha256_file
from recorder.config import Config
from recorder.database import Database
from recorder.errors import (
    AuthorityError,
    ConflictError,
    NotFoundError,
    ValidationError,
)
from recorder.event_logger import EventLogger
from recorder.memory_manager import MemoryManager
from recorder.retrieval import Retriever, SearchIndex
from recorder.validation import (
    EXPERIMENT_TRANSITIONS,
    INTERPRETATION_TRANSITIONS,
    TASK_TRANSITIONS,
    ActorType,
    ArtifactStatus,
    ArtifactType,
    DecisionCategory,
    DecisionStatus,
    EventStatus,
    EventType,
    ExperimentStatus,
    HypothesisStatus,
    InterpretationStatus,
    KnowledgeType,
    MemoryStatus,
    ObservationType,
    SCIENTIFIC_DECISION_CATEGORIES,
    TaskStatus,
    coerce_enum,
    validate_confidence,
    validate_entity_id,
    validate_json,
    validate_observation_lifecycle,
    validate_priority,
    validate_text,
    validate_transition,
    utc_now,
)


class Recorder:
    """The public Recording Agent API."""

    def __init__(
        self,
        config: Config | None = None,
        *,
        actor: str | None = None,
        actor_type: ActorType | str | None = None,
    ):
        self.config = config or Config.from_env()
        self.config.ensure_directories()
        self.default_actor = actor or self.config.default_actor
        self.default_actor_type = coerce_enum(
            actor_type or self.config.default_actor_type,
            ActorType,
            "actor_type",
        )
        self.db = Database(self.config)
        self.events = EventLogger()
        self.artifacts = ArtifactRegistry(self.config, self.events)
        self.memory = MemoryManager(self.config, self.events)
        self.search = SearchIndex()
        self.retriever = Retriever(self.db)
        self.logger = self._build_logger()

    def _build_logger(self) -> logging.Logger:
        logger = logging.getLogger(f"recorder.{id(self)}")
        logger.setLevel(logging.INFO)
        logger.propagate = False
        if not logger.handlers:
            log_path = self.config.logs_dir / "errors" / "recorder.log"
            handler = logging.FileHandler(log_path, encoding="utf-8")
            handler.setFormatter(
                logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s")
            )
            logger.addHandler(handler)
        return logger

    def _actor(
        self,
        actor: str | None,
        actor_type: ActorType | str | None,
    ) -> tuple[str, ActorType]:
        """Return the declared provenance labels for this operation.

        The recorder does not authenticate callers.  ``actor_type`` is a
        cooperative workflow label, not a security boundary.
        """

        actor_text = actor or self.default_actor
        actor_enum = coerce_enum(
            actor_type or self.default_actor_type,
            ActorType,
            "actor_type",
        )
        return actor_text, actor_enum

    @staticmethod
    def _require_researcher(actor_enum: ActorType, action: str) -> None:
        if actor_enum is not ActorType.RESEARCHER:
            raise AuthorityError(f"Only the researcher may {action}")

    def _after(self, event_type: EventType | str) -> list[Path] | None:
        try:
            return self.memory.after_event(event_type)
        except Exception as exc:  # projection failure must not lose DB history
            self.logger.exception("Memory projection failed after %s", event_type)
            return None

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------
    def initialize(self) -> dict[str, Any]:
        """Create/upgrade the database and render memory projections.

        The first successful initialization records ``DB_INITIALIZED``.
        Repeating the command on an already initialized database records an
        explicit ``SYSTEM_EVENT`` with action ``database_already_initialized``;
        it must not create a second misleading initialization event.
        """

        initialized_before = self.db.is_initialized()
        applied = self.db.initialize()

        with self.db.transaction() as connection:
            if not initialized_before:
                event_id = self.events.append(
                    connection,
                    EventType.DB_INITIALIZED,
                    "recording_agent",
                    ActorType.RECORDING_AGENT,
                    action="initialize_database",
                    description="Initialized research database and applied migrations",
                    payload={
                        "schema_version": self.db.schema_version(),
                        "applied_migrations": applied,
                    },
                )
                outcome = "initialized"
            elif applied:
                event_id = self.events.append(
                    connection,
                    EventType.DB_MIGRATED,
                    "recording_agent",
                    ActorType.RECORDING_AGENT,
                    action="initialize_database",
                    description=f"Initialized existing database and applied migrations: {applied}",
                    payload={
                        "schema_version": self.db.schema_version(),
                        "applied_migrations": applied,
                    },
                )
                outcome = "migrated"
            else:
                event_id = self.events.append(
                    connection,
                    EventType.SYSTEM_EVENT,
                    "recording_agent",
                    ActorType.RECORDING_AGENT,
                    action="database_already_initialized",
                    description="Database already initialized; no schema change required",
                    payload={
                        "schema_version": self.db.schema_version(),
                        "applied_migrations": [],
                    },
                )
                outcome = "already_initialized"

        self.memory.render()
        return {
            "database": str(self.config.database_path),
            "schema_version": self.db.schema_version(),
            "event_id": event_id,
            "outcome": outcome,
            "applied_migrations": applied,
        }

    def migrate(self) -> dict[str, Any]:
        """Apply pending migrations and record the event."""

        applied = self.db.migrate()
        if applied:
            with self.db.transaction() as connection:
                self.events.append(
                    connection,
                    EventType.DB_MIGRATED,
                    "recording_agent",
                    ActorType.RECORDING_AGENT,
                    action="migrate_database",
                    description=f"Applied database migrations: {applied}",
                    payload={"applied": applied, "schema_version": self.db.schema_version()},
                )
        self.memory.render()
        return {"applied": applied, "schema_version": self.db.schema_version()}

    def status(self) -> dict[str, Any]:
        """Return a compact operational status."""

        return {
            "database": str(self.config.database_path),
            "memory_dir": str(self.config.memory_dir),
            "schema_version": self.db.schema_version(),
            "counts": self.db.table_counts(),
            "integrity": self.db.integrity_report(),
            "recent_errors": self._recent_errors(),
        }

    def _recent_errors(self) -> list[dict[str, Any]]:
        with self.db.read() as connection:
            return [
                dict(row)
                for row in connection.execute(
                    "SELECT event_id, timestamp, event_type, description "
                    "FROM events WHERE status IN ('FAILURE', 'PARTIAL') "
                    "ORDER BY event_id DESC LIMIT 10"
                )
            ]

    def backup(self, output: str | Path | None = None) -> Path:
        """Back up the database and record the event."""

        path = self.db.backup(output)
        try:
            stored_path = path.relative_to(self.config.project_root).as_posix()
        except ValueError:
            stored_path = path.as_posix()
        with self.db.transaction() as connection:
            self.events.append(
                connection,
                EventType.DB_BACKUP_CREATED,
                "recording_agent",
                ActorType.RECORDING_AGENT,
                action="backup_database",
                description=f"Created database backup: {path.name}",
                payload={"path": stored_path, "sha256": sha256_file(path)},
            )
        return path

    def check(self, *, verify_artifacts: bool = True) -> dict[str, Any]:
        """Run integrity, foreign-key and optional artifact checks."""

        integrity = self.db.integrity_report()
        artifact_results: list[dict[str, Any]] = []
        inconsistencies: list[str] = []

        with self.db.transaction() as connection:
            if verify_artifacts:
                artifact_results = self.artifacts.verify(connection)
            inconsistencies = self.memory.detect_inconsistencies(connection)
            if not integrity["ok"] or inconsistencies:
                self.events.append(
                    connection,
                    EventType.INCONSISTENCY_DETECTED,
                    "recording_agent",
                    ActorType.RECORDING_AGENT,
                    action="integrity_check",
                    description="Integrity or consistency check reported issues",
                    payload={
                        "integrity_ok": integrity["ok"],
                        "inconsistencies": inconsistencies,
                        "artifact_issues": [
                            item for item in artifact_results if not item["ok"]
                        ],
                    },
                    status=EventStatus.FAILURE,
                )

        return {
            "integrity": integrity,
            "artifacts": artifact_results,
            "inconsistencies": inconsistencies,
            "ok": integrity["ok"] and not inconsistencies
            and not any(not item["ok"] for item in artifact_results),
        }

    def rebuild_memory(self) -> list[Path]:
        """Rebuild memory files from SQLite."""

        paths = self.memory.render()
        with self.db.transaction() as connection:
            self.events.append(
                connection,
                EventType.MEMORY_RENDERED,
                "recording_agent",
                ActorType.RECORDING_AGENT,
                action="rebuild_memory",
                description="Rebuilt memory projections from SQLite",
                payload={"files": [path.name for path in paths]},
            )
        return paths

    def export(self, output: str | Path | None = None) -> dict[str, Any]:
        """Export database tables as JSON."""

        return self.db.export_json(output)

    # ------------------------------------------------------------------
    # Events and generic records
    # ------------------------------------------------------------------
    def record_event(
        self,
        event_type: EventType | str,
        *,
        description: str,
        actor: str | None = None,
        actor_type: ActorType | str | None = None,
        entity_type: str | None = None,
        entity_id: Any = None,
        action: str | None = None,
        payload: Any = None,
        session_id: str | None = None,
        run_id: str | None = None,
        parent_event_id: int | None = None,
        status: EventStatus | str = EventStatus.SUCCESS,
    ) -> int:
        """Append an event."""

        actor_text, actor_enum = self._actor(actor, actor_type)

        with self.db.transaction() as connection:
            event_id = self.events.append(
                connection,
                event_type,
                actor_text,
                actor_enum,
                entity_type=entity_type,
                entity_id=entity_id,
                action=action,
                description=description,
                payload=payload,
                session_id=session_id,
                run_id=run_id,
                parent_event_id=parent_event_id,
                status=status,
            )
        self._after(event_type)
        return event_id

    # ------------------------------------------------------------------
    # Decisions
    # ------------------------------------------------------------------
    def record_decision(
        self,
        *,
        title: str,
        category: DecisionCategory | str,
        decision: str,
        rationale: str,
        alternatives_considered: str | None = None,
        evidence: str | None = None,
        status: DecisionStatus | str = DecisionStatus.ACTIVE,
        decided_by: str | None = None,
        supersedes_decision_id: int | None = None,
        related_experiment_id: int | None = None,
        actor: str | None = None,
        actor_type: ActorType | str | None = None,
        session_id: str | None = None,
        run_id: str | None = None,
    ) -> dict[str, Any]:
        """Record a decision; changing a decision creates a new record."""

        title_text = validate_text(title, "title") or ""
        category_enum = coerce_enum(category, DecisionCategory, "category")
        decision_text = validate_text(decision, "decision") or ""
        rationale_text = validate_text(rationale, "rationale") or ""
        status_enum = coerce_enum(status, DecisionStatus, "status")
        actor_text, actor_enum = self._actor(actor, actor_type)
        decided_by_text = validate_text(decided_by or actor_text, "decided_by") or ""
        alternatives_text = validate_text(
            alternatives_considered, "alternatives_considered", required=False
        )
        evidence_text = validate_text(evidence, "evidence", required=False)

        if (
            status_enum is DecisionStatus.ACTIVE
            and category_enum in SCIENTIFIC_DECISION_CATEGORIES
        ):
            self._require_researcher(actor_enum, f"make an active {category_enum.value} decision")

        with self.db.transaction() as connection:
            if supersedes_decision_id is not None:
                previous = connection.execute(
                    "SELECT * FROM decisions WHERE decision_id = ?",
                    (supersedes_decision_id,),
                ).fetchone()
                if previous is None:
                    raise NotFoundError(
                        f"Decision {supersedes_decision_id} does not exist"
                    )
                if previous["status"] not in ("ACTIVE", "PROPOSED"):
                    raise ConflictError(
                        f"Decision {supersedes_decision_id} is {previous['status']} "
                        "and cannot be superseded"
                    )
            else:
                previous = None

            if related_experiment_id is not None and connection.execute(
                "SELECT 1 FROM experiments WHERE experiment_id = ?",
                (related_experiment_id,),
            ).fetchone() is None:
                raise NotFoundError(
                    f"Experiment {related_experiment_id} does not exist"
                )

            cursor = connection.execute(
                """
                INSERT INTO decisions(
                    title, category, decision, rationale, alternatives_considered,
                    evidence, status, decided_by, supersedes_decision_id,
                    related_experiment_id
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    title_text,
                    category_enum.value,
                    decision_text,
                    rationale_text,
                    alternatives_text,
                    evidence_text,
                    status_enum.value,
                    decided_by_text,
                    supersedes_decision_id,
                    related_experiment_id,
                ),
            )
            decision_id = int(cursor.lastrowid)

            if previous is not None and status_enum is DecisionStatus.ACTIVE:
                connection.execute(
                    "UPDATE decisions SET status = 'SUPERSEDED' WHERE decision_id = ?",
                    (supersedes_decision_id,),
                )

            event_type = (
                EventType.USER_DECISION
                if actor_enum is ActorType.RESEARCHER
                else EventType.DECISION_CREATED
            )
            event_id = self.events.append(
                connection,
                event_type,
                actor_text,
                actor_enum,
                entity_type="DECISION",
                entity_id=decision_id,
                action="record_decision",
                description=f"Recorded decision: {title_text}",
                payload={
                    "decision_id": decision_id,
                    "category": category_enum.value,
                    "status": status_enum.value,
                    "supersedes_decision_id": supersedes_decision_id,
                },
                session_id=session_id,
                run_id=run_id,
            )

            if previous is not None and status_enum is DecisionStatus.ACTIVE:
                self.events.append(
                    connection,
                    EventType.DECISION_SUPERSEDED,
                    actor_text,
                    actor_enum,
                    entity_type="DECISION",
                    entity_id=decision_id,
                    action="supersede_decision",
                    description=f"Decision {decision_id} supersedes {supersedes_decision_id}",
                    payload={
                        "decision_id": decision_id,
                        "superseded_decision_id": supersedes_decision_id,
                    },
                    session_id=session_id,
                    run_id=run_id,
                )

            self.search.index(
                connection,
                "DECISION",
                decision_id,
                title_text,
                f"{category_enum.value} {status_enum.value} {decision_text} {rationale_text}",
            )

        self._after(event_type)
        return {
            "decision_id": decision_id,
            "event_id": event_id,
            "superseded_decision_id": supersedes_decision_id,
        }

    def get_decision(self, decision_id: int) -> dict[str, Any]:
        with self.db.read() as connection:
            row = connection.execute(
                "SELECT * FROM decisions WHERE decision_id = ?", (decision_id,)
            ).fetchone()
        if row is None:
            raise NotFoundError(f"Decision {decision_id} does not exist")
        return dict(row)

    # ------------------------------------------------------------------
    # Hypotheses
    # ------------------------------------------------------------------
    def record_hypothesis(
        self,
        *,
        statement: str,
        rationale: str | None = None,
        status: HypothesisStatus | str = HypothesisStatus.PROPOSED,
        proposed_by: str | None = None,
        supersedes_hypothesis_id: int | None = None,
        actor: str | None = None,
        actor_type: ActorType | str | None = None,
        run_id: str | None = None,
    ) -> dict[str, Any]:
        statement_text = validate_text(statement, "statement") or ""
        rationale_text = validate_text(rationale, "rationale", required=False)
        status_enum = coerce_enum(status, HypothesisStatus, "status")
        actor_text, actor_enum = self._actor(actor, actor_type)
        proposed_by_text = proposed_by or actor_text

        if status_enum is not HypothesisStatus.PROPOSED:
            self._require_researcher(actor_enum, "change hypothesis status")

        with self.db.transaction() as connection:
            if supersedes_hypothesis_id is not None:
                existing = connection.execute(
                    "SELECT status FROM hypotheses WHERE hypothesis_id = ?",
                    (supersedes_hypothesis_id,),
                ).fetchone()
                if existing is None:
                    raise NotFoundError(
                        f"Hypothesis {supersedes_hypothesis_id} does not exist"
                    )
                connection.execute(
                    "UPDATE hypotheses SET status = 'SUPERSEDED', updated_at = ? "
                    "WHERE hypothesis_id = ?",
                    (utc_now(), supersedes_hypothesis_id),
                )

            cursor = connection.execute(
                """
                INSERT INTO hypotheses(
                    statement, rationale, status, proposed_by,
                    supersedes_hypothesis_id
                ) VALUES (?, ?, ?, ?, ?)
                """,
                (
                    statement_text,
                    rationale_text,
                    status_enum.value,
                    proposed_by_text,
                    supersedes_hypothesis_id,
                ),
            )
            hypothesis_id = int(cursor.lastrowid)
            event_id = self.events.append(
                connection,
                EventType.HYPOTHESIS_CREATED,
                actor_text,
                actor_enum,
                entity_type="HYPOTHESIS",
                entity_id=hypothesis_id,
                action="record_hypothesis",
                description=f"Recorded hypothesis: {statement_text[:120]}",
                payload={
                    "hypothesis_id": hypothesis_id,
                    "status": status_enum.value,
                    "supersedes_hypothesis_id": supersedes_hypothesis_id,
                },
                run_id=run_id,
            )
            self.search.index(
                connection,
                "HYPOTHESIS",
                hypothesis_id,
                statement_text,
                f"{status_enum.value} {rationale_text or ''}",
            )

        self._after(EventType.HYPOTHESIS_CREATED)
        return {"hypothesis_id": hypothesis_id, "event_id": event_id}

    # ------------------------------------------------------------------
    # Experiments
    # ------------------------------------------------------------------
    def record_experiment(
        self,
        *,
        name: str,
        objective: str,
        methodology: str,
        hypothesis: str | None = None,
        hypothesis_id: int | None = None,
        null_hypothesis: str | None = None,
        dataset: str | None = None,
        dataset_id: int | None = None,
        cohort_definition: str | None = None,
        independent_variables: str | None = None,
        dependent_variables: str | None = None,
        controlled_variables: str | None = None,
        inclusion_criteria: str | None = None,
        exclusion_criteria: str | None = None,
        status: ExperimentStatus | str = ExperimentStatus.PLANNED,
        reproducibility_metadata: Any = None,
        actor: str | None = None,
        actor_type: ActorType | str | None = None,
        run_id: str | None = None,
    ) -> dict[str, Any]:
        """Create an experiment.  Only the researcher can create it APPROVED."""

        name_text = validate_text(name, "name") or ""
        objective_text = validate_text(objective, "objective") or ""
        methodology_text = validate_text(methodology, "methodology") or ""
        status_enum = coerce_enum(status, ExperimentStatus, "status")
        actor_text, actor_enum = self._actor(actor, actor_type)

        if status_enum not in (ExperimentStatus.PLANNED, ExperimentStatus.APPROVED):
            raise ValidationError("New experiments must start as PLANNED or APPROVED")
        if status_enum is ExperimentStatus.APPROVED:
            self._require_researcher(actor_enum, "approve an experiment")

        hypothesis_text = validate_text(hypothesis, "hypothesis", required=False)
        null_text = validate_text(null_hypothesis, "null_hypothesis", required=False)
        dataset_text = validate_text(dataset, "dataset", required=False)
        reproducibility_json = validate_json(
            reproducibility_metadata, "reproducibility_metadata"
        )

        with self.db.transaction() as connection:
            if hypothesis_id is not None and connection.execute(
                "SELECT 1 FROM hypotheses WHERE hypothesis_id = ?", (hypothesis_id,)
            ).fetchone() is None:
                raise NotFoundError(f"Hypothesis {hypothesis_id} does not exist")
            if dataset_id is not None and connection.execute(
                "SELECT 1 FROM datasets WHERE dataset_id = ?", (dataset_id,)
            ).fetchone() is None:
                raise NotFoundError(f"Dataset {dataset_id} does not exist")

            cursor = connection.execute(
                """
                INSERT INTO experiments(
                    name, objective, hypothesis, hypothesis_id, null_hypothesis,
                    methodology, dataset, dataset_id, cohort_definition,
                    independent_variables, dependent_variables, controlled_variables,
                    inclusion_criteria, exclusion_criteria, status,
                    approved_by, approved_at, reproducibility_metadata_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    name_text,
                    objective_text,
                    hypothesis_text,
                    hypothesis_id,
                    null_text,
                    methodology_text,
                    dataset_text,
                    dataset_id,
                    validate_text(cohort_definition, "cohort_definition", required=False),
                    validate_text(
                        independent_variables, "independent_variables", required=False
                    ),
                    validate_text(
                        dependent_variables, "dependent_variables", required=False
                    ),
                    validate_text(
                        controlled_variables, "controlled_variables", required=False
                    ),
                    validate_text(inclusion_criteria, "inclusion_criteria", required=False),
                    validate_text(exclusion_criteria, "exclusion_criteria", required=False),
                    status_enum.value,
                    actor_text if status_enum is ExperimentStatus.APPROVED else None,
                    utc_now() if status_enum is ExperimentStatus.APPROVED else None,
                    reproducibility_json,
                ),
            )
            experiment_id = int(cursor.lastrowid)
            event_id = self.events.append(
                connection,
                EventType.EXPERIMENT_CREATED,
                actor_text,
                actor_enum,
                entity_type="EXPERIMENT",
                entity_id=experiment_id,
                action="record_experiment",
                description=f"Created experiment: {name_text}",
                payload={
                    "experiment_id": experiment_id,
                    "status": status_enum.value,
                    "hypothesis_id": hypothesis_id,
                    "dataset_id": dataset_id,
                },
                run_id=run_id,
            )
            if status_enum is ExperimentStatus.APPROVED:
                self.events.append(
                    connection,
                    EventType.EXPERIMENT_APPROVED,
                    actor_text,
                    actor_enum,
                    entity_type="EXPERIMENT",
                    entity_id=experiment_id,
                    action="approve_experiment",
                    description=f"Approved experiment: {name_text}",
                    payload={"experiment_id": experiment_id},
                    run_id=run_id,
                )
            self.search.index(
                connection,
                "EXPERIMENT",
                experiment_id,
                name_text,
                f"{status_enum.value} {objective_text} {methodology_text}",
            )

        self._after(EventType.EXPERIMENT_CREATED)
        return {"experiment_id": experiment_id, "event_id": event_id}

    def approve_experiment(
        self,
        experiment_id: int,
        *,
        approved_by: str = "researcher",
        actor: str | None = None,
        actor_type: ActorType | str | None = None,
        run_id: str | None = None,
    ) -> dict[str, Any]:
        actor_text, actor_enum = self._actor(actor, actor_type)
        self._require_researcher(actor_enum, "approve an experiment")

        with self.db.transaction() as connection:
            row = connection.execute(
                "SELECT * FROM experiments WHERE experiment_id = ?", (experiment_id,)
            ).fetchone()
            if row is None:
                raise NotFoundError(f"Experiment {experiment_id} does not exist")
            validate_transition(
                ExperimentStatus(row["status"]),
                ExperimentStatus.APPROVED,
                EXPERIMENT_TRANSITIONS,
                "experiment",
            )
            connection.execute(
                "UPDATE experiments SET status = 'APPROVED', approved_by = ?, "
                "approved_at = ?, updated_at = ? WHERE experiment_id = ?",
                (approved_by, utc_now(), utc_now(), experiment_id),
            )
            event_id = self.events.append(
                connection,
                EventType.EXPERIMENT_APPROVED,
                actor_text,
                actor_enum,
                entity_type="EXPERIMENT",
                entity_id=experiment_id,
                action="approve_experiment",
                description=f"Approved experiment {experiment_id}",
                payload={"experiment_id": experiment_id, "approved_by": approved_by},
                run_id=run_id,
            )
            self._index_experiment(connection, experiment_id)

        self._after(EventType.EXPERIMENT_APPROVED)
        return {"experiment_id": experiment_id, "event_id": event_id, "status": "APPROVED"}

    def update_experiment_status(
        self,
        experiment_id: int,
        status: ExperimentStatus | str,
        *,
        result_summary: str | None = None,
        interpretation: str | None = None,
        limitations: str | None = None,
        reproducibility_metadata: Any = None,
        actor: str | None = None,
        actor_type: ActorType | str | None = None,
        run_id: str | None = None,
    ) -> dict[str, Any]:
        """Advance an experiment through its lifecycle."""

        requested = coerce_enum(status, ExperimentStatus, "status")
        actor_text, actor_enum = self._actor(actor, actor_type)

        if requested is ExperimentStatus.APPROVED:
            self._require_researcher(actor_enum, "approve an experiment")
        if interpretation is not None:
            self._require_researcher(actor_enum, "interpret experiment results")

        with self.db.transaction() as connection:
            row = connection.execute(
                "SELECT * FROM experiments WHERE experiment_id = ?", (experiment_id,)
            ).fetchone()
            if row is None:
                raise NotFoundError(f"Experiment {experiment_id} does not exist")
            current = ExperimentStatus(row["status"])
            validate_transition(current, requested, EXPERIMENT_TRANSITIONS, "experiment")

            if requested in (ExperimentStatus.APPROVED, ExperimentStatus.RUNNING) and (
                row["approved_by"] is None
            ):
                raise ConflictError("Experiment must be approved before it can run")

            assignments: list[str] = ["status = ?", "updated_at = ?"]
            params: list[Any] = [requested.value, utc_now()]

            if requested is ExperimentStatus.APPROVED:
                assignments.extend(["approved_by = ?", "approved_at = ?"])
                params.extend([actor_text, utc_now()])
            if requested is ExperimentStatus.RUNNING:
                assignments.append("started_at = ?")
                params.append(utc_now())
            if requested in (
                ExperimentStatus.COMPLETED,
                ExperimentStatus.FAILED,
                ExperimentStatus.ABANDONED,
            ):
                assignments.append("completed_at = ?")
                params.append(utc_now())
            if result_summary is not None:
                assignments.append("result_summary = ?")
                params.append(validate_text(result_summary, "result_summary") or "")
            if interpretation is not None:
                assignments.append("interpretation = ?")
                params.append(validate_text(interpretation, "interpretation") or "")
            if limitations is not None:
                assignments.append("limitations = ?")
                params.append(validate_text(limitations, "limitations") or "")
            if reproducibility_metadata is not None:
                assignments.append("reproducibility_metadata_json = ?")
                params.append(
                    validate_json(reproducibility_metadata, "reproducibility_metadata")
                )

            params.append(experiment_id)
            connection.execute(
                "UPDATE experiments SET " + ", ".join(assignments)
                + " WHERE experiment_id = ?",
                params,
            )

            event_type = {
                ExperimentStatus.APPROVED: EventType.EXPERIMENT_APPROVED,
                ExperimentStatus.RUNNING: EventType.EXPERIMENT_STARTED,
                ExperimentStatus.COMPLETED: EventType.EXPERIMENT_COMPLETED,
                ExperimentStatus.FAILED: EventType.EXPERIMENT_FAILED,
                ExperimentStatus.ABANDONED: EventType.EXPERIMENT_ABANDONED,
            }.get(requested, EventType.EXPERIMENT_CREATED)

            event_id = self.events.append(
                connection,
                event_type,
                actor_text,
                actor_enum,
                entity_type="EXPERIMENT",
                entity_id=experiment_id,
                action=f"experiment_{requested.value.lower()}",
                description=f"Experiment {experiment_id} is now {requested.value}",
                payload={
                    "experiment_id": experiment_id,
                    "previous_status": current.value,
                    "status": requested.value,
                },
                run_id=run_id,
            )
            self._index_experiment(connection, experiment_id)

        self._after(event_type)
        return {
            "experiment_id": experiment_id,
            "event_id": event_id,
            "status": requested.value,
        }

    def get_experiment(self, experiment_id: int) -> dict[str, Any]:
        with self.db.read() as connection:
            row = connection.execute(
                "SELECT * FROM experiments WHERE experiment_id = ?", (experiment_id,)
            ).fetchone()
        if row is None:
            raise NotFoundError(f"Experiment {experiment_id} does not exist")
        return dict(row)

    # ------------------------------------------------------------------
    # Observations, results and metrics
    # ------------------------------------------------------------------
    def record_observation(
        self,
        *,
        description: str,
        observation_type: ObservationType | str = ObservationType.QUANTITATIVE,
        experiment_id: int | None = None,
        measurement: Any = None,
        evidence_artifact_id: int | None = None,
        confidence: float | None = None,
        interpretation_status: InterpretationStatus | str = InterpretationStatus.PENDING,
        actor: str | None = None,
        actor_type: ActorType | str | None = None,
        run_id: str | None = None,
    ) -> dict[str, Any]:
        """Record an empirical observation separately from interpretation."""

        description_text = validate_text(description, "description") or ""
        type_enum = coerce_enum(observation_type, ObservationType, "observation_type")
        interpretation_enum = coerce_enum(
            interpretation_status, InterpretationStatus, "interpretation_status"
        )
        confidence_value = validate_confidence(confidence)
        measurement_json = validate_json(measurement, "measurement")
        actor_text, actor_enum = self._actor(actor, actor_type)

        if interpretation_enum is not InterpretationStatus.PENDING:
            self._require_researcher(actor_enum, "set observation interpretation")

        with self.db.transaction() as connection:
            if experiment_id is not None:
                experiment_row = connection.execute(
                    "SELECT status FROM experiments WHERE experiment_id = ?",
                    (experiment_id,),
                ).fetchone()
                if experiment_row is None:
                    raise NotFoundError(f"Experiment {experiment_id} does not exist")
                validate_observation_lifecycle(
                    ExperimentStatus(experiment_row["status"]), type_enum
                )
            if evidence_artifact_id is not None and connection.execute(
                "SELECT 1 FROM artifacts WHERE artifact_id = ?",
                (evidence_artifact_id,),
            ).fetchone() is None:
                raise NotFoundError(f"Artifact {evidence_artifact_id} does not exist")

            cursor = connection.execute(
                """
                INSERT INTO observations(
                    experiment_id, description, observation_type, measurement_json,
                    evidence_artifact_id, confidence, interpretation_status
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    experiment_id,
                    description_text,
                    type_enum.value,
                    measurement_json,
                    evidence_artifact_id,
                    confidence_value,
                    interpretation_enum.value,
                ),
            )
            observation_id = int(cursor.lastrowid)
            event_id = self.events.append(
                connection,
                EventType.OBSERVATION_CREATED,
                actor_text,
                actor_enum,
                entity_type="OBSERVATION",
                entity_id=observation_id,
                action="record_observation",
                description=f"Recorded {type_enum.value.lower()} observation",
                payload={
                    "observation_id": observation_id,
                    "experiment_id": experiment_id,
                    "observation_type": type_enum.value,
                    "interpretation_status": interpretation_enum.value,
                    "confidence": confidence_value,
                },
                run_id=run_id,
            )
            self.search.index(
                connection,
                "OBSERVATION",
                observation_id,
                f"Observation {observation_id}",
                f"{type_enum.value} {description_text}",
            )

        self._after(EventType.OBSERVATION_CREATED)
        return {"observation_id": observation_id, "event_id": event_id}

    def set_observation_interpretation(
        self,
        observation_id: int,
        status: InterpretationStatus | str,
        *,
        actor: str = "researcher",
        actor_type: ActorType | str = ActorType.RESEARCHER,
    ) -> dict[str, Any]:
        """Accept, reject or supersede an observation; researcher only."""

        requested = coerce_enum(status, InterpretationStatus, "interpretation_status")
        actor_text, actor_enum = self._actor(actor, actor_type)
        self._require_researcher(actor_enum, "set observation interpretation")

        with self.db.transaction() as connection:
            row = connection.execute(
                "SELECT * FROM observations WHERE observation_id = ?", (observation_id,)
            ).fetchone()
            if row is None:
                raise NotFoundError(f"Observation {observation_id} does not exist")
            validate_transition(
                InterpretationStatus(row["interpretation_status"]),
                requested,
                INTERPRETATION_TRANSITIONS,
                "observation",
            )
            connection.execute(
                "UPDATE observations SET interpretation_status = ? WHERE observation_id = ?",
                (requested.value, observation_id),
            )
            event_id = self.events.append(
                connection,
                EventType.OBSERVATION_CREATED,
                actor_text,
                actor_enum,
                entity_type="OBSERVATION",
                entity_id=observation_id,
                action="set_interpretation_status",
                description=f"Observation {observation_id} interpretation is {requested.value}",
                payload={
                    "observation_id": observation_id,
                    "interpretation_status": requested.value,
                },
            )
        self._after(EventType.OBSERVATION_CREATED)
        return {"observation_id": observation_id, "event_id": event_id, "status": requested.value}

    def record_result(
        self,
        experiment_id: int,
        *,
        summary: str,
        metrics: Iterable[dict[str, Any]],
        artifact_id: int | None = None,
        observation_type: ObservationType | str = ObservationType.STATISTICAL,
        confidence: float | None = None,
        actor: str | None = None,
        actor_type: ActorType | str | None = None,
        run_id: str | None = None,
    ) -> dict[str, Any]:
        """Record a result as an observation plus scalar metrics.

        This does not create a scientific finding.
        """

        summary_text = validate_text(summary, "summary") or ""
        type_enum = coerce_enum(observation_type, ObservationType, "observation_type")
        confidence_value = validate_confidence(confidence)
        actor_text, actor_enum = self._actor(actor, actor_type)

        metric_rows = list(metrics)
        normalized: list[dict[str, Any]] = []
        for index, metric in enumerate(metric_rows):
            if not isinstance(metric, dict):
                raise ValidationError(f"metric {index} must be an object")
            name = validate_text(metric.get("name"), f"metrics[{index}].name") or ""
            value = metric.get("value")
            try:
                numeric = float(value)
            except (TypeError, ValueError) as exc:
                raise ValidationError(f"metrics[{index}].value must be numeric") from exc
            if not math.isfinite(numeric):
                raise ValidationError(f"metrics[{index}].value must be finite")
            normalized.append(
                {
                    "name": name,
                    "value": numeric,
                    "unit": validate_text(
                        metric.get("unit"), f"metrics[{index}].unit", required=False
                    ),
                    "group_name": validate_text(
                        metric.get("group_name"),
                        f"metrics[{index}].group_name",
                        required=False,
                    ),
                    "recording_id": validate_entity_id(
                        metric.get("recording_id"), f"metrics[{index}].recording_id"
                    ),
                    "patient_id": validate_entity_id(
                        metric.get("patient_id"), f"metrics[{index}].patient_id"
                    ),
                    "metadata_json": validate_json(
                        metric.get("metadata"), f"metrics[{index}].metadata"
                    ),
                }
            )

        with self.db.transaction() as connection:
            experiment = connection.execute(
                "SELECT * FROM experiments WHERE experiment_id = ?", (experiment_id,)
            ).fetchone()
            if experiment is None:
                raise NotFoundError(f"Experiment {experiment_id} does not exist")
            if experiment["status"] not in {"RUNNING", "COMPLETED", "FAILED"}:
                raise ConflictError(
                    "Results can only be recorded for a running, completed or failed experiment"
                )
            if artifact_id is not None and connection.execute(
                "SELECT 1 FROM artifacts WHERE artifact_id = ?", (artifact_id,)
            ).fetchone() is None:
                raise NotFoundError(f"Artifact {artifact_id} does not exist")
            if run_id is not None and connection.execute(
                "SELECT 1 FROM agent_runs WHERE run_id = ?", (run_id,)
            ).fetchone() is None:
                raise NotFoundError(f"Agent run {run_id} does not exist")

            cursor = connection.execute(
                """
                INSERT INTO observations(
                    experiment_id, description, observation_type, measurement_json,
                    evidence_artifact_id, confidence, interpretation_status
                ) VALUES (?, ?, ?, ?, ?, ?, 'PENDING')
                """,
                (
                    experiment_id,
                    summary_text,
                    type_enum.value,
                    validate_json(
                        {
                            "metrics": [
                                {
                                    "name": item["name"],
                                    "value": item["value"],
                                    "unit": item["unit"],
                                    "group_name": item["group_name"],
                                    "recording_id": item["recording_id"],
                                    "patient_id": item["patient_id"],
                                }
                                for item in normalized
                            ]
                        },
                        "measurement",
                    ),
                    artifact_id,
                    confidence_value,
                ),
            )
            observation_id = int(cursor.lastrowid)

            for item in normalized:
                connection.execute(
                    """
                    INSERT INTO metrics(
                        experiment_id, run_id, metric_name, metric_value, unit,
                        group_name, recording_id, patient_id, metadata_json
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        experiment_id,
                        run_id,
                        item["name"],
                        item["value"],
                        item["unit"],
                        item["group_name"],
                        item["recording_id"],
                        item["patient_id"],
                        item["metadata_json"],
                    ),
                )

            event_id = self.events.append(
                connection,
                EventType.RESULT_GENERATED,
                actor_text,
                actor_enum,
                entity_type="EXPERIMENT",
                entity_id=experiment_id,
                action="record_result",
                description=f"Recorded result for experiment {experiment_id}",
                payload={
                    "experiment_id": experiment_id,
                    "observation_id": observation_id,
                    "metrics": normalized,
                    "artifact_id": artifact_id,
                },
                run_id=run_id,
            )
            self.search.index(
                connection,
                "OBSERVATION",
                observation_id,
                f"Result {observation_id}",
                f"{summary_text} {' '.join(item['name'] for item in normalized)}",
            )

        self._after(EventType.RESULT_GENERATED)
        return {
            "observation_id": observation_id,
            "event_id": event_id,
            "metric_count": len(normalized),
        }

    # ------------------------------------------------------------------
    # Tasks and agent runs
    # ------------------------------------------------------------------
    def record_task(
        self,
        *,
        title: str,
        description: str,
        assigned_agent: str | None = None,
        status: TaskStatus | str = TaskStatus.PENDING,
        priority: int = 0,
        related_experiment_id: int | None = None,
        parent_task_id: int | None = None,
        actor: str | None = None,
        actor_type: ActorType | str | None = None,
        run_id: str | None = None,
    ) -> dict[str, Any]:
        title_text = validate_text(title, "title") or ""
        description_text = validate_text(description, "description") or ""
        status_enum = coerce_enum(status, TaskStatus, "status")
        priority_value = validate_priority(priority)
        actor_text, actor_enum = self._actor(actor, actor_type)

        if status_enum is not TaskStatus.PENDING:
            raise ValidationError("New tasks must start as PENDING")

        with self.db.transaction() as connection:
            if related_experiment_id is not None and connection.execute(
                "SELECT 1 FROM experiments WHERE experiment_id = ?",
                (related_experiment_id,),
            ).fetchone() is None:
                raise NotFoundError(
                    f"Experiment {related_experiment_id} does not exist"
                )
            if parent_task_id is not None and connection.execute(
                "SELECT 1 FROM tasks WHERE task_id = ?", (parent_task_id,)
            ).fetchone() is None:
                raise NotFoundError(f"Parent task {parent_task_id} does not exist")

            cursor = connection.execute(
                """
                INSERT INTO tasks(
                    title, description, assigned_agent, status, priority,
                    related_experiment_id, parent_task_id
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    title_text,
                    description_text,
                    validate_text(assigned_agent, "assigned_agent", required=False),
                    status_enum.value,
                    priority_value,
                    related_experiment_id,
                    parent_task_id,
                ),
            )
            task_id = int(cursor.lastrowid)
            event_id = self.events.append(
                connection,
                EventType.TASK_CREATED,
                actor_text,
                actor_enum,
                entity_type="TASK",
                entity_id=task_id,
                action="record_task",
                description=f"Created task: {title_text}",
                payload={
                    "task_id": task_id,
                    "assigned_agent": assigned_agent,
                    "priority": priority_value,
                },
                run_id=run_id,
            )
            self.search.index(
                connection, "TASK", task_id, title_text, f"{status_enum.value} {description_text}"
            )

        self._after(EventType.TASK_CREATED)
        return {"task_id": task_id, "event_id": event_id}

    def update_task_status(
        self,
        task_id: int,
        status: TaskStatus | str,
        *,
        result: str | None = None,
        error: str | None = None,
        actor: str | None = None,
        actor_type: ActorType | str | None = None,
        run_id: str | None = None,
    ) -> dict[str, Any]:
        requested = coerce_enum(status, TaskStatus, "status")
        actor_text, actor_enum = self._actor(actor, actor_type)

        with self.db.transaction() as connection:
            row = connection.execute(
                "SELECT * FROM tasks WHERE task_id = ?", (task_id,)
            ).fetchone()
            if row is None:
                raise NotFoundError(f"Task {task_id} does not exist")
            current = TaskStatus(row["status"])
            validate_transition(current, requested, TASK_TRANSITIONS, "task")

            assignments = ["status = ?", "updated_at = ?"]
            params: list[Any] = [requested.value, utc_now()]
            if result is not None:
                assignments.append("result = ?")
                params.append(validate_text(result, "result") or "")
            if error is not None:
                assignments.append("error = ?")
                params.append(validate_text(error, "error") or "")
            params.append(task_id)
            connection.execute(
                "UPDATE tasks SET " + ", ".join(assignments) + " WHERE task_id = ?",
                params,
            )

            event_type = {
                TaskStatus.IN_PROGRESS: EventType.TASK_STARTED,
                TaskStatus.COMPLETED: EventType.TASK_COMPLETED,
                TaskStatus.FAILED: EventType.TASK_FAILED,
            }.get(requested, EventType.TASK_CREATED)
            event_id = self.events.append(
                connection,
                event_type,
                actor_text,
                actor_enum,
                entity_type="TASK",
                entity_id=task_id,
                action=f"task_{requested.value.lower()}",
                description=f"Task {task_id} is now {requested.value}",
                payload={
                    "task_id": task_id,
                    "previous_status": current.value,
                    "status": requested.value,
                },
                run_id=run_id,
                status=EventStatus.FAILURE if requested is TaskStatus.FAILED else EventStatus.SUCCESS,
            )
            self.search.index(
                connection,
                "TASK",
                task_id,
                row["title"],
                f"{requested.value} {row['description']} {result or ''} {error or ''}",
            )

        self._after(event_type)
        return {"task_id": task_id, "event_id": event_id, "status": requested.value}

    def record_agent_run(
        self,
        *,
        agent_name: str,
        input_summary: str,
        task_id: int | None = None,
        metadata: Any = None,
        run_id: str | None = None,
        actor: str | None = None,
        actor_type: ActorType | str | None = None,
    ) -> dict[str, Any]:
        """Start an agent run and write a local run log."""

        agent_text = validate_text(agent_name, "agent_name") or ""
        input_text = validate_text(input_summary, "input_summary") or ""
        identifier = run_id or str(uuid.uuid4())
        metadata_json = validate_json(metadata, "metadata")
        actor_text, actor_enum = self._actor(actor, actor_type)

        with self.db.transaction() as connection:
            if task_id is not None and connection.execute(
                "SELECT 1 FROM tasks WHERE task_id = ?", (task_id,)
            ).fetchone() is None:
                raise NotFoundError(f"Task {task_id} does not exist")
            connection.execute(
                """
                INSERT INTO agent_runs(
                    run_id, agent_name, started_at, task_id, input_summary,
                    status, metadata_json
                ) VALUES (?, ?, ?, ?, ?, 'RUNNING', ?)
                """,
                (
                    identifier,
                    agent_text,
                    utc_now(),
                    task_id,
                    input_text,
                    metadata_json,
                ),
            )
            event_id = self.events.append(
                connection,
                EventType.AGENT_RUN_STARTED,
                actor_text,
                actor_enum,
                entity_type="AGENT_RUN",
                entity_id=identifier,
                action="start_agent_run",
                description=f"Started agent run: {agent_text}",
                payload={"run_id": identifier, "agent_name": agent_text, "task_id": task_id},
                run_id=identifier,
            )

        run_log = self.config.logs_dir / "agent_runs" / f"{identifier}.json"
        run_log.write_text(
            json.dumps(
                {
                    "run_id": identifier,
                    "agent_name": agent_text,
                    "started_at": utc_now(),
                    "task_id": task_id,
                    "input_summary": input_text,
                    "metadata": metadata,
                    "status": "RUNNING",
                },
                indent=2,
                sort_keys=True,
                default=str,
            )
            + "\n",
            encoding="utf-8",
        )

        return {"run_id": identifier, "event_id": event_id, "status": "RUNNING"}

    def finish_agent_run(
        self,
        run_id: str,
        *,
        status: str = "COMPLETED",
        output_summary: str | None = None,
        error: str | None = None,
        actor: str | None = None,
        actor_type: ActorType | str | None = None,
    ) -> dict[str, Any]:
        """Finish an agent run."""

        status_text = str(status).upper()
        if status_text not in {"COMPLETED", "FAILED", "ABANDONED"}:
            raise ValidationError("status must be COMPLETED, FAILED or ABANDONED")
        output_text = validate_text(output_summary, "output_summary", required=False)
        error_text = validate_text(error, "error", required=False)
        actor_text, actor_enum = self._actor(actor, actor_type)

        with self.db.transaction() as connection:
            row = connection.execute(
                "SELECT * FROM agent_runs WHERE run_id = ?", (run_id,)
            ).fetchone()
            if row is None:
                raise NotFoundError(f"Agent run {run_id} does not exist")
            if row["status"] != "RUNNING":
                raise ConflictError(f"Agent run {run_id} is already {row['status']}")

            connection.execute(
                """
                UPDATE agent_runs SET finished_at = ?, output_summary = ?,
                    status = ?, error = ? WHERE run_id = ?
                """,
                (utc_now(), output_text, status_text, error_text, run_id),
            )
            event_type = {
                "COMPLETED": EventType.AGENT_RUN_COMPLETED,
                "FAILED": EventType.AGENT_RUN_FAILED,
                "ABANDONED": EventType.AGENT_RUN_FAILED,
            }[status_text]
            event_id = self.events.append(
                connection,
                event_type,
                actor_text,
                actor_enum,
                entity_type="AGENT_RUN",
                entity_id=run_id,
                action="finish_agent_run",
                description=f"Agent run {run_id} finished as {status_text}",
                payload={
                    "run_id": run_id,
                    "status": status_text,
                    "output_summary": output_text,
                    "error": error_text,
                },
                run_id=run_id,
                status=EventStatus.FAILURE if status_text == "FAILED" else EventStatus.SUCCESS,
            )

        run_log = self.config.logs_dir / "agent_runs" / f"{run_id}.json"
        if run_log.is_file():
            try:
                data = json.loads(run_log.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                data = {}
            data.update(
                {
                    "finished_at": utc_now(),
                    "status": status_text,
                    "output_summary": output_text,
                    "error": error_text,
                }
            )
            run_log.write_text(
                json.dumps(data, indent=2, sort_keys=True, default=str) + "\n",
                encoding="utf-8",
            )

        return {"run_id": run_id, "event_id": event_id, "status": status_text}

    # ------------------------------------------------------------------
    # Datasets and artifacts
    # ------------------------------------------------------------------
    def record_dataset(
        self,
        *,
        name: str,
        version: str,
        path: str | Path,
        checksum_manifest_path: str | Path | None = None,
        source: str | None = None,
        license: str | None = None,
        metadata: Any = None,
        actor: str | None = None,
        actor_type: ActorType | str | None = None,
    ) -> dict[str, Any]:
        """Register a dataset version and its checksum manifest."""

        name_text = validate_text(name, "name") or ""
        version_text = validate_text(version, "version") or ""
        path_text = validate_text(str(path), "path") or ""
        manifest_text = (
            validate_text(str(checksum_manifest_path), "checksum_manifest_path", required=False)
            if checksum_manifest_path is not None
            else None
        )
        manifest_hash = None
        if manifest_text:
            manifest_candidate = Path(manifest_text).expanduser()
            if not manifest_candidate.is_absolute():
                manifest_candidate = self.config.project_root / manifest_candidate
            if manifest_candidate.is_file():
                manifest_hash = sha256_file(manifest_candidate)
                manifest_text = (
                    manifest_candidate.relative_to(self.config.project_root).as_posix()
                    if manifest_candidate.is_relative_to(self.config.project_root)
                    else manifest_candidate.as_posix()
                )
            else:
                raise ValidationError(
                    f"Checksum manifest does not exist: {manifest_candidate}"
                )

        metadata_json = validate_json(metadata, "metadata")
        actor_text, actor_enum = self._actor(actor, actor_type)

        with self.db.transaction() as connection:
            existing = connection.execute(
                "SELECT dataset_id FROM datasets WHERE name = ? AND version = ? AND path = ?",
                (name_text, version_text, path_text),
            ).fetchone()
            if existing is not None:
                return {
                    "dataset_id": int(existing["dataset_id"]),
                    "event_id": None,
                    "created": False,
                }

            cursor = connection.execute(
                """
                INSERT INTO datasets(
                    name, version, path, checksum_manifest_path,
                    checksum_manifest_sha256, source, license, metadata_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    name_text,
                    version_text,
                    path_text,
                    manifest_text,
                    manifest_hash,
                    validate_text(source, "source", required=False),
                    validate_text(license, "license", required=False),
                    metadata_json,
                ),
            )
            dataset_id = int(cursor.lastrowid)
            event_id = self.events.append(
                connection,
                EventType.DATASET_REGISTERED,
                actor_text,
                actor_enum,
                entity_type="DATASET",
                entity_id=dataset_id,
                action="record_dataset",
                description=f"Registered dataset {name_text} {version_text}",
                payload={
                    "dataset_id": dataset_id,
                    "name": name_text,
                    "version": version_text,
                    "path": path_text,
                    "checksum_manifest_sha256": manifest_hash,
                },
            )
            self.search.index(
                connection,
                "DATASET",
                dataset_id,
                name_text,
                f"{version_text} {path_text}",
            )

        self._after(EventType.DATASET_REGISTERED)
        return {"dataset_id": dataset_id, "event_id": event_id, "created": True}

    def register_artifact(
        self,
        path: str | Path,
        *,
        name: str,
        artifact_type: ArtifactType | str = ArtifactType.OTHER,
        description: str | None = None,
        related_experiment_id: int | None = None,
        related_task_id: int | None = None,
        metadata: Any = None,
        actor: str | None = None,
        actor_type: ActorType | str | None = None,
        run_id: str | None = None,
    ) -> dict[str, Any]:
        actor_text, actor_enum = self._actor(actor, actor_type)
        with self.db.transaction() as connection:
            result = self.artifacts.register(
                connection,
                path,
                name=name,
                artifact_type=artifact_type,
                description=description,
                related_experiment_id=related_experiment_id,
                related_task_id=related_task_id,
                metadata=metadata,
                actor=actor_text,
                actor_type=actor_enum,
            )
            if result.get("changed"):
                self.search.index(
                    connection,
                    "ARTIFACT",
                    result["artifact_id"],
                    name,
                    f"{coerce_enum(artifact_type, ArtifactType, 'artifact_type').value} "
                    f"{result['path']} {description or ''}",
                )

        if result.get("changed"):
            self._after(
                EventType.ARTIFACT_CHANGED
                if result.get("supersedes_artifact_id") or result.get("reactivated")
                else EventType.ARTIFACT_REGISTERED
            )
        return result

    def verify_artifacts(self, *, artifact_id: int | None = None) -> list[dict[str, Any]]:
        with self.db.transaction() as connection:
            results = self.artifacts.verify(connection, artifact_id=artifact_id)
        self._after(EventType.ARTIFACT_MISSING)
        return results

    # ------------------------------------------------------------------
    # Memory operations
    # ------------------------------------------------------------------
    def create_memory(self, **kwargs) -> dict[str, Any]:
        with self.db.transaction() as connection:
            result = self.memory.create_memory(connection, **kwargs)
        self._after(EventType.MEMORY_CREATED)
        return result

    def update_memory(self, memory_id: int, **kwargs) -> dict[str, Any]:
        with self.db.transaction() as connection:
            result = self.memory.update_memory(connection, memory_id, **kwargs)
        self._after(EventType.MEMORY_UPDATED)
        return result

    def promote_memory(self, memory_id: int, **kwargs) -> dict[str, Any]:
        with self.db.transaction() as connection:
            result = self.memory.promote_memory(connection, memory_id, **kwargs)
        self._after(EventType.MEMORY_UPDATED)
        return result

    def archive_memory(self, memory_id: int, **kwargs) -> dict[str, Any]:
        with self.db.transaction() as connection:
            event_id = self.memory.archive_memory(connection, memory_id, **kwargs)
        self._after(EventType.MEMORY_UPDATED)
        return {"memory_id": memory_id, "event_id": event_id}

    def retrieve_memory(
        self,
        query: str,
        *,
        limit: int = 20,
        entity_types: Iterable[str] | None = None,
    ) -> list[dict[str, Any]]:
        return self.retriever.search(query, limit=limit, entity_types=entity_types)

    def get_project_state(self) -> dict[str, Any]:
        return self.retriever.get_project_state()

    def get_experiment_history(self, experiment_id: int) -> dict[str, Any]:
        return self.retriever.get_experiment_history(experiment_id)

    def get_decision_history(self, decision_id: int) -> dict[str, Any]:
        return self.retriever.get_decision_history(decision_id)

    def get_history(self, entity_type: str, entity_id: int | str) -> dict[str, Any]:
        return self.retriever.history(entity_type, entity_id)

    def get_context(self, **kwargs) -> dict[str, Any]:
        return self.retriever.get_context(**kwargs)

    # ------------------------------------------------------------------
    # Links
    # ------------------------------------------------------------------
    def link_records(
        self,
        *,
        source_type: str,
        source_id: int | str,
        target_type: str,
        target_id: int | str,
        relation: str,
        actor: str | None = None,
        actor_type: ActorType | str | None = None,
    ) -> dict[str, Any]:
        source_type_text = validate_text(source_type, "source_type") or ""
        target_type_text = validate_text(target_type, "target_type") or ""
        relation_text = validate_text(relation, "relation") or ""
        source_id_text = validate_entity_id(source_id, "source_id") or ""
        target_id_text = validate_entity_id(target_id, "target_id") or ""
        actor_text, actor_enum = self._actor(actor, actor_type)

        with self.db.transaction() as connection:
            existing = connection.execute(
                "SELECT link_id FROM record_links WHERE source_type = ? AND source_id = ? "
                "AND target_type = ? AND target_id = ? AND relation = ?",
                (
                    source_type_text,
                    source_id_text,
                    target_type_text,
                    target_id_text,
                    relation_text,
                ),
            ).fetchone()
            if existing is not None:
                return {"link_id": int(existing["link_id"]), "event_id": None, "created": False}

            event_id = self.events.append(
                connection,
                EventType.SYSTEM_EVENT,
                actor_text,
                actor_enum,
                entity_type=source_type_text,
                entity_id=source_id_text,
                action="link_records",
                description=f"Linked {source_type_text}:{source_id_text} "
                f"to {target_type_text}:{target_id_text} ({relation_text})",
                payload={
                    "target_type": target_type_text,
                    "target_id": target_id_text,
                    "relation": relation_text,
                },
            )
            cursor = connection.execute(
                """
                INSERT INTO record_links(
                    source_type, source_id, target_type, target_id, relation, event_id
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    source_type_text,
                    source_id_text,
                    target_type_text,
                    target_id_text,
                    relation_text,
                    event_id,
                ),
            )
        return {"link_id": int(cursor.lastrowid), "event_id": event_id, "created": True}

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    def _index_experiment(self, connection: sqlite3.Connection, experiment_id: int) -> None:
        row = connection.execute(
            "SELECT name, objective, methodology, result_summary, interpretation, status "
            "FROM experiments WHERE experiment_id = ?",
            (experiment_id,),
        ).fetchone()
        if row is None:
            return
        self.search.index(
            connection,
            "EXPERIMENT",
            experiment_id,
            row["name"],
            " ".join(
                str(value or "")
                for value in (
                    row["objective"],
                    row["methodology"],
                    row["result_summary"],
                    row["interpretation"],
                    row["status"],
                )
            ),
        )
