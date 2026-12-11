"""High-level Recording Agent façade and coder-agent integration helpers."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Iterable

from recorder.artifact_registry import sha256_file
from recorder.config import Config
from recorder.event_logger import EventLogger
from recorder.recorder import Recorder
from recorder.validation import ActorType, EventStatus, EventType


class RecordingAgent(Recorder):
    """The Recording Agent.

    It records and organises information.  It never promotes observations to
    scientific findings on its own.
    """

    def preflight(self, task: str, *, limit: int = 20) -> dict[str, Any]:
        """Retrieve relevant context before new work begins."""

        return self.get_context(task=task, limit=limit)

    def record_code_change(
        self,
        paths: Iterable[str | Path],
        *,
        change_type: str = "modified",
        description: str | None = None,
        actor: str | None = None,
        actor_type: ActorType | str | None = None,
        run_id: str | None = None,
    ) -> int:
        """Record a meaningful code change, with hashes for existing files."""

        files: list[dict[str, Any]] = []
        for item in paths:
            path = Path(item).expanduser()
            if not path.is_absolute():
                path = self.config.project_root / path
            path = path.resolve()
            try:
                stored = path.relative_to(self.config.project_root).as_posix()
            except ValueError:
                stored = path.as_posix()
            entry: dict[str, Any] = {"path": stored}
            if path.is_file():
                entry["sha256"] = sha256_file(path)
                entry["file_size"] = path.stat().st_size
            files.append(entry)

        event_type = (
            EventType.CODE_CREATED
            if change_type.lower() in {"created", "added", "new"}
            else EventType.CODE_MODIFIED
        )
        summary = description or f"{change_type.title()} {len(files)} code file(s)"
        return self.record_event(
            event_type,
            actor=actor,
            actor_type=actor_type,
            action=f"code_{change_type.lower()}",
            description=summary,
            payload={"files": files},
            run_id=run_id,
        )

    def record_test_result(
        self,
        *,
        command: str,
        passed: bool,
        summary: str | None = None,
        output: str | None = None,
        actor: str | None = None,
        actor_type: ActorType | str | None = None,
        run_id: str | None = None,
    ) -> int:
        """Record a test execution and its outcome."""

        return self.record_event(
            EventType.TEST_EXECUTED if passed else EventType.TEST_FAILED,
            actor=actor,
            actor_type=actor_type,
            action="test_executed",
            description=summary or ("Tests passed" if passed else "Tests failed"),
            payload={"command": command, "passed": passed, "output": output},
            run_id=run_id,
            status=EventStatus.SUCCESS if passed else EventStatus.FAILURE,
        )

    def record_error(
        self,
        *,
        error: str,
        context: str | None = None,
        artifact_ids: Iterable[int] | None = None,
        actor: str | None = None,
        actor_type: ActorType | str | None = None,
        run_id: str | None = None,
    ) -> int:
        """Record a failure or debugging event."""

        return self.record_event(
            EventType.ERROR_OCCURRED,
            actor=actor,
            actor_type=actor_type,
            action="record_error",
            description=error,
            payload={"error": error, "context": context, "artifact_ids": list(artifact_ids or [])},
            run_id=run_id,
            status=EventStatus.FAILURE,
        )

    def record_inconsistency(
        self,
        description: str,
        *,
        details: Any = None,
        actor: str = "recording_agent",
        actor_type: ActorType | str = ActorType.RECORDING_AGENT,
    ) -> int:
        """Record a detected inconsistency without resolving it silently."""

        return self.record_event(
            EventType.INCONSISTENCY_DETECTED,
            actor=actor,
            actor_type=actor_type,
            action="detect_inconsistency",
            description=description,
            payload={"details": details},
            status=EventStatus.FAILURE,
        )
