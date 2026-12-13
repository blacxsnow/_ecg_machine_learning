"""Tests for the review-queue builder helpers."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import numpy as np
import wfdb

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


def test_max_run_counts_consecutive_rail_samples():
    mask = np.array([False, True, True, True, False, True, True, False])
    assert module._max_run(mask) == 3
    assert module._max_run(np.zeros(10, dtype=bool)) == 0


def test_default_review_lead_for_record_level_rows():
    assert module._default_review_lead("georgia") == (1, "II")
    assert module._default_review_lead("isp") == (1, "ii")
    assert module._default_review_lead("ptb_local") == (1, "ii")
    assert module._default_review_lead("ikem") == (6, "II")
    assert module._default_review_lead("mitdb") == (0, "")


def test_queue_has_flagged_lead_columns():
    assert "flagged_leads" in module.QUEUE_FIELDS
    assert "flagged_lead_indices" in module.QUEUE_FIELDS


def test_priority_flag_union_matches_audit_definition():
    priority = module.PRIORITY_FLAGS
    assert "flatline" in priority
    assert "digital_rail" in priority
    assert "extreme_amplitude" not in priority
    assert "outlier_max_p2p" not in priority


def _write_record(path: Path, signal: np.ndarray, fs: float) -> None:
    wfdb.wrsamp(
        record_name="rec",
        fs=fs,
        units=["mV"] * signal.shape[1],
        sig_name=["I", "II"][: signal.shape[1]],
        p_signal=signal,
        fmt=["16"] * signal.shape[1],
        write_dir=str(path),
    )


def test_review_info_uses_centre_window_for_cohort(tmp_path):
    signal = np.zeros((3000, 2), dtype=float)
    signal[0:1000, 0] = np.linspace(-1.0, 1.0, 1000)
    signal[1000:2000, 0] = 0.0
    _write_record(tmp_path, signal, 100.0)

    index, segment, start, duration, label = module._review_info(
        "incart", tmp_path, "rec", "cohort", "flatline", 0
    )
    assert index == 0
    assert segment == "1"
    assert start == "10"
    assert float(duration) == 30.0
    assert label == "centre 10 s"


def test_review_info_finds_anomaly_segment_for_long_source(tmp_path):
    signal = np.zeros((1200, 2), dtype=float)
    signal[:, 0] = np.linspace(-1.0, 1.0, 1200)
    signal[1100:1105, 1] = 8.0
    _write_record(tmp_path, signal, 100.0)

    index, segment, start, duration, label = module._review_info(
        "brugada", tmp_path, "rec", "brugada", "outlier_max_p2p", None
    )
    assert index == 1
    assert segment == "1"
    assert start == "10"
    assert float(duration) == 12.0
    assert label == "anomaly segment"


def test_centre_window_uses_exact_start():
    fs = 257.0
    sig_len = int(round(1800.0 * fs))
    segment, start_s = module.centre_window(sig_len, fs)
    assert segment == 89
    assert start_s == "895"


def test_eight_bit_rail_is_symmetric():
    assert module.DIGITAL_LIMITS["80"] == (-127, 127)
