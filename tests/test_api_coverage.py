from __future__ import annotations

import json
from pathlib import Path

from recorder.agent import RecordingAgent


def test_task_agent_run_dataset_hypothesis_link_and_coder_helpers(
    recorder, project_root, sample_file
) -> None:
    task = recorder.record_task(
        title="Coverage task",
        description="Exercise task API.",
        assigned_agent="coder_agent",
        priority=2,
    )
    task_id = task["task_id"]
    recorder.update_task_status(task_id, "IN_PROGRESS")
    recorder.update_task_status(task_id, "COMPLETED", result="done")

    run = recorder.record_agent_run(
        agent_name="coder_agent",
        input_summary="Coverage run",
        task_id=task_id,
        run_id="coverage-run",
    )
    recorder.finish_agent_run(
        "coverage-run", status="COMPLETED", output_summary="done"
    )

    dataset_dir = project_root / "datasets" / "coverage"
    dataset_dir.mkdir(parents=True)
    (dataset_dir / "data.csv").write_text("a,b\n1,2\n", encoding="utf-8")
    (dataset_dir / "SHA256SUMS.txt").write_text("manifest\n", encoding="utf-8")
    dataset = recorder.record_dataset(
        name="Coverage dataset",
        version="0.1",
        path="datasets/coverage",
        checksum_manifest_path="datasets/coverage/SHA256SUMS.txt",
    )

    hypothesis = recorder.record_hypothesis(
        statement="Coverage hypothesis.",
        rationale="Exercise hypothesis API.",
        status="PROPOSED",
    )

    artifact = recorder.register_artifact(
        sample_file, name="coverage artifact", artifact_type="CSV"
    )
    link = recorder.link_records(
        source_type="TASK",
        source_id=task_id,
        target_type="ARTIFACT",
        target_id=artifact["artifact_id"],
        relation="uses_artifact",
    )

    coder_agent = RecordingAgent(recorder.config, actor="researcher", actor_type="RESEARCHER")
    coder_agent.record_code_change(["recorder/agent.py"], change_type="modified")
    coder_agent.record_test_result(
        command="pytest -q",
        passed=True,
        summary="coverage test",
    )
    coder_agent.record_error(error="Synthetic coverage error.")
    coder_agent.record_inconsistency(
        "Synthetic coverage inconsistency.",
        details={"audit": True},
    )

    with recorder.db.read() as connection:
        event_types = {
            row[0] for row in connection.execute("SELECT event_type FROM events")
        }
        task_row = connection.execute(
            "SELECT status, result FROM tasks WHERE task_id = ?", (task_id,)
        ).fetchone()
        run_row = connection.execute(
            "SELECT status, output_summary FROM agent_runs WHERE run_id = 'coverage-run'"
        ).fetchone()

    assert task_row["status"] == "COMPLETED"
    assert task_row["result"] == "done"
    assert run_row["status"] == "COMPLETED"
    assert dataset["dataset_id"] == 1
    assert hypothesis["hypothesis_id"] == 1
    assert link["created"] is True
    assert "TASK_COMPLETED" in event_types
    assert "CODE_MODIFIED" in event_types
    assert "TEST_EXECUTED" in event_types
    assert "ERROR_OCCURRED" in event_types
    assert "INCONSISTENCY_DETECTED" in event_types


def test_agent_run_log_file(recorder, project_root) -> None:
    run = recorder.record_agent_run(
        agent_name="coder_agent",
        input_summary="Log file test",
        run_id="log-file-run",
    )
    recorder.finish_agent_run(
        run["run_id"], status="COMPLETED", output_summary="finished"
    )
    log_path = project_root / "logs" / "agent_runs" / "log-file-run.json"
    assert log_path.is_file()
    payload = json.loads(log_path.read_text())
    assert payload["status"] == "COMPLETED"
    assert payload["output_summary"] == "finished"
