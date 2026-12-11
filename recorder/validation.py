"""Enumerations, input validation and cooperative role guardrails.

The database is deliberately explicit.  These types are the single Python
source for the values checked by the schema and by the API layer.
"""

from __future__ import annotations

import json
import math
import re
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Iterable, TypeVar

from recorder.errors import ValidationError

E = TypeVar("E", bound=Enum)


class ActorType(str, Enum):
    RESEARCHER = "RESEARCHER"
    CODER_AGENT = "CODER_AGENT"
    RECORDING_AGENT = "RECORDING_AGENT"
    SYSTEM = "SYSTEM"
    EXTERNAL_TOOL = "EXTERNAL_TOOL"


class EventType(str, Enum):
    USER_DECISION = "USER_DECISION"
    HYPOTHESIS_CREATED = "HYPOTHESIS_CREATED"
    HYPOTHESIS_UPDATED = "HYPOTHESIS_UPDATED"
    DECISION_CREATED = "DECISION_CREATED"
    DECISION_SUPERSEDED = "DECISION_SUPERSEDED"
    EXPERIMENT_CREATED = "EXPERIMENT_CREATED"
    EXPERIMENT_APPROVED = "EXPERIMENT_APPROVED"
    EXPERIMENT_STARTED = "EXPERIMENT_STARTED"
    EXPERIMENT_COMPLETED = "EXPERIMENT_COMPLETED"
    EXPERIMENT_FAILED = "EXPERIMENT_FAILED"
    EXPERIMENT_ABANDONED = "EXPERIMENT_ABANDONED"
    CODE_CREATED = "CODE_CREATED"
    CODE_MODIFIED = "CODE_MODIFIED"
    TEST_EXECUTED = "TEST_EXECUTED"
    TEST_FAILED = "TEST_FAILED"
    RESULT_GENERATED = "RESULT_GENERATED"
    OBSERVATION_CREATED = "OBSERVATION_CREATED"
    ARTIFACT_REGISTERED = "ARTIFACT_REGISTERED"
    ARTIFACT_CHANGED = "ARTIFACT_CHANGED"
    ARTIFACT_MISSING = "ARTIFACT_MISSING"
    MEMORY_CREATED = "MEMORY_CREATED"
    MEMORY_UPDATED = "MEMORY_UPDATED"
    MEMORY_RENDERED = "MEMORY_RENDERED"
    TASK_CREATED = "TASK_CREATED"
    TASK_STARTED = "TASK_STARTED"
    TASK_COMPLETED = "TASK_COMPLETED"
    TASK_FAILED = "TASK_FAILED"
    AGENT_RUN_STARTED = "AGENT_RUN_STARTED"
    AGENT_RUN_COMPLETED = "AGENT_RUN_COMPLETED"
    AGENT_RUN_FAILED = "AGENT_RUN_FAILED"
    DATASET_REGISTERED = "DATASET_REGISTERED"
    INCONSISTENCY_DETECTED = "INCONSISTENCY_DETECTED"
    ERROR_OCCURRED = "ERROR_OCCURRED"
    DB_INITIALIZED = "DB_INITIALIZED"
    DB_MIGRATED = "DB_MIGRATED"
    DB_BACKUP_CREATED = "DB_BACKUP_CREATED"
    SYSTEM_EVENT = "SYSTEM_EVENT"


class EventStatus(str, Enum):
    SUCCESS = "SUCCESS"
    FAILURE = "FAILURE"
    PARTIAL = "PARTIAL"
    INFO = "INFO"


class DecisionCategory(str, Enum):
    SCIENTIFIC = "SCIENTIFIC"
    MATHEMATICAL = "MATHEMATICAL"
    STATISTICAL = "STATISTICAL"
    EXPERIMENTAL = "EXPERIMENTAL"
    DATASET = "DATASET"
    ARCHITECTURE = "ARCHITECTURE"
    SOFTWARE = "SOFTWARE"
    INFRASTRUCTURE = "INFRASTRUCTURE"


class DecisionStatus(str, Enum):
    PROPOSED = "PROPOSED"
    ACTIVE = "ACTIVE"
    SUPERSEDED = "SUPERSEDED"
    REJECTED = "REJECTED"
    WITHDRAWN = "WITHDRAWN"


class HypothesisStatus(str, Enum):
    PROPOSED = "PROPOSED"
    UNDER_TEST = "UNDER_TEST"
    SUPPORTED = "SUPPORTED"
    REJECTED = "REJECTED"
    SUPERSEDED = "SUPERSEDED"


class ExperimentStatus(str, Enum):
    PLANNED = "PLANNED"
    APPROVED = "APPROVED"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    ABANDONED = "ABANDONED"


class TaskStatus(str, Enum):
    PENDING = "PENDING"
    IN_PROGRESS = "IN_PROGRESS"
    BLOCKED = "BLOCKED"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


class ArtifactType(str, Enum):
    SCRIPT = "SCRIPT"
    NOTEBOOK = "NOTEBOOK"
    PLOT = "PLOT"
    CSV = "CSV"
    PARQUET = "PARQUET"
    REPORT = "REPORT"
    CONFIG = "CONFIG"
    MODEL_CHECKPOINT = "MODEL_CHECKPOINT"
    DATASET = "DATASET"
    OTHER = "OTHER"


class ArtifactStatus(str, Enum):
    ACTIVE = "ACTIVE"
    SUPERSEDED = "SUPERSEDED"
    MISSING = "MISSING"
    MODIFIED = "MODIFIED"


class ObservationType(str, Enum):
    QUANTITATIVE = "QUANTITATIVE"
    QUALITATIVE = "QUALITATIVE"
    STATISTICAL = "STATISTICAL"
    TECHNICAL = "TECHNICAL"
    UNEXPECTED = "UNEXPECTED"
    NEGATIVE = "NEGATIVE"


class InterpretationStatus(str, Enum):
    PENDING = "PENDING"
    ACCEPTED = "ACCEPTED"
    REJECTED = "REJECTED"
    SUPERSEDED = "SUPERSEDED"


class KnowledgeType(str, Enum):
    FACT = "FACT"
    DEFINITION = "DEFINITION"
    METHOD = "METHOD"
    OBSERVATION = "OBSERVATION"
    FINDING = "FINDING"
    HYPOTHESIS = "HYPOTHESIS"
    ASSUMPTION = "ASSUMPTION"
    LIMITATION = "LIMITATION"
    OPEN_QUESTION = "OPEN_QUESTION"
    DECISION = "DECISION"


class MemoryStatus(str, Enum):
    PROPOSED = "PROPOSED"
    ACTIVE = "ACTIVE"
    SUPERSEDED = "SUPERSEDED"
    ARCHIVED = "ARCHIVED"
    REJECTED = "REJECTED"


MEMORY_CATEGORIES = (
    "objective",
    "hypothesis",
    "mathematical_foundation",
    "scientific_understanding",
    "methodology",
    "finding",
    "rejected_hypothesis",
    "decision",
    "limitation",
    "open_question",
    "project_status",
    "next_experiment",
    "dataset",
    "artifact_reference",
    "convention",
)

CATEGORY_ORDER = list(MEMORY_CATEGORIES)

SCIENTIFIC_DECISION_CATEGORIES = {
    DecisionCategory.SCIENTIFIC,
    DecisionCategory.MATHEMATICAL,
    DecisionCategory.STATISTICAL,
    DecisionCategory.EXPERIMENTAL,
    DecisionCategory.DATASET,
}

EXPERIMENT_TRANSITIONS = {
    ExperimentStatus.PLANNED: {
        ExperimentStatus.APPROVED,
        ExperimentStatus.ABANDONED,
    },
    ExperimentStatus.APPROVED: {
        ExperimentStatus.RUNNING,
        ExperimentStatus.ABANDONED,
    },
    ExperimentStatus.RUNNING: {
        ExperimentStatus.COMPLETED,
        ExperimentStatus.FAILED,
        ExperimentStatus.ABANDONED,
    },
    ExperimentStatus.COMPLETED: set(),
    ExperimentStatus.FAILED: set(),
    ExperimentStatus.ABANDONED: set(),
}

TASK_TRANSITIONS = {
    TaskStatus.PENDING: {TaskStatus.IN_PROGRESS, TaskStatus.CANCELLED},
    TaskStatus.IN_PROGRESS: {
        TaskStatus.BLOCKED,
        TaskStatus.COMPLETED,
        TaskStatus.FAILED,
        TaskStatus.CANCELLED,
    },
    TaskStatus.BLOCKED: {
        TaskStatus.IN_PROGRESS,
        TaskStatus.CANCELLED,
        TaskStatus.FAILED,
    },
    TaskStatus.COMPLETED: set(),
    TaskStatus.FAILED: set(),
    TaskStatus.CANCELLED: set(),
}

DESIGN_STAGE_OBSERVATIONS = {
    ObservationType.QUALITATIVE,
    ObservationType.TECHNICAL,
}
EXECUTION_OBSERVATION_TYPES = {
    ObservationType.QUANTITATIVE,
    ObservationType.STATISTICAL,
    ObservationType.UNEXPECTED,
    ObservationType.NEGATIVE,
}


def validate_observation_lifecycle(
    experiment_status: ExperimentStatus | str,
    observation_type: ObservationType | str,
) -> None:
    """Enforce the documented experiment-observation lifecycle.

    PLANNED/APPROVED experiments may carry design-stage observations
    (QUALITATIVE or TECHNICAL).  Execution observations require RUNNING,
    COMPLETED or FAILED.  ABANDONED (the schema's cancellation state) accepts no
    new observations.  ``experiment_id=None`` is exempt because it represents a
    general data or calibration observation.
    """

    status = coerce_enum(experiment_status, ExperimentStatus, "experiment status")
    observation = coerce_enum(
        observation_type, ObservationType, "observation_type"
    )

    if status in {ExperimentStatus.PLANNED, ExperimentStatus.APPROVED}:
        if observation not in DESIGN_STAGE_OBSERVATIONS:
            raise ValidationError(
                f"{observation.value} observations require RUNNING, COMPLETED or FAILED; "
                f"experiment is {status.value}"
            )
        return

    if status is ExperimentStatus.ABANDONED:
        raise ValidationError(
            "ABANDONED experiments cannot receive new observations; "
            "record a task or limitation instead"
        )


INTERPRETATION_TRANSITIONS = {
    InterpretationStatus.PENDING: {
        InterpretationStatus.ACCEPTED,
        InterpretationStatus.REJECTED,
        InterpretationStatus.SUPERSEDED,
    },
    InterpretationStatus.ACCEPTED: {InterpretationStatus.SUPERSEDED},
    InterpretationStatus.REJECTED: {InterpretationStatus.SUPERSEDED},
    InterpretationStatus.SUPERSEDED: set(),
}

MEMORY_KEY_PATTERN = re.compile(r"^[a-z0-9][a-z0-9._-]{0,127}$")


def utc_now() -> str:
    """Return a UTC ISO-8601 timestamp with millisecond precision."""

    return (
        datetime.now(timezone.utc)
        .isoformat(timespec="milliseconds")
        .replace("+00:00", "Z")
    )


def coerce_enum(value: E | str, enum_cls: type[E], field: str) -> E:
    """Convert a string or enum member to an enum member."""

    if isinstance(value, enum_cls):
        return value
    try:
        return enum_cls(str(value))
    except (ValueError, TypeError) as exc:
        allowed = ", ".join(member.value for member in enum_cls)
        raise ValidationError(f"{field} must be one of: {allowed}") from exc


def validate_text(
    value: Any,
    field: str,
    *,
    required: bool = True,
    max_length: int | None = None,
) -> str | None:
    """Validate a non-empty text field."""

    if value is None:
        if required:
            raise ValidationError(f"{field} is required")
        return None
    text = str(value).strip()
    if required and not text:
        raise ValidationError(f"{field} must not be empty")
    if max_length is not None and len(text) > max_length:
        raise ValidationError(f"{field} exceeds {max_length} characters")
    return text or None


def validate_confidence(value: float | None, field: str = "confidence") -> float | None:
    """Validate a probability-like confidence value."""

    if value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise ValidationError(f"{field} must be numeric") from exc
    if not math.isfinite(number) or not 0.0 <= number <= 1.0:
        raise ValidationError(f"{field} must be between 0 and 1")
    return number


def _reject_nonfinite(value: Any, path: str = "$") -> None:
    if isinstance(value, float) and not math.isfinite(value):
        raise ValidationError(f"Non-finite number at {path}")
    if isinstance(value, dict):
        for key, item in value.items():
            if not isinstance(key, str):
                raise ValidationError(f"JSON object keys must be strings at {path}")
            _reject_nonfinite(item, f"{path}.{key}")
    elif isinstance(value, (list, tuple)):
        for index, item in enumerate(value):
            _reject_nonfinite(item, f"{path}[{index}]")


def validate_json(value: Any, field: str = "payload") -> str | None:
    """Serialize a JSON-compatible value, rejecting NaN and infinity."""

    if value is None:
        return None
    if isinstance(value, str):
        try:
            parsed = json.loads(value)
        except json.JSONDecodeError as exc:
            raise ValidationError(f"{field} is not valid JSON") from exc
        value = parsed

    _reject_nonfinite(value)
    try:
        return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
    except (TypeError, ValueError) as exc:
        raise ValidationError(f"{field} is not JSON-compatible: {exc}") from exc


def validate_memory_key(value: Any) -> str:
    """Validate a stable memory key."""

    text = validate_text(value, "memory_key") or ""
    if not MEMORY_KEY_PATTERN.fullmatch(text):
        raise ValidationError(
            "memory_key must use lowercase letters, digits, dots, dashes or underscores"
        )
    return text


def validate_entity_id(value: Any, field: str = "entity_id") -> str | None:
    """Normalise an entity identifier to text."""

    if value is None:
        return None
    text = str(value).strip()
    if not text:
        raise ValidationError(f"{field} must not be empty")
    return text


def validate_priority(value: int | None) -> int:
    """Validate a non-negative integer priority."""

    if value is None:
        return 0
    try:
        priority = int(value)
    except (TypeError, ValueError) as exc:
        raise ValidationError("priority must be an integer") from exc
    if priority < 0:
        raise ValidationError("priority must be non-negative")
    return priority


def validate_transition(
    current: E,
    requested: E,
    allowed: dict[E, set[E]],
    entity: str,
) -> None:
    """Raise when a status transition is not allowed."""

    if current == requested:
        return
    if requested not in allowed.get(current, set()):
        raise ValidationError(
            f"Invalid {entity} transition: {current.value} -> {requested.value}"
        )


def enum_values(enum_cls: type[Enum]) -> Iterable[str]:
    """Return enum values for SQL/CLI help."""

    return (member.value for member in enum_cls)
