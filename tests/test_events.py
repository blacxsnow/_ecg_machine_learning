from __future__ import annotations

import sqlite3

import pytest

from recorder.database import Database
from recorder.errors import ValidationError


def test_event_insert_and_read(coder) -> None:
    event_id = coder.record_event(
        "CODE_MODIFIED",
        description="Changed PCA module",
        actor="coder_agent",
        actor_type="CODER_AGENT",
        entity_type="ARTIFACT",
        entity_id=1,
        payload={"files": ["ecg_ml/pca.py"]},
    )
    with coder.db.read() as connection:
        event = coder.events.get(connection, event_id)
    assert event["event_type"] == "CODE_MODIFIED"
    assert event["actor_type"] == "CODER_AGENT"
    assert event["entity_id"] == "1"


def test_events_are_immutable(recorder) -> None:
    event_id = recorder.record_event("SYSTEM_EVENT", description="immutable")
    with recorder.db.read() as connection:
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute(
                "UPDATE events SET description = 'changed' WHERE event_id = ?",
                (event_id,),
            )
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute("DELETE FROM events WHERE event_id = ?", (event_id,))


def test_event_persists_across_restart(recorder) -> None:
    recorder.record_event("SYSTEM_EVENT", description="restart test")
    reopened = Database(recorder.config)
    with reopened.read() as connection:
        row = connection.execute(
            "SELECT description FROM events ORDER BY event_id DESC LIMIT 1"
        ).fetchone()
    assert row["description"] == "restart test"


def test_invalid_event_type_and_payload_rejected(recorder) -> None:
    with pytest.raises(ValidationError):
        recorder.record_event("NOT_AN_EVENT", description="bad")
    with pytest.raises(ValidationError):
        recorder.record_event(
            "SYSTEM_EVENT",
            description="bad payload",
            payload={"value": float("nan")},
        )
    with pytest.raises(ValidationError):
        recorder.record_event("SYSTEM_EVENT", description="   ")


def test_parent_event_must_exist(recorder) -> None:
    with pytest.raises(ValidationError):
        recorder.record_event(
            "SYSTEM_EVENT",
            description="orphan",
            parent_event_id=99999,
        )
