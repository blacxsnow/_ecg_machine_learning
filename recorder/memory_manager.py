"""Versioned project memory and deterministic markdown projections."""

from __future__ import annotations

import json
import os
import sqlite3
from pathlib import Path
from typing import Any

from recorder.config import Config
from recorder.errors import AuthorityError, ConflictError, NotFoundError, ValidationError
from recorder.event_logger import EventLogger
from recorder.retrieval import SearchIndex
from recorder.validation import (
    ActorType,
    CATEGORY_ORDER,
    EventType,
    KnowledgeType,
    MEMORY_CATEGORIES,
    MemoryStatus,
    coerce_enum,
    utc_now,
    validate_confidence,
    validate_json,
    validate_memory_key,
    validate_text,
)

MEMORY_FILES = (
    "PROJECT_MEMORY.md",
    "CURRENT_STATE.md",
    "DECISIONS.md",
    "EXPERIMENT_INDEX.md",
    "OPEN_QUESTIONS.md",
)

CATEGORY_TITLES = {
    "objective": "Project Objectives",
    "hypothesis": "Research Hypotheses",
    "mathematical_foundation": "Accepted Mathematical Foundations",
    "scientific_understanding": "Current Scientific Understanding",
    "methodology": "Experimental Methodology",
    "finding": "Confirmed Findings",
    "rejected_hypothesis": "Rejected Hypotheses",
    "decision": "Important Decisions",
    "limitation": "Known Limitations",
    "open_question": "Open Questions",
    "project_status": "Current Project Status",
    "next_experiment": "Next Planned Experiments",
    "dataset": "Datasets",
    "artifact_reference": "Important Artifact References",
    "convention": "Implementation Conventions",
}

SIGNIFICANT_EVENTS = {
    EventType.DECISION_CREATED,
    EventType.DECISION_SUPERSEDED,
    EventType.EXPERIMENT_CREATED,
    EventType.EXPERIMENT_APPROVED,
    EventType.EXPERIMENT_STARTED,
    EventType.EXPERIMENT_COMPLETED,
    EventType.EXPERIMENT_FAILED,
    EventType.EXPERIMENT_ABANDONED,
    EventType.OBSERVATION_CREATED,
    EventType.RESULT_GENERATED,
    EventType.MEMORY_CREATED,
    EventType.MEMORY_UPDATED,
    EventType.ARTIFACT_REGISTERED,
    EventType.ARTIFACT_CHANGED,
    EventType.ARTIFACT_MISSING,
    EventType.DATASET_REGISTERED,
    EventType.TASK_COMPLETED,
    EventType.TASK_FAILED,
}


class MemoryManager:
    """Maintain memory versions and render the current knowledge projection."""

    def __init__(
        self,
        config: Config,
        events: EventLogger | None = None,
    ):
        self.config = config
        self.events = events or EventLogger()
        self.search_index = SearchIndex()

    @staticmethod
    def _require_researcher(actor_type: ActorType | str, action: str) -> None:
        actor = coerce_enum(actor_type, ActorType, "actor_type")
        if actor is not ActorType.RESEARCHER:
            raise AuthorityError(f"Only the researcher may {action}")

    # ------------------------------------------------------------------
    # Memory writes
    # ------------------------------------------------------------------
    def create_memory(
        self,
        connection: sqlite3.Connection,
        *,
        memory_key: str,
        category: str,
        title: str,
        content: str,
        knowledge_type: KnowledgeType | str,
        confidence: float | None = None,
        source_event_id: int | None = None,
        source_experiment_id: int | None = None,
        provenance: Any = None,
        status: MemoryStatus | str = MemoryStatus.ACTIVE,
        actor: str = "recording_agent",
        actor_type: ActorType | str = ActorType.RECORDING_AGENT,
    ) -> dict[str, Any]:
        """Create the first version of a memory entry."""

        key = validate_memory_key(memory_key)
        category_text = self._validate_category(category)
        title_text = validate_text(title, "title") or ""
        content_text = validate_text(content, "content") or ""
        knowledge = coerce_enum(knowledge_type, KnowledgeType, "knowledge_type")
        memory_status = coerce_enum(status, MemoryStatus, "status")
        confidence_value = validate_confidence(confidence)
        provenance_json = validate_json(provenance, "provenance")

        scientific_memory = (
            knowledge in {KnowledgeType.FACT, KnowledgeType.FINDING}
            or category_text
            in {"objective", "hypothesis", "finding", "rejected_hypothesis", "decision"}
            or knowledge is KnowledgeType.DECISION
        )
        if memory_status is MemoryStatus.ACTIVE and scientific_memory:
            self._require_researcher(actor_type, f"activate {category_text} memory")

        if source_event_id is not None and connection.execute(
            "SELECT 1 FROM events WHERE event_id = ?", (source_event_id,)
        ).fetchone() is None:
            raise NotFoundError(f"Source event {source_event_id} does not exist")
        if source_experiment_id is not None and connection.execute(
            "SELECT 1 FROM experiments WHERE experiment_id = ?", (source_experiment_id,)
        ).fetchone() is None:
            raise NotFoundError(f"Source experiment {source_experiment_id} does not exist")

        active = connection.execute(
            "SELECT memory_id FROM memory_entries WHERE memory_key = ? AND status = 'ACTIVE'",
            (key,),
        ).fetchone()
        if active is not None:
            raise ConflictError(
                f"Active memory key '{key}' already exists; update memory {active['memory_id']} "
                "instead of creating a second active version"
            )

        cursor = connection.execute(
            """
            INSERT INTO memory_entries(
                memory_key, version, category, title, content, knowledge_type,
                confidence, source_event_id, source_experiment_id, status,
                supersedes_memory_id, provenance_json
            ) VALUES (?, 1, ?, ?, ?, ?, ?, ?, ?, ?, NULL, ?)
            """,
            (
                key,
                category_text,
                title_text,
                content_text,
                knowledge.value,
                confidence_value,
                source_event_id,
                source_experiment_id,
                memory_status.value,
                provenance_json,
            ),
        )
        memory_id = int(cursor.lastrowid)

        event_id = self.events.append(
            connection,
            EventType.MEMORY_CREATED,
            actor,
            actor_type,
            entity_type="MEMORY",
            entity_id=memory_id,
            action="create_memory",
            description=f"Created memory {key} ({category_text}, {knowledge.value})",
            payload={
                "memory_id": memory_id,
                "memory_key": key,
                "category": category_text,
                "knowledge_type": knowledge.value,
                "status": memory_status.value,
            },
        )

        self.search_index.index(
            connection,
            "MEMORY",
            memory_id,
            title_text,
            f"{category_text} {knowledge.value} {content_text}",
        )

        return {"memory_id": memory_id, "event_id": event_id, "version": 1}

    def update_memory(
        self,
        connection: sqlite3.Connection,
        memory_id: int,
        *,
        change_reason: str,
        content: str | None = None,
        title: str | None = None,
        confidence: float | None = None,
        knowledge_type: KnowledgeType | str | None = None,
        provenance: Any = None,
        actor: str = "recording_agent",
        actor_type: ActorType | str = ActorType.RECORDING_AGENT,
    ) -> dict[str, Any]:
        """Create a new memory version and preserve the previous one."""

        current = self._get(connection, memory_id)
        if current["status"] != MemoryStatus.ACTIVE.value:
            raise ConflictError(
                f"Memory {memory_id} is {current['status']}; only ACTIVE memory can be updated"
            )

        reason = validate_text(change_reason, "change_reason") or ""
        new_content = validate_text(
            content if content is not None else current["content"], "content"
        ) or ""
        new_title = validate_text(
            title if title is not None else current["title"], "title"
        ) or ""
        new_knowledge = coerce_enum(
            knowledge_type if knowledge_type is not None else current["knowledge_type"],
            KnowledgeType,
            "knowledge_type",
        )
        new_confidence = validate_confidence(
            confidence if confidence is not None else current["confidence"]
        )
        provenance_json = (
            validate_json(provenance, "provenance")
            if provenance is not None
            else current["provenance_json"]
        )

        if current["category"] in {
            "objective",
            "hypothesis",
            "finding",
            "rejected_hypothesis",
            "decision",
        } or new_knowledge in {KnowledgeType.FACT, KnowledgeType.FINDING, KnowledgeType.DECISION}:
            self._require_researcher(actor_type, "change scientific or decision memory")

        connection.execute(
            "UPDATE memory_entries SET status = 'SUPERSEDED', updated_at = ? "
            "WHERE memory_id = ?",
            (utc_now(), memory_id),
        )

        cursor = connection.execute(
            """
            INSERT INTO memory_entries(
                memory_key, version, category, title, content, knowledge_type,
                confidence, source_event_id, source_experiment_id, status,
                supersedes_memory_id, provenance_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'ACTIVE', ?, ?)
            """,
            (
                current["memory_key"],
                int(current["version"]) + 1,
                current["category"],
                new_title,
                new_content,
                new_knowledge.value,
                new_confidence,
                current["source_event_id"],
                current["source_experiment_id"],
                memory_id,
                provenance_json,
            ),
        )
        new_memory_id = int(cursor.lastrowid)

        event_id = self.events.append(
            connection,
            EventType.MEMORY_UPDATED,
            actor,
            actor_type,
            entity_type="MEMORY",
            entity_id=new_memory_id,
            action="update_memory",
            description=f"Updated memory {current['memory_key']} to version "
            f"{int(current['version']) + 1}",
            payload={
                "memory_id": new_memory_id,
                "previous_memory_id": memory_id,
                "memory_key": current["memory_key"],
                "change_reason": reason,
            },
        )

        connection.execute(
            """
            INSERT INTO memory_revisions(
                memory_id, previous_memory_id, previous_content, new_content,
                change_reason, source_event_id, changed_by
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                new_memory_id,
                memory_id,
                current["content"],
                new_content,
                reason,
                event_id,
                actor,
            ),
        )

        self.search_index.index(
            connection,
            "MEMORY",
            new_memory_id,
            new_title,
            f"{current['category']} {new_knowledge.value} {new_content}",
        )

        return {
            "memory_id": new_memory_id,
            "previous_memory_id": memory_id,
            "event_id": event_id,
            "version": int(current["version"]) + 1,
        }

    def promote_memory(
        self,
        connection: sqlite3.Connection,
        memory_id: int,
        *,
        knowledge_type: KnowledgeType | str,
        rationale: str,
        confidence: float | None = None,
        actor_type: ActorType | str = ActorType.RESEARCHER,
        actor: str = "researcher",
    ) -> dict[str, Any]:
        """Promote a memory entry; researcher authority is mandatory."""

        self._require_researcher(actor_type, "promote memory")
        if not validate_text(rationale, "rationale"):
            raise ValidationError("rationale is required")

        return self.update_memory(
            connection,
            memory_id,
            change_reason=f"Promotion: {rationale}",
            knowledge_type=knowledge_type,
            confidence=confidence,
            actor=actor,
            actor_type=actor_type,
        )

    def archive_memory(
        self,
        connection: sqlite3.Connection,
        memory_id: int,
        *,
        reason: str,
        actor: str,
        actor_type: ActorType | str,
    ) -> int:
        """Archive an active memory entry while preserving it."""

        current = self._get(connection, memory_id)
        if current["status"] != MemoryStatus.ACTIVE.value:
            raise ConflictError(f"Memory {memory_id} is not ACTIVE")
        if current["category"] in {
            "objective",
            "hypothesis",
            "finding",
            "rejected_hypothesis",
            "decision",
        } or current["knowledge_type"] in {"FACT", "FINDING", "DECISION"}:
            self._require_researcher(actor_type, "archive scientific or decision memory")

        reason_text = validate_text(reason, "reason") or ""
        connection.execute(
            "UPDATE memory_entries SET status = 'ARCHIVED', updated_at = ? WHERE memory_id = ?",
            (utc_now(), memory_id),
        )
        event_id = self.events.append(
            connection,
            EventType.MEMORY_UPDATED,
            actor,
            actor_type,
            entity_type="MEMORY",
            entity_id=memory_id,
            action="archive_memory",
            description=f"Archived memory {current['memory_key']}",
            payload={"memory_id": memory_id, "reason": reason_text},
        )
        connection.execute(
            """
            INSERT INTO memory_revisions(
                memory_id, previous_memory_id, previous_content, new_content,
                change_reason, source_event_id, changed_by
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                memory_id,
                memory_id,
                current["content"],
                current["content"],
                f"Archived: {reason_text}",
                event_id,
                actor,
            ),
        )
        self.search_index.remove(connection, "MEMORY", memory_id)
        return event_id

    # ------------------------------------------------------------------
    # Reads and projections
    # ------------------------------------------------------------------
    def _get(self, connection: sqlite3.Connection, memory_id: int) -> sqlite3.Row:
        row = connection.execute(
            "SELECT * FROM memory_entries WHERE memory_id = ?", (memory_id,)
        ).fetchone()
        if row is None:
            raise NotFoundError(f"Memory {memory_id} does not exist")
        return row

    def get(self, connection: sqlite3.Connection, memory_id: int) -> sqlite3.Row:
        return self._get(connection, memory_id)

    def list_active(
        self,
        connection: sqlite3.Connection,
        *,
        category: str | None = None,
    ) -> list[sqlite3.Row]:
        if category is not None:
            category = self._validate_category(category)
            return list(
                connection.execute(
                    "SELECT * FROM memory_entries WHERE status = 'ACTIVE' AND category = ? "
                    "ORDER BY memory_key",
                    (category,),
                )
            )
        return list(
            connection.execute(
                "SELECT * FROM memory_entries WHERE status = 'ACTIVE' "
                "ORDER BY category, memory_key"
            )
        )

    @staticmethod
    def _validate_category(category: str) -> str:
        text = str(category).strip()
        if text not in MEMORY_CATEGORIES:
            raise ValidationError(
                f"category must be one of: {', '.join(MEMORY_CATEGORIES)}"
            )
        return text

    def should_refresh(self, event_type: EventType | str) -> bool:
        try:
            event = coerce_enum(event_type, EventType, "event_type")
        except ValidationError:
            return False
        return event in SIGNIFICANT_EVENTS

    def after_event(self, event_type: EventType | str) -> list[Path] | None:
        """Refresh the projection after a significant committed event."""

        if not self.should_refresh(event_type):
            return None
        return self.render()

    def render(self) -> list[Path]:
        """Write all markdown memory projections atomically."""

        self.config.memory_dir.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(
            str(self.config.database_path), timeout=self.config.busy_timeout_ms / 1000.0
        ) as connection:
            connection.row_factory = sqlite3.Row
            connection.execute("PRAGMA foreign_keys = ON")
            memory = self._render_project_memory(connection)
            current = self._render_current_state(connection)
            decisions = self._render_decisions(connection)
            experiments = self._render_experiments(connection)
            questions = self._render_open_questions(connection)

        outputs = {
            "PROJECT_MEMORY.md": memory,
            "CURRENT_STATE.md": current,
            "DECISIONS.md": decisions,
            "EXPERIMENT_INDEX.md": experiments,
            "OPEN_QUESTIONS.md": questions,
        }

        written: list[Path] = []
        for name, text in outputs.items():
            path = self.config.memory_dir / name
            temporary = path.with_suffix(path.suffix + ".tmp")
            temporary.write_text(text, encoding="utf-8")
            os.replace(temporary, path)
            written.append(path)
        return written

    rebuild = render

    def _header(self, connection: sqlite3.Connection, title: str) -> list[str]:
        version = connection.execute(
            "SELECT COALESCE(MAX(version), 0) FROM schema_migrations"
        ).fetchone()[0]
        counts = {
            table: connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            for table in (
                "events",
                "decisions",
                "experiments",
                "observations",
                "artifacts",
                "memory_entries",
            )
        }
        try:
            database_label = self.config.database_path.relative_to(
                self.config.project_root
            ).as_posix()
        except ValueError:
            database_label = self.config.database_path.name

        return [
            f"# {title}",
            "",
            "> Generated from SQLite. Do not edit by hand: update the database through",
            "> the Recording Agent or its CLI, then rebuild the projection.",
            "",
            f"- Generated at: {utc_now()}",
            f"- Database: `{database_label}`",
            f"- Schema version: {version}",
            f"- Counts: {json.dumps(counts, sort_keys=True)}",
            "",
        ]

    def _render_project_memory(self, connection: sqlite3.Connection) -> str:
        lines = self._header(connection, "Project Memory")
        entries = list(
            connection.execute(
                "SELECT * FROM memory_entries WHERE status = 'ACTIVE' "
                "ORDER BY category, memory_key"
            )
        )
        by_category: dict[str, list[sqlite3.Row]] = {}
        for entry in entries:
            by_category.setdefault(entry["category"], []).append(entry)

        for category in CATEGORY_ORDER:
            lines.append(f"## {CATEGORY_TITLES[category]}")
            lines.append("")
            category_entries = by_category.get(category, [])
            if not category_entries:
                lines.append("_No active entries._")
                lines.append("")
            for entry in category_entries:
                lines.append(f"### {entry['title']}")
                lines.append("")
                lines.append(
                    f"- Memory: `{entry['memory_key']}` v{entry['version']} "
                    f"(id {entry['memory_id']})"
                )
                lines.append(f"- Knowledge type: `{entry['knowledge_type']}`")
                if entry["confidence"] is not None:
                    lines.append(f"- Confidence: {entry['confidence']}")
                if entry["source_experiment_id"] is not None:
                    lines.append(f"- Source experiment: {entry['source_experiment_id']}")
                if entry["provenance_json"]:
                    lines.append(f"- Provenance: `{entry['provenance_json']}`")
                lines.append("")
                lines.append(entry["content"])
                lines.append("")

            if category == "decision":
                lines.extend(self._decision_table(connection))
            if category == "dataset":
                lines.extend(self._dataset_table(connection))
            if category == "artifact_reference":
                lines.extend(self._artifact_table(connection))

        return "\n".join(lines).rstrip() + "\n"

    def _render_current_state(self, connection: sqlite3.Connection) -> str:
        lines = self._header(connection, "Current Project State")

        status_entries = list(
            connection.execute(
                "SELECT * FROM memory_entries WHERE status = 'ACTIVE' "
                "AND category IN ('project_status', 'next_experiment') "
                "ORDER BY category, memory_key"
            )
        )
        for entry in status_entries:
            lines.append(f"## {CATEGORY_TITLES[entry['category']]}: {entry['title']}")
            lines.append("")
            lines.append(entry["content"])
            lines.append("")

        lines.append("## Experiment Status")
        rows = list(
            connection.execute(
                "SELECT experiment_id, name, status, created_at, updated_at "
                "FROM experiments ORDER BY experiment_id DESC LIMIT 20"
            )
        )
        if rows:
            lines.append("| ID | Experiment | Status | Updated |")
            lines.append("|---:|---|---|---|")
            for row in rows:
                lines.append(
                    f"| {row['experiment_id']} | {self._escape(row['name'])} | "
                    f"{row['status']} | {row['updated_at']} |"
                )
        else:
            lines.append("_No experiment records._")
        lines.append("")

        lines.append("## Open Tasks")
        tasks = list(
            connection.execute(
                "SELECT task_id, title, status, assigned_agent, priority FROM tasks "
                "WHERE status IN ('PENDING', 'IN_PROGRESS', 'BLOCKED') "
                "ORDER BY priority DESC, task_id"
            )
        )
        if tasks:
            lines.append("| ID | Task | Status | Agent | Priority |")
            lines.append("|---:|---|---|---|---:|")
            for task in tasks:
                lines.append(
                    f"| {task['task_id']} | {self._escape(task['title'])} | "
                    f"{task['status']} | {task['assigned_agent'] or ''} | {task['priority']} |"
                )
        else:
            lines.append("_No open tasks._")
        lines.append("")

        lines.append("## Recent Events")
        events = list(
            connection.execute(
                "SELECT event_id, timestamp, event_type, actor, actor_type, "
                "entity_type, entity_id, description FROM events "
                "ORDER BY event_id DESC LIMIT 20"
            )
        )
        if events:
            for event in events:
                target = (
                    f"{event['entity_type']}:{event['entity_id']}"
                    if event["entity_type"]
                    else "-"
                )
                lines.append(
                    f"- `{event['timestamp']}` {event['event_type']} "
                    f"[{event['actor_type']}:{event['actor']}] {target} — "
                    f"{event['description']}"
                )
        else:
            lines.append("_No events._")
        lines.append("")

        return "\n".join(lines).rstrip() + "\n"

    def _decision_table(self, connection: sqlite3.Connection) -> list[str]:
        rows = list(
            connection.execute(
                "SELECT decision_id, title, category, status, decided_by, "
                "supersedes_decision_id FROM decisions ORDER BY decision_id"
            )
        )
        lines = ["### Recorded Decision Index", ""]
        if not rows:
            lines.extend(["_No decision records._", ""])
            return lines
        lines.append("| ID | Title | Category | Status | Supersedes |")
        lines.append("|---:|---|---|---|---:|")
        for row in rows:
            lines.append(
                f"| {row['decision_id']} | {self._escape(row['title'])} | "
                f"{row['category']} | {row['status']} | "
                f"{row['supersedes_decision_id'] or ''} |"
            )
        lines.append("")
        return lines

    def _dataset_table(self, connection: sqlite3.Connection) -> list[str]:
        rows = list(
            connection.execute(
                "SELECT dataset_id, name, version, path FROM datasets ORDER BY dataset_id"
            )
        )
        lines = ["### Registered Datasets", ""]
        if not rows:
            lines.extend(["_No dataset records._", ""])
            return lines
        lines.append("| ID | Name | Version | Path |")
        lines.append("|---:|---|---|---|")
        for row in rows:
            lines.append(
                f"| {row['dataset_id']} | {self._escape(row['name'])} | "
                f"{self._escape(row['version'])} | `{row['path']}` |"
            )
        lines.append("")
        return lines

    def _artifact_table(self, connection: sqlite3.Connection) -> list[str]:
        rows = list(
            connection.execute(
                "SELECT artifact_id, name, artifact_type, path, status FROM artifacts "
                "ORDER BY artifact_id DESC LIMIT 30"
            )
        )
        lines = ["### Registered Artifacts", ""]
        if not rows:
            lines.extend(["_No artifact records._", ""])
            return lines
        lines.append("| ID | Name | Type | Status | Path |")
        lines.append("|---:|---|---|---|---|")
        for row in rows:
            lines.append(
                f"| {row['artifact_id']} | {self._escape(row['name'])} | "
                f"{row['artifact_type']} | {row['status']} | `{row['path']}` |"
            )
        lines.append("")
        return lines

    def _render_decisions(self, connection: sqlite3.Connection) -> str:
        lines = self._header(connection, "Decision History")
        rows = list(
            connection.execute(
                "SELECT * FROM decisions ORDER BY decision_id"
            )
        )
        if not rows:
            lines.append("_No decision records._")
            return "\n".join(lines).rstrip() + "\n"

        for row in rows:
            lines.append(f"## {row['decision_id']}. {row['title']}")
            lines.append("")
            lines.append(f"- Category: `{row['category']}`")
            lines.append(f"- Status: `{row['status']}`")
            lines.append(f"- Decided by: {row['decided_by']}")
            lines.append(f"- Created: {row['created_at']}")
            if row["supersedes_decision_id"] is not None:
                lines.append(f"- Supersedes: decision {row['supersedes_decision_id']}")
            if row["related_experiment_id"] is not None:
                lines.append(f"- Related experiment: {row['related_experiment_id']}")
            lines.append("")
            lines.append("**Decision**")
            lines.append("")
            lines.append(row["decision"])
            lines.append("")
            lines.append("**Rationale**")
            lines.append("")
            lines.append(row["rationale"])
            lines.append("")
            if row["alternatives_considered"]:
                lines.append("**Alternatives considered**")
                lines.append("")
                lines.append(row["alternatives_considered"])
                lines.append("")
            if row["evidence"]:
                lines.append("**Evidence**")
                lines.append("")
                lines.append(row["evidence"])
                lines.append("")

        return "\n".join(lines).rstrip() + "\n"

    def _render_experiments(self, connection: sqlite3.Connection) -> str:
        lines = self._header(connection, "Experiment Index")
        rows = list(
            connection.execute(
                """
                SELECT e.*,
                    (SELECT COUNT(*) FROM observations o
                     WHERE o.experiment_id = e.experiment_id) AS observation_count,
                    (SELECT COUNT(*) FROM metrics m
                     WHERE m.experiment_id = e.experiment_id) AS metric_count,
                    (SELECT COUNT(*) FROM artifacts a
                     WHERE a.related_experiment_id = e.experiment_id) AS artifact_count
                FROM experiments e ORDER BY e.experiment_id
                """
            )
        )
        if not rows:
            lines.append("_No experiment records._")
            return "\n".join(lines).rstrip() + "\n"

        for row in rows:
            lines.append(f"## {row['experiment_id']}. {row['name']}")
            lines.append("")
            lines.append(f"- Status: `{row['status']}`")
            lines.append(f"- Created: {row['created_at']}")
            if row["approved_by"]:
                lines.append(f"- Approved by: {row['approved_by']} at {row['approved_at']}")
            if row["hypothesis_id"] is not None:
                lines.append(f"- Hypothesis: {row['hypothesis_id']}")
            if row["dataset"]:
                lines.append(f"- Dataset: {row['dataset']}")
            lines.append(
                f"- Observations: {row['observation_count']} | "
                f"Metrics: {row['metric_count']} | Artifacts: {row['artifact_count']}"
            )
            lines.append("")
            lines.append(f"**Objective**\n\n{row['objective']}")
            lines.append("")
            lines.append(f"**Methodology**\n\n{row['methodology']}")
            lines.append("")
            if row["result_summary"]:
                lines.append(f"**Result summary**\n\n{row['result_summary']}")
                lines.append("")
            if row["interpretation"]:
                lines.append(f"**Interpretation**\n\n{row['interpretation']}")
                lines.append("")
            if row["limitations"]:
                lines.append(f"**Limitations**\n\n{row['limitations']}")
                lines.append("")

        return "\n".join(lines).rstrip() + "\n"

    def _render_open_questions(self, connection: sqlite3.Connection) -> str:
        lines = self._header(connection, "Open Questions")
        rows = list(
            connection.execute(
                "SELECT * FROM memory_entries WHERE status = 'ACTIVE' "
                "AND knowledge_type = 'OPEN_QUESTION' ORDER BY memory_key"
            )
        )
        if not rows:
            lines.append("_No open questions._")
            return "\n".join(lines).rstrip() + "\n"

        for row in rows:
            lines.append(f"## {row['title']}")
            lines.append("")
            lines.append(f"- Memory: `{row['memory_key']}` v{row['version']}")
            if row["provenance_json"]:
                lines.append(f"- Provenance: `{row['provenance_json']}`")
            lines.append("")
            lines.append(row["content"])
            lines.append("")

        return "\n".join(lines).rstrip() + "\n"

    @staticmethod
    def _escape(value: Any) -> str:
        return str(value).replace("|", "\\|").replace("\n", " ")

    def detect_inconsistencies(self, connection: sqlite3.Connection) -> list[str]:
        """Return deterministic integrity observations requiring attention."""

        issues: list[str] = []

        for row in connection.execute(
            "SELECT memory_id, memory_key, knowledge_type FROM memory_entries "
            "WHERE status = 'ACTIVE' AND knowledge_type IN ('FACT', 'FINDING') "
            "AND source_event_id IS NULL AND source_experiment_id IS NULL "
            "AND (provenance_json IS NULL OR provenance_json = 'null')"
        ):
            issues.append(
                f"Memory {row['memory_id']} ({row['memory_key']}) is {row['knowledge_type']} "
                "without an event, experiment or provenance record"
            )

        for row in connection.execute(
            "SELECT experiment_id, name FROM experiments WHERE status IN ('RUNNING', 'COMPLETED', 'FAILED') "
            "AND (approved_by IS NULL OR approved_at IS NULL)"
        ):
            issues.append(
                f"Experiment {row['experiment_id']} ({row['name']}) advanced without approval"
            )

        for row in connection.execute(
            "SELECT observation_id FROM observations WHERE interpretation_status = 'ACCEPTED' "
            "AND evidence_artifact_id IS NULL"
        ):
            issues.append(
                f"Observation {row['observation_id']} is ACCEPTED without an evidence artifact"
            )

        return issues
