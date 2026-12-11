from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

import recorder.config
from recorder.cli import main
from recorder.config import Config
from recorder.errors import ConfigurationError
from recorder.recorder import Recorder


def _make_project(root: Path) -> None:
    root.mkdir(parents=True, exist_ok=True)
    (root / "database").mkdir(exist_ok=True)


def test_resolve_precedence_and_relative_database(tmp_path: Path) -> None:
    root_a = tmp_path / "a"
    root_b = tmp_path / "b"
    _make_project(root_a)
    _make_project(root_b)
    env = {
        "ECG_PROJECT_ROOT": str(root_b),
        "ECG_DATABASE_PATH": str(root_b / "env.db"),
    }

    explicit = Config.resolve(
        project_root=root_a, database_path=root_a / "explicit.db", environ=env
    )
    assert explicit.project_root == root_a.resolve()
    assert explicit.database_path == (root_a / "explicit.db").resolve()

    from_env = Config.resolve(environ=env)
    assert from_env.project_root == root_b.resolve()
    assert from_env.database_path == (root_b / "env.db").resolve()

    relative = Config.resolve(
        project_root=root_a,
        environ={"ECG_DATABASE_PATH": "nested/research.db"},
    )
    assert relative.database_path == (root_a / "nested" / "research.db").resolve()


def test_invalid_environment_paths(tmp_path: Path) -> None:
    with pytest.raises(ConfigurationError):
        Config.resolve(environ={"ECG_PROJECT_ROOT": str(tmp_path / "missing")})
    with pytest.raises(ConfigurationError):
        Config.resolve(
            project_root=tmp_path,
            environ={"ECG_DATABASE_PATH": str(tmp_path)},
        )
    with pytest.raises(ConfigurationError):
        Config.resolve(environ={"ECG_PROJECT_ROOT": ""})
    with pytest.raises(ConfigurationError):
        Config.resolve(environ={"ECG_DATABASE_PATH": "  "})


def test_cli_uses_environment_paths(tmp_path: Path, monkeypatch, capsys) -> None:
    root = tmp_path / "env-project"
    _make_project(root)
    database = root / "custom" / "research.db"
    monkeypatch.setenv("ECG_PROJECT_ROOT", str(root))
    monkeypatch.setenv("ECG_DATABASE_PATH", str(database))

    assert main(["init"]) == 0
    capsys.readouterr()
    assert database.is_file()

    assert main(["status", "--json"]) == 0
    status = json.loads(capsys.readouterr().out)
    assert Path(status["database"]) == database.resolve()
    assert status["integrity"]["ok"]

    assert main(["check"]) == 0
    capsys.readouterr()
    assert main(["backup"]) == 0
    backup_output = capsys.readouterr().out.strip()
    assert Path(backup_output).is_file()
    assert Path(backup_output).is_relative_to(root.resolve())

    export_path = root / "results" / "tables" / "export.json"
    assert main(["export", "--output", str(export_path)]) == 0
    capsys.readouterr()
    assert export_path.is_file()
    assert json.loads(export_path.read_text())["schema_version"] == 1


def test_cli_does_not_fall_back_to_default_database(tmp_path: Path, monkeypatch, capsys) -> None:
    sentinel = tmp_path / "sentinel-default"
    _make_project(sentinel)
    schema_source = Path(recorder.config.__file__).resolve().parent.parent / "database"
    shutil.copy2(schema_source / "schema.sql", sentinel / "database" / "schema.sql")
    shutil.copytree(schema_source / "migrations", sentinel / "database" / "migrations")

    env_project = tmp_path / "env-project"
    _make_project(env_project)
    env_database = env_project / "database" / "research.db"

    monkeypatch.setattr(recorder.config, "DEFAULT_PROJECT_ROOT", sentinel)
    monkeypatch.setenv("ECG_PROJECT_ROOT", str(env_project))
    monkeypatch.setenv("ECG_DATABASE_PATH", str(env_database))

    assert main(["init"]) == 0
    capsys.readouterr()

    assert env_database.is_file()
    assert not (sentinel / "database" / "research.db").exists()


def test_explicit_cli_paths_beat_environment(tmp_path: Path, monkeypatch, capsys) -> None:
    env_root = tmp_path / "env"
    explicit_root = tmp_path / "explicit"
    _make_project(env_root)
    _make_project(explicit_root)
    monkeypatch.setenv("ECG_PROJECT_ROOT", str(env_root))
    monkeypatch.setenv("ECG_DATABASE_PATH", str(env_root / "env.db"))

    assert main([
        "--project-root", str(explicit_root),
        "--database", str(explicit_root / "explicit.db"),
        "init",
    ]) == 0
    capsys.readouterr()
    assert (explicit_root / "explicit.db").is_file()
    assert not (env_root / "env.db").exists()


def test_api_and_cli_resolve_the_same_configuration(tmp_path: Path, monkeypatch, capsys) -> None:
    root = tmp_path / "same"
    _make_project(root)
    database = root / "custom.db"
    monkeypatch.setenv("ECG_PROJECT_ROOT", str(root))
    monkeypatch.setenv("ECG_DATABASE_PATH", str(database))

    assert main(["config", "--json"]) == 0
    cli_config = json.loads(capsys.readouterr().out)
    api_config = Config.from_env()
    assert cli_config["database_path"] == str(api_config.database_path)
    assert cli_config["project_root"] == str(api_config.project_root)
    recorder = Recorder(api_config)
    assert str(recorder.config.database_path) == cli_config["database_path"]


def test_cli_configuration_errors_are_clear(tmp_path: Path, monkeypatch, capsys) -> None:
    monkeypatch.setenv("ECG_PROJECT_ROOT", str(tmp_path / "does-not-exist"))
    assert main(["status"]) == 2
    error = capsys.readouterr().err
    assert "CONFIGURATION ERROR" in error
    assert "Project root is not a directory" in error
