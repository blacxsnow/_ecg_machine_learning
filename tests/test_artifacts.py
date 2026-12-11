from __future__ import annotations

from pathlib import Path

import pytest

from recorder.errors import ValidationError


def test_artifact_registration_is_hashed_and_idempotent(recorder, sample_file: Path) -> None:
    first = recorder.register_artifact(
        sample_file,
        name="sample table",
        artifact_type="CSV",
    )
    second = recorder.register_artifact(
        sample_file,
        name="sample table",
        artifact_type="CSV",
    )
    assert first["created"] is True
    assert second["created"] is False
    assert first["artifact_id"] == second["artifact_id"]
    assert len(first["sha256"]) == 64
    assert first["path"].endswith("sample.csv")


def test_changed_artifact_creates_new_version(recorder, sample_file: Path) -> None:
    first = recorder.register_artifact(sample_file, name="sample", artifact_type="CSV")
    sample_file.write_text("a,b\n2,3\n", encoding="utf-8")
    issues = recorder.verify_artifacts()
    assert issues and issues[0]["reason"] == "changed"

    second = recorder.register_artifact(sample_file, name="sample", artifact_type="CSV")
    assert second["artifact_id"] != first["artifact_id"]
    assert second["supersedes_artifact_id"] == first["artifact_id"]

    with recorder.db.read() as connection:
        old = connection.execute(
            "SELECT status FROM artifacts WHERE artifact_id = ?",
            (first["artifact_id"],),
        ).fetchone()
    assert old["status"] == "SUPERSEDED"


def test_reverting_content_reactivates_prior_snapshot(recorder, sample_file: Path) -> None:
    first = recorder.register_artifact(sample_file, name="sample", artifact_type="CSV")
    sample_file.write_text("a,b\n2,3\n", encoding="utf-8")
    second = recorder.register_artifact(sample_file, name="sample", artifact_type="CSV")
    sample_file.write_text("a,b\n1,2\n", encoding="utf-8")
    reverted = recorder.register_artifact(sample_file, name="sample", artifact_type="CSV")

    assert reverted["artifact_id"] == first["artifact_id"]
    assert reverted["changed"] is True
    with recorder.db.read() as connection:
        current = connection.execute(
            "SELECT status FROM artifacts WHERE artifact_id = ?",
            (second["artifact_id"],),
        ).fetchone()["status"]
    assert current == "SUPERSEDED"


def test_missing_artifact_is_detected(recorder, sample_file: Path) -> None:
    registered = recorder.register_artifact(sample_file, name="sample", artifact_type="CSV")
    sample_file.unlink()
    issues = recorder.verify_artifacts()
    assert issues[0]["artifact_id"] == registered["artifact_id"]
    assert issues[0]["reason"] == "missing"
    with recorder.db.read() as connection:
        status = connection.execute(
            "SELECT status FROM artifacts WHERE artifact_id = ?",
            (registered["artifact_id"],),
        ).fetchone()["status"]
    assert status == "MISSING"


def test_nonexistent_artifact_is_rejected(recorder) -> None:
    with pytest.raises(ValidationError):
        recorder.register_artifact(
            recorder.config.project_root / "does-not-exist.py",
            name="missing",
        )
