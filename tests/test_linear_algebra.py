from __future__ import annotations

import numpy as np

from ecg_ml.linear_algebra import (
    centre,
    correlation_matrix,
    covariance_matrix,
    covariance_reconstruction_rmse,
    eigen_desc,
    explained_variance_ratio,
    numerical_rank,
    reconstruction_errors,
    svd_frobenius_error_bound,
    svd_truncated,
)


def test_centre_and_covariance() -> None:
    matrix = np.array(
        [[1, 2], [2, 4], [3, 5], [4, 8], [5, 9], [6, 11]],
        dtype=float,
    )
    centred, mean = centre(matrix)
    np.testing.assert_allclose(mean, [3.5, 6.5])
    np.testing.assert_allclose(centred.mean(axis=0), 0.0)

    covariance = covariance_matrix(matrix)
    np.testing.assert_allclose(covariance, [[3.5, 6.3], [6.3, 11.5]])


def test_correlation_diagonal_is_one() -> None:
    matrix = np.array([[1, 10], [2, 20], [3, 30], [4, 40]], dtype=float)
    correlation = correlation_matrix(matrix)
    np.testing.assert_allclose(np.diag(correlation), [1.0, 1.0])
    assert np.isclose(correlation[0, 1], 1.0, atol=1e-12)


def test_svd_truncation_error_matches_theory() -> None:
    rng = np.random.default_rng(42)
    matrix = rng.normal(size=(8, 5))
    reconstructed, _, singular_values, _ = svd_truncated(matrix, rank=2)

    errors = reconstruction_errors(matrix, reconstructed)
    assert np.isclose(errors["frobenius"], np.linalg.norm(matrix - reconstructed, "fro"))
    assert np.isclose(
        svd_frobenius_error_bound(np.linalg.svd(matrix, compute_uv=False), 2),
        np.linalg.norm(matrix - reconstructed, "fro"),
    )


def test_numerical_rank_tolerance() -> None:
    matrix = np.diag([1.0, 1e-3, 1e-9])
    assert numerical_rank(matrix) == 3
    assert numerical_rank(matrix, relative_tolerance=1e-6) == 2


def test_explained_variance_and_rmse_bound() -> None:
    eigenvalues = np.array([5.0, 3.0, 2.0])
    ratios = explained_variance_ratio(eigenvalues)
    np.testing.assert_allclose(ratios, [0.5, 0.3, 0.2])
    assert np.isclose(covariance_reconstruction_rmse(eigenvalues, 2, 3), np.sqrt(2.0 / 3.0))
