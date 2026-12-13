"""Tests for the per-unit evaluation helpers."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "per_unit", ROOT / "experiments/58_build_event_level_evaluation.py")
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def test_standard_lead_mapping():
    assert MODULE.standard_lead("MLII") == "II"
    assert MODULE.standard_lead("ml ii") == "II"
    assert MODULE.standard_lead("AVR") == "aVR"
    assert MODULE.standard_lead("avf") == "aVF"
    assert MODULE.standard_lead("v3") == "V3"
    assert MODULE.standard_lead("V6") == "V6"
    assert MODULE.standard_lead("II") == "II"


def test_unit_id_is_stable_and_distinct():
    a = MODULE.unit_id("incart", "I01@0s", "II", "openecg", "qrs_estimate")
    b = MODULE.unit_id("incart", "I01@0s", "II", "openecg", "qrs_estimate")
    c = MODULE.unit_id("incart", "I01@0s", "II", "openecg", "rpeak")
    assert a == b and len(a) == 16
    assert a != c


def test_hr_stats_median_and_variants():
    values = [0.0, 600.0, 1200.0, 2400.0]
    stats = MODULE.hr_stats(values)
    assert stats["n"] == 4
    assert stats["median"] == pytest.approx(100.0)
    assert stats["low"] == pytest.approx(50.0)


def test_signal_quality_reports_flatline():
    qc = MODULE.signal_quality(np.zeros(500), 500.0, "mV", 1.0, "test", "none")
    assert qc["p2p"] == 0.0
    assert qc["flatline_fraction"] == pytest.approx(1.0)
    assert qc["nonfinite_samples"] == 0


def test_aggregate_sums_and_hr_metrics():
    rows = [
        {"dataset": "ludb", "model": "x", "n_ref": 2, "n_pred": 3, "tp": 2, "fp": 1, "fn": 0,
         "hr_error_abs": 1.0, "hr_error": 1.0},
        {"dataset": "ludb", "model": "x", "n_ref": 2, "n_pred": 1, "tp": 1, "fp": 0, "fn": 1,
         "hr_error_abs": 3.0, "hr_error": -3.0},
    ]
    out = MODULE._aggregate(rows, ("dataset", "model"))
    assert len(out) == 1
    agg = out[0]
    assert (agg["n_ref"], agg["n_pred"], agg["tp"], agg["fp"], agg["fn"]) == (4, 4, 3, 1, 1)
    assert agg["sensitivity"] == pytest.approx(0.75)
    assert agg["hr_mae"] == pytest.approx(2.0)
    assert agg["hr_bias"] == pytest.approx(-1.0)


def test_aggregate_no_reference_has_no_detection_scores():
    rows = [
        {"dataset": "ptbxl", "model": "x", "n_ref": 0, "n_pred": 4, "tp": 0, "fp": 0, "fn": 0,
         "n_outside_window": 2, "hr_error_abs": 2.0, "hr_error": 2.0},
    ]
    agg = MODULE._aggregate(rows, ("dataset", "model"))[0]
    assert agg["n_pred"] == 4
    assert agg["n_outside_window"] == 2
    assert agg["sensitivity"] is None and agg["ppv"] is None and agg["f1"] is None
    assert agg["hr_mae"] == pytest.approx(2.0)
