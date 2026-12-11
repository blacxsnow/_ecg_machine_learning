"""Sampling-theory helpers extracted from ``signal-study.ipynb``."""

from __future__ import annotations

import numpy as np


def sine_wave(
    amplitude: float,
    frequency_hz: float,
    sampling_hz: float,
    duration_s: float,
    phase: float = 0.0,
) -> tuple[np.ndarray, np.ndarray]:
    """Return a sampled sine wave and its time vector."""

    if sampling_hz <= 0:
        raise ValueError("sampling_hz must be positive")
    if duration_s <= 0:
        raise ValueError("duration_s must be positive")

    n_samples = int(round(sampling_hz * duration_s))
    time = np.arange(n_samples) / sampling_hz
    signal = amplitude * np.sin(2 * np.pi * frequency_hz * time + phase)
    return time, signal


def nyquist_frequency(sampling_hz: float) -> float:
    """Return the Nyquist frequency."""

    if sampling_hz <= 0:
        raise ValueError("sampling_hz must be positive")
    return sampling_hz / 2.0


def alias_frequency(frequency_hz: float, sampling_hz: float) -> float:
    """Return the observed alias in ``[0, sampling_hz / 2]``."""

    if sampling_hz <= 0:
        raise ValueError("sampling_hz must be positive")
    folded = frequency_hz % sampling_hz
    if folded > sampling_hz / 2.0:
        folded = sampling_hz - folded
    return folded


def naive_downsample(signal: np.ndarray, factor: int) -> np.ndarray:
    """Take every ``factor``-th sample without an anti-alias filter."""

    if factor < 1:
        raise ValueError("factor must be at least 1")
    return np.asarray(signal)[::factor]


def time_vector(n_samples: int, sampling_hz: float) -> np.ndarray:
    """Return a time vector for ``n_samples`` at ``sampling_hz``."""

    if n_samples < 0:
        raise ValueError("n_samples must be non-negative")
    if sampling_hz <= 0:
        raise ValueError("sampling_hz must be positive")
    return np.arange(n_samples) / sampling_hz
