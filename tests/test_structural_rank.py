from __future__ import annotations

import numpy as np

from ecg_ml.leads import LIMB_TRANSFORM
from experiments.structural_rank import (
    STRUCTURAL_RANK,
    limb_identity_metrics,
    structural_basis,
    structural_projection_metrics,
    structural_vs_pca,
)


def _exact_structural_signal(samples: int = 1000, seed: int = 3) -> np.ndarray:
    rng = np.random.default_rng(seed)
    independent = rng.normal(size=(samples, 8))
    independent = independent - independent.mean(axis=0)
    signal = np.zeros((samples, 12))
    signal[:, :6] = independent[:, :2] @ LIMB_TRANSFORM.T
    signal[:, 6:] = independent[:, 2:]
    return signal


def test_structural_basis_is_rank_eight() -> None:
    basis, q = structural_basis()
    assert basis.shape == (12, STRUCTURAL_RANK)
    assert np.linalg.matrix_rank(basis) == 8
    assert q.shape == (12, 8)
    assert np.allclose(q.T @ q, np.eye(8), atol=1e-12)


def test_exact_limb_construction_has_zero_structural_and_limb_residual() -> None:
    signal = _exact_structural_signal()
    structural = structural_projection_metrics(signal, lead_names=[
        "I", "II", "III", "aVR", "aVL", "aVF", "V1", "V2", "V3", "V4", "V5", "V6"
    ])
    limb = limb_identity_metrics(signal)

    assert structural["struct8_rmse_uV"] < 1e-10
    assert structural["struct8_energy_captured"] > 1 - 1e-12
    assert limb["limb_rmse_uV"] < 1e-10
    assert limb["limb_max_uV"] < 1e-10


def test_structural_vs_pca_full_rank_structure_is_near_identical() -> None:
    signal = _exact_structural_signal()
    row, spectrum = structural_vs_pca(
        signal,
        condition="unfiltered",
        lead_names=[
            "I", "II", "III", "aVR", "aVL", "aVF", "V1", "V2", "V3", "V4", "V5", "V6"
        ],
    )
    assert row["struct8_rmse_uV"] < 1e-10
    assert row["pca8_rmse_uV"] < 1e-10
    assert row["pca6_rmse_uV"] > 0
    assert len(spectrum) == 12
    assert "struct8_per_lead_rmse_uV" not in row
    assert "struct8_rmse_I_uV" in row


def test_limb_violation_increases_structural_residual() -> None:
    rng = np.random.default_rng(9)
    signal = _exact_structural_signal()
    signal[:, 2] += rng.normal(scale=0.05, size=signal.shape[0])
    structural = structural_projection_metrics(signal, lead_names=[
        "I", "II", "III", "aVR", "aVL", "aVF", "V1", "V2", "V3", "V4", "V5", "V6"
    ])
    limb = limb_identity_metrics(signal)
    assert structural["struct8_rmse_uV"] > 0.01
    assert limb["limb_rmse_uV"] > 0.01
    assert 0 <= structural["struct8_energy_captured"] <= 1
