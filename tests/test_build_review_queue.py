"""Tests for the review-queue builder helpers."""

from __future__ import annotations

import importlib.util
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = PROJECT_ROOT / "experiments" / "33_build_review_queue.py"

spec = importlib.util.spec_from_file_location("build_review_queue", SCRIPT)
assert spec and spec.loader
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def test_flagged_lead_union_and_names():
    row = {
        "rail_leads": "0",
        "nonfinite_leads": "2",
        "flatline_leads": "9|11",
    }
    indices = module._lead_indices(row)
    assert indices == [0, 2, 9, 11]
    assert module._lead_names("chapman", indices) == ["I", "III", "V4", "V6"]
    assert module._lead_names("isp", [0, 2, 9]) == ["i", "iii", "v4"]


def test_flagged_lead_names_are_empty_for_variable_lead_datasets():
    assert module._lead_names("mitdb", [0, 1]) == []


def test_queue_has_flagged_lead_columns():
    assert "flagged_leads" in module.QUEUE_FIELDS
    assert "flagged_lead_indices" in module.QUEUE_FIELDS


def test_priority_flag_union_matches_audit_definition():
    priority = module.PRIORITY_FLAGS
    assert "flatline" in priority
    assert "digital_rail" in priority
    assert "extreme_amplitude" not in priority
    assert "outlier_max_p2p" not in priority
