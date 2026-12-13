"""Tests for the all-model/all-lead data-generation benchmark helpers."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import numpy as np
import polars as pl
import pytest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "allmodel", ROOT / "experiments/56_all_model_all_lead.py")
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def test_models_use_registered_xqrs_name():
    assert "wfdb_xqrs" in MODULE.MODELS
    assert "xqrs" not in MODULE.MODELS


def test_hr_values_four_definitions():
    times = [0.0, 600.0, 1200.0, 2400.0]
    values = MODULE.hr_values(times)
    assert values["n"] == 4
    assert values["median"] == pytest.approx(100.0)
    assert values["trace"] == pytest.approx((100 + 100 + 50) / 3)
    assert values["low"] == pytest.approx(50.0)
    assert values["high"] == pytest.approx(100.0)


def test_hr_values_requires_two_events():
    assert MODULE.hr_values([100.0])["n"] == 1
    assert "median" not in MODULE.hr_values([100.0])


def test_match_events_is_maximum_cardinality():
    # Nearest-greedy would match ref 0 to pred 1 and leave ref 10 unmatched.
    result = MODULE.match_events([-9.0, 1.0], [0.0, 10.0], tolerance=10.0)
    assert result["tp"] == 2
    assert result["fp"] == 0
    assert result["fn"] == 0
    assert result["mae"] == pytest.approx(9.0)


def test_match_events_minimises_error_and_respects_tolerance():
    result = MODULE.match_events([2.0, 98.0], [0.0, 100.0], tolerance=10.0)
    assert result["tp"] == 2
    assert result["mae"] == pytest.approx(2.0)
    result = MODULE.match_events([100.0], [0.0], tolerance=100.0)
    assert result["tp"] == 1
    result = MODULE.match_events([101.0], [0.0], tolerance=100.0)
    assert result["tp"] == 0 and result["fn"] == 1


def test_pair_qrs_audit_bounds_by_next_onset():
    pairs, audit = MODULE.pair_qrs_audit([100.0, 300.0, 600.0], [250.0, 900.0])
    assert pairs == [(100.0, 250.0), (600.0, 900.0)]
    assert audit["skipped_onsets"] == 1
    assert audit["unused_offsets"] == 0

    pairs, audit = MODULE.pair_qrs_audit([100.0, 200.0], [250.0])
    assert pairs == [(200.0, 250.0)]
    assert audit["skipped_onsets"] == 1
    assert audit["n_pairs"] == 1


def test_pair_qrs_audit_reports_unmatched_offsets():
    pairs, audit = MODULE.pair_qrs_audit([100.0], [250.0, 900.0])
    assert pairs == [(100.0, 250.0)]
    assert audit["unused_offsets"] == 1


def test_select_mimic_rows_is_deterministic_and_order_independent():
    records = pl.DataFrame({
        "subject_id": [2, 2, 1, 1],
        "study_id": [21, 20, 11, 10],
        "file_name": ["b2", "b1", "a2", "a1"],
        "ecg_time": ["2020-02-01", "2020-01-01", "2020-02-01", "2020-01-01"],
        "path": ["p/b2", "p/b1", "p/a2", "p/a1"],
    })
    measurements = pl.DataFrame({"study_id": [21, 20, 11, 10],
                                 "rr_interval": [800.0, 900.0, 700.0, 600.0]})
    first = MODULE.select_mimic_rows(records, measurements, n=2, seed=7)
    second = MODULE.select_mimic_rows(records.reverse(), measurements.reverse(), n=2, seed=7)
    assert first["study_id"].to_list() == second["study_id"].to_list()
    # earliest ecg_time per subject: 10 (a1) and 20 (b1)
    assert sorted(first["study_id"].to_list()) == [10, 20]


def test_select_mimic_rows_respects_seed_for_subset():
    records = pl.DataFrame({
        "subject_id": list(range(10)),
        "study_id": list(range(100, 110)),
        "file_name": [f"f{i}" for i in range(10)],
        "ecg_time": ["2020-01-01"] * 10,
        "path": [f"p/{i}" for i in range(10)],
    })
    measurements = pl.DataFrame({"study_id": list(range(100, 110)),
                                 "rr_interval": [800.0] * 10})
    a = MODULE.select_mimic_rows(records, measurements, n=4, seed=11)
    b = MODULE.select_mimic_rows(records, measurements, n=4, seed=11)
    c = MODULE.select_mimic_rows(records, measurements, n=4, seed=12)
    assert a["study_id"].to_list() == b["study_id"].to_list()
    assert a["study_id"].to_list() != c["study_id"].to_list()


def test_lead_items_limits():
    names = ["i", "ii", "v1"]
    assert MODULE.lead_items(names) == [(0, "i"), (1, "ii"), (2, "v1")]
    assert MODULE.lead_items(names, 2) == [(0, "i"), (1, "ii")]


def test_iter_chunks_respects_record_limit(monkeypatch):
    units = []
    for record in ("a", "b", "c"):
        for offset in (0, 300):
            for lead in ("i", "ii"):
                units.append((record, offset, lead, np.zeros(4), 1.0, [], None, None, {}))

    def fake_units(dataset, max_leads=None):
        yield from units

    monkeypatch.setattr(MODULE, "iter_record_units", fake_units)
    chunks = list(MODULE.iter_chunks("ludb", size=2, max_records=2))
    assert len(chunks) == 1
    assert {unit[0] for unit in chunks[0]} == {"a", "b"}
    assert len(chunks[0]) == 8

    chunks = list(MODULE.iter_chunks("ludb", size=1))
    assert [len({unit[0] for unit in chunk}) for chunk in chunks] == [1, 1, 1]

def test_classify_call_task_statuses():
    base = MODULE.classify_call("wfdb_xqrs", 5, 5, 0, {}, {}, False)
    assert base == {"inference_status": "complete", "detection_status": "events",
                    "delineation_status": "not_applicable"}
    zero = MODULE.classify_call("wfdb_xqrs", 0, 0, 0, {}, {}, False)
    assert zero["detection_status"] == "zero_detection"
    partial = MODULE.classify_call("yolo1d", 4, 0, 4,
                                   {"n_pairs": 4, "skipped_onsets": 1, "unused_offsets": 0},
                                   {}, False)
    assert partial["detection_status"] == "events"
    assert partial["delineation_status"] == "partial"
    failed = MODULE.classify_call("openecg", 2, 0, 2, {"n_pairs": 1},
                                  {"rpeak_error": "RuntimeError"}, False)
    assert failed["detection_status"] == "failed"
    crashed = MODULE.classify_call("openecg", 0, 0, 0, {}, {}, True)
    assert crashed == {"inference_status": "failed", "detection_status": "failed",
                       "delineation_status": "failed"}


def test_build_provenance_is_deterministic_and_complete():
    first = MODULE.build_provenance(["ludb"])
    second = MODULE.build_provenance(["ludb"])
    assert first["config_id"] == second["config_id"]
    assert len(first["config_id"]) == 16
    assert set(first["models"]) == set(MODULE.MODELS)
    assert first["window_ms"] == MODULE.WINDOW_MS
    assert first["device"] in {"cpu", "cuda"}

def test_flatline_run_fraction():
    assert MODULE.flatline_run_fraction(np.zeros(500), 500.0) == pytest.approx(1.0)
    t = np.linspace(0, 1, 500)
    assert MODULE.flatline_run_fraction(np.sin(2 * np.pi * 2 * t), 500.0) < 0.1
    values = np.r_[np.zeros(100), np.arange(1, 401)]
    assert MODULE.flatline_run_fraction(values, 500.0) == pytest.approx(100 / 500)


def test_mimic_hr_uses_single_machine_reference():
    metrics, reference = MODULE.hr_metric_pairs("mimic")
    assert metrics == [("median", "machine_hr")]
    assert reference == "machine_hr"
    metrics, reference = MODULE.hr_metric_pairs("incart")
    assert reference == "reference_beats"
    assert {name for name, _ in metrics} == {"median", "trace", "low", "high"}

def test_run_scope_signature_changes_with_scope():
    a = MODULE.run_scope_signature(["ludb"], 1, 2, 3, list(MODULE.MODELS[:3]))
    b = MODULE.run_scope_signature(["ludb"], 1, 2, 3, list(MODULE.MODELS[:3]))
    c = MODULE.run_scope_signature(["ludb"], 10, 2, 3, list(MODULE.MODELS[:3]))
    d = MODULE.run_scope_signature(["ludb"], 1, 2, 2, list(MODULE.MODELS[:2]))
    assert a == b
    assert a != c and a != d
