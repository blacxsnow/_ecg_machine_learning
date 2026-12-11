from __future__ import annotations

import numpy as np
import polars as pl

from experiments.pca_filtered_unfiltered import (
    FILTER_SPEC,
    K_VALUES,
    bandpass_filter,
    filter_difference,
    pca_reconstruct_record,
    select_cohort,
)


def _synthetic_metadata(n_patients: int = 150) -> pl.DataFrame:
    rows = []
    for patient in range(n_patients):
        for record in range(2):
            ecg_id = patient * 2 + record + 1
            rows.append(
                {
                    "ecg_id": ecg_id,
                    "patient_id": float(patient),
                    "filename_lr": f"records100/{ecg_id:05d}_lr",
                    "strat_fold": (patient % 10) + 1,
                }
            )
    return pl.DataFrame(rows)


def test_cohort_selection_is_seeded_and_patient_distinct() -> None:
    metadata = _synthetic_metadata()
    first = select_cohort(metadata, n_records=100, seed=123)
    second = select_cohort(metadata, n_records=100, seed=123)
    other = select_cohort(metadata, n_records=100, seed=456)

    assert first.height == 100
    assert first["patient_id"].n_unique() == 100
    assert first["ecg_id"].n_unique() == 100
    assert first["ecg_id"].to_list() == second["ecg_id"].to_list()
    assert first["ecg_id"].to_list() != other["ecg_id"].to_list()


def test_zero_phase_bandpass_preserves_mid_band_and_removes_baseline() -> None:
    fs = 100.0
    time = np.arange(1000) / fs
    baseline = np.full((1000, 12), 2.0)
    mid = np.sin(2 * np.pi * 5 * time)[:, None]
    high = 0.25 * np.sin(2 * np.pi * 48 * time)[:, None]
    signal = baseline + mid + high

    filtered = bandpass_filter(signal, fs=fs)

    assert filtered.shape == signal.shape
    assert np.isfinite(filtered).all()
    assert abs(float(np.mean(filtered))) < 0.01
    # 5 Hz should survive; the out-of-band baseline and 48 Hz should be small.
    assert np.sqrt(np.mean(filtered[:, 0] ** 2)) > 0.5
    assert np.sqrt(np.mean((filtered - mid)[:, 0] ** 2)) < 0.2


def test_pca_full_rank_reconstruction_is_exact_and_mean_is_restored() -> None:
    rng = np.random.default_rng(7)
    signal = rng.normal(size=(1000, 12)).cumsum(axis=0) / 100.0
    rows, spectrum = pca_reconstruct_record(signal, lead_names=[
        "I", "II", "III", "aVR", "aVL", "aVF", "V1", "V2", "V3", "V4", "V5", "V6"
    ])

    assert len(rows) == len(K_VALUES)
    assert len(spectrum) == 12
    assert np.isclose(sum(item["explained_variance_ratio"] for item in spectrum), 1.0)
    full = next(row for row in rows if row["k"] == 12)
    assert full["rmse_uV"] < 1e-8
    assert full["relative_frobenius"] < 1e-10
    assert set(full) >= {"rmse_mV", "rmse_uV", "relative_frobenius", "evr_k", "cumulative_evr_k"}


def test_pca_errors_decrease_with_rank_and_filter_difference_is_separate() -> None:
    rng = np.random.default_rng(11)
    signal = rng.normal(size=(1000, 12))
    filtered = bandpass_filter(signal, fs=100.0)
    rows, _ = pca_reconstruct_record(signal, lead_names=[f"L{i}" for i in range(12)])
    errors = {int(row["k"]): float(row["rmse_uV"]) for row in rows}
    assert errors[2] > errors[3] > errors[5] > errors[6] > errors[8] > errors[12]

    difference = filter_difference(signal, filtered, lead_names=[f"L{i}" for i in range(12)])
    assert difference["filter_rmse_uV"] > 0
    assert len(difference["filter_rmse_uV_per_lead"]) == 12
    assert FILTER_SPEC["phase"].startswith("zero-phase")


def test_probability_like_evr_values_are_valid() -> None:
    rng = np.random.default_rng(3)
    signal = rng.normal(size=(1000, 12))
    rows, _ = pca_reconstruct_record(signal, lead_names=[f"L{i}" for i in range(12)])
    for row in rows:
        assert 0 <= row["evr_k"] <= 1
        assert 0 <= row["cumulative_evr_k"] <= 1 + 1e-12
