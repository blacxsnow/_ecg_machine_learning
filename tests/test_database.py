from __future__ import annotations

import sqlite3

import pytest

from recorder.config import Config
from recorder.database import Database
from recorder.errors import IntegrityError


def test_database_creation_and_schema(config: Config) -> None:
    database = Database(config)
    database.initialize()

    assert config.database_path.is_file()
    assert database.schema_version() == 1
    assert database.integrity_report()["ok"]

    with database.read() as connection:
        tables = {
            row[0]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }
    for table in (
        "events",
        "decisions",
        "experiments",
        "hypotheses",
        "tasks",
        "artifacts",
        "observations",
        "memory_entries",
        "memory_revisions",
        "agent_runs",
        "metrics",
        "datasets",
        "record_links",
    ):
        assert table in tables


def test_wal_and_foreign_keys(config: Config) -> None:
    database = Database(config)
    database.initialize()

    with database.read() as connection:
        assert connection.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
        assert connection.execute("PRAGMA foreign_keys").fetchone()[0] == 1
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute(
                "INSERT INTO decisions(title, category, decision, rationale, decided_by, "
                "related_experiment_id) VALUES ('x', 'SCIENTIFIC', 'd', 'r', 'p', 999)"
            )


def test_migrations_are_idempotent(config: Config) -> None:
    database = Database(config)
    database.initialize()
    assert database.migrate() == []
    assert database.schema_version() == 1


def test_checksum_change_is_detected(config: Config, tmp_path) -> None:
    migrations = tmp_path / "migrations"
    migrations.mkdir()
    migration = migrations / "0001_initial.sql"
    migration.write_text("CREATE TABLE example(x INTEGER);", encoding="utf-8")
    config = Config.create(
        project_root=tmp_path / "project",
        migrations_dir=migrations,
    )
    database = Database(config)
    database.initialize()

    migration.write_text("CREATE TABLE example(x INTEGER, y INTEGER);", encoding="utf-8")
    with pytest.raises(IntegrityError):
        database.migrate()


def test_backup_is_verified_and_independent(recorder) -> None:
    recorder.record_event("SYSTEM_EVENT", description="before backup")
    path = recorder.backup()
    assert path.is_file()

    backup_db = Database(
        Config.create(
            project_root=recorder.config.project_root,
            database_path=path,
        )
    )
    assert backup_db.integrity_report()["ok"]
    with backup_db.read() as connection:
        count_before = connection.execute("SELECT COUNT(*) FROM events").fetchone()[0]

    recorder.record_event("SYSTEM_EVENT", description="after backup")
    with backup_db.read() as connection:
        count_after = connection.execute("SELECT COUNT(*) FROM events").fetchone()[0]
    assert count_before == count_after
