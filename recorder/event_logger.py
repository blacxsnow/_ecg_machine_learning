"""Append-only research event log."""

from __future__ import annotations

import sqlite3
from typing import Any

from recorder.errors import ValidationError
from recorder.validation import (
    ActorType,
    EventStatus,
    EventType,
    coerce_enum,
    validate_entity_id,
    validate_json,
    validate_text,
)


class EventLogger:
    """Write meaningful research and implementation events."""

    def append(
        self,
        connection: sqlite3.Connection,
        event_type: EventType | str,
        actor: str,
        actor_type: ActorType | str,
        *,
        entity_type: str | None = None,
        entity_id: Any = None,
        action: str | None = None,
        description: str | None = None,
        payload: Any = None,
        session_id: str | None = None,
        run_id: str | None = None,
        parent_event_id: int | None = None,
        status: EventStatus | str = EventStatus.SUCCESS,
        timestamp: str | None = None,
    ) -> int:
        """Append one event and return its identifier."""

        event = coerce_enum(event_type, EventType, "event_type")
        actor_enum = coerce_enum(actor_type, ActorType, "actor_type")
        actor_text = validate_text(actor, "actor") or ""
        status_enum = coerce_enum(status, EventStatus, "status")

        description_text = validate_text(description, "description") or ""
        entity_type_text = validate_text(entity_type, "entity_type", required=False)
        entity_id_text = validate_entity_id(entity_id)
        action_text = validate_text(action, "action", required=False)
        payload_json = validate_json(payload, "payload")
        session_text = validate_text(session_id, "session_id", required=False)
        run_text = validate_text(run_id, "run_id", required=False)

        if parent_event_id is not None:
            exists = connection.execute(
                "SELECT 1 FROM events WHERE event_id = ?", (parent_event_id,)
            ).fetchone()
            if not exists:
                raise ValidationError(f"parent_event_id {parent_event_id} does not exist")

        if timestamp is None:
            cursor = connection.execute(
                """
                INSERT INTO events(
                    event_type, actor, actor_type, entity_type, entity_id,
                    action, description, payload_json, session_id, run_id,
                    parent_event_id, status
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    event.value,
                    actor_text,
                    actor_enum.value,
                    entity_type_text,
                    entity_id_text,
                    action_text,
                    description_text,
                    payload_json,
                    session_text,
                    run_text,
                    parent_event_id,
                    status_enum.value,
                ),
            )
        else:
            cursor = connection.execute(
                """
                INSERT INTO events(
                    timestamp, event_type, actor, actor_type, entity_type,
                    entity_id, action, description, payload_json, session_id,
                    run_id, parent_event_id, status
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    timestamp,
                    event.value,
                    actor_text,
                    actor_enum.value,
                    entity_type_text,
                    entity_id_text,
                    action_text,
                    description_text,
                    payload_json,
                    session_text,
                    run_text,
                    parent_event_id,
                    status_enum.value,
                ),
            )

        return int(cursor.lastrowid)

    def get(self, connection: sqlite3.Connection, event_id: int) -> sqlite3.Row | None:
        """Fetch one event."""

        return connection.execute(
            "SELECT * FROM events WHERE event_id = ?", (event_id,)
        ).fetchone()

    def list(
        self,
        connection: sqlite3.Connection,
        *,
        entity_type: str | None = None,
        entity_id: Any = None,
        event_type: EventType | str | None = None,
        limit: int = 100,
    ) -> list[sqlite3.Row]:
        """Return recent events, optionally filtered."""

        clauses: list[str] = []
        params: list[Any] = []

        if entity_type is not None:
            clauses.append("entity_type = ?")
            params.append(entity_type)
        if entity_id is not None:
            clauses.append("entity_id = ?")
            params.append(str(entity_id))
        if event_type is not None:
            clauses.append("event_type = ?")
            params.append(coerce_enum(event_type, EventType, "event_type").value)

        where = " WHERE " + " AND ".join(clauses) if clauses else ""
        params.append(int(limit))
        return list(
            connection.execute(
                "SELECT * FROM events" + where + " ORDER BY event_id DESC LIMIT ?",
                params,
            )
        )
