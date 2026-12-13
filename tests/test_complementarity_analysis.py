"""Tests for the complementarity analysis helpers."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import numpy as np
import polars as pl
import pytest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "complementarity", ROOT / "experiments/59_complementarity_analysis.py")
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def test_cluster_times_single_link_and_median():
    assert MODULE.cluster_times([0.0, 50.0, 200.0, 250.0], 100.0) == [25.0, 225.0]
    assert MODULE.cluster_times([], 100.0) == []
    assert MODULE.cluster_times([10.0], 100.0) == [10.0]


def test_cluster_times_chains_within_tolerance():
    # 0-90-180 chains under single-link at 100 ms.
    assert MODULE.cluster_times([0.0, 90.0, 180.0], 100.0) == [90.0]


def test_detection_metrics_handles_empty_denominators():
    assert MODULE.detection_metrics(0, 0, 0) == {
        "sensitivity": None, "ppv": None, "f1": None}
    metrics = MODULE.detection_metrics(8, 1, 2)
    assert metrics["sensitivity"] == pytest.approx(0.8)
    assert metrics["ppv"] == pytest.approx(8 / 9)
    assert metrics["f1"] == pytest.approx(16 / 19)


def test_ratio():
    assert MODULE.ratio(1, 4) == 0.25
    assert MODULE.ratio(1, 0) is None


def test_metric_functions_are_nan_safe():
    tp = np.array([0.0, 2.0])
    fp = np.array([0.0, 0.0])
    fn = np.array([0.0, 1.0])
    f1 = MODULE.metric_f1(tp, fp, fn)
    assert np.isnan(f1[0])
    assert f1[1] == pytest.approx(0.8)


def test_record_level_performance_groups_and_labels():
    frame = pl.DataFrame({
        "dataset": ["ludb", "ludb"],
        "evaluation_record_id": ["r1", "r1"],
        "native_record": ["r1", "r1"],
        "lead_standard": ["I", "I"],
        "model": ["yolo1d", "openecg"],
        "stream": ["qrs_estimate", "qrs_estimate"],
        "n_ref": [10, 10],
        "n_pred": [10, 11],
        "tp": [9, 10],
        "fp": [1, 1],
        "fn": [1, 0],
    })
    out = MODULE.record_level_performance("ludb", frame)
    assert out.height == 2
    labels = set(out["stream_label"].to_list())
    assert labels == {"YOLO/Q", "OpenECG/Q"}
    yolo = out.filter(pl.col("stream_label") == "YOLO/Q").row(0, named=True)
    assert yolo["f1"] == pytest.approx(18 / 20)


def test_records_matrix_single_key():
    rows = [
        {"native_record": "a", "tp": 1, "fp": 2, "fn": 3},
        {"native_record": "a", "tp": 4, "fp": 5, "fn": 6},
        {"native_record": "b", "tp": 7, "fp": 8, "fn": 9},
    ]
    matrix = MODULE.records_matrix("ludb", ["a", "b"], rows,
                                   ("native_record",), ("tp", "fp", "fn"))
    assert matrix.shape == (2, 3)
    assert matrix[0].tolist() == [5.0, 7.0, 9.0]
    assert matrix[1].tolist() == [7.0, 8.0, 9.0]
