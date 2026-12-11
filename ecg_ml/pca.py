"""PCA models for multilead ECG matrices.

The model preserves the distinction between covariance PCA and correlation
PCA.  In both cases each recording is centred independently at reconstruction
time, while the basis and (for correlation PCA) the scale are estimated from a
training population.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

import numpy as np

from ecg_ml.linear_algebra import (
    covariance_matrix,
    cumulative_variance_ratio,
    eigen_desc,
    explained_variance_ratio,
)
from ecg_ml.metrics import per_lead_rmse, relative_frobenius, rmse


@dataclass(frozen=True)
class PCAModel:
    """A fitted covariance or correlation PCA basis."""

    method: str
    mean: np.ndarray
    components: np.ndarray
    eigenvalues: np.ndarray
    scale: np.ndarray | None = None

    def __post_init__(self) -> None:
        if self.method not in {"covariance", "correlation"}:
            raise ValueError("method must be 'covariance' or 'correlation'")
        if self.components.ndim != 2:
            raise ValueError("components must be two-dimensional")
        if self.components.shape[0] != self.mean.size:
            raise ValueError("components and mean dimensions do not match")
        if self.eigenvalues.size != self.components.shape[1]:
            raise ValueError("eigenvalues and components dimensions do not match")
        if self.method == "correlation" and self.scale is None:
            raise ValueError("correlation PCA requires a scale vector")

    @classmethod
    def fit(cls, matrix: np.ndarray, method: str = "covariance") -> "PCAModel":
        """Fit PCA to a ``(n_samples, n_features)`` training matrix."""

        values = np.asarray(matrix, dtype=float)
        if values.ndim != 2:
            raise ValueError("matrix must be two-dimensional")

        mean = values.mean(axis=0)
        centred = values - mean

        if method == "covariance":
            matrix_cov = covariance_matrix(values)
            eigenvalues, components = eigen_desc(matrix_cov)
            return cls(
                method=method,
                mean=mean,
                components=components,
                eigenvalues=eigenvalues,
                scale=None,
            )

        if method == "correlation":
            std = centred.std(axis=0, ddof=1)
            if np.any(std <= 0):
                raise ValueError("cannot fit correlation PCA with zero variance")
            standardised = centred / std
            matrix_corr = covariance_matrix(standardised)
            eigenvalues, components = eigen_desc(matrix_corr)
            return cls(
                method=method,
                mean=mean,
                components=components,
                eigenvalues=eigenvalues,
                scale=std,
            )

        raise ValueError("method must be 'covariance' or 'correlation'")

    @classmethod
    def from_covariance(
        cls,
        covariance: np.ndarray,
        *,
        method: str = "covariance",
        scale: np.ndarray | None = None,
    ) -> "PCAModel":
        """Build a basis from a population covariance/correlation matrix."""

        matrix = np.asarray(covariance, dtype=float)
        eigenvalues, components = eigen_desc(matrix)
        return cls(
            method=method,
            mean=np.zeros(matrix.shape[0], dtype=float),
            components=components,
            eigenvalues=eigenvalues,
            scale=scale,
        )

    @property
    def explained_variance_ratio(self) -> np.ndarray:
        return explained_variance_ratio(self.eigenvalues)

    @property
    def cumulative_variance_ratio(self) -> np.ndarray:
        return cumulative_variance_ratio(self.eigenvalues)

    def transform(
        self,
        matrix: np.ndarray,
        n_components: int | None = None,
        *,
        per_recording: bool = False,
    ) -> np.ndarray:
        """Project recordings onto the first ``n_components`` components."""

        values = np.asarray(matrix, dtype=float)
        if values.ndim != 2 or values.shape[1] != self.mean.size:
            raise ValueError("matrix has the wrong number of features")

        k = self._component_count(n_components)
        reference = values.mean(axis=0) if per_recording else self.mean
        centred = values - reference
        if self.method == "correlation":
            assert self.scale is not None
            centred = centred / self.scale
        return centred @ self.components[:, :k]

    def reconstruct(
        self,
        matrix: np.ndarray,
        n_components: int | None = None,
        *,
        per_recording: bool = False,
    ) -> tuple[np.ndarray, np.ndarray]:
        """Return ``(reconstruction, residual)`` for each recording.

        Set ``per_recording=True`` to centre each recording with its own mean,
        which is the protocol used in the exploratory PTB-XL reconstruction
        notebook when the basis is estimated from a training population.
        """

        values = np.asarray(matrix, dtype=float)
        k = self._component_count(n_components)
        reference = values.mean(axis=0) if per_recording else self.mean
        scores = self.transform(values, n_components=k, per_recording=per_recording)
        centred = scores @ self.components[:, :k].T

        if self.method == "correlation":
            assert self.scale is not None
            centred = centred * self.scale

        reconstruction = centred + reference
        return reconstruction, values - reconstruction

    def evaluate(
        self,
        matrix: np.ndarray,
        n_components: int,
        lead_names: Sequence[str] | None = None,
        *,
        per_recording: bool = False,
    ) -> dict[str, object]:
        """Evaluate reconstruction of one recording."""

        reconstructed, residual = self.reconstruct(
            matrix, n_components, per_recording=per_recording
        )
        result: dict[str, object] = {
            "method": self.method,
            "n_components": n_components,
            "rmse": rmse(matrix, reconstructed),
            "relative_error": relative_frobenius(matrix, reconstructed),
        }
        if lead_names is not None:
            result["per_lead_rmse"] = per_lead_rmse(
                matrix, reconstructed, lead_names
            )
        return result

    def _component_count(self, n_components: int | None) -> int:
        maximum = self.components.shape[1]
        if n_components is None:
            return maximum
        if not 1 <= n_components <= maximum:
            raise ValueError(f"n_components must be between 1 and {maximum}")
        return n_components


def fit_covariance_pca(matrix: np.ndarray) -> PCAModel:
    """Convenience wrapper for covariance PCA."""

    return PCAModel.fit(matrix, method="covariance")


def fit_correlation_pca(matrix: np.ndarray) -> PCAModel:
    """Convenience wrapper for correlation PCA."""

    return PCAModel.fit(matrix, method="correlation")
