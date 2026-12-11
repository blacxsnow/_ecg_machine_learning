"""Filtered vs unfiltered individual-record PCA on 100 PTB-XL records.

Run:
    conda run -n medresearch python experiments/02_pca_filtered_unfiltered_100_records.py

The experiment is descriptive.  It does not claim that filtering improves
physiological fidelity merely because reconstruction error changes.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import polars as pl
import wfdb

from ecg_ml.config import FIGURES_DIR
from ecg_ml.io import LEADS, find_ptbxl_database, load_ptbxl_metadata, load_ptbxl_record
from ecg_ml.reproducibility import collect_environment, sha256_file
from experiments.pca_filtered_unfiltered import (
    DEFAULT_SEED,
    FILTER_SPEC,
    K_VALUES,
    bandpass_filter,
    filter_difference,
    pca_reconstruct_record,
    select_cohort,
    summarise,
)

TABLES_DIR = FIGURES_DIR.parent / "tables" / "pca_filtered_unfiltered_100_records"
FIGURES_OUT = FIGURES_DIR / "pca_filtered_unfiltered"
REPORT_PATH = FIGURES_DIR.parent / "reports" / "pca_filtered_unfiltered_100_records.md"


def _load_and_validate(
    metadata: pl.DataFrame,
    cohort: pl.DataFrame,
    database: Path,
) -> tuple[list[dict[str, Any]], pl.DataFrame]:
    rows: list[dict[str, Any]] = []
    manifest_rows: list[dict[str, Any]] = []

    for selection in cohort.iter_rows(named=True):
        ecg_id = int(selection["ecg_id"])
        record = load_ptbxl_record(
            ecg_id, fs=100, database=database, metadata=metadata, validate=True
        )
        signal = np.asarray(record.p_signal, dtype=float)
        if signal.shape[1] != len(LEADS):
            raise ValueError(f"ECG {ecg_id}: expected 12 leads, got {signal.shape[1]}")
        if record.fs != 100:
            raise ValueError(f"ECG {ecg_id}: expected 100 Hz, got {record.fs}")
        if record.sig_len != 1000:
            raise ValueError(f"ECG {ecg_id}: expected 1000 samples, got {record.sig_len}")

        row = metadata.filter(pl.col("ecg_id") == ecg_id).row(0, named=True)
        relative_path = str(row["filename_lr"])
        digital = wfdb.rdrecord(str(database / relative_path), physical=False)
        digital_values = np.asarray(digital.d_signal, dtype=float)
        gain = np.asarray(digital.adc_gain, dtype=float)
        baseline = np.asarray(digital.baseline, dtype=float)
        if np.any(gain == 0):
            raise ValueError(f"ECG {ecg_id}: zero ADC gain")
        reconstructed_physical = (digital_values - baseline) / gain
        calibration_diff = float(np.max(np.abs(reconstructed_physical - signal)))

        filtered = bandpass_filter(
            signal,
            fs=100.0,
            low_hz=FILTER_SPEC["low_hz"],
            high_hz=FILTER_SPEC["high_hz"],
            order=FILTER_SPEC["order"],
            padlen=FILTER_SPEC["padlen"],
        )

        rows.append(
            {
                "ecg_id": ecg_id,
                "patient_id": str(selection["patient_id"]),
                "selection_order": int(selection["selection_order"]),
                "strat_fold": int(selection["strat_fold"]),
                "signal_unfiltered": signal,
                "signal_filtered": filtered,
                "calibration_max_abs_diff_mV": calibration_diff,
            }
        )
        manifest_rows.append(
            {
                "selection_order": int(selection["selection_order"]),
                "ecg_id": ecg_id,
                "patient_id": str(selection["patient_id"]),
                "strat_fold": int(selection["strat_fold"]),
                "filename_lr": relative_path,
                "sampling_hz": int(record.fs),
                "samples": int(record.sig_len),
                "leads": int(record.n_sig),
                "lead_names": "|".join(record.sig_name),
                "units": "|".join(record.units),
                "calibration_max_abs_diff_mV": calibration_diff,
            }
        )

    manifest = pl.DataFrame(manifest_rows)
    if manifest["ecg_id"].n_unique() != len(cohort):
        raise AssertionError("Cohort contains duplicate ECG IDs")
    if manifest["patient_id"].n_unique() != len(cohort):
        raise AssertionError("Cohort does not contain 100 distinct patients")
    if manifest["calibration_max_abs_diff_mV"].max() > 1e-9:
        raise AssertionError("Physical signal calibration check failed")
    return rows, manifest


def _figure_waveforms(records: list[dict[str, Any]], out: Path) -> Path:
    first = records[0]
    time = np.arange(1000) / 100.0
    fig, axes = plt.subplots(2, 1, figsize=(14, 7), sharex=True)
    for axis, lead in zip(axes, ["II", "V1"]):
        index = LEADS.index(lead)
        axis.plot(time, first["signal_unfiltered"][:, index], label="Unfiltered", linewidth=0.9)
        axis.plot(time, first["signal_filtered"][:, index], label="Filtered", linewidth=0.9)
        axis.set_ylabel(f"{lead} (mV)")
        axis.grid(alpha=0.3)
        axis.legend()
    axes[-1].set_xlabel("Time (s)")
    fig.suptitle(
        f"PTB-XL ECG {first['ecg_id']} — original and zero-phase filtered"
    )
    fig.tight_layout()
    path = out / "representative_original_filtered.png"
    fig.savefig(path, dpi=180, bbox_inches="tight")
    plt.close(fig)
    return path


def _figure_filter_alteration(records: list[dict[str, Any]], out: Path) -> Path:
    first = records[0]
    time = np.arange(1000) / 100.0
    index = LEADS.index("II")
    difference = first["signal_unfiltered"][:, index] - first["signal_filtered"][:, index]
    fig, axes = plt.subplots(2, 1, figsize=(14, 6), sharex=True)
    axes[0].plot(time, first["signal_unfiltered"][:, index], label="Unfiltered")
    axes[0].plot(time, first["signal_filtered"][:, index], label="Filtered")
    axes[0].set_ylabel("Lead II (mV)")
    axes[0].legend()
    axes[0].grid(alpha=0.3)
    axes[1].plot(time, difference, color="tab:red")
    axes[1].axhline(0, linestyle="--", linewidth=0.8)
    axes[1].set_ylabel("Unfiltered − filtered (mV)")
    axes[1].set_xlabel("Time (s)")
    axes[1].grid(alpha=0.3)
    fig.suptitle("Filtering alteration is separate from PCA reconstruction error")
    fig.tight_layout()
    path = out / "filter_alteration.png"
    fig.savefig(path, dpi=180, bbox_inches="tight")
    plt.close(fig)
    return path


def _figure_reconstruction_grid(
    records: list[dict[str, Any]], out: Path, k_values: tuple[int, ...] = K_VALUES
) -> Path:
    first = records[0]
    time = np.arange(1000) / 100.0
    lead_index = LEADS.index("II")
    fig, axes = plt.subplots(2, len(k_values), figsize=(18, 7), sharex=True, sharey=True)
    for row, condition in enumerate(["unfiltered", "filtered"]):
        signal = first[f"signal_{condition}"]
        metrics_by_k = first[f"pca_{condition}"]
        for column, k in enumerate(k_values):
            axes[row, column].plot(time, signal[:, lead_index], color="black", linewidth=0.8, label="Original")
            axes[row, column].plot(
                time, metrics_by_k[k]["reconstruction"][:, lead_index],
                color="tab:orange", linewidth=0.8, label="Reconstruction"
            )
            axes[row, column].set_title(f"{condition}, k={k}")
            axes[row, column].grid(alpha=0.25)
    axes[0, 0].legend(fontsize=8)
    for axis in axes[-1, :]:
        axis.set_xlabel("Time (s)")
    for axis in axes[:, 0]:
        axis.set_ylabel("Lead II (mV)")
    fig.suptitle(f"ECG {first['ecg_id']} — reconstruction across k")
    fig.tight_layout()
    path = out / "reconstruction_k_comparison.png"
    fig.savefig(path, dpi=170, bbox_inches="tight")
    plt.close(fig)
    return path


def _figure_rmse_vs_k(distribution: pl.DataFrame, out: Path) -> Path:
    fig, axes = plt.subplots(1, 2, figsize=(14, 5))
    for axis, metric, label in zip(
        axes,
        ["rmse_uV", "relative_frobenius"],
        ["RMSE (µV)", "Relative Frobenius error"],
    ):
        for condition, color in [("unfiltered", "tab:blue"), ("filtered", "tab:orange")]:
            subset = distribution.filter(
                (pl.col("metric") == metric) & (pl.col("condition") == condition)
            ).sort("k")
            axis.plot(subset["k"], subset["median"], marker="o", label=condition, color=color)
            axis.fill_between(
                subset["k"], subset["p25"], subset["p75"], alpha=0.15, color=color
            )
        axis.set_xlabel("Number of components")
        axis.set_ylabel(label)
        axis.set_title(f"{label} (median, IQR band)")
        axis.grid(alpha=0.3)
        axis.legend()
    fig.tight_layout()
    path = out / "rmse_vs_components.png"
    fig.savefig(path, dpi=180, bbox_inches="tight")
    plt.close(fig)
    return path


def _figure_distributions(metrics: pl.DataFrame, out: Path) -> Path:
    fig, axis = plt.subplots(figsize=(12, 6))
    positions = []
    data = []
    labels = []
    for idx, condition in enumerate(["unfiltered", "filtered"]):
        for j, k in enumerate(K_VALUES):
            values = metrics.filter(
                (pl.col("condition") == condition) & (pl.col("k") == k)
            )["rmse_uV"].to_numpy()
            positions.append(idx * 10 + j)
            data.append(values)
            labels.append(f"{condition[:3]}\nk={k}")
    axis.boxplot(data, positions=positions, widths=0.7, showfliers=False)
    axis.set_xticks(positions)
    axis.set_xticklabels(labels, rotation=90, fontsize=7)
    axis.set_ylabel("Per-record RMSE (µV)")
    axis.set_title("Per-record reconstruction error distributions")
    axis.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    path = out / "per_record_rmse_distribution.png"
    fig.savefig(path, dpi=180, bbox_inches="tight")
    plt.close(fig)
    return path


def _figure_per_lead(per_lead: pl.DataFrame, out: Path) -> Path:
    selected = per_lead.filter(pl.col("k") == 6).sort("k")
    fig, axis = plt.subplots(figsize=(13, 5))
    width = 0.38
    x = np.arange(len(LEADS))
    for offset, condition in [(-width / 2, "unfiltered"), (width / 2, "filtered")]:
        subset = selected.filter(pl.col("condition") == condition)
        values = [float(subset.filter(pl.col("lead") == lead)["mean"].item()) for lead in LEADS]
        axis.bar(x + offset, values, width=width, label=condition)
    axis.set_xticks(x)
    axis.set_xticklabels(LEADS)
    axis.set_ylabel("Mean RMSE (µV)")
    axis.set_title("Per-lead reconstruction RMSE at k=6")
    axis.grid(axis="y", alpha=0.3)
    axis.legend()
    fig.tight_layout()
    path = out / "per_lead_rmse_comparison.png"
    fig.savefig(path, dpi=180, bbox_inches="tight")
    plt.close(fig)
    return path


def _figure_explained_variance(variance: pl.DataFrame, out: Path) -> Path:
    fig, axis = plt.subplots(figsize=(8, 5))
    for condition in ["unfiltered", "filtered"]:
        subset = variance.filter(
            (pl.col("condition") == condition) & (pl.col("statistic") == "mean")
        ).sort("component")
        axis.plot(
            subset["component"], subset["cumulative"], marker="o", label=condition
        )
    axis.set_xlabel("Number of components")
    axis.set_ylabel("Cumulative explained variance")
    axis.set_ylim(0, 1.02)
    axis.set_title("Explained variance across records (mean)")
    axis.grid(alpha=0.3)
    axis.legend()
    fig.tight_layout()
    path = out / "explained_variance_curves.png"
    fig.savefig(path, dpi=180, bbox_inches="tight")
    plt.close(fig)
    return path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--n-records", type=int, default=100)
    parser.add_argument("--database", type=Path, default=None)
    parser.add_argument("--table-dir", type=Path, default=TABLES_DIR)
    parser.add_argument("--figure-dir", type=Path, default=FIGURES_OUT)
    args = parser.parse_args(argv)

    database = find_ptbxl_database(args.database)
    metadata = load_ptbxl_metadata(database)
    cohort = select_cohort(metadata, n_records=args.n_records, seed=args.seed)

    final_records, manifest = _load_and_validate(metadata, cohort, database)

    # Attach per-k reconstructions to the in-memory records for plotting.
    record_metric_rows: list[dict[str, Any]] = []
    spectrum_rows: list[dict[str, Any]] = []
    filter_rows: list[dict[str, Any]] = []

    for record in final_records:
        for condition in ["unfiltered", "filtered"]:
            metrics, spectrum = pca_reconstruct_record(
                record[f"signal_{condition}"],
                lead_names=LEADS,
                k_values=K_VALUES,
            )
            signal = record[f"signal_{condition}"]
            mean = signal.mean(axis=0)
            u, singular, vt = np.linalg.svd(signal - mean, full_matrices=False)
            reconstructions = {}
            for row in metrics:
                k = int(row["k"])
                reconstructions[k] = {
                    **row,
                    "reconstruction": (u[:, :k] @ np.diag(singular[:k]) @ vt[:k, :]) + mean,
                }
            record[f"pca_{condition}"] = reconstructions
            for row in metrics:
                record_metric_rows.append(
                    {
                        "ecg_id": record["ecg_id"],
                        "patient_id": record["patient_id"],
                        "condition": condition,
                        **row,
                    }
                )
            for row in spectrum:
                spectrum_rows.append(
                    {
                        "ecg_id": record["ecg_id"],
                        "patient_id": record["patient_id"],
                        "condition": condition,
                        **row,
                    }
                )
        alteration = filter_difference(
            record["signal_unfiltered"], record["signal_filtered"], lead_names=LEADS
        )
        record["filter_metrics"] = alteration
        filter_row = {
            "ecg_id": record["ecg_id"],
            "patient_id": record["patient_id"],
            "calibration_max_abs_diff_mV": record["calibration_max_abs_diff_mV"],
            "filter_rmse_mV": alteration["filter_rmse_mV"],
            "filter_rmse_uV": alteration["filter_rmse_uV"],
            "filter_relative_frobenius": alteration["filter_relative_frobenius"],
        }
        for lead, value in alteration["filter_rmse_uV_per_lead"].items():
            filter_row[f"filter_rmse_{lead}_uV"] = value
        filter_rows.append(filter_row)

    metrics_frame = pl.DataFrame(record_metric_rows)
    spectrum_frame = pl.DataFrame(spectrum_rows)
    filter_frame = pl.DataFrame(filter_rows)

    # Distribution summaries.
    distribution_rows = []
    for condition in ["unfiltered", "filtered"]:
        for k in K_VALUES:
            subset = metrics_frame.filter(
                (pl.col("condition") == condition) & (pl.col("k") == k)
            )
            for metric in ["rmse_mV", "rmse_uV", "relative_frobenius", "evr_k", "cumulative_evr_k"]:
                summary = summarise(subset[metric].to_numpy())
                distribution_rows.append(
                    {"condition": condition, "k": k, "metric": metric, **summary}
                )
    distribution = pl.DataFrame(distribution_rows)

    # Paired differences: filtered minus unfiltered, matched by ecg_id.
    paired_rows = []
    for k in K_VALUES:
        for metric in ["rmse_uV", "relative_frobenius"]:
            pivoted = metrics_frame.filter(pl.col("k") == k).pivot(
                values=metric, index="ecg_id", on="condition"
            )
            differences = (
                pivoted["filtered"].to_numpy() - pivoted["unfiltered"].to_numpy()
            )
            paired_rows.append(
                {"k": k, "metric": f"{metric}_filtered_minus_unfiltered", **summarise(differences)}
            )
    paired = pl.DataFrame(paired_rows)

    # Per-lead summaries.
    lead_rows = []
    for condition in ["unfiltered", "filtered"]:
        for k in K_VALUES:
            subset = metrics_frame.filter(
                (pl.col("condition") == condition) & (pl.col("k") == k)
            )
            for lead in LEADS:
                values = subset[f"rmse_{lead}_uV"].to_numpy()
                lead_rows.append(
                    {"condition": condition, "k": k, "lead": lead, **summarise(values)}
                )
    per_lead = pl.DataFrame(lead_rows)

    filter_lead_rows = []
    for lead in LEADS:
        values = filter_frame[f"filter_rmse_{lead}_uV"].to_numpy()
        filter_lead_rows.append({"lead": lead, **summarise(values)})
    filter_per_lead = pl.DataFrame(filter_lead_rows)

    # Explained variance summary.
    variance_rows = []
    for condition in ["unfiltered", "filtered"]:
        for component in range(1, 13):
            subset = spectrum_frame.filter(
                (pl.col("condition") == condition)
                & (pl.col("component") == component)
            )
            for statistic in ["mean", "median"]:
                values = subset["explained_variance_ratio"].to_numpy()
                cumulative = subset["cumulative_explained_variance"].to_numpy()
                variance_rows.append(
                    {
                        "condition": condition,
                        "component": component,
                        "statistic": statistic,
                        "evr": float(np.mean(values) if statistic == "mean" else np.median(values)),
                        "cumulative": float(
                            np.mean(cumulative) if statistic == "mean" else np.median(cumulative)
                        ),
                    }
                )
    variance = pl.DataFrame(variance_rows)

    filter_summary = pl.DataFrame(
        [
            {
                "metric": metric,
                **summarise(filter_frame[column].to_numpy()),
            }
            for metric, column in [
                ("filter_rmse_mV", "filter_rmse_mV"),
                ("filter_rmse_uV", "filter_rmse_uV"),
                ("filter_relative_frobenius", "filter_relative_frobenius"),
            ]
        ]
    )

    table_dir = args.table_dir
    figure_dir = args.figure_dir
    table_dir.mkdir(parents=True, exist_ok=True)
    figure_dir.mkdir(parents=True, exist_ok=True)

    manifest.write_csv(table_dir / "cohort_manifest.csv")
    metrics_frame.write_csv(table_dir / "record_metrics.csv")
    spectrum_frame.write_csv(table_dir / "pca_spectrum.csv")
    filter_frame.write_csv(table_dir / "filter_metrics.csv")
    distribution.write_csv(table_dir / "distribution_summary.csv")
    paired.write_csv(table_dir / "paired_differences.csv")
    per_lead.write_csv(table_dir / "per_lead_summary.csv")
    filter_per_lead.write_csv(table_dir / "filter_per_lead_summary.csv")
    variance.write_csv(table_dir / "explained_variance_summary.csv")
    filter_summary.write_csv(table_dir / "filter_summary.csv")

    config = {
        "experiment": "filtered_vs_unfiltered_individual_record_pca",
        "dataset": "PTB-XL 1.0.3",
        "dataset_path": str(database),
        "n_records": len(final_records),
        "n_patients": int(manifest["patient_id"].n_unique()),
        "selection": {
            "method": "shuffle unique patient IDs with NumPy default_rng; choose one record per selected patient",
            "seed": args.seed,
        },
        "sampling_hz": 100,
        "leads": LEADS,
        "k_values": list(K_VALUES),
        "filter": FILTER_SPEC,
        "coefficient_domain": "SVD of centred record; reconstruction restores per-lead means",
        "environment": collect_environment(Path(__file__).resolve().parent.parent),
        "cohort_manifest_sha256": sha256_file(table_dir / "cohort_manifest.csv"),
    }
    (table_dir / "configuration.json").write_text(
        json.dumps(config, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )

    figures = [
        _figure_waveforms(final_records, figure_dir),
        _figure_filter_alteration(final_records, figure_dir),
        _figure_reconstruction_grid(final_records, figure_dir),
        _figure_rmse_vs_k(distribution, figure_dir),
        _figure_distributions(metrics_frame, figure_dir),
        _figure_per_lead(per_lead, figure_dir),
        _figure_explained_variance(variance, figure_dir),
    ]

    print(
        json.dumps(
            {
                "records": len(final_records),
                "patients": int(manifest["patient_id"].n_unique()),
                "tables": str(table_dir),
                "figures": [str(path) for path in figures],
                "config": str(table_dir / "configuration.json"),
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
