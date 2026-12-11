from __future__ import annotations

import pytest

from recorder.errors import AuthorityError, ConflictError


def _create(recorder, **overrides):
    arguments = dict(
        memory_key="objective.primary",
        category="objective",
        title="Primary objective",
        content="Develop ECG analysis proficiency.",
        knowledge_type="DEFINITION",
        actor="researcher",
        actor_type="RESEARCHER",
    )
    arguments.update(overrides)
    return recorder.create_memory(**arguments)


def test_memory_creation_and_active_key_uniqueness(recorder) -> None:
    created = _create(recorder)
    assert created["version"] == 1
    with pytest.raises(ConflictError):
        _create(recorder)


def test_memory_update_creates_revision_and_preserves_previous(recorder) -> None:
    created = _create(recorder)
    updated = recorder.update_memory(
        created["memory_id"],
        content="Develop mathematical and computational ECG proficiency.",
        change_reason="Clarified scope",
        actor="researcher",
        actor_type="RESEARCHER",
    )
    assert updated["version"] == 2
    assert updated["previous_memory_id"] == created["memory_id"]

    history = recorder.get_history("MEMORY", updated["memory_id"])
    assert len(history["revisions"]) == 1
    assert history["revisions"][0]["previous_content"] == "Develop ECG analysis proficiency."
    assert history["revisions"][0]["new_content"].startswith("Develop mathematical")

    with recorder.db.read() as connection:
        old = connection.execute(
            "SELECT status FROM memory_entries WHERE memory_id = ?",
            (created["memory_id"],),
        ).fetchone()
        active = connection.execute(
            "SELECT COUNT(*) FROM memory_entries WHERE memory_key = ? AND status = 'ACTIVE'",
            ("objective.primary",),
        ).fetchone()
    assert old["status"] == "SUPERSEDED"
    assert active[0] == 1


def test_coder_cannot_change_objective(recorder, coder) -> None:
    created = _create(recorder)
    with pytest.raises(AuthorityError):
        coder.update_memory(
            created["memory_id"],
            content="A coder-authored objective.",
            change_reason="Unauthorized change",
            actor="coder_agent",
            actor_type="CODER_AGENT",
        )


def test_coder_cannot_activate_finding(coder) -> None:
    with pytest.raises(AuthorityError):
        _create(
            coder,
            memory_key="finding.test",
            category="finding",
            title="Finding",
            content="A result is true.",
            knowledge_type="FINDING",
            actor="coder_agent",
            actor_type="CODER_AGENT",
        )


def test_researcher_can_promote_observation_to_finding(recorder, coder) -> None:
    created = _create(
        coder,
        memory_key="observation.single",
        category="scientific_understanding",
        title="Single observation",
        content="One record had low reconstruction error.",
        knowledge_type="OBSERVATION",
        confidence=0.5,
        actor="coder_agent",
        actor_type="CODER_AGENT",
    )
    promoted = recorder.promote_memory(
        created["memory_id"],
        knowledge_type="FINDING",
        rationale="Replicated across the approved cohort",
        confidence=0.9,
        actor="researcher",
        actor_type="RESEARCHER",
    )
    with recorder.db.read() as connection:
        row = connection.execute(
            "SELECT knowledge_type, confidence FROM memory_entries WHERE memory_id = ?",
            (promoted["memory_id"],),
        ).fetchone()
    assert row["knowledge_type"] == "FINDING"
    assert row["confidence"] == 0.9


def test_memory_rebuild_from_database(recorder) -> None:
    _create(recorder)
    for path in (recorder.config.memory_dir).glob("*.md"):
        path.unlink()

    paths = recorder.rebuild_memory()
    names = {path.name for path in paths}
    assert "PROJECT_MEMORY.md" in names
    assert "OBJECTIVE" in (recorder.config.memory_dir / "PROJECT_MEMORY.md").read_text().upper()
    content = (recorder.config.memory_dir / "PROJECT_MEMORY.md").read_text()
    assert "Develop ECG analysis proficiency." in content


def test_archive_preserves_memory(recorder) -> None:
    created = _create(recorder)
    recorder.archive_memory(
        created["memory_id"],
        reason="Superseded by a new objective",
        actor="researcher",
        actor_type="RESEARCHER",
    )
    with recorder.db.read() as connection:
        row = connection.execute(
            "SELECT status FROM memory_entries WHERE memory_id = ?",
            (created["memory_id"],),
        ).fetchone()
    assert row["status"] == "ARCHIVED"
