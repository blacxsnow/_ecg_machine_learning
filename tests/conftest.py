"""Shared pytest fixtures.  All tests use temporary databases."""

from __future__ import annotations

from pathlib import Path

import pytest

from recorder.config import Config
from recorder.recorder import Recorder


@pytest.fixture
def project_root(tmp_path: Path) -> Path:
    root = tmp_path / "project"
    root.mkdir()
    return root


@pytest.fixture
def config(project_root: Path) -> Config:
    return Config.create(project_root=project_root)


@pytest.fixture
def recorder(config: Config) -> Recorder:
    instance = Recorder(
        config, actor="researcher", actor_type="RESEARCHER"
    )
    instance.initialize()
    return instance


@pytest.fixture
def coder(config: Config) -> Recorder:
    instance = Recorder(
        config, actor="coder_agent", actor_type="CODER_AGENT"
    )
    instance.initialize()
    return instance


@pytest.fixture
def sample_file(project_root: Path) -> Path:
    path = project_root / "results" / "tables" / "sample.csv"
    path.parent.mkdir(parents=True)
    path.write_text("a,b\n1,2\n", encoding="utf-8")
    return path
