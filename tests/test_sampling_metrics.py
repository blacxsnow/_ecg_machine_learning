from __future__ import annotations

import numpy as np

from ecg_ml.metrics import per_lead_rmse, pooled_rmse, rmse, summarise_values
from ecg_ml.sampling import alias_frequency, naive_downsample, nyquist_frequency, sine_wave


def test_sampling_theory_helpers() -> None:
    time, signal = sine_wave(1.0, 2.0, 100.0, 1.0)
    assert time.size == 100
    assert signal.shape == (100,)
    assert nyquist_frequency(100.0) == 50.0
    assert alias_frequency(60.0, 100.0) == 40.0
    assert naive_downsample(np.arange(10), 2).tolist() == [0, 2, 4, 6, 8]


def test_metrics() -> None:
    original = np.array([[1.0, 2.0], [3.0, 4.0]])
    reconstructed = np.array([[1.0, 2.0], [3.0, 3.0]])
    assert rmse(original, reconstructed) == 0.5
    per_lead = per_lead_rmse(original, reconstructed, ["a", "b"])
    assert per_lead["a"] == 0.0
    assert np.isclose(per_lead["b"], np.sqrt(0.5))
    assert pooled_rmse(np.array([3.0, 4.0])) == np.sqrt(12.5)
    summary = summarise_values([1.0, 2.0, 3.0])
    assert summary["median"] == 2.0
