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
    review._QUEUE_CACHE.clear()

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
