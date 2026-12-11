from __future__ import annotations

from recorder.bootstrap import bootstrap


def test_bootstrap_is_idempotent(recorder) -> None:
    first = bootstrap(recorder, seed_id="test-seed")
    assert first["status"] == "seeded"
    second = bootstrap(recorder, seed_id="test-seed")
    assert second["status"] == "already_seeded"

    with recorder.db.read() as connection:
        observations = connection.execute("SELECT COUNT(*) FROM observations").fetchone()[0]
        active_memory = connection.execute(
            "SELECT COUNT(*) FROM memory_entries WHERE status = 'ACTIVE'"
        ).fetchone()[0]
        completed = connection.execute(
            "SELECT COUNT(*) FROM events WHERE action = 'bootstrap_seed_complete'"
        ).fetchone()[0]

    assert observations == 6
    assert active_memory >= 15
    assert completed == 1


def test_bootstrap_does_not_create_findings(recorder) -> None:
    bootstrap(recorder, seed_id="test-seed-no-findings")
    with recorder.db.read() as connection:
        findings = connection.execute(
            "SELECT COUNT(*) FROM memory_entries WHERE knowledge_type = 'FINDING'"
        ).fetchone()[0]
    assert findings == 0
