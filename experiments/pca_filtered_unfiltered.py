"""Core helpers for the filtered vs unfiltered individual-record PCA experiment.

No population PCA basis is used here.  Each recording is filtered, centred,
decomposed by SVD and reconstructed independently.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Sequence

import numpy as np
import polars as pl
from scipy import signal as scipy_signal

from ecg_ml.metrics import per_lead_rmse, relative_frobenius, rmse

K_VALUES = (2, 3, 5, 6, 8, 12)
DEFAULT_SEED = 20261209
FILTER_SPEC = {
    "family": "Butterworth",
    "type": "bandpass",
    "order": 4,
    "low_hz": 0.5,
    "high_hz": 40.0,
    "implementation": "scipy.signal.sosfiltfilt",
    "padding": "odd",
    "padlen": 60,
    "phase": "zero-phase (forward-backward SOS)",
    "applied_to": "physical mV signal, each lead independently",
}


@dataclass(frozen=True)
class FilteredRecord:
    ecg_id: int
    patient_id: str
    unfiltered: np.ndarray
    filtered: np.ndarray
    calibration_max_abs_diff_mV: float


def select_cohort(
    metadata: pl.DataFrame,
    n_records: int = 100,
    seed: int = DEFAULT_SEED,
) -> pl.DataFrame:
    """Select one record for each of ``n_records`` distinct patients.

    Patients are shuffled with a fixed NumPy generator; within a selected
    patient, one record is chosen with the same generator.  The returned frame
    is ordered by selection order.
    """

    required = {"ecg_id", "patient_id", "filename_lr", "strat_fold"}
    missing = required - set(metadata.columns)
    if missing:
        raise ValueError(f"Missing cohort columns: {sorted(missing)}")
    if n_records <= 0:
        raise ValueError("n_records must be positive")

    patients = sorted(
        str(value)
        for value in metadata["patient_id"].drop_nulls().unique().to_list()
    )
    if len(patients) < n_records:
        raise ValueError(
            f"Requested {n_records} patients but metadata has {len(patients)}"
        )

    rng = np.random.default_rng(seed)
    patient_order = rng.permutation(len(patients))
    selected: list[dict[str, object]] = []

    for patient_index in patient_order:
        patient_id = patients[int(patient_index)]
        rows = metadata.filter(
            pl.col("patient_id").cast(pl.String) == patient_id
        ).sort("ecg_id")
        if rows.height == 0:
            continue
        ecg_ids = rows["ecg_id"].to_list()
        chosen_ecg_id = int(ecg_ids[int(rng.integers(0, len(ecg_ids)))])
        chosen = rows.filter(pl.col("ecg_id") == chosen_ecg_id).row(0, named=True)
        selected.append(
            {
                "selection_order": len(selected) + 1,
                "ecg_id": int(chosen["ecg_id"]),
                "patient_id": patient_id,
                "strat_fold": int(chosen["strat_fold"]),
                "filename_lr": str(chosen["filename_lr"]),
            }
        )
        if len(selected) == n_records:
            break

    if len(selected) != n_records:
        raise RuntimeError("Could not select the requested number of records")
    return pl.DataFrame(selected)


def bandpass_filter(
    signal: np.ndarray,
    *,
    fs: float = 100.0,
    low_hz: float = FILTER_SPEC["low_hz"],
    high_hz: float = FILTER_SPEC["high_hz"],
    order: int = FILTER_SPEC["order"],
    padlen: int = FILTER_SPEC["padlen"],
) -> np.ndarray:
    """Apply a documented zero-phase Butterworth bandpass filter."""

    values = np.asarray(signal, dtype=float)
    if values.ndim != 2:
        raise ValueError("signal must have shape (samples, leads)")
    if not np.isfinite(values).all():
        raise ValueError("signal contains non-finite values")
    if not 0 < low_hz < high_hz < fs / 2:
        raise ValueError("filter cutoffs must satisfy 0 < low < high < fs/2")
    if order < 1:
        raise ValueError("filter order must be positive")
    if values.shape[0] < 10:
        raise ValueError("signal is too short for zero-phase filtering")

    sos = scipy_signal.butter(
        order, [low_hz, high_hz], btype="bandpass", fs=fs, output="sos"
    )
    effective_padlen = min(int(padlen), values.shape[0] - 1)
    filtered = scipy_signal.sosfiltfilt(
        sos,
        values,
        axis=0,
        padtype="odd",
        padlen=effective_padlen,
    )
    if not np.isfinite(filtered).all():
        raise ValueError("filter produced non-finite values")
    return np.asarray(filtered, dtype=float)


def _component_metrics(
    original: np.ndarray,
    reconstructed: np.ndarray,
    lead_names: Sequence[str],
) -> dict[str, object]:
    return {
        "rmse_mV": rmse(original, reconstructed),
        "rmse_uV": rmse(original, reconstructed) * 1000.0,
        "relative_frobenius": relative_frobenius(original, reconstructed),
        "per_lead_rmse_uV": {
            name: value * 1000.0
            for name, value in per_lead_rmse(
                original, reconstructed, lead_names
            ).items()
        },
    }


def pca_reconstruct_record(
    signal: np.ndarray,
    *,
    lead_names: Sequence[str],
    k_values: Iterable[int] = K_VALUES,
) -> tuple[list[dict[str, object]], list[dict[str, object]]]:
    """Run per-record SVD PCA and return long metrics plus spectrum rows."""

    values = np.asarray(signal, dtype=float)
    if values.ndim != 2:
        raise ValueError("signal must have shape (samples, leads)")
    if values.shape[1] != len(lead_names):
        raise ValueError("lead_names length does not match signal columns")
    if not np.isfinite(values).all():
        raise ValueError("signal contains non-finite values")

    mean = values.mean(axis=0)
    centred = values - mean
    u, singular_values, vt = np.linalg.svd(centred, full_matrices=False)
    total_energy = float(np.sum(singular_values**2))
    if total_energy <= 0:
        raise ValueError("record has zero variance")

    evr = singular_values**2 / total_energy
    cumulative = np.cumsum(evr)
    rank = int(np.min(values.shape))

    spectrum: list[dict[str, object]] = []
    for index, (singular, ratio, cum) in enumerate(
        zip(singular_values, evr, cumulative), start=1
    ):
        spectrum.append(
            {
                "component": index,
                "singular_value": float(singular),
                "eigenvalue": float(singular**2 / (values.shape[0] - 1)),
                "explained_variance_ratio": float(ratio),
                "cumulative_explained_variance": float(cum),
            }
        )

    rows: list[dict[str, object]] = []
    for k in k_values:
        k = int(k)
        if not 1 <= k <= rank:
            raise ValueError(f"k={k} is outside valid rank 1..{rank}")
        reconstruction = (
            u[:, :k] @ np.diag(singular_values[:k]) @ vt[:k, :]
        ) + mean
        metrics = _component_metrics(values, reconstruction, lead_names)
        row: dict[str, object] = {
            "k": k,
            "rank": rank,
            "evr_k": float(evr[k - 1]),
            "cumulative_evr_k": float(cumulative[k - 1]),
            "rmse_mV": metrics["rmse_mV"],
            "rmse_uV": metrics["rmse_uV"],
            "relative_frobenius": metrics["relative_frobenius"],
        }
        for lead, value in metrics["per_lead_rmse_uV"].items():
            row[f"rmse_{lead}_uV"] = value
        rows.append(row)

    # A full-rank reconstruction is the numerical baseline.
    full_reconstruction = (u @ np.diag(singular_values) @ vt) + mean
    if not np.allclose(full_reconstruction, values, atol=1e-10, rtol=1e-10):
        raise AssertionError("k=rank reconstruction does not reproduce the signal")

    return rows, spectrum


def filter_difference(
    unfiltered: np.ndarray,
    filtered: np.ndarray,
    *,
    lead_names: Sequence[str],
) -> dict[str, object]:
    """Quantify filtering alteration separately from PCA reconstruction error."""

    original = np.asarray(unfiltered, dtype=float)
    changed = np.asarray(filtered, dtype=float)
    if original.shape != changed.shape:
        raise ValueError("unfiltered and filtered shapes differ")
    metrics = _component_metrics(original, changed, lead_names)
    return {
        "filter_rmse_mV": metrics["rmse_mV"],
        "filter_rmse_uV": metrics["rmse_uV"],
        "filter_relative_frobenius": metrics["relative_frobenius"],
        "filter_rmse_uV_per_lead": metrics["per_lead_rmse_uV"],
    }


def summarise(values: Sequence[float] | np.ndarray) -> dict[str, float]:
    """Distribution summary with mean, median, SD, IQR and percentiles."""

    array = np.asarray(values, dtype=float)
    if array.size == 0:
        raise ValueError("cannot summarise an empty array")
    q05, q25, q75, q95 = np.quantile(array, [0.05, 0.25, 0.75, 0.95])
    return {
        "count": float(array.size),
        "mean": float(np.mean(array)),
        "median": float(np.median(array)),
        "std": float(np.std(array, ddof=1)) if array.size > 1 else 0.0,
        "iqr": float(q75 - q25),
        "p05": float(q05),
        "p25": float(q25),
        "p75": float(q75),
        "p95": float(q95),
        "min": float(np.min(array)),
        "max": float(np.max(array)),
    }
