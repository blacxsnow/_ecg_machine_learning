"""Tests for the all-lead fusion benchmark helpers."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "alllead", ROOT / "experiments/52_alllead_fusion_benchmark.py")
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def test_select_records_is_deterministic_and_disjoint():
    if not MODULE.ds.incart_records():
        pytest.skip("INCART records are not available in this checkout")
    first = MODULE.select_records("incart")
    second = MODULE.select_records("incart")
    assert first == second
    assert len(first) == MODULE.N_RECORDS
    assert len({row["record"] for row in first}) == MODULE.N_RECORDS
    splits = [row["split"] for row in first]
    assert splits.count("fit") == MODULE.SPLITS[0]
    assert splits.count("val") == MODULE.SPLITS[1]
    assert splits.count("test") == MODULE.SPLITS[2]
    assert set(splits) == {"fit", "val", "test"}


def test_cluster_events_chains_and_preserves_provenance():
    events = [
        {"time_ms": 100.0, "lead": "I", "base_model": "xqrs", "kind": "rpeak"},
        {"time_ms": 180.0, "lead": "II", "base_model": "xqrs", "kind": "rpeak"},
        {"time_ms": 260.0, "lead": "V1", "base_model": "xqrs", "kind": "rpeak"},
        {"time_ms": 500.0, "lead": "II", "base_model": "xqrs", "kind": "rpeak"},
    ]
    fused = MODULE.cluster_events(events, tolerance=100.0)
    assert len(fused) == 2
    assert fused[0]["n_leads"] == 3
    assert fused[0]["leads"] == "I|II|V1"
    assert fused[0]["n_events"] == 3
    assert fused[0]["spread_ms"] == pytest.approx(160.0)
    assert fused[0]["span_flagged"] is True
    assert fused[1]["n_leads"] == 1


def test_cluster_events_is_strict_about_tolerance_boundary():
    events = [
        {"time_ms": 0.0, "lead": "I", "base_model": "xqrs", "kind": "rpeak"},
        {"time_ms": 100.0, "lead": "II", "base_model": "xqrs", "kind": "rpeak"},
        {"time_ms": 201.0, "lead": "V1", "base_model": "xqrs", "kind": "rpeak"},
    ]
    fused = MODULE.cluster_events(events, tolerance=100.0)
    assert len(fused) == 2
    assert fused[0]["n_leads"] == 2


def test_match_events_one_to_one_and_tolerance():
    refs = [1000.0, 1800.0, 2600.0]
    result = MODULE.match_events([1005.0, 1005.0, 1810.0, 2610.0], refs, tolerance=100.0)
    assert result["tp"] == 3
    assert result["fp"] == 1
    assert result["fn"] == 0
    result = MODULE.match_events([1101.0], refs, tolerance=100.0)
    assert result["tp"] == 0
    assert result["fp"] == 1
    assert result["fn"] == 3


def test_consensus_counts_base_models_once():
    clusters = [
        {"time_ms": 500.0, "models": "openecg", "leads": "II", "n_leads": 1, "weight": 1.0},
        {"time_ms": 900.0, "models": "openecg|xqrs", "leads": "II|V1", "n_leads": 2, "weight": 2.0},
        {"time_ms": 1300.0, "models": "xqrs", "leads": "V1", "n_leads": 1, "weight": 1.0},
    ]
    cons2 = MODULE.consensus_from(clusters, 2)
    assert [round(c["time_ms"]) for c in cons2] == [900]
    assert cons2[0]["n_leads"] == 2
    assert cons2[0]["n_models"] == 2
    cons1 = MODULE.consensus_from(clusters, 1)
    assert len(cons1) == 3
    lead2 = MODULE.consensus_from(clusters, 1, min_leads=2)
    assert [round(c["time_ms"]) for c in lead2] == [900]


def test_pair_qrs_and_alpha_mapping():
    pairs = MODULE.pair_qrs([100.0, 500.0], [220.0, 620.0])
    assert pairs == [(100.0, 220.0), (500.0, 620.0)]
    assert MODULE.pair_qrs([100.0], [1000.0]) == []  # duration out of range
    fit = {"lead_median": {"ii": 0.4}, "pooled_median": 0.35}
    assert MODULE.alpha_for("II", fit) == pytest.approx(0.4)
    assert MODULE.alpha_for("mlii", fit) == pytest.approx(0.4)
    assert MODULE.alpha_for("V9", fit) == pytest.approx(0.35)


def test_lead_quality_flat_lead_is_zero():
    assert MODULE.lead_quality(np.zeros(256), 256.0) == 0.0
    t = np.linspace(0, 1, 256)
    clean = np.sin(2 * np.pi * 1.2 * t)
    noisy = clean + 0.5 * np.random.default_rng(0).standard_normal(clean.size)
    assert MODULE.lead_quality(clean, 256.0) > MODULE.lead_quality(noisy, 256.0)


def test_hr_from_median_rr():
    times = [0.0, 800.0, 1600.0, 2400.0]
    assert MODULE.hr_from_median_rr(times) == pytest.approx(75.0)
    assert MODULE.hr_from_median_rr([0.0, 800.0]) is None

def test_cluster_events_flags_span_beyond_tolerance():
    # 0/90/180: consecutive gaps are within tolerance, total span is not.
    events = [
        {"time_ms": 0.0, "lead": "I", "base_model": "xqrs", "kind": "rpeak"},
        {"time_ms": 90.0, "lead": "II", "base_model": "xqrs", "kind": "rpeak"},
        {"time_ms": 180.0, "lead": "V1", "base_model": "xqrs", "kind": "rpeak"},
    ]
    fused = MODULE.cluster_events(events, tolerance=100.0)
    assert len(fused) == 1
    assert fused[0]["spread_ms"] == pytest.approx(180.0)
    assert fused[0]["span_flagged"] is True

def test_read_done_includes_zero_event_calls(tmp_path):
    path = tmp_path / "done.csv"
    path.write_text(
        "dataset,record,offset_s,lead,model,status,n_events,runtime_ms\n"
        "incart,I01,0,II,xqrs,ok,0,10.0\n"
        "incart,I01,0,II,openecg,ok,9,12.0\n")
    keys = MODULE.read_done(path)
    assert ("incart", "I01", 0, "II", "xqrs") in keys
    assert len(keys) == 2
