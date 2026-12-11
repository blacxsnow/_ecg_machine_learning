"""Structural lead geometry versus empirical PCA rank.

The six limb leads have an exact rank-2 construction from leads I and II.
Together with six precordial leads this gives an exact structural 12-lead
subspace of dimension 8.  This module compares the residual to that exact
subspace with the best empirical rank-8 PCA residual for the same record.
"""

from __future__ import annotations

from typing import Iterable, Sequence

import numpy as np

from ecg_ml.leads import LIMB_TRANSFORM, limb_residuals
from ecg_ml.metrics import rmse
from experiments.pca_filtered_unfiltered import summarise
from experiments.pca_filtered_unfiltered import K_VALUES, pca_reconstruct_record

PRECORDIAL_COUNT = 6
STRUCTURAL_RANK = 2 + PRECORDIAL_COUNT


def structural_basis() -> tuple[np.ndarray, np.ndarray]:
    """Return ``(B, Q)`` for the exact rank-8 12-lead structural subspace.

    Columns 0–1 are the limb degrees (I, II); columns 2–7 are V1–V6.
    ``Q`` is an orthonormal basis obtained by QR.
    """

    basis = np.zeros((12, STRUCTURAL_RANK), dtype=float)
    basis[:6, :2] = LIMB_TRANSFORM
    basis[6:, 2:] = np.eye(PRECORDIAL_COUNT)
    if np.linalg.matrix_rank(basis) != STRUCTURAL_RANK:
        raise AssertionError("Structural lead basis is not rank 8")
    q, _ = np.linalg.qr(basis)
    return basis, q


def limb_identity_metrics(signal: np.ndarray) -> dict[str, float]:
    """Return per-identity and combined limb residual metrics in µV."""

    values = np.asarray(signal, dtype=float)
    if values.ndim != 2 or values.shape[1] != 12:
        raise ValueError("signal must have shape (samples, 12)")
    residuals = limb_residuals(values[:, :6])
    result: dict[str, float] = {}
    for name, residual in residuals.items():
        result[f"limb_{name}_rmse_uV"] = float(
            np.sqrt(np.mean(residual**2)) * 1000.0
        )
        result[f"limb_{name}_max_uV"] = float(np.max(np.abs(residual)) * 1000.0)
    stacked = np.stack(list(residuals.values()), axis=0)
    result["limb_rmse_uV"] = float(np.sqrt(np.mean(stacked**2)) * 1000.0)
    result["limb_max_uV"] = float(np.max(np.abs(stacked)) * 1000.0)
    return result


def structural_projection_metrics(
    signal: np.ndarray,
    *,
    q: np.ndarray | None = None,
    lead_names: Sequence[str] | None = None,
) -> dict[str, object]:
    """Residual of the centred record to the exact rank-8 structural subspace."""

    values = np.asarray(signal, dtype=float)
    if values.ndim != 2 or values.shape[1] != 12:
        raise ValueError("signal must have shape (samples, 12)")
    if lead_names is not None and values.shape[1] != len(lead_names):
        raise ValueError("lead_names length does not match signal columns")
    q = structural_basis()[1] if q is None else q
    if q.shape != (12, STRUCTURAL_RANK):
        raise ValueError("q must be 12 x 8")

    centred = values - values.mean(axis=0)
    projection = centred @ q @ q.T
    residual = centred - projection
    centred_energy = float(np.sum(centred**2))
    residual_energy = float(np.sum(residual**2))
    if centred_energy <= 0:
        raise ValueError("record has zero variance")

    per_lead = np.sqrt(np.mean(residual**2, axis=0)) * 1000.0
    return {
        "struct8_rmse_uV": float(np.sqrt(np.mean(residual**2)) * 1000.0),
        "struct8_relative_frobenius": float(
            np.linalg.norm(residual, ord="fro") / np.linalg.norm(centred, ord="fro")
        ),
        "struct8_energy_captured": float(1.0 - residual_energy / centred_energy),
        "struct8_residual_energy_fraction": float(residual_energy / centred_energy),
        "struct8_per_lead_rmse_uV": {
            name: float(value) for name, value in zip(lead_names, per_lead)
        } if lead_names is not None else {},
    }


def structural_vs_pca(
    signal: np.ndarray,
    *,
    condition: str,
    lead_names: Sequence[str],
    k_values: Iterable[int] = K_VALUES,
    return_pca_rows: bool = False,
):
    """Return one record's structural/PCA comparison and its spectrum.

    Set ``return_pca_rows=True`` to also return the per-k PCA metric rows.
    """

    q = structural_basis()[1]
    structural = structural_projection_metrics(signal, q=q, lead_names=lead_names)
    structural_per_lead = structural.pop("struct8_per_lead_rmse_uV")
    limb = limb_identity_metrics(signal)
    pca_rows, spectrum = pca_reconstruct_record(
        signal, lead_names=lead_names, k_values=k_values
    )
    pca_by_k = {int(row["k"]): row for row in pca_rows}
    pca8 = pca_by_k[8]["rmse_uV"]
    pca6 = pca_by_k[6]["rmse_uV"]
    pca12 = pca_by_k[12]["rmse_uV"]
    struct8 = structural["struct8_rmse_uV"]

    # Singular-value tail after the 8th component, from the already-computed SVD.
    singular = np.asarray([item["singular_value"] for item in spectrum], dtype=float)
    tail_energy = float(np.sum(singular[8:] ** 2) / np.sum(singular**2))

    row: dict[str, object] = {
        "condition": condition,
        **structural,
        **limb,
        "pca2_rmse_uV": pca_by_k[2]["rmse_uV"],
        "pca3_rmse_uV": pca_by_k[3]["rmse_uV"],
        "pca5_rmse_uV": pca_by_k[5]["rmse_uV"],
        "pca6_rmse_uV": pca6,
        "pca8_rmse_uV": pca8,
        "pca12_rmse_uV": pca12,
        "pca8_minus_struct8_uV": float(pca8 - struct8),
        "pca8_over_struct8": float(pca8 / struct8) if struct8 > 0 else None,
        "pca8_tail_energy_fraction": tail_energy,
    }
    for lead, value in structural_per_lead.items():
        row[f"struct8_rmse_{lead}_uV"] = value
    if return_pca_rows:
        return row, spectrum, pca_rows
    return row, spectrum


def summarize_structural(rows: Iterable[dict[str, object]]) -> list[dict[str, object]]:
    """Summarize structural/PCA metrics by condition."""

    rows = list(rows)
    metrics = [
        "struct8_rmse_uV",
        "struct8_relative_frobenius",
        "struct8_energy_captured",
        "limb_rmse_uV",
        "limb_max_uV",
        "pca6_rmse_uV",
        "pca8_rmse_uV",
        "pca12_rmse_uV",
        "pca8_minus_struct8_uV",
        "pca8_over_struct8",
        "pca8_tail_energy_fraction",
    ]
    summary: list[dict[str, object]] = []
    for condition in sorted({str(row["condition"]) for row in rows}):
        selection = [row for row in rows if row["condition"] == condition]
        for metric in metrics:
            values = np.array([row[metric] for row in selection], dtype=float)
            summary.append(
                {"condition": condition, "metric": metric, **summarise(values)}
            )
    return summary


def paired_condition_summary(rows: Iterable[dict[str, object]]) -> list[dict[str, object]]:
    """Filtered-minus-unfiltered paired differences by ECG ID."""

    rows = list(rows)
    by_id: dict[int, dict[str, dict[str, object]]] = {}
    for row in rows:
        by_id.setdefault(int(row["ecg_id"]), {})[str(row["condition"])] = row
    output: list[dict[str, object]] = []
    for metric in ["struct8_rmse_uV", "limb_rmse_uV", "pca8_rmse_uV", "pca8_over_struct8"]:
        differences = []
        for conditions in by_id.values():
            if "filtered" in conditions and "unfiltered" in conditions:
                differences.append(
                    float(conditions["filtered"][metric]) - float(conditions["unfiltered"][metric])
                )
        output.append({"metric": metric, **summarise(differences)})
    return output
