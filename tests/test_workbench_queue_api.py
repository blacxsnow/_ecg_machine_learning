"""Tests for Workbench queue-directory selection and queue notes."""

from __future__ import annotations

import csv
import json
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
from workbench import review  # noqa: E402


def _write_queue(path: Path, records: list[str]) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=["db", "record", "lead", "lead_index", "note", "priority"],
        )
        writer.writeheader()
        for record in records:
            writer.writerow({
                "db": "mimic", "record": record, "lead": "II", "lead_index": "1",
                "note": f"default {record}", "priority": "1",
            })


def test_queue_api_selector_and_note(tmp_path, monkeypatch):
    queue_dir = tmp_path / "queues"
    queue_dir.mkdir()
    _write_queue(queue_dir / "task_a.queue", ["1"])
    _write_queue(queue_dir / "task_b.queue", ["2"])
    events_path = queue_dir / "task_a.events.json"
    events_path.write_text(json.dumps({
        "mimic::1::0": {"consensus2": [1000.0, 2000.0], "xqrs": [1005.0]}
    }), encoding="utf-8")
    (queue_dir / "index.json").write_text(json.dumps({
        "default": "task_a",
        "queues": [
            {"id": "task_a", "label": "Task A", "file": "task_a.queue",
             "events": "task_a.events.json"},
            {"id": "task_b", "label": "Task B", "file": "task_b.queue"},
        ],
    }), encoding="utf-8")
    monkeypatch.setenv("ECG_REVIEW_QUEUE_DIR", str(queue_dir))
    monkeypatch.delenv("ECG_REVIEW_QUEUE", raising=False)
    monkeypatch.setenv("ECG_QUEUE_NOTES", str(tmp_path / "queue_notes.json"))
    monkeypatch.setenv("ECG_REVIEW_STATUS", str(tmp_path / "status.json"))
    monkeypatch.setenv("ECG_LEAD_DECISIONS", str(tmp_path / "leads.json"))
    monkeypatch.setattr(review, "_ACTIVE_QUEUE", None)
    review._QUEUE_CACHE.clear()

    client = wb.app.test_client()
    queues = client.get("/api/review/queues").get_json()
    assert queues["active_id"] == "task_a"
    assert [item["label"] for item in queues["queues"]] == ["Task A", "Task B"]

    payload = client.get("/api/review", query_string={"limit": 1}).get_json()
    assert payload["queue_id"] == "task_a"
    assert payload["queue_label"] == "Task A"
    assert payload["rows"][0]["note"] == "default 1"

    response = client.post("/api/review/note", json={
        "queue_id": "task_a", "db": "mimic", "record": "1", "lead": "II",
        "note": "queue context",
    })
    assert response.status_code == 200
    payload = client.get("/api/review", query_string={"limit": 1}).get_json()
    assert payload["rows"][0]["note"] == "queue context"

    assert client.post("/api/review/queue", json={"id": "task_b"}).status_code == 200
    payload = client.get("/api/review", query_string={"limit": 1}).get_json()
    assert payload["queue_id"] == "task_b"
    assert payload["rows"][0]["note"] == "default 2"

    review.set_active_queue("task_a")
    wb._queue_event_cache.clear()
    events = wb._queue_events("mimic", "1", 0)
    assert events["consensus2"] == [1000.0, 2000.0]
    assert events["xqrs"] == [1005.0]
