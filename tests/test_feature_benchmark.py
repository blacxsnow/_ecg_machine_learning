"""Tests for the ECG feature-detection benchmark utilities."""

from __future__ import annotations

import numpy as np
import pytest

from ecg_ml.feature_bench import datasets as ds
from ecg_ml.feature_bench import metrics as fm


def test_match_times_one_to_one_tolerance() -> None:
    result = fm.match_times([100.0, 200.0, 500.0], [105.0, 300.0], 10.0)
    assert result["tp"] == 1
    assert result["fp"] == 2
    assert result["fn"] == 1
    assert result["matches"][0][2] == -5.0


def test_match_times_no_reference() -> None:
    result = fm.match_times([100.0], [], 10.0)
    assert result["tp"] == 0
    assert result["fp"] == 1
    assert result["fn"] == 0


def test_rr_qc_regular_and_boundary_exclusion() -> None:
    peaks = [0.0, 800.0, 1600.0, 2400.0, 3200.0]
    qc = fm.rr_qc(peaks)
    assert qc["n_peaks"] == 5
    assert qc["rr_count"] == 2
    assert qc["rr_median_s"] == 0.8
    assert qc["hr_median"] == 75.0
    assert "insufficient_peaks" not in qc["flags"]


def test_rr_qc_flags_duplicate_and_abrupt() -> None:
    peaks = [0.0, 100.0, 110.0, 1000.0, 3000.0]
    qc = fm.rr_qc(peaks)
    assert "duplicate_or_near_duplicate" in qc["flags"]
    assert "abrupt_rr_change" in qc["flags"] or "rr_outside_physiological_limits" in qc["flags"]


def test_delineation_qc() -> None:
    features = {
        "P_onset": [100.0, 900.0],
        "P_offset": [180.0, 980.0],
        "QRS_onset": [200.0, 1000.0],
        "QRS_offset": [300.0, 1100.0],
        "T_onset": [350.0, 1150.0],
        "T_offset": [550.0, 1350.0],
    }
    qc = fm.delineation_qc(features, 2000.0)
    assert qc["n_p"] == 2
    assert qc["n_qrs"] == 2
    assert qc["qrs_duration_median_ms"] == 100.0
    assert "qrs_duration_outside_limits" not in qc["flags"]


def test_delineation_qc_flags_bad_duration() -> None:
    features = {
        "P_onset": [100.0],
        "P_offset": [400.0],
        "QRS_onset": [500.0],
        "QRS_offset": [900.0],
        "T_onset": [950.0],
        "T_offset": [1000.0],
    }
    qc = fm.delineation_qc(features, 2000.0)
    assert "qrs_duration_outside_limits" in qc["flags"]
    assert "p_duration_outside_limits" in qc["flags"]


def test_pairwise_boundary_agreement_returns_f1() -> None:
    result = fm.pairwise_boundary_agreement([100.0, 200.0], [105.0, 205.0], 10.0)
    assert result["f1"] == 1.0


def test_ludb_reference_parsing() -> None:
    if not (ds.LUDB_ROOT / "data" / "11.hea").exists():
        pytest.skip("LUDB is not available locally")
    reference = ds.ludb_reference("11", "ii")
    assert reference.dataset == "ludb"
    assert reference.fs == 500.0
    assert len(reference.waves["QRS_onset"]) > 5
    assert len(reference.waves["P_onset"]) > 0
    assert len(reference.rpeaks_ms) > 5
    assert reference.zone_ms[0] < reference.zone_ms[1]


def test_isp_reference_parsing() -> None:
    rows_file = ds.ISP_ROOT / "test_isp_delineation_data.csv"
    if not rows_file.exists():
        pytest.skip("ISP is not available locally")
    row = ds.isp_rows()[0]
    reference = ds.isp_reference(row, "ii")
    assert reference.dataset == "isp"
    assert reference.fs == 1000.0
    assert ":" in reference.record_id
    assert len(reference.waves["QRS_onset"]) > 0


def test_resample_and_fixed_length() -> None:
    signal = np.sin(np.linspace(0, 4 * np.pi, 1000))
    resampled = ds.resample_signal(signal, 1000.0, 500.0)
    assert resampled.size == 500
    fixed = ds.fixed_length(signal, 2000)
    assert fixed.size == 2000
    cropped = ds.fixed_length(signal, 500)
    assert cropped.size == 500

def test_match_times_is_maximum_cardinality() -> None:
    # Nearest-greedy would match ref 0 to pred 1 and leave ref 10 unmatched.
    result = fm.match_times([-9.0, 1.0], [0.0, 10.0], 10.0)
    assert result["tp"] == 2
    assert result["fp"] == 0
    assert result["fn"] == 0


def test_match_times_minimises_error_among_maximum_matches() -> None:
    result = fm.match_times([2.0, 98.0], [0.0, 100.0], 10.0)
    assert result["tp"] == 2
    assert [round(abs(m[2]), 1) for m in result["matches"]] == [2.0, 2.0]

def test_isp_lead_scale_uses_selected_lead() -> None:
    units = ["mkv", "mv", "mkv"]
    assert ds.isp_lead_scale(units, 0) == 0.001
    assert ds.isp_lead_scale(units, 1) == 1.0
    assert ds.isp_lead_scale(units, 2) == 0.001
    assert ds.isp_lead_scale(units, 0, units="native") == 1.0


def test_isp_lead_scale_rejects_unknown_or_missing_units() -> None:
    with pytest.raises(ValueError):
        ds.isp_lead_scale(["mkv"], 3)
    with pytest.raises(ValueError):
        ds.isp_lead_scale([], 0)
    with pytest.raises(ValueError):
        ds.isp_lead_scale(["unknown"], 0)

def test_match_pairs_exposes_indices() -> None:
    pairs = fm.match_pairs([-9.0, 1.0], [0.0, 10.0], 10.0)
    assert len(pairs) == 2
    assert {r for r, _, _ in pairs} == {0, 1}
    assert {c for _, c, _ in pairs} == {0, 1}
    assert all(abs(error) == 9.0 for _, _, error in pairs)
