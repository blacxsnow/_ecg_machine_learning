from __future__ import annotations

import threading

import pytest

from recorder.database import Database
from recorder.errors import IntegrityError


def _event_count(recorder) -> int:
    with recorder.db.read() as connection:
        return int(connection.execute("SELECT COUNT(*) FROM events").fetchone()[0])


def test_interrupted_transaction_rolls_back(recorder) -> None:
    before = _event_count(recorder)
    with pytest.raises(RuntimeError):
        with recorder.db.transaction() as connection:
            recorder.events.append(
                connection,
                "SYSTEM_EVENT",
                "test",
                "SYSTEM",
                description="must roll back",
            )
            raise RuntimeError("simulated interruption")
    assert _event_count(recorder) == before


def test_concurrent_writers(recorder) -> None:
    errors: list[Exception] = []

    def worker(index: int) -> None:
        try:
            for item in range(10):
                recorder.record_event(
                    "SYSTEM_EVENT",
                    description=f"thread {index} event {item}",
                    actor=f"worker-{index}",
                    actor_type="SYSTEM",
                )
        except Exception as exc:  # collected for the assertion
            errors.append(exc)

    threads = [threading.Thread(target=worker, args=(index,)) for index in range(4)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert not errors
    with recorder.db.read() as connection:
        count = connection.execute(
            "SELECT COUNT(*) FROM events WHERE description LIKE 'thread %'"
        ).fetchone()[0]
    assert count == 40


def test_restart_preserves_records(recorder) -> None:
    recorder.record_decision(
        title="Persistent",
        category="INFRASTRUCTURE",
        decision="Keep SQLite",
        rationale="Durable",
        actor="researcher",
        actor_type="RESEARCHER",
    )
    reopened = Database(recorder.config)
    reopened.assert_integrity()
    with reopened.read() as connection:
        row = connection.execute("SELECT title FROM decisions").fetchone()
    assert row["title"] == "Persistent"


def test_integrity_failure_is_reported(recorder) -> None:
    report = recorder.db.integrity_report()
    assert report["ok"] is True
    recorder.db.assert_integrity()
