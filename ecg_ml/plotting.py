"""Plotting helpers for ECG signals, covariance matrices and PCA spectra."""

from __future__ import annotations

from pathlib import Path
from typing import Sequence

import matplotlib.pyplot as plt
import numpy as np

from ecg_ml.config import FIGURES_DIR


def save_figure(fig, path: str | Path, dpi: int = 200) -> Path:
    """Save a figure, creating parent directories as needed."""

    output = Path(path).expanduser()
    output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output, dpi=dpi, bbox_inches="tight")
    return output


def plot_leads(
    time: np.ndarray,
    signal: np.ndarray,
    lead_names: Sequence[str],
    title: str = "ECG leads",
    figsize: tuple[float, float] = (15.0, 18.0),
    linewidth: float = 0.7,
    save: str | Path | None = None,
):
    """Plot each lead in a vertically stacked subplot."""

    signal = np.asarray(signal, dtype=float)
    time = np.asarray(time, dtype=float)
    if signal.ndim != 2 or signal.shape[1] != len(lead_names):
        raise ValueError("signal shape does not match lead_names")

    fig, axes = plt.subplots(
        signal.shape[1], 1, figsize=figsize, sharex=True
    )

    for index, axis in enumerate(np.atleast_1d(axes)):
        axis.plot(time, signal[:, index], linewidth=linewidth)
        axis.set_ylabel(lead_names[index], rotation=0, labelpad=20)
        axis.grid(alpha=0.3)

    np.atleast_1d(axes)[-1].set_xlabel("Time (seconds)")
    fig.suptitle(title, fontsize=13)
    fig.tight_layout()

    if save is not None:
        save_figure(fig, save)

    return fig, axes


def plot_covariance(
    covariance: np.ndarray,
    lead_names: Sequence[str],
    title: str = "Lead covariance matrix",
    save: str | Path | None = None,
):
    """Plot a covariance or correlation matrix as a heatmap."""

    covariance = np.asarray(covariance, dtype=float)
    if covariance.shape != (len(lead_names), len(lead_names)):
        raise ValueError("covariance shape does not match lead_names")

    fig, axis = plt.subplots(figsize=(9, 7))
    image = axis.imshow(covariance, cmap="coolwarm", aspect="auto")
    fig.colorbar(image, ax=axis, label="Value")
    axis.set_xticks(range(len(lead_names)), lead_names)
    axis.set_yticks(range(len(lead_names)), lead_names)
    axis.set_xlabel("Lead")
    axis.set_ylabel("Lead")
    axis.set_title(title)
    fig.tight_layout()

    if save is not None:
        save_figure(fig, save)

    return fig, axis


def plot_scree(
    eigenvalues: np.ndarray,
    title: str = "PCA scree plot",
    save: str | Path | None = None,
):
    """Plot individual and cumulative explained variance."""

    eigenvalues = np.asarray(eigenvalues, dtype=float)
    ratio = eigenvalues / eigenvalues.sum()
    cumulative = np.cumsum(ratio)
    components = np.arange(1, eigenvalues.size + 1)

    fig, axes = plt.subplots(1, 2, figsize=(13, 4))
    axes[0].semilogy(components, eigenvalues, marker="o")
    axes[0].set_xlabel("Principal component")
    axes[0].set_ylabel("Eigenvalue")
    axes[0].set_title("Eigenvalue spectrum")
    axes[0].grid(alpha=0.3)

    axes[1].plot(components, cumulative, marker="o")
    axes[1].set_ylim(0.0, 1.02)
    axes[1].set_xlabel("Principal component")
    axes[1].set_ylabel("Cumulative explained variance")
    axes[1].set_title("Cumulative variance")
    axes[1].grid(alpha=0.3)

    fig.suptitle(title)
    fig.tight_layout()

    if save is not None:
        save_figure(fig, save)

    return fig, axes


def plot_reconstruction(
    time: np.ndarray,
    original: np.ndarray,
    reconstructed: np.ndarray,
    lead_names: Sequence[str],
    lead_index: int = 0,
    title: str = "PCA reconstruction",
    save: str | Path | None = None,
):
    """Plot an original lead, its reconstruction and the residual."""

    original = np.asarray(original, dtype=float)
    reconstructed = np.asarray(reconstructed, dtype=float)
    if original.shape != reconstructed.shape:
        raise ValueError("original and reconstructed must have the same shape")

    fig, axes = plt.subplots(2, 1, figsize=(14, 6), sharex=True)
    axes[0].plot(time, original[:, lead_index], label="Original")
    axes[0].plot(time, reconstructed[:, lead_index], label="Reconstructed")
    axes[0].set_ylabel("mV")
    axes[0].legend()
    axes[0].grid(alpha=0.3)

    axes[1].plot(time, original[:, lead_index] - reconstructed[:, lead_index])
    axes[1].axhline(0.0, linestyle="--", linewidth=0.8)
    axes[1].set_xlabel("Time (seconds)")
    axes[1].set_ylabel("Residual (mV)")
    axes[1].grid(alpha=0.3)

    fig.suptitle(f"{title} — {lead_names[lead_index]}")
    fig.tight_layout()

    if save is not None:
        save_figure(fig, save)

    return fig, axes


def default_figure_path(name: str) -> Path:
    """Return a path below ``results/figures``."""

    return FIGURES_DIR / name
