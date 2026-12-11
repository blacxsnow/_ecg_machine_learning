from __future__ import annotations

import pytest

from recorder.errors import ConflictError, ValidationError


def test_repeated_initialization_does_not_duplicate_db_initialized(recorder) -> None:
    recorder.initialize()
    recorder.initialize()

    with recorder.db.read() as connection:
        initialized = connection.execute(
            "SELECT COUNT(*) FROM events WHERE event_type = 'DB_INITIALIZED'"
        ).fetchone()[0]
        already = connection.execute(
            "SELECT COUNT(*) FROM events WHERE event_type = 'SYSTEM_EVENT' "
            "AND action = 'database_already_initialized'"
        ).fetchone()[0]

    assert initialized == 1
    assert already == 2


def test_observation_lifecycle_and_result_permissions(recorder, coder) -> None:
    experiment = recorder.record_experiment(
        name="Lifecycle experiment",
        objective="Exercise observation lifecycle.",
        methodology="Synthetic infrastructure only.",
    )
    experiment_id = experiment["experiment_id"]

    # PLANNED: design-stage observations only.
    coder.record_observation(
        description="Design-stage technical note.",
        observation_type="TECHNICAL",
        experiment_id=experiment_id,
    )
    with pytest.raises(ValidationError):
        coder.record_observation(
            description="Execution observation before approval.",
            observation_type="QUANTITATIVE",
            experiment_id=experiment_id,
        )

    recorder.approve_experiment(experiment_id)
    with pytest.raises(ValidationError):
        coder.record_observation(
            description="Execution observation in APPROVED state.",
            observation_type="QUANTITATIVE",
            experiment_id=experiment_id,
        )

    coder.update_experiment_status(experiment_id, "RUNNING")
    coder.record_observation(
        description="Execution observation while running.",
        observation_type="QUANTITATIVE",
        experiment_id=experiment_id,
    )
    coder.record_result(
        experiment_id,
        summary="Execution result.",
        metrics=[{"name": "x", "value": 1.0}],
    )

    coder.update_experiment_status(experiment_id, "ABANDONED")
    with pytest.raises(ValidationError):
        coder.record_observation(
            description="No observations after abandonment.",
            observation_type="TECHNICAL",
            experiment_id=experiment_id,
        )
    with pytest.raises(ConflictError):
        coder.record_result(
            experiment_id,
            summary="No result after abandonment.",
            metrics=[{"name": "x", "value": 2.0}],
        )


def test_failed_experiment_accepts_negative_observations(recorder, coder) -> None:
    experiment = recorder.record_experiment(
        name="Failed lifecycle experiment",
        objective="Exercise failure observations.",
        methodology="Synthetic infrastructure only.",
    )
    experiment_id = experiment["experiment_id"]
    recorder.approve_experiment(experiment_id)
    coder.update_experiment_status(experiment_id, "RUNNING")
    coder.update_experiment_status(experiment_id, "FAILED")
    coder.record_observation(
        description="Failure observation is allowed.",
        observation_type="NEGATIVE",
        experiment_id=experiment_id,
    )


def test_result_is_rejected_before_running(recorder, coder) -> None:
    experiment = recorder.record_experiment(
        name="Pre-run result experiment",
        objective="Exercise result lifecycle.",
        methodology="Synthetic infrastructure only.",
    )
    with pytest.raises(ConflictError):
        coder.record_result(
            experiment["experiment_id"],
            summary="Too early.",
            metrics=[{"name": "x", "value": 1.0}],
        )
