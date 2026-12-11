from __future__ import annotations

import numpy as np

from ecg_ml.pca import PCAModel, fit_correlation_pca, fit_covariance_pca


def _matrix() -> np.ndarray:
    rng = np.random.default_rng(7)
    latent = rng.normal(size=(120, 2))
    mixing = np.array([[1.0, 0.2], [0.5, 0.8], [0.1, 0.3]])
    return latent @ mixing.T + np.array([0.1, -0.2, 0.05])


def test_full_rank_reconstruction_is_exact() -> None:
    matrix = _matrix()
    for model in (fit_covariance_pca(matrix), fit_correlation_pca(matrix)):
        reconstructed, residual = model.reconstruct(matrix, n_components=3)
        np.testing.assert_allclose(reconstructed, matrix, atol=1e-10)
        np.testing.assert_allclose(residual, 0.0, atol=1e-10)


def test_covariance_and_correlation_models_differ() -> None:
    matrix = _matrix()
    covariance = fit_covariance_pca(matrix)
    correlation = fit_correlation_pca(matrix)
    assert covariance.method == "covariance"
    assert correlation.method == "correlation"
    assert covariance.scale is None
    assert correlation.scale is not None
    assert not np.allclose(covariance.components, correlation.components)


def test_eigenvalues_descending_and_variance_ratios() -> None:
    model = PCAModel.fit(_matrix(), method="covariance")
    assert np.all(np.diff(model.eigenvalues) <= 1e-12)
    assert np.isclose(model.explained_variance_ratio.sum(), 1.0)
    assert np.isclose(model.cumulative_variance_ratio[-1], 1.0)


def test_fewer_components_increase_error() -> None:
    matrix = _matrix()
    model = fit_covariance_pca(matrix)
    one = model.evaluate(matrix, 1)["rmse"]
    two = model.evaluate(matrix, 2)["rmse"]
    assert one > two >= 0.0
