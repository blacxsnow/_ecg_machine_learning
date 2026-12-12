"""Tests for the Workbench view-only LAN mode."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

WORKBENCH = Path(__file__).resolve().parents[1] / "tools/ecg-workbench"
if not (WORKBENCH / "workbench/app.py").exists():
    pytest.skip(
        "ECG Workbench submodule is not initialised; run tools/setup-workbench.sh",
        allow_module_level=True,
    )
sys.path.insert(0, str(WORKBENCH))

from workbench import app as wb  # noqa: E402


def test_view_only_blocks_validation_and_writes(tmp_path, monkeypatch):
    monkeypatch.setenv("ECG_DATA_DIR", str(tmp_path))
    monkeypatch.setattr(wb, "_VIEW_ONLY", True)
    client = wb.app.test_client()

    config = client.get("/api/config").get_json()
    assert config["view_only"] is True

    assert client.post(
        "/api/config", json={"data_dir": str(tmp_path)}
    ).status_code == 403
    assert client.post(
        "/api/flags", json={"db": "mimic", "record": "1", "flagged": True}
    ).status_code == 403
    assert client.post(
        "/api/review/queue", json={"id": "anything"}
    ).status_code == 403
    assert client.post(
        "/api/review/note", json={"queue_id": "q", "db": "d", "record": "r"}
    ).status_code == 403
    assert client.post(
        "/api/review/lead", json={}
    ).status_code == 403
    assert client.post(
        "/api/review/status", json={}
    ).status_code == 403
    assert client.get("/api/review").status_code == 403

    # Read-only browsing remains available. Queue metadata is empty rather than
    # exposing review data to view-only clients.
    assert client.get("/api/dbs").status_code == 200
    queues = client.get("/api/review/queues")
    assert queues.status_code == 200
    assert queues.get_json()["view_only"] is True
    assert queues.get_json()["queues"] == []


def test_write_mode_reports_view_only_false(tmp_path, monkeypatch):
    monkeypatch.setenv("ECG_DATA_DIR", str(tmp_path))
    monkeypatch.setattr(wb, "_VIEW_ONLY", False)
    client = wb.app.test_client()
    assert client.get("/api/config").get_json()["view_only"] is False
