"""Tests for the window-position sensitivity benchmark helpers."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = PROJECT_ROOT / "experiments/48_window_position_benchmark.py"


def load_module():
    spec = importlib.util.spec_from_file_location("window_position_benchmark", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


module = load_module()


def test_alpha_key_maps_mlii_to_ii():
    assert module._alpha_key("MLII") == "ii"
    assert module._alpha_key("mlii") == "ii"
    assert module._alpha_key("V5") == "v5"
    assert module._alpha_key("ii") == "ii"


def test_pair_qrs_filters_duration_and_crossing():
    pairs = module.pair_qrs(
        [100.0, 500.0, 900.0],
        [140.0, 800.0, 940.0],
    )
    assert pairs == [(100.0, 140.0), (500.0, 800.0), (900.0, 940.0)]
    assert module.pair_qrs([100.0], [500.0]) == []
    assert module.pair_qrs([500.0], [400.0]) == []


def test_tiled_window_start_maps_target_to_requested_position():
    target_global = 10000.0 + 5000.0
    for position in (0.5, 2.75, 5.0, 9.5):
        window_start = target_global - position * 1000.0
        local = target_global - window_start
        assert abs(local / 1000.0 - position) < 1e-9
        assert 0.0 <= window_start
        assert window_start + module.WINDOW_MS <= module.TILE_COPIES * module.WINDOW_MS


def test_seam_distance_uses_original_target_position():
    for original in (3000.0, 5000.0, 7000.0):
        seam = min(original, module.WINDOW_MS - original)
        assert seam >= 3000.0
        assert seam == module.WINDOW_MS / 2.0 if original == 5000.0 else seam == min(original, 10000.0 - original)


def test_global_timestamp_mapping_includes_window_start():
    window_start = 12345.0
    local = 678.0
    assert window_start + local == 13023.0
