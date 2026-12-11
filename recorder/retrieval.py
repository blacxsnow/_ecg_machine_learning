"""SQLite FTS5 search and relevance-based context retrieval."""

from __future__ import annotations

import json
import re
import sqlite3
from typing import Any, Iterable

from recorder.database import Database
from recorder.errors import NotFoundError, ValidationError

TOKEN_PATTERN = re.compile(r"[A-Za-z0-9_]+")


class SearchIndex:
    """Maintain the unified FTS5 search projection."""

    def index(
        self,
        connection: sqlite3.Connection,
        entity_type: str,
        entity_id: int | str,
        title: str,
        body: str,
    ) -> None:
        entity_id_text = str(entity_id)
        connection.execute(
            "DELETE FROM search_index WHERE entity_type = ? AND entity_id = ?",
            (entity_type, entity_id_text),
        )
        connection.execute(
            "INSERT INTO search_index(entity_type, entity_id, title, body) VALUES (?, ?, ?, ?)",
            (entity_type, entity_id_text, title or "", body or ""),
        )

    def remove(
        self,
        connection: sqlite3.Connection,
        entity_type: str,
        entity_id: int | str,
    ) -> None:
        connection.execute(
            "DELETE FROM search_index WHERE entity_type = ? AND entity_id = ?",
            (entity_type, str(entity_id)),
        )

    def rebuild(self, connection: sqlite3.Connection) -> int:
        """Rebuild the FTS index from authoritative tables."""

        connection.execute("DELETE FROM search_index")
        count = 0

        def add(entity_type: str, entity_id: Any, title: str, body: str) -> None:
            nonlocal count
            connection.execute(
                "INSERT INTO search_index(entity_type, entity_id, title, body) "
                "VALUES (?, ?, ?, ?)",
                (entity_type, str(entity_id), title or "", body or ""),
            )
            count += 1

        for row in connection.execute(
            "SELECT memory_id, title, content, category, knowledge_type "
            "FROM memory_entries WHERE status = 'ACTIVE'"
        ):
            add(
                "MEMORY",
                row["memory_id"],
                row["title"],
                f"{row['category']} {row['knowledge_type']} {row['content']}",
            )

        for row in connection.execute(
            "SELECT decision_id, title, decision, rationale, category, status FROM decisions"
        ):
            add(
                "DECISION",
                row["decision_id"],
                row["title"],
                f"{row['category']} {row['status']} {row['decision']} {row['rationale']}",
            )

        for row in connection.execute(
            "SELECT experiment_id, name, objective, methodology, result_summary, "
            "interpretation, status FROM experiments"
        ):
            add(
                "EXPERIMENT",
                row["experiment_id"],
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

        for row in connection.execute(
            "SELECT observation_id, description, measurement_json, interpretation_status "
            "FROM observations"
        ):
            add(
                "OBSERVATION",
                row["observation_id"],
                f"Observation {row['observation_id']}",
                f"{row['description']} {row['measurement_json'] or ''} "
                f"{row['interpretation_status']}",
            )

        for row in connection.execute(
            "SELECT artifact_id, name, path, description, artifact_type FROM artifacts"
        ):
            add(
                "ARTIFACT",
                row["artifact_id"],
                row["name"],
                f"{row['artifact_type']} {row['path']} {row['description'] or ''}",
            )

        for row in connection.execute(
            "SELECT task_id, title, description, status FROM tasks"
        ):
            add("TASK", row["task_id"], row["title"], f"{row['status']} {row['description']}")

        for row in connection.execute(
            "SELECT hypothesis_id, statement, rationale, status FROM hypotheses"
        ):
            add(
                "HYPOTHESIS",
                row["hypothesis_id"],
                row["statement"],
                f"{row['status']} {row['rationale'] or ''}",
            )

        for row in connection.execute(
            "SELECT dataset_id, name, version, path FROM datasets"
        ):
            add(
                "DATASET",
                row["dataset_id"],
                row["name"],
                f"{row['version']} {row['path']}",
            )

        return count


class Retriever:
    """Retrieve relevant historical context without dumping the whole DB."""

    def __init__(self, database: Database):
        self.database = database
        self.index = SearchIndex()

    @staticmethod
    def _fts_query(query: str) -> str:
        tokens = TOKEN_PATTERN.findall(query)
        if not tokens:
            return ""
        return " OR ".join(f'"{token}"' for token in tokens)

    def search(
        self,
        query: str,
        *,
        limit: int = 20,
        entity_types: Iterable[str] | None = None,
    ) -> list[dict[str, Any]]:
        """Search memory, decisions, experiments, observations and artifacts."""

        text = (query or "").strip()
        if not text:
            raise ValidationError("query must not be empty")

        fts_query = self._fts_query(text)
        type_filter = [item.upper() for item in entity_types] if entity_types else None

        with self.database.read() as connection:
            if fts_query:
                clauses = ["search_index MATCH ?"]
                params: list[Any] = [fts_query]
                if type_filter:
                    placeholders = ",".join("?" for _ in type_filter)
                    clauses.append(f"entity_type IN ({placeholders})")
                    params.extend(type_filter)
                params.append(int(limit))
                try:
                    rows = connection.execute(
                        "SELECT entity_type, entity_id, title, "
                        "snippet(search_index, 3, '[', ']', '...', 18) AS snippet, "
                        "bm25(search_index) AS score "
                        "FROM search_index WHERE " + " AND ".join(clauses) +
                        " ORDER BY score LIMIT ?",
                        params,
                    ).fetchall()
                    return [dict(row) for row in rows]
                except sqlite3.OperationalError:
                    pass

            # Deterministic fallback for simple substrings or unavailable FTS.
            like = f"%{text}%"
            clauses = ["(title LIKE ? OR body LIKE ?)"]
            params = [like, like]
            if type_filter:
                placeholders = ",".join("?" for _ in type_filter)
                clauses.append(f"entity_type IN ({placeholders})")
                params.extend(type_filter)
            params.append(int(limit))
            rows = connection.execute(
                "SELECT entity_type, entity_id, title, "
                "substr(body, 1, 300) AS snippet, 0.0 AS score "
                "FROM search_index WHERE " + " AND ".join(clauses) +
                " ORDER BY entity_type, entity_id LIMIT ?",
                params,
            ).fetchall()
            return [dict(row) for row in rows]

    def get_project_state(self) -> dict[str, Any]:
        """Return the current project state used before new work."""

        with self.database.read() as connection:
            active_memory = [
                dict(row)
                for row in connection.execute(
                    "SELECT memory_id, memory_key, category, title, content, "
                    "knowledge_type, confidence, updated_at "
                    "FROM memory_entries WHERE status = 'ACTIVE' "
                    "ORDER BY category, memory_key"
                )
            ]
            decisions = [
                dict(row)
                for row in connection.execute(
                    "SELECT decision_id, title, category, decision, status, decided_by "
                    "FROM decisions WHERE status IN ('ACTIVE', 'PROPOSED') "
                    "ORDER BY decision_id"
                )
            ]
            experiments = [
                dict(row)
                for row in connection.execute(
                    "SELECT experiment_id, name, status, created_at, updated_at "
                    "FROM experiments ORDER BY experiment_id DESC LIMIT 20"
                )
            ]
            open_tasks = [
                dict(row)
                for row in connection.execute(
                    "SELECT task_id, title, status, assigned_agent, priority "
                    "FROM tasks WHERE status IN ('PENDING', 'IN_PROGRESS', 'BLOCKED') "
                    "ORDER BY priority DESC, task_id"
                )
            ]
            recent_events = [
                dict(row)
                for row in connection.execute(
                    "SELECT event_id, timestamp, event_type, actor, actor_type, "
                    "entity_type, entity_id, description, status "
                    "FROM events ORDER BY event_id DESC LIMIT 20"
                )
            ]
            counts = {
                row["table_name"]: int(row["count"])
                for row in connection.execute(
                    "SELECT 'events' AS table_name, COUNT(*) AS count FROM events "
                    "UNION ALL SELECT 'decisions', COUNT(*) FROM decisions "
                    "UNION ALL SELECT 'experiments', COUNT(*) FROM experiments "
                    "UNION ALL SELECT 'observations', COUNT(*) FROM observations "
                    "UNION ALL SELECT 'artifacts', COUNT(*) FROM artifacts "
                    "UNION ALL SELECT 'memory_entries', COUNT(*) FROM memory_entries"
                )
            }

        groups: dict[str, list[dict[str, Any]]] = {}
        for entry in active_memory:
            groups.setdefault(entry["category"], []).append(entry)

        return {
            "objective": groups.get("objective", []),
            "current_status": groups.get("project_status", []),
            "next_experiments": groups.get("next_experiment", []),
            "open_questions": groups.get("open_question", []),
            "limitations": groups.get("limitation", []),
            "decisions": decisions,
            "experiments": experiments,
            "open_tasks": open_tasks,
            "recent_events": recent_events,
            "counts": counts,
        }

    def get_experiment_history(self, experiment_id: int) -> dict[str, Any]:
        """Return an experiment, observations, metrics, artifacts and events."""

        with self.database.read() as connection:
            experiment = connection.execute(
                "SELECT * FROM experiments WHERE experiment_id = ?", (experiment_id,)
            ).fetchone()
            if experiment is None:
                raise NotFoundError(f"Experiment {experiment_id} does not exist")

            observations = [
                dict(row)
                for row in connection.execute(
                    "SELECT * FROM observations WHERE experiment_id = ? ORDER BY observation_id",
                    (experiment_id,),
                )
            ]
            metrics = [
                dict(row)
                for row in connection.execute(
                    "SELECT * FROM metrics WHERE experiment_id = ? ORDER BY metric_id",
                    (experiment_id,),
                )
            ]
            artifacts = [
                dict(row)
                for row in connection.execute(
                    "SELECT * FROM artifacts WHERE related_experiment_id = ? "
                    "ORDER BY artifact_id",
                    (experiment_id,),
                )
            ]
            events = [
                dict(row)
                for row in connection.execute(
                    "SELECT * FROM events WHERE entity_type = 'EXPERIMENT' AND entity_id = ? "
                    "ORDER BY event_id",
                    (str(experiment_id),),
                )
            ]
            hypotheses = []
            if experiment["hypothesis_id"] is not None:
                hypothesis = connection.execute(
                    "SELECT * FROM hypotheses WHERE hypothesis_id = ?",
                    (experiment["hypothesis_id"],),
                ).fetchone()
                if hypothesis is not None:
                    hypotheses.append(dict(hypothesis))

        return {
            "experiment": dict(experiment),
            "observations": observations,
            "metrics": metrics,
            "artifacts": artifacts,
            "events": events,
            "hypotheses": hypotheses,
        }

    def _decision_chain(
        self, connection: sqlite3.Connection, decision_id: int
    ) -> list[sqlite3.Row]:
        chain: list[sqlite3.Row] = []
        seen: set[int] = set()
        current: int | None = decision_id

        # Walk backwards to the first decision.
        backwards: list[sqlite3.Row] = []
        while current is not None and current not in seen:
            seen.add(current)
            row = connection.execute(
                "SELECT * FROM decisions WHERE decision_id = ?", (current,)
            ).fetchone()
            if row is None:
                break
            backwards.append(row)
            current = row["supersedes_decision_id"]

        for row in reversed(backwards):
            chain.append(row)

        # Walk forwards through direct and indirect supersessions.
        current_ids = [decision_id]
        while current_ids:
            placeholders = ",".join("?" for _ in current_ids)
            rows = connection.execute(
                f"SELECT * FROM decisions WHERE supersedes_decision_id IN ({placeholders}) "
                "ORDER BY decision_id",
                current_ids,
            ).fetchall()
            current_ids = []
            for row in rows:
                if int(row["decision_id"]) not in seen:
                    seen.add(int(row["decision_id"]))
                    chain.append(row)
                    current_ids.append(int(row["decision_id"]))

        return chain

    def get_decision_history(self, decision_id: int) -> dict[str, Any]:
        """Return a decision and its full supersession chain."""

        with self.database.read() as connection:
            chain = self._decision_chain(connection, decision_id)
            if not chain:
                raise NotFoundError(f"Decision {decision_id} does not exist")

            events = [
                dict(row)
                for row in connection.execute(
                    "SELECT * FROM events WHERE entity_type = 'DECISION' AND entity_id = ? "
                    "ORDER BY event_id",
                    (str(decision_id),),
                )
            ]

        return {
            "decision": dict(chain[0]),
            "chain": [dict(row) for row in chain],
            "events": events,
        }

    def get_memory_history(self, memory_id: int) -> dict[str, Any]:
        """Return a memory version and its revision history."""

        with self.database.read() as connection:
            entry = connection.execute(
                "SELECT * FROM memory_entries WHERE memory_id = ?", (memory_id,)
            ).fetchone()
            if entry is None:
                raise NotFoundError(f"Memory {memory_id} does not exist")

            revisions = [
                dict(row)
                for row in connection.execute(
                    "SELECT * FROM memory_revisions WHERE memory_id = ? OR previous_memory_id = ? "
                    "ORDER BY revision_id",
                    (memory_id, memory_id),
                )
            ]

        return {"memory": dict(entry), "revisions": revisions}

    def history(self, entity_type: str, entity_id: int | str) -> dict[str, Any]:
        """Return history for a supported entity type."""

        entity = entity_type.upper()
        identifier = int(entity_id) if str(entity_id).isdigit() else entity_id

        if entity == "DECISION":
            return self.get_decision_history(int(identifier))
        if entity == "EXPERIMENT":
            return self.get_experiment_history(int(identifier))
        if entity == "MEMORY":
            return self.get_memory_history(int(identifier))

        with self.database.read() as connection:
            events = [
                dict(row)
                for row in connection.execute(
                    "SELECT * FROM events WHERE entity_type = ? AND entity_id = ? "
                    "ORDER BY event_id",
                    (entity, str(entity_id)),
                )
            ]
        return {"entity_type": entity, "entity_id": str(entity_id), "events": events}

    def get_context(
        self,
        *,
        task: str | None = None,
        experiment_id: int | None = None,
        decision_id: int | None = None,
        limit: int = 20,
    ) -> dict[str, Any]:
        """Assemble a compact, provenance-bearing context bundle."""

        state = self.get_project_state()
        context: dict[str, Any] = {
            "task": task,
            "project_state": state,
            "search_results": [],
            "experiment_history": None,
            "decision_history": None,
        }

        if task:
            context["search_results"] = self.search(task, limit=limit)

        if experiment_id is not None:
            context["experiment_history"] = self.get_experiment_history(experiment_id)

        if decision_id is not None:
            context["decision_history"] = self.get_decision_history(decision_id)

        return context

    @staticmethod
    def context_as_markdown(context: dict[str, Any]) -> str:
        """Render a context bundle as compact markdown."""

        lines: list[str] = ["# Recording Agent Context", ""]
        if context.get("task"):
            lines.extend([f"Task: {context['task']}", ""])

        state = context.get("project_state", {})
        for section in (
            "objective",
            "current_status",
            "next_experiments",
            "open_questions",
            "limitations",
        ):
            items = state.get(section, [])
            if not items:
                continue
            lines.append(f"## {section.replace('_', ' ').title()}")
            for item in items:
                lines.append(
                    f"- [{item.get('memory_id', '?')}] {item.get('title', '')}: "
                    f"{item.get('content', '')}"
                )
            lines.append("")

        decisions = state.get("decisions", [])
        if decisions:
            lines.append("## Active Decisions")
            for item in decisions:
                lines.append(
                    f"- [{item['decision_id']}] {item['title']} "
                    f"({item['category']}, {item['status']})"
                )
            lines.append("")

        results = context.get("search_results", [])
        if results:
            lines.append("## Search Results")
            for item in results:
                lines.append(
                    f"- {item['entity_type']} {item['entity_id']}: "
                    f"{item['title']} — {item.get('snippet', '')}"
                )
            lines.append("")

        experiment = context.get("experiment_history")
        if experiment:
            row = experiment["experiment"]
            lines.append("## Experiment")
            lines.append(f"- [{row['experiment_id']}] {row['name']} ({row['status']})")
            lines.append(f"- Objective: {row['objective']}")
            if row.get("result_summary"):
                lines.append(f"- Result summary: {row['result_summary']}")
            lines.append("")

        decision = context.get("decision_history")
        if decision:
            lines.append("## Decision Chain")
            for row in decision["chain"]:
                lines.append(
                    f"- [{row['decision_id']}] {row['title']} ({row['status']})"
                )
            lines.append("")

        return "\n".join(lines).rstrip() + "\n"

    @staticmethod
    def json_dumps(value: Any) -> str:
        return json.dumps(value, indent=2, sort_keys=True, default=str)
