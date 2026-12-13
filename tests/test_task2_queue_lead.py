"""Tests for MIT-BIH lead selection in the Task 2 queue builder."""

from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "task2_queue", ROOT / "experiments/45_build_task2_review_queue.py")
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def test_choose_mitdb_lead_prefers_mlii():
    assert MODULE.choose_mitdb_lead(["V5", "V2"]) == ("V5", 0)
    assert MODULE.choose_mitdb_lead(["MLII", "V1"]) == ("MLII", 0)
    assert MODULE.choose_mitdb_lead(["V1", "MLII"]) == ("MLII", 1)
    assert MODULE.choose_mitdb_lead([]) == ("MLII", 0)
