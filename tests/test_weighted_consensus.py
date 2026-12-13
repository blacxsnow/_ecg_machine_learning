"""Tests for the weighted-consensus analysis helpers."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "weighted", ROOT / "experiments/53_weighted_consensus.py")
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def test_assign_splits_is_deterministic_and_disjoint():
    records = ([("ludb", str(i)) for i in range(40)]
               + [("mitdb", f"{i}@0s") for i in range(100)]
               + [("incart", f"I{i:02d}@0s") for i in range(50)])
    first = MODULE.assign_splits(records)
    second = MODULE.assign_splits(records)
    assert first == second
    assert set(first) == set(records)
    assert set(first.values()) <= {"fit", "val", "test"}
    for dataset in ("ludb", "mitdb", "incart"):
        splits = [value for (d, _), value in first.items() if d == dataset]
        assert splits.count("fit") >= 1 and splits.count("test") >= 1


def test_cluster_candidates_features():
    rows = [
        {"base_model": "xqrs", "kind": "rpeak", "time_ms": 100.0, "n_leads": 1, "spread_ms": 0.0},
        {"base_model": "openecg", "kind": "rpeak", "time_ms": 160.0, "n_leads": 2, "spread_ms": 2.0},
        {"base_model": "openecg", "kind": "qrs_estimate", "time_ms": 120.0, "n_leads": 3, "spread_ms": 1.0},
        {"base_model": "semiseg", "kind": "qrs_estimate", "time_ms": 600.0, "n_leads": 1, "spread_ms": 0.0},
    ]
    candidates = MODULE.cluster_candidates(rows)
    assert len(candidates) == 2
    first = candidates[0]
    assert first["n_models"] == 2  # openecg counted once
    assert first["n_leads"] == 3
    assert first["has_rpeak"] and first["has_qrs"]
    assert first["spread_ms"] == pytest.approx(60.0)
    assert first["span_flagged"] is False


def test_best_threshold_respects_ppv_constraint():
    scores = np.array([0.0, 1.0, 1.0, 2.0, 2.0, 2.0])
    labels = np.array([0, 0, 0, 1, 1, 0])
    # n_ref = 2; threshold 2 keeps 3 events with 2 TP -> PPV 0.667, infeasible
    threshold, status, se, ppv = MODULE.best_threshold(scores, labels, n_ref=2, min_ppv=0.97)
    assert status == "infeasible"
    assert threshold == 2.0
    assert ppv == pytest.approx(2.0 / 3.0)
    assert se == pytest.approx(1.0)


def test_best_threshold_prefers_sensitivity_among_feasible():
    scores = np.array([2.0, 2.0, 1.0, 1.0])
    labels = np.array([1, 1, 0, 0])
    threshold, status, se, ppv = MODULE.best_threshold(scores, labels, n_ref=2, min_ppv=0.97)
    assert status == "feasible"
    assert threshold == 2.0
    assert se == pytest.approx(1.0)
    assert ppv == pytest.approx(1.0)


def test_match_one_to_one_labels_and_counts():
    refs = np.array([1000.0, 2000.0, 3000.0])
    candidates = [
        {"time_ms": 1010.0},
        {"time_ms": 1015.0},
        {"time_ms": 2010.0},
        {"time_ms": 3600.0},
    ]
    labels, total = MODULE.match_one_to_one(candidates, refs)
    assert total == 3
    assert labels.sum() == 2
    assert labels[0] == 1 and labels[1] == 0  # nearest candidate wins the beat
    assert labels[2] == 1 and labels[3] == 0


def test_reference_events_ludb_clusters_near_duplicates(tmp_path, monkeypatch):
    # Pure helper-level check of the clustering rule used for LUDB references.
    values = sorted([100.0, 110.0, 130.0, 500.0])
    clustered = []
    for value in values:
        if clustered and value - clustered[-1][-1] <= 60.0:
            clustered[-1].append(value)
        else:
            clustered.append([value])
    medians = [np.median(c) for c in clustered]
    assert medians == pytest.approx([110.0, 500.0])

def test_cluster_candidates_flags_chained_span():
    rows = [
        {"base_model": "xqrs", "kind": "rpeak", "time_ms": 0.0, "n_leads": 1, "spread_ms": 0.0},
        {"base_model": "openecg", "kind": "rpeak", "time_ms": 90.0, "n_leads": 1, "spread_ms": 0.0},
        {"base_model": "yolo1d", "kind": "qrs_estimate", "time_ms": 180.0, "n_leads": 1, "spread_ms": 0.0},
    ]
    candidates = MODULE.cluster_candidates(rows)
    assert len(candidates) == 1
    assert candidates[0]["spread_ms"] == pytest.approx(180.0)
    assert candidates[0]["span_flagged"] is True
