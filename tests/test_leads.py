from __future__ import annotations

import numpy as np

from ecg_ml.leads import (
    LIMB_TRANSFORM,
    limb_from_i_ii,
    limb_rank,
    limb_residual_summary,
    limb_residuals,
    limb_transform_matrix,
)


def test_limb_rank_is_two() -> None:
    assert limb_rank() == 2
    assert np.linalg.matrix_rank(LIMB_TRANSFORM) == 2


def test_limb_identities_hold_for_derived_leads() -> None:
    time = np.arange(0, 5, 0.01)
    lead_i = np.sin(2 * np.pi * time)
    lead_ii = 1.2 * np.sin(2 * np.pi * time - 0.4)
    leads = limb_from_i_ii(lead_i, lead_ii)
    matrix = limb_transform_matrix()

    stacked = np.column_stack([leads[name] for name in ("I", "II", "III", "aVR", "aVL", "aVF")])
    np.testing.assert_allclose(stacked, np.column_stack([lead_i, lead_ii]) @ matrix.T)

    residuals = limb_residuals(stacked)
    for residual in residuals.values():
        np.testing.assert_allclose(residual, 0.0, atol=1e-12)

    summary = limb_residual_summary(stacked)
    assert set(summary) == {"III", "aVR", "aVL", "aVF"}
    assert all(values["max_abs"] < 1e-12 for values in summary.values())
