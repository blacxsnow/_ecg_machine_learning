"""ADC quantisation and WFDB calibration helpers.

Extracted from ``adc-qunatizer.ipynb`` and ``mit-bih.ipynb``.  The formulas
are intentionally explicit: they are part of the scientific record.
"""

from __future__ import annotations

import numpy as np


def quantisation_step(bits: int, v_min: float, v_max: float) -> float:
    """Return the uniform quantiser step ``delta``."""

    if bits <= 0:
        raise ValueError("bits must be positive")
    if not v_max > v_min:
        raise ValueError("v_max must be greater than v_min")
    return (v_max - v_min) / (2**bits)


def quantise(
    signal: np.ndarray,
    bits: int,
    v_min: float,
    v_max: float,
) -> tuple[np.ndarray, np.ndarray]:
    """Uniformly quantise a signal.

    Returns the reconstructed midpoint values and the integer levels.
    """

    values = np.asarray(signal, dtype=float)
    delta = quantisation_step(bits, v_min, v_max)
    levels = 2**bits

    indices = np.floor((values - v_min) / delta).astype(int)
    indices = np.clip(indices, 0, levels - 1)
    reconstructed = v_min + (indices + 0.5) * delta

    return reconstructed, indices


def quantisation_error(
    signal: np.ndarray,
    reconstructed: np.ndarray,
) -> dict[str, float]:
    """Return maximum and RMS quantisation error."""

    signal = np.asarray(signal, dtype=float)
    reconstructed = np.asarray(reconstructed, dtype=float)
    if signal.shape != reconstructed.shape:
        raise ValueError("signal and reconstructed must have the same shape")

    error = signal - reconstructed
    return {
        "max_abs_error": float(np.max(np.abs(error))),
        "rmse": float(np.sqrt(np.mean(error**2))),
    }


def digital_to_physical(
    digital: np.ndarray,
    adc_gain: np.ndarray | float,
    baseline: np.ndarray | float,
) -> np.ndarray:
    """Convert WFDB digital samples to physical units."""

    digital = np.asarray(digital, dtype=float)
    gain = np.asarray(adc_gain, dtype=float)
    baseline_arr = np.asarray(baseline, dtype=float)

    if np.any(gain == 0):
        raise ValueError("ADC gain must be non-zero")

    return (digital - baseline_arr) / gain


def physical_to_digital(
    physical: np.ndarray,
    adc_gain: np.ndarray | float,
    baseline: np.ndarray | float,
) -> np.ndarray:
    """Convert physical units back to WFDB digital counts."""

    physical = np.asarray(physical, dtype=float)
    gain = np.asarray(adc_gain, dtype=float)
    baseline_arr = np.asarray(baseline, dtype=float)

    if np.any(gain == 0):
        raise ValueError("ADC gain must be non-zero")

    return physical * gain + baseline_arr
