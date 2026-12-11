"""SQLite connection management, migrations, integrity checks and backup."""

from __future__ import annotations

import hashlib
import json
import re
import sqlite3
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

from recorder.config import Config
from recorder.errors import IntegrityError, ValidationError
from recorder.validation import utc_now

MIGRATION_FILE_PATTERN = re.compile(r"^(\d+)_([A-Za-z0-9_.-]+)\.sql$")
INTERNAL_TABLES = {"search_index", "schema_migrations"}


class Database:
    """A small, explicit SQLite wrapper.

    Connections are short-lived.  Every write operation uses
    ``BEGIN IMMEDIATE`` so concurrent writers fail fast and can be retried.
    """

    def __init__(self, config: Config):
        self.config = config

    def connect(self) -> sqlite3.Connection:
        """Open a configured connection."""

        connection = sqlite3.connect(
            str(self.config.database_path),
            timeout=self.config.busy_timeout_ms / 1000.0,
            isolation_level=None,
            check_same_thread=False,
        )
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA journal_mode = WAL")
        connection.execute("PRAGMA synchronous = FULL")
        connection.execute(f"PRAGMA busy_timeout = {int(self.config.busy_timeout_ms)}")
        return connection

    @contextmanager
    def read(self) -> Iterator[sqlite3.Connection]:
        """Open a read connection."""

        connection = self.connect()
        try:
            yield connection
        finally:
            connection.close()

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        """Run a write transaction with lock retries."""

        last_error: Exception | None = None

        for attempt in range(self.config.max_write_retries):
            connection = self.connect()
            try:
                connection.execute("BEGIN IMMEDIATE")
                yield connection
                connection.commit()
                return
            except sqlite3.OperationalError as exc:
                connection.rollback()
                last_error = exc
                if "locked" in str(exc).lower() or "busy" in str(exc).lower():
                    time.sleep(0.02 * (attempt + 1))
                    continue
                raise
            except BaseException:
                connection.rollback()
                raise
            finally:
                connection.close()

        raise last_error or RuntimeError("Could not acquire a database write lock")

    def is_initialized(self) -> bool:
        """Return whether the database file already contains the core schema."""

        if not self.config.database_path.is_file():
            return False
        with self.connect() as connection:
            row = connection.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='events'"
            ).fetchone()
        return row is not None

    def initialize(self) -> list[int]:
        """Create the database, apply migrations and return applied versions."""

        self.config.ensure_directories()
        with self.connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS schema_migrations (
                    version INTEGER PRIMARY KEY,
                    name TEXT NOT NULL,
                    checksum TEXT NOT NULL,
                    applied_at TEXT NOT NULL
                )
                """
            )
        applied = self.migrate()
        return applied

    def migration_files(self) -> list[Path]:
        """Return migration files in version order."""

        if not self.config.migrations_dir.is_dir():
            raise ValidationError(
                f"Migration directory not found: {self.config.migrations_dir}"
            )

        files: list[tuple[int, Path]] = []
        for path in self.config.migrations_dir.glob("*.sql"):
            match = MIGRATION_FILE_PATTERN.match(path.name)
            if not match:
                raise ValidationError(f"Invalid migration filename: {path.name}")
            files.append((int(match.group(1)), path))
        files.sort(key=lambda item: item[0])

        versions = [version for version, _ in files]
        if len(versions) != len(set(versions)):
            raise IntegrityError("Duplicate migration versions")

        return [path for _, path in files]

    @staticmethod
    def _checksum(path: Path) -> str:
        return hashlib.sha256(path.read_bytes()).hexdigest()

    @staticmethod
    def _sql_literal(value: str) -> str:
        return "'" + value.replace("'", "''") + "'"

    def _apply_script(
        self,
        connection: sqlite3.Connection,
        script: str,
        *,
        version: int,
        name: str,
        checksum: str,
    ) -> None:
        """Apply DDL and its migration row atomically."""

        statement = (
            "BEGIN IMMEDIATE;\n"
            + script
            + "\nINSERT INTO schema_migrations(version, name, checksum, applied_at) "
            + f"VALUES ({version}, {self._sql_literal(name)}, "
            + f"{self._sql_literal(checksum)}, {self._sql_literal(utc_now())});\n"
            + f"PRAGMA user_version = {version};\n"
            + "COMMIT;\n"
        )
        try:
            connection.executescript(statement)
        except Exception:
            try:
                connection.rollback()
            finally:
                raise

    def migrate(self) -> list[int]:
        """Apply pending migrations; return the applied versions."""

        self.config.ensure_directories()
        applied: list[int] = []

        with self.connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS schema_migrations (
                    version INTEGER PRIMARY KEY,
                    name TEXT NOT NULL,
                    checksum TEXT NOT NULL,
                    applied_at TEXT NOT NULL
                )
                """
            )
            existing = {
                int(row["version"]): row
                for row in connection.execute(
                    "SELECT version, name, checksum FROM schema_migrations"
                )
            }

            for path in self.migration_files():
                match = MIGRATION_FILE_PATTERN.match(path.name)
                assert match is not None
                version = int(match.group(1))
                checksum = self._checksum(path)

                if version in existing:
                    if existing[version]["checksum"] != checksum:
                        raise IntegrityError(
                            f"Migration {path.name} checksum changed after application"
                        )
                    continue

                self._apply_script(
                    connection,
                    path.read_text(encoding="utf-8"),
                    version=version,
                    name=path.name,
                    checksum=checksum,
                )
                applied.append(version)

        return applied

    def schema_version(self) -> int:
        """Return the latest applied schema version."""

        with self.read() as connection:
            row = connection.execute(
                "SELECT COALESCE(MAX(version), 0) AS version FROM schema_migrations"
            ).fetchone()
            return int(row["version"]) if row else 0

    def integrity_report(self) -> dict[str, Any]:
        """Run SQLite integrity and foreign-key checks."""

        with self.read() as connection:
            integrity = [
                row[0]
                for row in connection.execute("PRAGMA integrity_check").fetchall()
            ]
            quick = [
                row[0]
                for row in connection.execute("PRAGMA quick_check").fetchall()
            ]
            foreign_keys = [
                dict(row)
                for row in connection.execute("PRAGMA foreign_key_check").fetchall()
            ]

        return {
            "integrity_check": integrity,
            "quick_check": quick,
            "foreign_key_check": foreign_keys,
            "ok": integrity == ["ok"] and quick == ["ok"] and not foreign_keys,
        }

    def assert_integrity(self) -> None:
        """Raise if any integrity check fails."""

        report = self.integrity_report()
        if not report["ok"]:
            raise IntegrityError(json.dumps(report, sort_keys=True))

    def backup(self, output: str | Path | None = None) -> Path:
        """Create and verify an atomic SQLite backup."""

        self.config.backup_dir.mkdir(parents=True, exist_ok=True)
        if output is None:
            stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
            output_path = self.config.backup_dir / f"research-{stamp}.db"
        else:
            output_path = Path(output).expanduser().resolve()
            output_path.parent.mkdir(parents=True, exist_ok=True)

        source = self.connect()
        destination = sqlite3.connect(str(output_path))
        try:
            source.backup(destination)
            destination.commit()
        finally:
            destination.close()
            source.close()

        with sqlite3.connect(str(output_path)) as check:
            result = check.execute("PRAGMA integrity_check").fetchone()
            if not result or result[0] != "ok":
                raise IntegrityError(f"Backup failed integrity check: {output_path}")

        return output_path

    def table_counts(self) -> dict[str, int]:
        """Return row counts for user-facing tables."""

        tables = (
            "events",
            "decisions",
            "hypotheses",
            "experiments",
            "tasks",
            "artifacts",
            "observations",
            "memory_entries",
            "memory_revisions",
            "agent_runs",
            "metrics",
            "datasets",
            "record_links",
        )
        with self.read() as connection:
            counts: dict[str, int] = {}
            for table in tables:
                try:
                    row = connection.execute(
                        f"SELECT COUNT(*) AS n FROM {table}"
                    ).fetchone()
                    counts[table] = int(row["n"]) if row else 0
                except sqlite3.OperationalError:
                    counts[table] = 0
        return counts

    def export_json(self, output: str | Path | None = None) -> dict[str, Any]:
        """Export all user-facing tables as JSON."""

        with self.read() as connection:
            names = [
                row["name"]
                for row in connection.execute(
                    "SELECT name FROM sqlite_master WHERE type='table' "
                    "AND name NOT LIKE 'sqlite_%' ORDER BY name"
                )
                if row["name"] not in {name for name in INTERNAL_TABLES if name == "search_index"}
                and not row["name"].startswith("search_index_")
            ]

            payload: dict[str, Any] = {
                "exported_at": utc_now(),
                "schema_version": self.schema_version(),
                "tables": {},
            }
            for name in names:
                rows = connection.execute(f"SELECT * FROM {name}").fetchall()
                payload["tables"][name] = [dict(row) for row in rows]

        if output is not None:
            path = Path(output).expanduser().resolve()
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(
                json.dumps(payload, indent=2, sort_keys=True, default=str) + "\n",
                encoding="utf-8",
            )
        return payload
