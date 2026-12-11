"""Limb-lead geometry and rank diagnostics.

The six frontal leads have rank two under the standard Einthoven and Goldberger
definitions.  These functions make that structure explicit and testable.
"""

from __future__ import annotations

import numpy as np

LIMB_LEADS = ("I", "II", "III", "aVR", "aVL", "aVF")
PRECORDIAL_LEADS = ("V1", "V2", "V3", "V4", "V5", "V6")
ALL_LEADS = LIMB_LEADS + PRECORDIAL_LEADS

# Rows: I, II, III, aVR, aVL, aVF.  Columns: I, II.
LIMB_TRANSFORM = np.array(
    [
        [1.0, 0.0],
        [0.0, 1.0],
        [-1.0, 1.0],
        [-0.5, -0.5],
        [1.0, -0.5],
        [-0.5, 1.0],
    ],
    dtype=float,
)


def limb_from_i_ii(lead_i: np.ndarray, lead_ii: np.ndarray) -> dict[str, np.ndarray]:
    """Derive the six limb leads from leads I and II."""

    lead_i = np.asarray(lead_i, dtype=float)
    lead_ii = np.asarray(lead_ii, dtype=float)
    if lead_i.shape != lead_ii.shape:
        raise ValueError("lead I and lead II must have the same shape")

    return {
        "I": lead_i,
        "II": lead_ii,
        "III": lead_ii - lead_i,
        "aVR": -(lead_i + lead_ii) / 2.0,
        "aVL": lead_i - lead_ii / 2.0,
        "aVF": lead_ii - lead_i / 2.0,
    }


def limb_transform_matrix() -> np.ndarray:
    """Return the 6x2 limb-lead transform matrix."""

    return LIMB_TRANSFORM.copy()


def limb_rank() -> int:
    """Return the algebraic rank of the ideal limb-lead transform."""

    return int(np.linalg.matrix_rank(LIMB_TRANSFORM))


def limb_residuals(leads: np.ndarray) -> dict[str, np.ndarray]:
    """Return residuals for the four independent limb identities.

    ``leads`` must contain the six limb leads in ``LIMB_LEADS`` order.
    """

    leads = np.asarray(leads, dtype=float)
    if leads.ndim != 2 or leads.shape[1] != 6:
        raise ValueError("leads must have shape (n_samples, 6)")

    lead_i, lead_ii, lead_iii, avr, avl, avf = leads.T

    return {
        "III": lead_iii - (lead_ii - lead_i),
        "aVR": avr + (lead_i + lead_ii) / 2.0,
        "aVL": avl - (lead_i - lead_ii / 2.0),
        "aVF": avf - (lead_ii - lead_i / 2.0),
    }


def limb_residual_summary(leads: np.ndarray) -> dict[str, dict[str, float]]:
    """Return maximum and RMS residual for each limb identity."""

    summary: dict[str, dict[str, float]] = {}
    for name, residual in limb_residuals(leads).items():
        summary[name] = {
            "max_abs": float(np.max(np.abs(residual))),
            "rmse": float(np.sqrt(np.mean(residual**2))),
        }
    return summary
