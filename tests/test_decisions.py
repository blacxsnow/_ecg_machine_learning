from __future__ import annotations

import sqlite3

import pytest

from recorder.errors import AuthorityError


def test_researcher_decision(recorder) -> None:
    result = recorder.record_decision(
        title="Use covariance PCA for the primary reconstruction",
        category="SCIENTIFIC",
        decision="Use covariance PCA",
        rationale="Preserves lead-scale variance",
        decided_by="researcher",
        actor="researcher",
        actor_type="RESEARCHER",
    )
    decision = recorder.get_decision(result["decision_id"])
    assert decision["status"] == "ACTIVE"
    assert decision["decided_by"] == "researcher"


def test_coder_cannot_make_scientific_decision(coder) -> None:
    with pytest.raises(AuthorityError):
        coder.record_decision(
            title="Coder decision",
            category="STATISTICAL",
            decision="Change the test",
            rationale="Convenience",
            actor="coder_agent",
            actor_type="CODER_AGENT",
        )


def test_coder_can_make_architecture_decision(coder) -> None:
    result = coder.record_decision(
        title="Use Polars for metadata",
        category="ARCHITECTURE",
        decision="Use Polars",
        rationale="Consistent with existing analysis code",
        decided_by="coder_agent",
        actor="coder_agent",
        actor_type="CODER_AGENT",
    )
    assert result["decision_id"] == 1


def test_decision_supersession_preserves_original(recorder) -> None:
    first = recorder.record_decision(
        title="Use 100 Hz primary",
        category="EXPERIMENTAL",
        decision="Use 100 Hz",
        rationale="Initial plan",
        actor="researcher",
        actor_type="RESEARCHER",
    )
    second = recorder.record_decision(
        title="Use 500 Hz primary",
        category="EXPERIMENTAL",
        decision="Use 500 Hz",
        rationale="Retain high-frequency content",
        supersedes_decision_id=first["decision_id"],
        actor="researcher",
        actor_type="RESEARCHER",
    )

    history = recorder.get_decision_history(second["decision_id"])
    assert len(history["chain"]) == 2
    assert history["chain"][0]["decision_id"] == first["decision_id"]
    assert history["chain"][0]["status"] == "SUPERSEDED"
    assert history["chain"][1]["decision_id"] == second["decision_id"]
    assert history["chain"][1]["status"] == "ACTIVE"

    original = recorder.get_decision(first["decision_id"])
    assert original["rationale"] == "Initial plan"


def test_decision_content_is_immutable(recorder) -> None:
    result = recorder.record_decision(
        title="Immutable",
        category="SOFTWARE",
        decision="Keep it",
        rationale="Audit",
        actor="researcher",
        actor_type="RESEARCHER",
    )
    with recorder.db.read() as connection:
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute(
                "UPDATE decisions SET decision = 'changed' WHERE decision_id = ?",
                (result["decision_id"],),
            )
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute(
                "DELETE FROM decisions WHERE decision_id = ?",
                (result["decision_id"],),
            )


def test_proposed_supersession_does_not_retire_active_decision(recorder) -> None:
    first = recorder.record_decision(
        title="Active",
        category="SCIENTIFIC",
        decision="A",
        rationale="R",
        actor="researcher",
        actor_type="RESEARCHER",
    )
    recorder.record_decision(
        title="Proposal",
        category="SCIENTIFIC",
        decision="B",
        rationale="R2",
        status="PROPOSED",
        supersedes_decision_id=first["decision_id"],
        actor="researcher",
        actor_type="RESEARCHER",
    )
    assert recorder.get_decision(first["decision_id"])["status"] == "ACTIVE"
