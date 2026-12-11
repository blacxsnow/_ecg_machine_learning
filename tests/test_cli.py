from __future__ import annotations

import json
from pathlib import Path

from recorder.cli import main


def test_cli_init_status_and_decision(tmp_path: Path, capsys) -> None:
    root = tmp_path / "project"
    root.mkdir()

    assert main(["--project-root", str(root), "init"]) == 0
    capsys.readouterr()
    assert main(["--project-root", str(root), "status", "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["schema_version"] == 1
    assert payload["integrity"]["ok"]

    assert main([
        "--project-root", str(root),
        "decisions", "add",
        "--title", "CLI decision",
        "--category", "SOFTWARE",
        "--decision", "Use argparse",
        "--rationale", "Standard library",
    ]) == 0
    capsys.readouterr()

    assert main(["--project-root", str(root), "decisions", "list", "--json"]) == 0
    rows = json.loads(capsys.readouterr().out)
    assert rows[0]["title"] == "CLI decision"


def test_cli_memory_rebuild(tmp_path: Path, capsys) -> None:
    root = tmp_path / "project"
    root.mkdir()
    assert main(["--project-root", str(root), "init"]) == 0
    capsys.readouterr()

    assert main(["--project-root", str(root), "memory", "rebuild", "--yes"]) == 0
    assert (root / "memory" / "PROJECT_MEMORY.md").is_file()


def test_cli_requires_existing_database(tmp_path: Path, capsys) -> None:
    root = tmp_path / "project"
    root.mkdir()
    assert main(["--project-root", str(root), "status"]) == 2
    assert "Database not found" in capsys.readouterr().err


def test_cli_task_artifact_and_agent_run(tmp_path: Path, capsys) -> None:
    root = tmp_path / "project"
    root.mkdir()
    database = root / "database" / "research.db"
    common = ["--project-root", str(root), "--database", str(database)]

    assert main(common + ["init"]) == 0
    capsys.readouterr()

    assert main(common + [
        "tasks", "add",
        "--title", "CLI task",
        "--description", "Exercise the task CLI.",
        "--priority", "3",
    ]) == 0
    task = json.loads(capsys.readouterr().out)
    assert task["task_id"] == 1

    assert main(common + ["tasks", "status", "1", "IN_PROGRESS"]) == 0
    capsys.readouterr()
    assert main(common + ["tasks", "status", "1", "COMPLETED", "--result", "done"]) == 0
    capsys.readouterr()

    artifact = root / "results" / "tables" / "cli.txt"
    artifact.parent.mkdir(parents=True)
    artifact.write_text("cli artifact\n", encoding="utf-8")
    assert main(common + [
        "artifacts", "register", str(artifact),
        "--name", "CLI artifact", "--type", "OTHER",
    ]) == 0
    registered = json.loads(capsys.readouterr().out)
    assert registered["changed"] is True
    assert main(common + ["artifacts", "verify"]) == 0
    capsys.readouterr()

    assert main(common + [
        "agent-runs", "start",
        "--agent-name", "coder_agent",
        "--input-summary", "CLI run",
        "--run-id", "cli-run",
    ]) == 0
    capsys.readouterr()
    assert main(common + [
        "agent-runs", "finish", "cli-run",
        "--status", "COMPLETED", "--output-summary", "done",
    ]) == 0
    capsys.readouterr()
    assert main(common + ["agent-runs", "list", "--json"]) == 0
    runs = json.loads(capsys.readouterr().out)
    assert runs[0]["run_id"] == "cli-run"
    assert main(common + ["check"]) == 0
