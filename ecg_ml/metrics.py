"""Reconstruction and summary metrics used by the PCA experiments."""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np
import polars as pl


def rmse(original: np.ndarray, reconstructed: np.ndarray) -> float:
    """Root mean squared error over all elements."""

    original = np.asarray(original, dtype=float)
    reconstructed = np.asarray(reconstructed, dtype=float)
    if original.shape != reconstructed.shape:
        raise ValueError("original and reconstructed must have the same shape")
    return float(np.sqrt(np.mean((original - reconstructed) ** 2)))


def per_lead_rmse(
    original: np.ndarray,
    reconstructed: np.ndarray,
    lead_names: Sequence[str],
) -> dict[str, float]:
    """RMSE for each column."""

    original = np.asarray(original, dtype=float)
    reconstructed = np.asarray(reconstructed, dtype=float)
    if original.shape != reconstructed.shape:
        raise ValueError("original and reconstructed must have the same shape")
    if original.ndim != 2:
        raise ValueError("signals must be two-dimensional")
    if original.shape[1] != len(lead_names):
        raise ValueError("lead_names length does not match signal columns")

    errors = np.sqrt(np.mean((original - reconstructed) ** 2, axis=0))
    return {name: float(value) for name, value in zip(lead_names, errors)}


def pooled_rmse(values: np.ndarray) -> float:
    """Pooled RMSE: square, average, then square-root."""

    values = np.asarray(values, dtype=float)
    return float(np.sqrt(np.mean(values**2)))


def relative_frobenius(original: np.ndarray, reconstructed: np.ndarray) -> float:
    """Relative Frobenius reconstruction error."""

    original = np.asarray(original, dtype=float)
    reconstructed = np.asarray(reconstructed, dtype=float)
    if original.shape != reconstructed.shape:
        raise ValueError("original and reconstructed must have the same shape")
    denominator = float(np.linalg.norm(original, ord="fro"))
    if denominator == 0.0:
        return 0.0
    return float(np.linalg.norm(original - reconstructed, ord="fro") / denominator)


def summarise_values(values: Sequence[float] | np.ndarray) -> dict[str, float]:
    """Mean, median, SD and percentiles for a collection of values."""

    array = np.asarray(values, dtype=float)
    if array.size == 0:
        raise ValueError("values must not be empty")
    return {
        "count": float(array.size),
        "mean": float(np.mean(array)),
        "median": float(np.median(array)),
        "sd": float(np.std(array, ddof=1)) if array.size > 1 else 0.0,
        "p90": float(np.quantile(array, 0.90)),
        "p95": float(np.quantile(array, 0.95)),
        "p99": float(np.quantile(array, 0.99)),
        "min": float(np.min(array)),
        "max": float(np.max(array)),
    }


def summarise_by_group(
    frame: pl.DataFrame,
    group_columns: Sequence[str],
    value_column: str,
) -> pl.DataFrame:
    """Summarise a Polars frame by group, using the project's metric set."""

    return (
        frame.group_by(list(group_columns))
        .agg(
            pl.col(value_column).mean().alias("mean"),
            pl.col(value_column).median().alias("median"),
            pl.col(value_column).std().alias("sd"),
            pl.col(value_column).quantile(0.90).alias("p90"),
            pl.col(value_column).quantile(0.95).alias("p95"),
            pl.col(value_column).quantile(0.99).alias("p99"),
            pl.len().alias("count"),
        )
        .sort(list(group_columns))
    )
