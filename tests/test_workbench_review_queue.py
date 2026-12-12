"""Tests for the Workbench review-queue bridge."""

from __future__ import annotations

import csv
import sys
from pathlib import Path

import pytest

WORKBENCH = Path(__file__).resolve().parents[1] / "tools/ecg-workbench"
if not (WORKBENCH / "workbench/review.py").exists():
    pytest.skip(
        "ECG Workbench submodule is not initialised; run tools/setup-workbench.sh",
        allow_module_level=True,
    )
sys.path.insert(0, str(WORKBENCH))

from workbench import review  # noqa: E402


def test_review_queue_filters_and_tracks_status(tmp_path, monkeypatch):
    queue = tmp_path / "queue.csv"
    status = tmp_path / "status.json"
    rows = [
        {
            "db": "chapman",
            "record": "WFDBRecords/01/014/JS00459",
            "lead": "V6",
            "lead_index": "11",
            "flags": "flatline",
            "priority": "1",
        },
        {
            "db": "ikem",
            "record": "100363",
            "lead": "V5",
            "lead_index": "4",
            "flags": "extreme_amplitude",
            "priority": "0",
        },
    ]
    with queue.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    monkeypatch.setenv("ECG_REVIEW_QUEUE", str(queue))
    monkeypatch.setenv("ECG_REVIEW_STATUS", str(status))
    monkeypatch.setenv("ECG_LEAD_DECISIONS", str(tmp_path / "leads.json"))
    review._QUEUE_CACHE.clear()
    review._DECISION_CACHE.clear()

    path, loaded = review.load_queue()
    assert path == queue
    assert len(loaded) == 2
    assert [row["db"] for row in review.filter_queue(loaded, priority=True)] == ["chapman"]

    review.set_review_status("chapman", "WFDBRecords/01/014/JS00459", "reviewed")
    selected = review.filter_queue(loaded, status="unreviewed")
    assert [row["db"] for row in selected] == ["ikem"]

    stats = review.queue_stats(loaded)
    assert stats["reviewed"] == 1
    assert stats["priority_done"] == 1

    review._QUEUE_CACHE.clear()
    review._DECISION_CACHE.clear()


def test_lead_decision_and_augmented_flag(tmp_path, monkeypatch):
    monkeypatch.setenv("ECG_LEAD_DECISIONS", str(tmp_path / "leads.json"))
    available = [
        "I", "II", "III", "aVR", "aVL", "aVF",
        "V1", "V2", "V3", "V4", "V5", "V6",
    ]
    review.set_lead_decision(
        "chapman", "WFDBRecords/01/014/JS00459", "III", 2,
        flags="flatline", decision="exclude",
        available_leads=available, flagged_leads=["III"],
        auto_status="confirmed", confirmed=True,
    )
    entry = review.lead_decision_entries()[
        "chapman::WFDBRecords/01/014/JS00459::#2"
    ]
    assert entry["augmented"] is True
    assert "I and II" in entry["augment_reason"]

    review.set_lead_decision(
        "chapman", "WFDBRecords/01/014/JS00459", "I", 0,
        flags="", decision="exclude",
        available_leads=available, flagged_leads=["III"],
        auto_status="unknown", confirmed=True,
    )
    entry = review.lead_decision_entries()[
        "chapman::WFDBRecords/01/014/JS00459::#2"
    ]
    assert entry["augmented"] is False
    assert "source lead I is excluded" in entry["augment_reason"]

def test_queue_directory_registry_and_notes(tmp_path, monkeypatch):
    queue_dir = tmp_path / "queues"
    queue_dir.mkdir()
    queue_a = queue_dir / "task_a.queue"
    queue_b = queue_dir / "task_b.queue"
    for path, record in ((queue_a, "1"), (queue_b, "2")):
        with path.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(
                handle,
                fieldnames=["db", "record", "lead", "lead_index", "note", "priority"],
            )
            writer.writeheader()
            writer.writerow({
                "db": "mimic", "record": record, "lead": "II", "lead_index": "1",
                "note": f"default note {record}", "priority": "1",
            })
    (queue_dir / "index.json").write_text(
        '{"default":"task_a","queues":['
        '{"id":"task_a","label":"Task A","file":"task_a.queue"},'
        '{"id":"task_b","label":"Task B","file":"task_b.queue"}]}',
        encoding="utf-8",
    )
    monkeypatch.setenv("ECG_REVIEW_QUEUE_DIR", str(queue_dir))
    monkeypatch.delenv("ECG_REVIEW_QUEUE", raising=False)
    monkeypatch.setenv("ECG_QUEUE_NOTES", str(tmp_path / "queue_notes.json"))
    monkeypatch.setattr(review, "_ACTIVE_QUEUE", None)
    review._QUEUE_CACHE.clear()

    entries = review.queue_registry()
    assert [(entry["id"], entry["label"]) for entry in entries] == [
        ("task_a", "Task A"), ("task_b", "Task B")
    ]
    meta = review.active_queue_meta()
    assert meta["id"] == "task_a"
    path, rows = review.load_queue()
    assert path == queue_a
    assert rows[0]["queue_id"] == "task_a"
    assert rows[0]["note"] == "default note 1"

    review.set_queue_note("task_a", "mimic", "1", "II", "review context")
    review._QUEUE_CACHE.clear()
    _, rows = review.load_queue()
    assert rows[0]["note"] == "review context"

    review.set_active_queue("task_b")
    path, rows = review.load_queue()
    assert path == queue_b
    assert rows[0]["note"] == "default note 2"

