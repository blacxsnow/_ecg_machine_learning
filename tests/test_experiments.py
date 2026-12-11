from __future__ import annotations

import pytest

from recorder.errors import AuthorityError, ConflictError, ValidationError


def _create(recorder, **overrides):
    arguments = dict(
        name="PCA reconstruction",
        objective="Measure reconstruction error",
        methodology="Fit on folds 1-8, evaluate fold 9",
        dataset="PTB-XL 1.0.3",
        actor="researcher",
        actor_type="RESEARCHER",
    )
    arguments.update(overrides)
    return recorder.record_experiment(**arguments)


def test_experiment_lifecycle(recorder, coder) -> None:
    created = _create(recorder)
    assert recorder.get_experiment(created["experiment_id"])["status"] == "PLANNED"

    with pytest.raises(AuthorityError):
        coder.approve_experiment(
            created["experiment_id"],
            actor="coder_agent",
            actor_type="CODER_AGENT",
        )

    recorder.approve_experiment(
        created["experiment_id"],
        actor="researcher",
        actor_type="RESEARCHER",
    )
    coder.update_experiment_status(
        created["experiment_id"],
        "RUNNING",
        actor="coder_agent",
        actor_type="CODER_AGENT",
    )
    coder.update_experiment_status(
        created["experiment_id"],
        "COMPLETED",
        result_summary="Completed",
        actor="coder_agent",
        actor_type="CODER_AGENT",
    )

    experiment = recorder.get_experiment(created["experiment_id"])
    assert experiment["status"] == "COMPLETED"
    assert experiment["approved_by"] == "researcher"
    assert experiment["completed_at"] is not None


def test_experiment_cannot_run_before_approval(recorder) -> None:
    created = _create(recorder)
    with pytest.raises(ValidationError):
        recorder.update_experiment_status(
            created["experiment_id"],
            "RUNNING",
            actor="researcher",
            actor_type="RESEARCHER",
        )


def test_only_researcher_can_set_interpretation(recorder, coder) -> None:
    created = _create(recorder)
    recorder.approve_experiment(created["experiment_id"], actor="researcher", actor_type="RESEARCHER")
    coder.update_experiment_status(
        created["experiment_id"], "RUNNING", actor="coder_agent", actor_type="CODER_AGENT"
    )
    with pytest.raises(AuthorityError):
        coder.update_experiment_status(
            created["experiment_id"],
            "COMPLETED",
            interpretation="This proves the hypothesis",
            actor="coder_agent",
            actor_type="CODER_AGENT",
        )


def test_result_creates_observation_and_metrics(recorder, coder) -> None:
    created = _create(recorder)
    recorder.approve_experiment(created["experiment_id"], actor="researcher", actor_type="RESEARCHER")
    coder.update_experiment_status(
        created["experiment_id"], "RUNNING", actor="coder_agent", actor_type="CODER_AGENT"
    )
    result = coder.record_result(
        created["experiment_id"],
        summary="Fold 9 pooled RMSE",
        metrics=[
            {"name": "pooled_rmse", "value": 0.95, "unit": "uV"},
            {"name": "n_recordings", "value": 2183, "unit": "count"},
        ],
        actor="coder_agent",
        actor_type="CODER_AGENT",
    )
    history = recorder.get_experiment_history(created["experiment_id"])
    assert result["metric_count"] == 2
    assert len(history["observations"]) == 1
    assert len(history["metrics"]) == 2
    assert history["observations"][0]["interpretation_status"] == "PENDING"


def test_invalid_experiment_transition(recorder) -> None:
    created = _create(recorder)
    with pytest.raises(ValidationError):
        recorder.update_experiment_status(
            created["experiment_id"],
            "COMPLETED",
            actor="researcher",
            actor_type="RESEARCHER",
        )
