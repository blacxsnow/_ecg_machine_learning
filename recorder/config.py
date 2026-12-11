"""Recorder configuration and path resolution."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Mapping

from recorder.errors import ConfigurationError

DEFAULT_PROJECT_ROOT = Path(__file__).resolve().parent.parent


def _env_value(environ: Mapping[str, str], name: str) -> str | None:
    if name not in environ:
        return None
    value = environ[name]
    if not str(value).strip():
        raise ConfigurationError(f"{name} is set but empty")
    return str(value)


@dataclass(frozen=True)
class Config:
    """Filesystem configuration for one research project.

    Precedence for CLI/API resolution is:

    1. explicit ``project_root`` / ``database_path`` arguments,
    2. ``ECG_PROJECT_ROOT`` / ``ECG_DATABASE_PATH`` environment variables,
    3. repository defaults.
    """

    project_root: Path = DEFAULT_PROJECT_ROOT
    database_path: Path | None = None
    memory_dir: Path | None = None
    logs_dir: Path | None = None
    results_dir: Path | None = None
    backup_dir: Path | None = None
    schema_path: Path = field(
        default_factory=lambda: DEFAULT_PROJECT_ROOT / "database" / "schema.sql"
    )
    migrations_dir: Path = field(
        default_factory=lambda: DEFAULT_PROJECT_ROOT / "database" / "migrations"
    )
    busy_timeout_ms: int = 5000
    max_write_retries: int = 5
    default_actor: str = "recording_agent"
    default_actor_type: str = "RECORDING_AGENT"

    def __post_init__(self) -> None:
        root = Path(self.project_root).expanduser().resolve()
        if not root.is_dir():
            raise ConfigurationError(f"Project root is not a directory: {root}")
        object.__setattr__(self, "project_root", root)

        database_path = self.database_path or root / "database" / "research.db"
        database_candidate = Path(database_path).expanduser()
        if not database_candidate.is_absolute():
            database_candidate = root / database_candidate
        database_candidate = database_candidate.resolve()
        if database_candidate.exists() and database_candidate.is_dir():
            raise ConfigurationError(
                f"Database path is a directory, not a database file: {database_candidate}"
            )
        if database_candidate.parent.exists() and not database_candidate.parent.is_dir():
            raise ConfigurationError(
                f"Database parent is not a directory: {database_candidate.parent}"
            )

        memory_dir = self.memory_dir or root / "memory"
        logs_dir = self.logs_dir or root / "logs"
        results_dir = self.results_dir or root / "results"
        backup_dir = self.backup_dir or root / "database" / "backups"

        object.__setattr__(self, "database_path", database_candidate)
        object.__setattr__(self, "memory_dir", Path(memory_dir).expanduser().resolve())
        object.__setattr__(self, "logs_dir", Path(logs_dir).expanduser().resolve())
        object.__setattr__(self, "results_dir", Path(results_dir).expanduser().resolve())
        object.__setattr__(self, "backup_dir", Path(backup_dir).expanduser().resolve())
        object.__setattr__(self, "schema_path", Path(self.schema_path).expanduser().resolve())
        object.__setattr__(
            self, "migrations_dir", Path(self.migrations_dir).expanduser().resolve()
        )

    @classmethod
    def create(
        cls,
        project_root: str | Path | None = None,
        database_path: str | Path | None = None,
        **kwargs,
    ) -> "Config":
        """Build a config with explicit paths only (no environment lookup)."""

        root = Path(project_root) if project_root is not None else DEFAULT_PROJECT_ROOT
        return cls(project_root=root, database_path=database_path, **kwargs)

    @classmethod
    def resolve(
        cls,
        project_root: str | Path | None = None,
        database_path: str | Path | None = None,
        *,
        environ: Mapping[str, str] | None = None,
        **kwargs,
    ) -> "Config":
        """Resolve configuration with explicit > environment > default precedence."""

        env = os.environ if environ is None else environ
        env_root = _env_value(env, "ECG_PROJECT_ROOT")
        env_database = _env_value(env, "ECG_DATABASE_PATH")

        root_value: str | Path = (
            project_root if project_root is not None else (env_root or DEFAULT_PROJECT_ROOT)
        )
        database_value: str | Path | None = (
            database_path if database_path is not None else env_database
        )
        return cls(
            project_root=Path(root_value),
            database_path=Path(database_value) if database_value is not None else None,
            **kwargs,
        )

    @classmethod
    def from_env(cls, environ: Mapping[str, str] | None = None) -> "Config":
        """Build a config from environment variables."""

        return cls.resolve(environ=environ)

    def ensure_directories(self) -> None:
        """Create runtime directories, reporting clear configuration failures."""

        for path in (
            self.database_path.parent,
            self.memory_dir,
            self.logs_dir,
            self.logs_dir / "agent_runs",
            self.logs_dir / "errors",
            self.results_dir,
            self.backup_dir,
        ):
            try:
                path.mkdir(parents=True, exist_ok=True)
            except OSError as exc:
                raise ConfigurationError(f"Could not create directory {path}: {exc}") from exc

    def effective(self) -> dict[str, str]:
        """Return the effective configuration for diagnostics."""

        return {
            "project_root": str(self.project_root),
            "database_path": str(self.database_path),
            "memory_dir": str(self.memory_dir),
            "logs_dir": str(self.logs_dir),
            "results_dir": str(self.results_dir),
            "backup_dir": str(self.backup_dir),
            "schema_path": str(self.schema_path),
            "migrations_dir": str(self.migrations_dir),
        }
