from __future__ import annotations

import numpy as np

from ecg_ml.calibration import (
    digital_to_physical,
    physical_to_digital,
    quantisation_error,
    quantisation_step,
    quantise,
)


def test_quantisation_matches_notebook_demo() -> None:
    sampling_hz = 100
    duration = 2
    time = np.arange(0, duration, 1 / sampling_hz)
    signal = 4.5 * np.sin(2 * np.pi * 2 * time)

    reconstructed, indices = quantise(signal, bits=3, v_min=-5, v_max=5)
    error = quantisation_error(signal, reconstructed)

    assert quantisation_step(3, -5, 5) == 1.25
    assert error["max_abs_error"] == 0.625
    assert indices.min() >= 0
    assert indices.max() <= 7


def test_wfdb_calibration_roundtrip() -> None:
    digital = np.array([958, 1024, 1100], dtype=float)
    physical = digital_to_physical(digital, adc_gain=200.0, baseline=1024)
    restored = physical_to_digital(physical, adc_gain=200.0, baseline=1024)
    np.testing.assert_allclose(restored, digital)
    assert physical[0] == -0.33
