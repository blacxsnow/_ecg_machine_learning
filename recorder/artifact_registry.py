"""Artifact registration, hashing and integrity verification."""

from __future__ import annotations

import hashlib
import sqlite3
from pathlib import Path
from typing import Any

from recorder.config import Config
from recorder.errors import NotFoundError, ValidationError
from recorder.event_logger import EventLogger
from recorder.validation import (
    ArtifactStatus,
    ArtifactType,
    ActorType,
    EventType,
    coerce_enum,
    validate_confidence,
    validate_json,
    validate_text,
)


def sha256_file(path: str | Path, chunk_size: int = 1024 * 1024) -> str:
    """Return a file's SHA-256 digest."""

    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(chunk_size), b""):
            digest.update(chunk)
    return digest.hexdigest()


class ArtifactRegistry:
    """Register immutable artifact snapshots and verify them."""

    def __init__(self, config: Config, events: EventLogger | None = None):
        self.config = config
        self.events = events or EventLogger()

    def _resolve_path(self, path: str | Path) -> tuple[Path, str]:
        candidate = Path(path).expanduser()
        if not candidate.is_absolute():
            candidate = self.config.project_root / candidate
        candidate = candidate.resolve()

        if not candidate.is_file():
            raise ValidationError(f"Artifact path does not exist or is not a file: {candidate}")

        try:
            stored = candidate.relative_to(self.config.project_root).as_posix()
        except ValueError:
            stored = candidate.as_posix()

        return candidate, stored

    def _path_from_stored(self, stored: str) -> Path:
        path = Path(stored)
        if not path.is_absolute():
            path = self.config.project_root / path
        return path

    def register(
        self,
        connection: sqlite3.Connection,
        path: str | Path,
        *,
        name: str,
        artifact_type: ArtifactType | str = ArtifactType.OTHER,
        description: str | None = None,
        related_experiment_id: int | None = None,
        related_task_id: int | None = None,
        metadata: Any = None,
        actor: str = "recording_agent",
        actor_type: ActorType | str = ActorType.RECORDING_AGENT,
    ) -> dict[str, Any]:
        """Register a file snapshot.

        Re-registering the same path and hash is idempotent.  A changed file
        creates a new snapshot and supersedes the previous active snapshot.
        """

        resolved, stored_path = self._resolve_path(path)
        digest = sha256_file(resolved)
        size = resolved.stat().st_size
        type_enum = coerce_enum(artifact_type, ArtifactType, "artifact_type")
        name_text = validate_text(name, "name") or ""
        description_text = validate_text(description, "description", required=False)
        metadata_json = validate_json(metadata, "metadata")

        if related_experiment_id is not None:
            if connection.execute(
                "SELECT 1 FROM experiments WHERE experiment_id = ?",
                (related_experiment_id,),
            ).fetchone() is None:
                raise NotFoundError(f"Experiment {related_experiment_id} does not exist")
        if related_task_id is not None:
            if connection.execute(
                "SELECT 1 FROM tasks WHERE task_id = ?", (related_task_id,)
            ).fetchone() is None:
                raise NotFoundError(f"Task {related_task_id} does not exist")

        existing = connection.execute(
            "SELECT * FROM artifacts WHERE path = ? AND sha256 = ?", (stored_path, digest)
        ).fetchone()
        if existing is not None:
            if existing["status"] == "ACTIVE":
                return {
                    "artifact_id": int(existing["artifact_id"]),
                    "event_id": None,
                    "created": False,
                    "changed": False,
                    "sha256": digest,
                    "path": stored_path,
                }

            # The file has reverted to an older registered content hash.
            # Reactivate that snapshot rather than violating the path+hash
            # uniqueness constraint or silently returning a stale record.
            current = connection.execute(
                "SELECT artifact_id FROM artifacts WHERE path = ? "
                "AND status IN ('ACTIVE', 'MODIFIED', 'MISSING') "
                "ORDER BY artifact_id DESC LIMIT 1",
                (stored_path,),
            ).fetchone()
            if current is not None:
                connection.execute(
                    "UPDATE artifacts SET status = 'SUPERSEDED' WHERE artifact_id = ?",
                    (int(current["artifact_id"]),),
                )
            connection.execute(
                "UPDATE artifacts SET status = 'ACTIVE' WHERE artifact_id = ?",
                (int(existing["artifact_id"]),),
            )
            event_id = self.events.append(
                connection,
                EventType.ARTIFACT_CHANGED,
                actor,
                actor_type,
                entity_type="ARTIFACT",
                entity_id=int(existing["artifact_id"]),
                action="reactivate_artifact",
                description=f"Reactivated artifact snapshot: {name_text}",
                payload={
                    "artifact_id": int(existing["artifact_id"]),
                    "path": stored_path,
                    "sha256": digest,
                    "superseded_artifact_id": (
                        int(current["artifact_id"]) if current is not None else None
                    ),
                },
            )
            return {
                "artifact_id": int(existing["artifact_id"]),
                "event_id": event_id,
                "created": False,
                "changed": True,
                "sha256": digest,
                "path": stored_path,
                "reactivated": True,
            }

        previous = connection.execute(
            "SELECT * FROM artifacts WHERE path = ? "
            "AND status IN ('ACTIVE', 'MODIFIED', 'MISSING') "
            "ORDER BY artifact_id DESC LIMIT 1",
            (stored_path,),
        ).fetchone()

        cursor = connection.execute(
            """
            INSERT INTO artifacts(
                artifact_type, name, path, sha256, file_size, description,
                related_experiment_id, related_task_id, status,
                supersedes_artifact_id, metadata_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'ACTIVE', ?, ?)
            """,
            (
                type_enum.value,
                name_text,
                stored_path,
                digest,
                size,
                description_text,
                related_experiment_id,
                related_task_id,
                int(previous["artifact_id"]) if previous else None,
                metadata_json,
            ),
        )
        artifact_id = int(cursor.lastrowid)

        if previous is not None:
            connection.execute(
                "UPDATE artifacts SET status = 'SUPERSEDED' WHERE artifact_id = ?",
                (int(previous["artifact_id"]),),
            )

        event_type = EventType.ARTIFACT_CHANGED if previous else EventType.ARTIFACT_REGISTERED
        event_id = self.events.append(
            connection,
            event_type,
            actor,
            actor_type,
            entity_type="ARTIFACT",
            entity_id=artifact_id,
            action="register_artifact",
            description=f"Registered {type_enum.value} artifact: {name_text}",
            payload={
                "artifact_id": artifact_id,
                "path": stored_path,
                "sha256": digest,
                "file_size": size,
                "supersedes_artifact_id": int(previous["artifact_id"]) if previous else None,
            },
        )

        return {
            "artifact_id": artifact_id,
            "event_id": event_id,
            "created": True,
            "changed": True,
            "sha256": digest,
            "path": stored_path,
            "supersedes_artifact_id": int(previous["artifact_id"]) if previous else None,
        }

    def get(self, connection: sqlite3.Connection, artifact_id: int) -> sqlite3.Row:
        row = connection.execute(
            "SELECT * FROM artifacts WHERE artifact_id = ?", (artifact_id,)
        ).fetchone()
        if row is None:
            raise NotFoundError(f"Artifact {artifact_id} does not exist")
        return row

    def list(
        self,
        connection: sqlite3.Connection,
        *,
        status: ArtifactStatus | str | None = None,
        artifact_type: ArtifactType | str | None = None,
        limit: int = 200,
    ) -> list[sqlite3.Row]:
        clauses: list[str] = []
        params: list[Any] = []
        if status is not None:
            clauses.append("status = ?")
            params.append(coerce_enum(status, ArtifactStatus, "status").value)
        if artifact_type is not None:
            clauses.append("artifact_type = ?")
            params.append(coerce_enum(artifact_type, ArtifactType, "artifact_type").value)
        where = " WHERE " + " AND ".join(clauses) if clauses else ""
        params.append(int(limit))
        return list(
            connection.execute(
                "SELECT * FROM artifacts" + where + " ORDER BY artifact_id DESC LIMIT ?",
                params,
            )
        )

    def verify(
        self,
        connection: sqlite3.Connection,
        *,
        artifact_id: int | None = None,
        actor: str = "recording_agent",
        actor_type: ActorType | str = ActorType.RECORDING_AGENT,
    ) -> list[dict[str, Any]]:
        """Detect missing or changed artifact files."""

        if artifact_id is None:
            rows = connection.execute(
                "SELECT * FROM artifacts WHERE status IN ('ACTIVE', 'MODIFIED', 'MISSING') "
                "ORDER BY artifact_id"
            ).fetchall()
        else:
            rows = [self.get(connection, artifact_id)]

        results: list[dict[str, Any]] = []
        for row in rows:
            path = self._path_from_stored(str(row["path"]))
            reason: str | None = None
            new_status: str | None = None

            if not path.is_file():
                reason = "missing"
                new_status = ArtifactStatus.MISSING.value
                event_type = EventType.ARTIFACT_MISSING
            else:
                digest = sha256_file(path)
                if digest != row["sha256"]:
                    reason = "changed"
                    new_status = ArtifactStatus.MODIFIED.value
                    event_type = EventType.ARTIFACT_CHANGED

            if reason is None:
                results.append(
                    {
                        "artifact_id": int(row["artifact_id"]),
                        "path": str(row["path"]),
                        "status": str(row["status"]),
                        "ok": True,
                    }
                )
                continue

            if new_status != row["status"]:
                connection.execute(
                    "UPDATE artifacts SET status = ? WHERE artifact_id = ?",
                    (new_status, int(row["artifact_id"])),
                )

            event_id = self.events.append(
                connection,
                event_type,
                actor,
                actor_type,
                entity_type="ARTIFACT",
                entity_id=int(row["artifact_id"]),
                action=f"artifact_{reason}",
                description=f"Artifact {reason}: {row['path']}",
                payload={
                    "artifact_id": int(row["artifact_id"]),
                    "path": str(row["path"]),
                    "expected_sha256": row["sha256"],
                },
                status="FAILURE",
            )
            results.append(
                {
                    "artifact_id": int(row["artifact_id"]),
                    "path": str(row["path"]),
                    "status": new_status,
                    "ok": False,
                    "reason": reason,
                    "event_id": event_id,
                }
            )

        return results
