"""Tests for the multi-model ventricular localisation helpers."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = PROJECT_ROOT / "experiments" / "40_ventricular_localisation.py"
spec = importlib.util.spec_from_file_location("ventricular_localisation", SCRIPT)
assert spec and spec.loader
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def test_pair_intervals_and_unpaired():
    pairs, unpaired_on, unpaired_off = module.pair_intervals(
        [100.0, 900.0], [160.0, 960.0, 1200.0]
    )
    assert pairs == [(100.0, 160.0), (900.0, 960.0)]
    assert unpaired_on == 0
    assert unpaired_off == 1


def test_cluster_by_time_and_match_events():
    events = [{"time_ms": value} for value in (100, 120, 500, 520, 900)]
    clusters = module.cluster_by_time(events, 50.0)
    assert [len(cluster) for cluster in clusters] == [2, 2, 1]

    stats = module.match_events([100.0, 300.0, 500.0], [110.0, 500.0, 800.0], 50.0)
    assert stats["tp"] == 2
    assert stats["fp"] == 1
    assert stats["fn"] == 1
    assert abs(stats["sensitivity"] - 2 / 3) < 1e-9


def test_rr_hr_and_edge_policies():
    times = [100.0, 900.0, 1700.0, 2500.0]
    stats = module.rr_hr(times, 3000.0, "all")
    assert stats["n_rr"] == 3
    assert abs(stats["rr_median_s"] - 0.8) < 1e-9
    assert abs(stats["hr_from_median_rr"] - 75.0) < 1e-9
    assert abs(stats["trace_time_average_hr"] - 80.0) < 1e-9

    dropped = module.rr_hr(times, 3000.0, "drop_edges")
    assert dropped["n_rr"] == 1
    assert abs(dropped["trace_time_average_hr"] - 40.0) < 1e-9

    trimmed = module.rr_hr(times, 3000.0, "trim_0_5s")
    assert trimmed["n_events"] == 3
    assert trimmed["n_rr"] == 2

    short = module.rr_hr([0.0, 100.0, 200.0], 1000.0, "all")
    assert "frequent_rr_below_0.30s" in short["flags"]


def test_fuse_and_reconcile_across_leads_and_models():
    raw = []
    for lead in ("i", "ii"):
        for time in (1000.0, 2000.0):
            raw.append({
                "dataset": "demo",
                "record": "r1",
                "lead": lead,
                "model": "wfdb_xqrs",
                "family": "wfdb_xqrs",
                "base_model": "xqrs",
                "kind": "rpeak",
                "time_ms": time,
                "onset_ms": "",
                "offset_ms": "",
                "duration_ms": "",
                "confidence": "",
                "qc_flags": "",
            })
    for lead in ("i", "ii"):
        raw.append({
            "dataset": "demo",
            "record": "r1",
            "lead": lead,
            "model": "yolo1d",
            "family": "yolo1d_est",
            "base_model": "yolo1d",
            "kind": "qrs_estimate",
            "time_ms": 2010.0,
            "onset_ms": 1960.0,
            "offset_ms": 2060.0,
            "duration_ms": 100.0,
            "confidence": "",
            "qc_flags": "",
        })
    fused = module.fuse_per_model(raw)
    assert len([row for row in fused if row["family"] == "wfdb_xqrs"]) == 2
    assert len([row for row in fused if row["family"] == "yolo1d_est"]) == 1

    reconciled = module.reconcile(fused)
    strategies = {row["strategy"] for row in reconciled}
    assert {"xqrs", "yolo_est", "union"} <= strategies
    consensus = [row for row in reconciled if row["strategy"] == "consensus2"]
    assert len(consensus) == 1
    assert abs(consensus[0]["time_ms"] - 2007.5) < 10.0


def test_alpha_for_lead_mapping():
    fit = {"pooled_median": 0.43, "lead_median": {"ii": 0.47, "v5": 0.47}}
    assert module.alpha_for("MLII", fit) == 0.47
    assert module.alpha_for("V5", fit) == 0.47
    assert module.alpha_for("unknown", fit) == 0.43

def test_focus_target_and_window():
    consensus = [0.5, 1.5, 2.5, 3.5, 4.5, 5.5, 6.5]
    target = module.choose_focus_target(consensus, 7.0)
    assert target == 3.5

    boundary = {
        "T_offset": [0.9, 1.9, 2.9, 3.86, 4.9],
        "P_onset": [0.25, 1.25, 2.25, 3.25, 4.26, 5.27],
    }
    start, end, mode = module.focus_window(target, consensus, boundary, 7.0)
    assert mode == "T-end -> P-onset"
    assert abs(start - (2.9 - 0.02)) < 1e-9
    assert abs(end - (4.26 + 0.02)) < 1e-9
    assert start < target < end

    # Missing boundaries fall back to RR midpoints.
    start, end, mode = module.focus_window(target, consensus, {}, 7.0)
    assert mode == "RR midpoints"
    assert abs(start - 2.98) < 1e-9
    assert abs(end - 4.02) < 1e-9

