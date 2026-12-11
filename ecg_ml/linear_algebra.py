"""Covariance, eigendecomposition, SVD and reconstruction utilities.

The functions in this module come from the exploratory PCA/SVD notebooks and
keep the same definitions: sample covariance uses ``n - 1`` and covariance
eigenvectors are returned in descending eigenvalue order.
"""

from __future__ import annotations

import numpy as np


def centre(matrix: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Centre columns and return ``(centred, mean)``."""

    values = np.asarray(matrix, dtype=float)
    if values.ndim != 2:
        raise ValueError("matrix must be two-dimensional")
    mean = values.mean(axis=0)
    return values - mean, mean


def covariance_matrix(matrix: np.ndarray, ddof: int = 1) -> np.ndarray:
    """Return the sample covariance matrix of column variables."""

    values = np.asarray(matrix, dtype=float)
    if values.ndim != 2:
        raise ValueError("matrix must be two-dimensional")
    if values.shape[0] <= ddof:
        raise ValueError("not enough samples for the requested ddof")

    centred = values - values.mean(axis=0)
    return (centred.T @ centred) / (values.shape[0] - ddof)


def correlation_matrix(matrix: np.ndarray, ddof: int = 1) -> np.ndarray:
    """Return the Pearson correlation matrix of column variables."""

    values = np.asarray(matrix, dtype=float)
    if values.ndim != 2:
        raise ValueError("matrix must be two-dimensional")

    centred, _ = centre(values)
    std = centred.std(axis=0, ddof=ddof)
    if np.any(std <= 0):
        raise ValueError("cannot standardise a zero-variance column")

    standardised = centred / std
    return (standardised.T @ standardised) / (values.shape[0] - ddof)


def eigen_desc(matrix: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Return eigenvalues and eigenvectors in descending eigenvalue order."""

    values = np.asarray(matrix, dtype=float)
    if values.ndim != 2 or values.shape[0] != values.shape[1]:
        raise ValueError("matrix must be square")

    eigenvalues, eigenvectors = np.linalg.eigh(values)
    order = np.argsort(eigenvalues)[::-1]
    return eigenvalues[order], eigenvectors[:, order]


def explained_variance_ratio(eigenvalues: np.ndarray) -> np.ndarray:
    """Return the fraction of total variance per component."""

    eigenvalues = np.asarray(eigenvalues, dtype=float)
    total = eigenvalues.sum()
    if total <= 0:
        raise ValueError("eigenvalues must sum to a positive value")
    return eigenvalues / total


def cumulative_variance_ratio(eigenvalues: np.ndarray) -> np.ndarray:
    """Return cumulative explained-variance ratios."""

    return np.cumsum(explained_variance_ratio(eigenvalues))


def numerical_rank(
    matrix: np.ndarray,
    relative_tolerance: float | None = None,
) -> int:
    """Return rank using an explicit singular-value tolerance.

    ``np.linalg.matrix_rank`` uses a machine-epsilon-scale default.  ECG
    spectra contain very small but non-zero tails, so a relative tolerance is
    useful for answering "effective rank" questions without silently changing
    the meaning of "numerical rank".
    """

    values = np.asarray(matrix, dtype=float)
    singular_values = np.linalg.svd(values, compute_uv=False)
    if singular_values.size == 0:
        return 0

    if relative_tolerance is None:
        largest = singular_values[0]
        tolerance = np.finfo(float).eps * max(values.shape) * largest
    else:
        if relative_tolerance < 0:
            raise ValueError("relative_tolerance must be non-negative")
        tolerance = relative_tolerance * singular_values[0]

    return int(np.sum(singular_values > tolerance))


def svd_truncated(
    matrix: np.ndarray,
    rank: int,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Return ``(X_k, U_k, s_k, VT_k)`` for a rank-``k`` approximation."""

    values = np.asarray(matrix, dtype=float)
    if values.ndim != 2:
        raise ValueError("matrix must be two-dimensional")
    if rank < 0 or rank > min(values.shape):
        raise ValueError("rank must be between 0 and min(shape)")

    u, singular_values, vt = np.linalg.svd(values, full_matrices=False)
    u_k = u[:, :rank]
    s_k = singular_values[:rank]
    vt_k = vt[:rank, :]
    reconstructed = u_k @ np.diag(s_k) @ vt_k
    return reconstructed, u_k, s_k, vt_k


def reconstruction_errors(
    original: np.ndarray,
    reconstructed: np.ndarray,
) -> dict[str, float]:
    """Return Frobenius, relative Frobenius, RMSE and maximum errors."""

    original = np.asarray(original, dtype=float)
    reconstructed = np.asarray(reconstructed, dtype=float)
    if original.shape != reconstructed.shape:
        raise ValueError("original and reconstructed must have the same shape")

    error = original - reconstructed
    frobenius = float(np.linalg.norm(error, ord="fro"))
    denominator = float(np.linalg.norm(original, ord="fro"))
    return {
        "frobenius": frobenius,
        "relative_frobenius": frobenius / denominator if denominator else 0.0,
        "rmse": float(np.sqrt(np.mean(error**2))),
        "max_abs": float(np.max(np.abs(error))),
    }


def svd_frobenius_error_bound(
    singular_values: np.ndarray,
    retained_rank: int,
) -> float:
    """Theoretical Frobenius error of a truncated SVD."""

    singular_values = np.asarray(singular_values, dtype=float)
    if retained_rank < 0:
        raise ValueError("retained_rank must be non-negative")
    return float(np.sqrt(np.sum(singular_values[retained_rank:] ** 2)))


def covariance_reconstruction_rmse(
    eigenvalues: np.ndarray,
    retained_rank: int,
    n_features: int,
) -> float:
    """Expected per-element RMSE from discarded covariance variance."""

    eigenvalues = np.asarray(eigenvalues, dtype=float)
    if retained_rank < 0:
        raise ValueError("retained_rank must be non-negative")
    if n_features <= 0:
        raise ValueError("n_features must be positive")
    return float(np.sqrt(np.sum(eigenvalues[retained_rank:]) / n_features))
