"""Revised full-cohort PTB-XL PCA: sampling rate, unfiltered only.

Revision of ``experiments/05_full_cohort_pca_sampling_filter.py``.

Changes requested for this version:

* the Butterworth band-pass filtering condition is discontinued;
* ECG 10565 is excluded from both 100 Hz and 500 Hz analyses because its
  500 Hz lead-I digital recording contains a confirmed corruption block;
* all other eligible records are retained, including the other records of
  patient 17505;
* only unfiltered individual-record PCA and structural rank-8 comparisons are
  recomputed, at k = 2, 3, 5, 6, 8, 12.

Raw PTB-XL files are never modified.  Historical results from experiment 3
remain untouched; this script writes to a separate revision directory.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import polars as pl
import wfdb

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from ecg_ml.config import FIGURES_DIR
from ecg_ml.io import LEADS, find_ptbxl_database, load_ptbxl_metadata
from ecg_ml.reproducibility import collect_environment, sha256_file
from experiments.pca_filtered_unfiltered import K_VALUES, summarise
from experiments.structural_rank import structural_vs_pca

EXCLUDED_ECG_IDS = {10565}
EXCLUSION_REASONS = {
    10565: (
        "Confirmed corruption in the 500 Hz digital lead-I recording: samples "
        "2048-4095 (4.096-8.192 s) contain a 2048-sample, near-full-scale, "
        "high-entropy block that is absent from the paired 100 Hz record and "
        "from the other 11 leads. Excluded from both 100 Hz and 500 Hz "
        "analyses to avoid conditioning the revised comparison on a corrupted "
        "record. Raw files preserved unchanged."
    )
}
EXPECTED_NAMES = [lead.upper() for lead in LEADS]
TABLES = FIGURES_DIR.parent / "tables" / "full_cohort_pca_unfiltered_revised"
FIGURES = FIGURES_DIR / "full_cohort_pca_unfiltered_revised"
ORIGINAL_TABLES = FIGURES_DIR.parent / "tables" / "full_cohort_pca_sampling_filter"

STRUCTURAL_METRICS = [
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


def _split_for_fold(fold: int) -> str:
    if 1 <= fold <= 8:
        return "train"
    if fold == 9:
        return "validation"
    if fold == 10:
        return "test"
    raise ValueError(f"Unexpected fold {fold}")


def _load_signal(database: Path, filename: str, expected_fs: int) -> np.ndarray:
    """Load one raw PTB-XL record as physical mV without any filtering."""

    path = database / filename
    record = wfdb.rdrecord(str(path), physical=False)
    if int(record.fs) != expected_fs:
        raise ValueError(f"expected {expected_fs} Hz, got {record.fs}")
    if record.d_signal is None:
        raise ValueError("no digital signal")
    if record.n_sig != 12:
        raise ValueError(f"expected 12 leads, got {record.n_sig}")
    if [str(name).upper() for name in record.sig_name] != EXPECTED_NAMES:
        raise ValueError(f"unexpected lead order: {record.sig_name}")
    if any(str(unit).lower() != "mv" for unit in record.units):
        raise ValueError(f"unexpected units: {record.units}")
    expected_samples = 1000 if expected_fs == 100 else 5000
    if record.sig_len != expected_samples:
        raise ValueError(f"expected {expected_samples} samples, got {record.sig_len}")
    gain = np.asarray(record.adc_gain, dtype=float)
    baseline = np.asarray(record.baseline, dtype=float)
    if gain.shape != (12,) or np.any(gain == 0):
        raise ValueError("invalid ADC gain")
    signal = (np.asarray(record.d_signal, dtype=float) - baseline) / gain
    if signal.shape != (expected_samples, 12):
        raise ValueError(f"unexpected physical shape {signal.shape}")
    if not np.isfinite(signal).all():
        raise ValueError("non-finite physical signal")
    return signal


def _summary_rows(
    frame: pl.DataFrame, group_columns: list[str], metric: str
) -> list[dict]:
    grouped = (
        frame.group_by(group_columns)
        .agg(
            pl.col(metric).mean().alias("mean"),
            pl.col(metric).median().alias("median"),
            pl.col(metric).std().alias("std"),
            (pl.col(metric).quantile(0.75) - pl.col(metric).quantile(0.25)).alias(
                "iqr"
            ),
            pl.col(metric).quantile(0.05).alias("p05"),
            pl.col(metric).quantile(0.25).alias("p25"),
            pl.col(metric).quantile(0.75).alias("p75"),
            pl.col(metric).quantile(0.95).alias("p95"),
            pl.col(metric).min().alias("min"),
            pl.col(metric).max().alias("max"),
            pl.len().alias("count"),
        )
        .sort(group_columns)
    )
    rows = []
    for row in grouped.iter_rows(named=True):
        rows.append(
            {
                **{key: row[key] for key in group_columns},
                "metric": metric,
                **{
                    key: row[key]
                    for key in [
                        "mean",
                        "median",
                        "std",
                        "iqr",
                        "p05",
                        "p25",
                        "p75",
                        "p95",
                        "min",
                        "max",
                        "count",
                    ]
                },
            }
        )
    return rows


def _paired_rate(frame: pl.DataFrame) -> pl.DataFrame:
    base = (
        frame.filter(pl.col("rate") == 100)
        .select(["ecg_id", "k", "rmse_uV", "relative_frobenius"])
        .rename({"rmse_uV": "rmse_uV_100", "relative_frobenius": "rel_100"})
    )
    other = (
        frame.filter(pl.col("rate") == 500)
        .select(["ecg_id", "k", "rmse_uV", "relative_frobenius"])
        .rename({"rmse_uV": "rmse_uV_500", "relative_frobenius": "rel_500"})
    )
    return base.join(other, on=["ecg_id", "k"], how="inner").with_columns(
        (pl.col("rmse_uV_500") - pl.col("rmse_uV_100")).alias("rmse_uV_diff"),
        (pl.col("rel_500") - pl.col("rel_100")).alias("rel_diff"),
    )


# ---------------------------------------------------------------------------
# Figures
# ---------------------------------------------------------------------------
def _figure_rmse(distribution: pl.DataFrame, path: Path) -> None:
    fig, axis = plt.subplots(figsize=(9, 5))
    for rate in [100, 500]:
        subset = distribution.filter(
            (pl.col("rate") == rate) & (pl.col("metric") == "rmse_uV")
        ).sort("k")
        axis.plot(subset["k"], subset["median"], marker="o", label=f"{rate} Hz")
        axis.fill_between(subset["k"], subset["p25"], subset["p75"], alpha=0.12)
    axis.set_xlabel("Number of components")
    axis.set_ylabel("Median reconstruction RMSE (µV)")
    axis.set_yscale("log")
    axis.set_title("Unfiltered reconstruction error (median, IQR band)")
    axis.grid(alpha=0.3, which="both")
    axis.legend()
    fig.tight_layout()
    fig.savefig(path, dpi=180, bbox_inches="tight")
    plt.close(fig)


def _figure_paired_rate(pairs: pl.DataFrame, path: Path) -> None:
    fig, axis = plt.subplots(figsize=(9, 4.8))
    ks = sorted(pairs["k"].unique().to_list())
    data = [pairs.filter(pl.col("k") == k)["rmse_uV_diff"].to_numpy() for k in ks]
    axis.boxplot(data, showfliers=False)
    axis.set_xticks(range(1, len(ks) + 1))
    axis.set_xticklabels(ks)
    axis.axhline(0, color="black", linewidth=0.8, linestyle="--")
    axis.set_xlabel("k")
    axis.set_ylabel("500 Hz minus 100 Hz RMSE (µV)")
    axis.set_title("Paired sampling-rate difference")
    axis.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(path, dpi=180, bbox_inches="tight")
    plt.close(fig)


def _figure_spectrum(spectrum_summary: pl.DataFrame, path: Path) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(13, 4.5))
    for rate in [100, 500]:
        evr = spectrum_summary.filter(
            (pl.col("rate") == rate)
            & (pl.col("field") == "explained_variance_ratio")
        ).sort("component")
        cumulative = spectrum_summary.filter(
            (pl.col("rate") == rate)
            & (pl.col("field") == "cumulative_explained_variance")
        ).sort("component")
        axes[0].plot(evr["component"], evr["mean"], marker="o", label=f"{rate} Hz")
        axes[1].plot(
            cumulative["component"], cumulative["mean"], marker="o", label=f"{rate} Hz"
        )
    axes[0].set_xlabel("Component")
    axes[0].set_ylabel("Mean explained variance ratio")
    axes[0].set_title("Individual-record explained variance")
    axes[1].set_xlabel("Component")
    axes[1].set_ylabel("Mean cumulative EVR")
    axes[1].set_ylim(0, 1.02)
    axes[1].set_title("Cumulative explained variance")
    for axis in axes:
        axis.grid(alpha=0.3)
    axes[0].legend()
    fig.tight_layout()
    fig.savefig(path, dpi=180, bbox_inches="tight")
    plt.close(fig)


def _figure_structural(structural: pl.DataFrame, path: Path) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(13, 4.8))
    rates = [100, 500]
    ratios = [
        structural.filter(pl.col("rate") == rate)["pca8_over_struct8"].to_numpy()
        for rate in rates
    ]
    axes[0].boxplot(ratios, showfliers=False)
    axes[0].set_xticks(range(1, len(rates) + 1))
    axes[0].set_xticklabels([f"{rate} Hz" for rate in rates])
    axes[0].set_ylabel("PCA8 / structural8 residual")
    axes[0].set_title("Empirical vs exact structural rank-8")
    axes[0].grid(axis="y", alpha=0.3)

    for rate in rates:
        subset = structural.filter(pl.col("rate") == rate)
        axes[1].scatter(
            subset["struct8_rmse_uV"],
            subset["pca8_rmse_uV"],
            s=4,
            alpha=0.25,
            label=f"{rate} Hz",
        )
    axes[1].set_xscale("log")
    axes[1].set_yscale("log")
    axes[1].set_xlabel("Structural rank-8 residual (µV)")
    axes[1].set_ylabel("Empirical PCA8 residual (µV)")
    axes[1].set_title("Structural vs empirical residual")
    axes[1].grid(alpha=0.3, which="both")
    axes[1].legend()
    fig.tight_layout()
    fig.savefig(path, dpi=180, bbox_inches="tight")
    plt.close(fig)


def _figure_patient(patient: pl.DataFrame, path: Path) -> None:
    fig, axis = plt.subplots(figsize=(8, 5))
    rates = [100, 500]
    values = [
        patient.filter((pl.col("rate") == rate) & (pl.col("k") == 8))[
            "rmse_mean_uV"
        ].to_numpy()
        for rate in rates
    ]
    axis.boxplot(values, showfliers=False)
    axis.set_xticks(range(1, len(rates) + 1))
    axis.set_xticklabels([f"{rate} Hz" for rate in rates])
    axis.set_ylabel("Patient-mean RMSE at k=8 (µV)")
    axis.set_title("Patient-level reconstruction error")
    axis.set_yscale("log")
    axis.grid(axis="y", alpha=0.3, which="both")
    fig.tight_layout()
    fig.savefig(path, dpi=180, bbox_inches="tight")
    plt.close(fig)


def _figure_split(split: pl.DataFrame, path: Path) -> None:
    fig, axis = plt.subplots(figsize=(9, 5))
    splits = ["train", "validation", "test"]
    rates = [100, 500]
    width = 0.8 / len(rates)
    x = np.arange(len(splits))
    for index, rate in enumerate(rates):
        values = [
            float(
                split.filter(
                    (pl.col("rate") == rate)
                    & (pl.col("split") == name)
                    & (pl.col("k") == 8)
                    & (pl.col("metric") == "rmse_uV")
                )["median"].item()
            )
            for name in splits
        ]
        axis.bar(
            x + (index - (len(rates) - 1) / 2) * width,
            values,
            width=width,
            label=f"{rate} Hz",
        )
    axis.set_xticks(x)
    axis.set_xticklabels(splits)
    axis.set_ylabel("Median RMSE at k=8 (µV)")
    axis.set_title("Train / validation / test reconstruction error")
    axis.set_yscale("log")
    axis.grid(axis="y", alpha=0.3, which="both")
    axis.legend()
    fig.tight_layout()
    fig.savefig(path, dpi=180, bbox_inches="tight")
    plt.close(fig)


def _figure_per_lead(per_lead: pl.DataFrame, path: Path) -> None:
    fig, axis = plt.subplots(figsize=(10, 5))
    width = 0.8 / 2
    x = np.arange(len(LEADS))
    for index, rate in enumerate([100, 500]):
        subset = per_lead.filter((pl.col("rate") == rate) & (pl.col("k") == 8))
        lookup = {row["lead"]: row["mean"] for row in subset.iter_rows(named=True)}
        axis.bar(
            x + (index - 0.5) * width,
            [lookup[lead] for lead in LEADS],
            width=width,
            label=f"{rate} Hz",
        )
    axis.set_xticks(x)
    axis.set_xticklabels(LEADS, rotation=45)
    axis.set_ylabel("Mean RMSE at k=8 (µV)")
    axis.set_title("Per-lead reconstruction error")
    axis.set_yscale("log")
    axis.grid(axis="y", alpha=0.3, which="both")
    axis.legend()
    fig.tight_layout()
    fig.savefig(path, dpi=180, bbox_inches="tight")
    plt.close(fig)


def _figure_exclusion_effect(effect: pl.DataFrame, path: Path) -> None:
    subset = effect.filter(pl.col("metric") == "rmse_uV")
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.8))
    ks = sorted(subset["k"].unique().to_list())
    x = np.arange(len(ks))
    for index, rate in enumerate([100, 500]):
        axis = axes[index]
        rows = subset.filter(pl.col("rate") == rate).sort("k")
        axis.plot(x, rows["original_all_mean"], marker="o", label="original all")
        axis.plot(x, rows["revised_mean"], marker="s", label="revised (no 10565)")
        axis.set_xticks(x)
        axis.set_xticklabels(ks)
        axis.set_xlabel("k")
        axis.set_ylabel("Mean RMSE (µV)")
        axis.set_yscale("log")
        axis.set_title(f"{rate} Hz: effect of excluding ECG 10565")
        axis.grid(alpha=0.3, which="both")
        axis.legend()
    fig.tight_layout()
    fig.savefig(path, dpi=180, bbox_inches="tight")
    plt.close(fig)


def _figure_outliers(outliers: pl.DataFrame, path: Path) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(12, 5))
    for index, rate in enumerate([100, 500]):
        axis = axes[index]
        subset = (
            outliers.filter(pl.col("rate") == rate)
            .sort("struct8_rmse_uV", descending=True)
            .head(15)
        )
        y = np.arange(subset.height)[::-1]
        axis.barh(y, subset["struct8_rmse_uV"])
        axis.set_yticks(y)
        axis.set_yticklabels(
            [f"{int(r['ecg_id'])}" for r in subset.iter_rows(named=True)],
            fontsize=7,
        )
        axis.set_xscale("log")
        axis.set_xlabel("Structural rank-8 RMSE (µV)")
        axis.set_title(f"{rate} Hz: top structural residuals")
        axis.grid(axis="x", alpha=0.3, which="both")
    fig.tight_layout()
    fig.savefig(path, dpi=180, bbox_inches="tight")
    plt.close(fig)


# ---------------------------------------------------------------------------
# Comparison with the original full-cohort run
# ---------------------------------------------------------------------------
def _comparison_rows(
    frame: pl.DataFrame,
    version: str,
    metrics: list[str],
    *,
    k_values: list[int] | None,
) -> list[dict]:
    rows: list[dict] = []
    for rate in sorted(frame["rate"].unique().to_list()):
        if k_values is None:
            subset = frame.filter(pl.col("rate") == rate)
            for metric in metrics:
                rows.append(
                    {
                        "version": version,
                        "rate": rate,
                        "k": None,
                        "metric": metric,
                        **summarise(subset[metric].to_numpy()),
                    }
                )
        else:
            for k in k_values:
                subset = frame.filter(
                    (pl.col("rate") == rate) & (pl.col("k") == k)
                )
                for metric in metrics:
                    rows.append(
                        {
                            "version": version,
                            "rate": rate,
                            "k": k,
                            "metric": metric,
                            **summarise(subset[metric].to_numpy()),
                        }
                    )
    return rows


def _effect_rows(
    original_all: pl.DataFrame,
    revised: pl.DataFrame,
    metrics: list[str],
    *,
    structural: bool,
) -> list[dict]:
    rows: list[dict] = []
    for rate in [100, 500]:
        if structural:
            groups: list[int | None] = [None]
        else:
            groups = list(K_VALUES)
        for k in groups:
            if structural:
                a = original_all.filter(pl.col("rate") == rate)
                b = revised.filter(pl.col("rate") == rate)
            else:
                a = original_all.filter(
                    (pl.col("rate") == rate) & (pl.col("k") == k)
                )
                b = revised.filter((pl.col("rate") == rate) & (pl.col("k") == k))
            for metric in metrics:
                sa = summarise(a[metric].to_numpy())
                sb = summarise(b[metric].to_numpy())
                delta_mean = sb["mean"] - sa["mean"]
                delta_std = sb["std"] - sa["std"]
                rows.append(
                    {
                        "rate": rate,
                        "k": k,
                        "metric": metric,
                        "original_all_mean": sa["mean"],
                        "revised_mean": sb["mean"],
                        "delta_mean": delta_mean,
                        "percent_change_mean": (
                            100.0 * delta_mean / abs(sa["mean"])
                            if sa["mean"] != 0
                            else None
                        ),
                        "original_all_std": sa["std"],
                        "revised_std": sb["std"],
                        "delta_std": delta_std,
                        "percent_change_std": (
                            100.0 * delta_std / abs(sa["std"])
                            if sa["std"] != 0
                            else None
                        ),
                        "original_all_p95": sa["p95"],
                        "revised_p95": sb["p95"],
                        "original_all_max": sa["max"],
                        "revised_max": sb["max"],
                        "original_all_count": sa["count"],
                        "revised_count": sb["count"],
                    }
                )
    return rows


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", type=Path, default=None)
    parser.add_argument("--table-dir", type=Path, default=TABLES)
    parser.add_argument("--figure-dir", type=Path, default=FIGURES)
    parser.add_argument(
        "--original-table-dir", type=Path, default=ORIGINAL_TABLES
    )
    parser.add_argument(
        "--limit", type=int, default=None, help="smoke-test limit; not for report"
    )
    args = parser.parse_args(argv)
    start = time.perf_counter()

    database = find_ptbxl_database(args.database)
    metadata = load_ptbxl_metadata(database)
    if args.limit is not None:
        metadata = metadata.head(args.limit)

    records = []
    for row in metadata.iter_rows(named=True):
        ecg_id = int(row["ecg_id"])
        included = ecg_id not in EXCLUDED_ECG_IDS
        records.append(
            {
                "ecg_id": ecg_id,
                "patient_id": str(row["patient_id"]),
                "strat_fold": int(row["strat_fold"]),
                "split": _split_for_fold(int(row["strat_fold"])),
                "filename_lr": str(row["filename_lr"]),
                "filename_hr": str(row["filename_hr"]),
                "analysis_status": "included" if included else "excluded",
                "exclusion_reason": EXCLUSION_REASONS.get(ecg_id, ""),
            }
        )
    cohort = pl.DataFrame(records)
    included = cohort.filter(pl.col("analysis_status") == "included")
    excluded = cohort.filter(pl.col("analysis_status") == "excluded")

    args.table_dir.mkdir(parents=True, exist_ok=True)
    args.figure_dir.mkdir(parents=True, exist_ok=True)
    cohort.write_csv(args.table_dir / "cohort_manifest.csv")
    excluded.write_csv(args.table_dir / "exclusions.csv")

    split_patients = {
        split: set(included.filter(pl.col("split") == split)["patient_id"].to_list())
        for split in ["train", "validation", "test"]
    }
    overlaps = {
        "train_validation": len(
            split_patients["train"] & split_patients["validation"]
        ),
        "train_test": len(split_patients["train"] & split_patients["test"]),
        "validation_test": len(
            split_patients["validation"] & split_patients["test"]
        ),
    }
    if any(overlaps.values()):
        raise AssertionError(f"Patient overlap across official folds: {overlaps}")
    if args.limit is None and excluded.height != len(EXCLUDED_ECG_IDS):
        raise AssertionError(
            f"Expected {len(EXCLUDED_ECG_IDS)} exclusions, found {excluded.height}"
        )

    record_rows: list[dict] = []
    structural_rows: list[dict] = []
    spectrum_rows: list[dict] = []
    for index, source in enumerate(included.iter_rows(named=True), start=1):
        for rate, column in [(100, "filename_lr"), (500, "filename_hr")]:
            signal = _load_signal(database, str(source[column]), rate)
            condition = f"{rate}_unfiltered"
            structural, spectrum, pca_rows = structural_vs_pca(
                signal,
                condition=condition,
                lead_names=LEADS,
                k_values=K_VALUES,
                return_pca_rows=True,
            )
            base = {
                "ecg_id": source["ecg_id"],
                "patient_id": source["patient_id"],
                "strat_fold": source["strat_fold"],
                "split": source["split"],
                "rate": rate,
                "filtering": "unfiltered",
                "condition": condition,
            }
            for pca_row in pca_rows:
                record_rows.append({**base, **pca_row})
            structural_rows.append({**base, **structural})
            for item in spectrum:
                spectrum_rows.append(
                    {
                        **base,
                        "component": item["component"],
                        "singular_value": item["singular_value"],
                        "eigenvalue": item["eigenvalue"],
                        "explained_variance_ratio": item[
                            "explained_variance_ratio"
                        ],
                        "cumulative_explained_variance": item[
                            "cumulative_explained_variance"
                        ],
                    }
                )
        if index % 500 == 0:
            print(f"{index}/{included.height} records", flush=True)

    record_frame = pl.DataFrame(record_rows)
    structural_frame = pl.DataFrame(structural_rows)
    spectrum_frame = pl.DataFrame(spectrum_rows)
    record_frame.write_parquet(args.table_dir / "record_metrics.parquet")
    structural_frame.write_parquet(args.table_dir / "structural_metrics.parquet")
    spectrum_frame.write_parquet(args.table_dir / "spectrum.parquet")

    # Distribution summaries.
    distribution_rows: list[dict] = []
    for metric in [
        "rmse_mV",
        "rmse_uV",
        "relative_frobenius",
        "evr_k",
        "cumulative_evr_k",
    ]:
        distribution_rows.extend(
            _summary_rows(record_frame, ["rate", "k"], metric)
        )
    distribution = pl.DataFrame(distribution_rows)
    distribution.write_csv(args.table_dir / "distribution_summary.csv")

    per_lead_rows: list[dict] = []
    for lead in LEADS:
        rows = _summary_rows(record_frame, ["rate", "k"], f"rmse_{lead}_uV")
        for row in rows:
            row["lead"] = lead
        per_lead_rows.extend(rows)
    per_lead = pl.DataFrame(per_lead_rows).drop("metric")
    per_lead.write_csv(args.table_dir / "per_lead_summary.csv")

    patient = (
        record_frame.group_by(["patient_id", "rate", "k"])
        .agg(
            pl.col("rmse_uV").mean().alias("rmse_mean_uV"),
            pl.col("rmse_uV").median().alias("rmse_median_uV"),
            pl.col("rmse_uV").max().alias("rmse_max_uV"),
            pl.col("relative_frobenius").mean().alias("relative_mean"),
            pl.len().alias("record_count"),
        )
        .sort(["patient_id", "rate", "k"])
    )
    patient.write_parquet(args.table_dir / "patient_metrics.parquet")
    patient_summary_rows: list[dict] = []
    for rate in [100, 500]:
        subset = patient.filter(
            (pl.col("rate") == rate) & (pl.col("k") == 8)
        )
        patient_summary_rows.append(
            {
                "rate": rate,
                "k": 8,
                "patients": subset.height,
                **summarise(subset["rmse_mean_uV"].to_numpy()),
            }
        )
    pl.DataFrame(patient_summary_rows).write_csv(
        args.table_dir / "patient_summary.csv"
    )

    split_rows: list[dict] = []
    for metric in ["rmse_uV", "relative_frobenius"]:
        grouped = (
            record_frame.group_by(["split", "rate", "k"])
            .agg(
                pl.col(metric).mean().alias("mean"),
                pl.col(metric).median().alias("median"),
                pl.col(metric).std().alias("std"),
                (pl.col(metric).quantile(0.75) - pl.col(metric).quantile(0.25)).alias(
                    "iqr"
                ),
                pl.col(metric).quantile(0.05).alias("p05"),
                pl.col(metric).quantile(0.95).alias("p95"),
                pl.len().alias("count"),
            )
            .sort(["split", "rate", "k"])
        )
        for row in grouped.iter_rows(named=True):
            split_rows.append({**row, "metric": metric})
    split_summary = pl.DataFrame(split_rows)
    split_summary.write_csv(args.table_dir / "split_summary.csv")

    rate_pairs = _paired_rate(record_frame)
    rate_pairs.write_parquet(args.table_dir / "paired_rate_records.parquet")
    rate_rows: list[dict] = []
    for metric in ["rmse_uV_diff", "rel_diff"]:
        rate_rows.extend(_summary_rows(rate_pairs, ["k"], metric))
    pl.DataFrame(rate_rows).write_csv(args.table_dir / "paired_rate_summary.csv")

    structural_rows_summary: list[dict] = []
    for metric in STRUCTURAL_METRICS:
        structural_rows_summary.extend(
            _summary_rows(structural_frame, ["rate"], metric)
        )
    structural_summary = pl.DataFrame(structural_rows_summary)
    structural_summary.write_csv(args.table_dir / "structural_summary.csv")

    identity_rows: list[dict] = []
    for identity in ["III", "aVR", "aVL", "aVF"]:
        for metric in ["rmse_uV", "max_uV"]:
            rows = _summary_rows(
                structural_frame, ["rate"], f"limb_{identity}_{metric}"
            )
            for row in rows:
                row["identity"] = identity
                row["limb_metric"] = metric
            identity_rows.extend(rows)
    identity_summary = pl.DataFrame(identity_rows).drop("metric")
    identity_summary.write_csv(args.table_dir / "limb_identity_summary.csv")

    spectrum_rows_summary: list[dict] = []
    for rate in sorted(spectrum_frame["rate"].unique().to_list()):
        subset = spectrum_frame.filter(pl.col("rate") == rate)
        for component in range(1, 13):
            values = subset.filter(pl.col("component") == component)
            for field in [
                "singular_value",
                "explained_variance_ratio",
                "cumulative_explained_variance",
            ]:
                spectrum_rows_summary.append(
                    {
                        "rate": rate,
                        "component": component,
                        "field": field,
                        **summarise(values[field].to_numpy()),
                    }
                )
    spectrum_summary = pl.DataFrame(spectrum_rows_summary)
    spectrum_summary.write_csv(args.table_dir / "spectrum_summary.csv")

    # Outliers: top structural residuals per rate and per patient.
    outlier_rows: list[dict] = []
    for rate in [100, 500]:
        subset = structural_frame.filter(pl.col("rate") == rate).sort(
            "struct8_rmse_uV", descending=True
        ).head(20)
        for rank, row in enumerate(subset.iter_rows(named=True), start=1):
            outlier_rows.append(
                {
                    "rate": rate,
                    "rank_within_rate": rank,
                    **{
                        key: row[key]
                        for key in [
                            "ecg_id",
                            "patient_id",
                            "split",
                            "struct8_rmse_uV",
                            "struct8_relative_frobenius",
                            "limb_rmse_uV",
                            "limb_max_uV",
                            "pca8_rmse_uV",
                            "pca8_over_struct8",
                            "pca8_tail_energy_fraction",
                        ]
                    },
                    **{
                        f"struct8_rmse_{lead}_uV": row[
                            f"struct8_rmse_{lead}_uV"
                        ]
                        for lead in LEADS
                    },
                }
            )
    outliers = pl.DataFrame(outlier_rows)
    outliers.write_csv(args.table_dir / "outliers.csv")

    patient_outlier_rows: list[dict] = []
    for patient_id in structural_frame["patient_id"].unique().to_list():
        subset = structural_frame.filter(pl.col("patient_id") == patient_id)
        worst = subset.sort("struct8_rmse_uV", descending=True).row(0, named=True)
        patient_outlier_rows.append(
            {
                "patient_id": patient_id,
                "records": subset["ecg_id"].n_unique(),
                "max_struct8_rmse_uV": worst["struct8_rmse_uV"],
                "worst_rate": worst["rate"],
                "worst_ecg_id": worst["ecg_id"],
                "max_limb_rmse_uV": subset["limb_rmse_uV"].max(),
                "max_pca8_rmse_uV": subset["pca8_rmse_uV"].max(),
                "min_pca8_over_struct8": subset["pca8_over_struct8"].min(),
            }
        )
    patient_outliers = (
        pl.DataFrame(patient_outlier_rows)
        .sort("max_struct8_rmse_uV", descending=True)
        .head(20)
    )
    patient_outliers.write_csv(args.table_dir / "patient_outliers.csv")

    # Comparison with the original full-cohort run (unfiltered conditions only).
    comparison_path = args.original_table_dir / "record_metrics.parquet"
    structural_comparison_path = args.original_table_dir / "structural_metrics.parquet"
    validation: dict[str, object] = {}
    if (
        args.limit is None
        and comparison_path.is_file()
        and structural_comparison_path.is_file()
    ):
        original_records = pl.read_parquet(comparison_path).filter(
            pl.col("filtering") == "unfiltered"
        )
        original_structural = pl.read_parquet(structural_comparison_path).filter(
            pl.col("filtering") == "unfiltered"
        )
        original_excluding = original_records.filter(
            pl.col("ecg_id") != 10565
        )
        original_structural_excluding = original_structural.filter(
            pl.col("ecg_id") != 10565
        )

        record_metrics = ["rmse_uV", "relative_frobenius"]
        comparison_rows = []
        comparison_rows.extend(
            _comparison_rows(
                original_records,
                "original_all_unfiltered",
                record_metrics,
                k_values=list(K_VALUES),
            )
        )
        comparison_rows.extend(
            _comparison_rows(
                original_excluding,
                "original_excluding_10565_unfiltered",
                record_metrics,
                k_values=list(K_VALUES),
            )
        )
        comparison_rows.extend(
            _comparison_rows(
                record_frame,
                "revised_unfiltered",
                record_metrics,
                k_values=list(K_VALUES),
            )
        )
        pl.DataFrame(comparison_rows).write_csv(
            args.table_dir / "comparison_with_original.csv"
        )

        structural_comparison_rows = []
        for version, frame in [
            ("original_all_unfiltered", original_structural),
            ("original_excluding_10565_unfiltered", original_structural_excluding),
            ("revised_unfiltered", structural_frame),
        ]:
            structural_comparison_rows.extend(
                _comparison_rows(
                    frame,
                    version,
                    [
                        "struct8_rmse_uV",
                        "limb_rmse_uV",
                        "pca8_rmse_uV",
                        "pca8_over_struct8",
                    ],
                    k_values=None,
                )
            )
        pl.DataFrame(structural_comparison_rows).write_csv(
            args.table_dir / "comparison_structural_with_original.csv"
        )

        effect = pl.DataFrame(
            _effect_rows(
                original_records,
                record_frame,
                ["rmse_uV", "relative_frobenius"],
                structural=False,
            )
        )
        effect_structural = pl.DataFrame(
            _effect_rows(
                original_structural,
                structural_frame,
                [
                    "struct8_rmse_uV",
                    "limb_rmse_uV",
                    "pca8_rmse_uV",
                    "pca8_over_struct8",
                ],
                structural=True,
            )
        )
        effect_all = pl.concat([effect, effect_structural])
        effect_all.write_csv(args.table_dir / "effect_of_excluding_10565.csv")

        excluded_record = original_records.filter(pl.col("ecg_id") == 10565)
        excluded_record.write_csv(args.table_dir / "excluded_record_metrics.csv")
        excluded_structural = original_structural.filter(
            pl.col("ecg_id") == 10565
        )
        excluded_structural.write_csv(
            args.table_dir / "excluded_record_structural_metrics.csv"
        )

        revised_key = record_frame.select(
            [
                "ecg_id",
                "rate",
                "k",
                pl.col("rmse_uV").alias("rmse_revised"),
                pl.col("relative_frobenius").alias("rel_revised"),
            ]
        )
        original_key = original_excluding.select(
            [
                "ecg_id",
                "rate",
                "k",
                pl.col("rmse_uV").alias("rmse_original"),
                pl.col("relative_frobenius").alias("rel_original"),
            ]
        )
        joined = revised_key.join(
            original_key, on=["ecg_id", "rate", "k"], how="inner"
        )
        validation = {
            "comparison_available": True,
            "joined_rows": joined.height,
            "revised_rows": record_frame.height,
            "original_unfiltered_excluding_10565_rows": original_excluding.height,
            "max_abs_diff_rmse_uV": float(
                (joined["rmse_revised"] - joined["rmse_original"]).abs().max()
            ),
            "max_abs_diff_relative_frobenius": float(
                (joined["rel_revised"] - joined["rel_original"]).abs().max()
            ),
        }
    else:
        validation = {"comparison_available": False}

    config = {
        "experiment": "full_cohort_pca_unfiltered_revised",
        "revision_of": "full_cohort_pca_sampling_filter",
        "dataset": "PTB-XL 1.0.3",
        "dataset_path": str(database),
        "records_total": cohort.height,
        "records_included": included.height,
        "records_excluded": excluded.height,
        "excluded_ecg_ids": sorted(EXCLUDED_ECG_IDS),
        "exclusion_reasons": EXCLUSION_REASONS,
        "patients_total": int(cohort["patient_id"].n_unique()),
        "patients_included": int(included["patient_id"].n_unique()),
        "splits": {
            "train_folds": [1, 2, 3, 4, 5, 6, 7, 8],
            "validation_fold": 9,
            "test_fold": 10,
        },
        "patient_overlap_after_exclusion": overlaps,
        "rates_hz": [100, 500],
        "filtering": "none",
        "filtering_note": (
            "The Butterworth 0.5-40 Hz condition from experiment 3 is "
            "discontinued because of edge transients. No replacement filter "
            "is introduced in this revision."
        ),
        "k_values": list(K_VALUES),
        "structural_rank": 8,
        "structural_basis": "I, II, V1..V6 with exact limb transform",
        "coefficient_domain": "SVD of each centred record; per-lead means restored",
        "raw_files_modified": False,
        "comparison_validation": validation,
        "environment": collect_environment(Path(__file__).resolve().parent.parent),
    }
    (args.table_dir / "configuration.json").write_text(
        json.dumps(config, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    (args.table_dir / "run_summary.json").write_text(
        json.dumps(
            {
                "records_total": cohort.height,
                "records_included": included.height,
                "records_excluded": excluded.height,
                "processed_records": included.height,
                "rates": [100, 500],
                "k_values": list(K_VALUES),
                "elapsed_seconds": time.perf_counter() - start,
                "comparison_validation": validation,
            },
            indent=2,
            sort_keys=True,
        )
        + "\n",
        encoding="utf-8",
    )

    _figure_rmse(distribution, args.figure_dir / "rmse_vs_components.png")
    _figure_paired_rate(rate_pairs, args.figure_dir / "paired_rate_rmse.png")
    _figure_spectrum(spectrum_summary, args.figure_dir / "explained_variance.png")
    _figure_structural(structural_frame, args.figure_dir / "structural_vs_pca8.png")
    _figure_patient(patient, args.figure_dir / "patient_level_rmse.png")
    _figure_split(split_summary, args.figure_dir / "split_performance.png")
    _figure_per_lead(per_lead, args.figure_dir / "per_lead_rmse.png")
    _figure_outliers(outliers, args.figure_dir / "outliers_structural.png")
    effect_path = args.table_dir / "effect_of_excluding_10565.csv"
    if effect_path.is_file():
        _figure_exclusion_effect(
            pl.read_csv(effect_path), args.figure_dir / "exclusion_effect.png"
        )

    print(
        json.dumps(
            {
                "records_total": cohort.height,
                "records_included": included.height,
                "records_excluded": excluded.height,
                "elapsed_seconds": time.perf_counter() - start,
                "tables": str(args.table_dir),
                "figures": str(args.figure_dir),
                "comparison_validation": validation,
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
