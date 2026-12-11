"""Full-cohort PTB-XL PCA: sampling rate × filtering.

All eligible paired 100/500 Hz records are processed. Individual-record PCA
only; no population PCA basis is fitted.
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
import pyarrow as pa
import pyarrow.parquet as pq
import wfdb

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from ecg_ml.config import FIGURES_DIR
from ecg_ml.io import LEADS, find_ptbxl_database, load_ptbxl_metadata
from ecg_ml.reproducibility import collect_environment, sha256_file
from experiments.pca_filtered_unfiltered import FILTER_SPEC, K_VALUES, bandpass_filter, summarise
from experiments.structural_rank import structural_vs_pca

PADLEN_SECONDS = 0.6
EXPECTED_NAMES = [lead.upper() for lead in LEADS]
TABLES = FIGURES_DIR.parent / "tables" / "full_cohort_pca_sampling_filter"
FIGURES = FIGURES_DIR / "full_cohort_pca_sampling_filter"
RECORD_METRICS = TABLES / "record_metrics.parquet"
STRUCTURAL_METRICS = TABLES / "structural_metrics.parquet"
SPECTRUM = TABLES / "spectrum.parquet"
COHORT_PATH = TABLES / "cohort_manifest.csv"

RECORD_COLUMNS = [
    "ecg_id", "patient_id", "strat_fold", "split", "rate", "filtering",
    "condition", "k", "rank", "evr_k", "cumulative_evr_k",
    "rmse_mV", "rmse_uV", "relative_frobenius",
] + [f"rmse_{lead}_uV" for lead in LEADS]
RECORD_SCHEMA = pa.schema(
    [(name, pa.int64()) for name in ["ecg_id", "strat_fold", "rate", "k", "rank"]]
    + [(name, pa.string()) for name in ["patient_id", "split", "filtering", "condition"]]
    + [(name, pa.float64()) for name in RECORD_COLUMNS if name not in {
        "ecg_id", "patient_id", "strat_fold", "split", "rate", "filtering",
        "condition", "k", "rank"
    }]
)

STRUCT_COLUMNS = [
    "ecg_id", "patient_id", "strat_fold", "split", "rate", "filtering", "condition",
    "struct8_rmse_uV", "struct8_relative_frobenius", "struct8_energy_captured",
    "struct8_residual_energy_fraction", "limb_rmse_uV", "limb_max_uV",
    "limb_III_rmse_uV", "limb_III_max_uV", "limb_aVR_rmse_uV", "limb_aVR_max_uV",
    "limb_aVL_rmse_uV", "limb_aVL_max_uV", "limb_aVF_rmse_uV", "limb_aVF_max_uV",
    "pca2_rmse_uV", "pca3_rmse_uV", "pca5_rmse_uV", "pca6_rmse_uV",
    "pca8_rmse_uV", "pca12_rmse_uV", "pca8_minus_struct8_uV",
    "pca8_over_struct8", "pca8_tail_energy_fraction",
] + [f"struct8_rmse_{lead}_uV" for lead in LEADS]
STRUCT_SCHEMA = pa.schema(
    [(name, pa.int64()) for name in ["ecg_id", "strat_fold", "rate"]]
    + [(name, pa.string()) for name in ["patient_id", "split", "filtering", "condition"]]
    + [(name, pa.float64()) for name in STRUCT_COLUMNS if name not in {
        "ecg_id", "patient_id", "strat_fold", "split", "rate", "filtering", "condition"
    }]
)

SPECTRUM_COLUMNS = [
    "ecg_id", "patient_id", "strat_fold", "split", "rate", "filtering", "condition",
    "component", "singular_value", "eigenvalue", "explained_variance_ratio",
    "cumulative_explained_variance",
]
SPECTRUM_SCHEMA = pa.schema(
    [(name, pa.int64()) for name in ["ecg_id", "strat_fold", "rate", "component"]]
    + [(name, pa.string()) for name in ["patient_id", "split", "filtering", "condition"]]
    + [(name, pa.float64()) for name in ["singular_value", "eigenvalue",
        "explained_variance_ratio", "cumulative_explained_variance"]]
)


class BatchWriter:
    def __init__(self, path: Path, schema: pa.Schema, batch_size: int = 512):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.writer = pq.ParquetWriter(path, schema, compression="snappy")
        self.schema = schema
        self.batch_size = batch_size
        self.buffer: list[dict] = []

    def add(self, row: dict) -> None:
        self.buffer.append(row)
        if len(self.buffer) >= self.batch_size:
            self.flush()

    def flush(self) -> None:
        if not self.buffer:
            return
        self.writer.write_table(pa.Table.from_pylist(self.buffer, schema=self.schema))
        self.buffer.clear()

    def close(self) -> None:
        self.flush()
        self.writer.close()


def _split_for_fold(fold: int) -> str:
    if 1 <= fold <= 8:
        return "train"
    if fold == 9:
        return "validation"
    if fold == 10:
        return "test"
    raise ValueError(f"Unexpected fold {fold}")


def _load_digital_signal(database: Path, filename: str, expected_fs: int):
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


def _calibration_probe(database: Path, filename: str, expected_fs: int) -> float:
    path = database / filename
    digital = wfdb.rdrecord(str(path), physical=False)
    physical = wfdb.rdrecord(str(path), physical=True)
    computed = (np.asarray(digital.d_signal, dtype=float) - np.asarray(digital.baseline)) / np.asarray(digital.adc_gain, dtype=float)
    return float(np.max(np.abs(computed - np.asarray(physical.p_signal, dtype=float))))


def _summary_rows(frame: pl.DataFrame, group_columns: list[str], metric: str) -> list[dict]:
    grouped = (
        frame.group_by(group_columns)
        .agg(
            pl.col(metric).mean().alias("mean"),
            pl.col(metric).median().alias("median"),
            pl.col(metric).std().alias("std"),
            (pl.col(metric).quantile(0.75) - pl.col(metric).quantile(0.25)).alias("iqr"),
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
        rows.append({**{key: row[key] for key in group_columns}, "metric": metric,
                     **{key: row[key] for key in ["mean", "median", "std", "iqr", "p05", "p25", "p75", "p95", "min", "max", "count"]}})
    return rows


def _paired_rate(frame: pl.DataFrame, filtering: str) -> pl.DataFrame:
    base = frame.filter((pl.col("rate") == 100) & (pl.col("filtering") == filtering)).select(
        ["ecg_id", "k", "rmse_uV", "relative_frobenius"]
    ).rename({"rmse_uV": "rmse_uV_100", "relative_frobenius": "rel_100"})
    other = frame.filter((pl.col("rate") == 500) & (pl.col("filtering") == filtering)).select(
        ["ecg_id", "k", "rmse_uV", "relative_frobenius"]
    ).rename({"rmse_uV": "rmse_uV_500", "relative_frobenius": "rel_500"})
    joined = base.join(other, on=["ecg_id", "k"], how="inner").with_columns(
        (pl.col("rmse_uV_500") - pl.col("rmse_uV_100")).alias("rmse_uV_diff"),
        (pl.col("rel_500") - pl.col("rel_100")).alias("rel_diff"),
    ).with_columns(pl.lit(filtering).alias("filtering"))
    return joined


def _paired_filter(frame: pl.DataFrame, rate: int) -> pl.DataFrame:
    base = frame.filter((pl.col("rate") == rate) & (pl.col("filtering") == "unfiltered")).select(
        ["ecg_id", "k", "rmse_uV", "relative_frobenius"]
    ).rename({"rmse_uV": "rmse_uV_unfiltered", "relative_frobenius": "rel_unfiltered"})
    other = frame.filter((pl.col("rate") == rate) & (pl.col("filtering") == "filtered")).select(
        ["ecg_id", "k", "rmse_uV", "relative_frobenius"]
    ).rename({"rmse_uV": "rmse_uV_filtered", "relative_frobenius": "rel_filtered"})
    joined = base.join(other, on=["ecg_id", "k"], how="inner").with_columns(
        (pl.col("rmse_uV_filtered") - pl.col("rmse_uV_unfiltered")).alias("rmse_uV_diff"),
        (pl.col("rel_filtered") - pl.col("rel_unfiltered")).alias("rel_diff"),
    ).with_columns(pl.lit(rate).alias("rate"))
    return joined


def _figure_rmse(frame: pl.DataFrame, path: Path) -> None:
    fig, axis = plt.subplots(figsize=(9, 5))
    for condition in sorted(frame["condition"].unique().to_list()):
        subset = frame.filter((pl.col("condition") == condition) & (pl.col("metric") == "rmse_uV")).sort("k")
        axis.plot(subset["k"], subset["median"], marker="o", label=condition)
        axis.fill_between(subset["k"], subset["p25"], subset["p75"], alpha=0.10)
    axis.set_xlabel("Number of components")
    axis.set_ylabel("Median reconstruction RMSE (µV)")
    axis.set_yscale("log")
    axis.set_title("Reconstruction error by condition (median, IQR band)")
    axis.grid(alpha=0.3, which="both")
    axis.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(path, dpi=180, bbox_inches="tight")
    plt.close(fig)


def _figure_pairwise(frame: pl.DataFrame, path: Path, contrast: str) -> None:
    fig, axes = plt.subplots(1, 2 if contrast == "filtering" else 1, figsize=(12, 4.5), squeeze=False)
    groups = sorted(frame["k"].unique().to_list())
    if contrast == "rate":
        axis = axes[0, 0]
        for filtering in sorted(frame["filtering"].unique().to_list()):
            data = [frame.filter((pl.col("k") == k) & (pl.col("filtering") == filtering))["rmse_uV_diff"].to_numpy() for k in groups]
            axis.boxplot(data, positions=np.arange(len(groups)) + (0.18 if filtering == "filtered" else -0.18), widths=0.3, showfliers=False)
        axis.set_title("500 Hz minus 100 Hz paired RMSE difference")
    else:
        for idx, rate in enumerate(sorted(frame["rate"].unique().to_list())):
            axis = axes[0, idx]
            data = [frame.filter((pl.col("k") == k) & (pl.col("rate") == rate))["rmse_uV_diff"].to_numpy() for k in groups]
            axis.boxplot(data, positions=range(len(groups)), widths=0.6, showfliers=False)
            axis.set_title(f"{rate} Hz: filtered minus unfiltered")
    for axis in np.atleast_1d(axes).flat:
        axis.set_xticks(range(len(groups)))
        axis.set_xticklabels(groups)
        axis.set_xlabel("k")
        axis.set_ylabel("Paired RMSE difference (µV)")
        axis.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(path, dpi=180, bbox_inches="tight")
    plt.close(fig)


def _figure_spectrum(frame: pl.DataFrame, path: Path) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(13, 4.5))
    for condition in sorted(frame["condition"].unique().to_list()):
        evr = frame.filter(
            (pl.col("condition") == condition)
            & (pl.col("field") == "explained_variance_ratio")
        ).sort("component")
        cumulative = frame.filter(
            (pl.col("condition") == condition)
            & (pl.col("field") == "cumulative_explained_variance")
        ).sort("component")
        axes[0].plot(evr["component"], evr["mean"], marker="o", label=condition)
        axes[1].plot(cumulative["component"], cumulative["mean"], marker="o", label=condition)
    axes[0].set_xlabel("Component")
    axes[0].set_ylabel("Mean explained variance ratio")
    axes[0].set_title("Individual-record explained variance")
    axes[1].set_xlabel("Component")
    axes[1].set_ylabel("Mean cumulative EVR")
    axes[1].set_ylim(0, 1.02)
    axes[1].set_title("Cumulative explained variance")
    for axis in axes:
        axis.grid(alpha=0.3)
    axes[0].legend(fontsize=7)
    fig.tight_layout()
    fig.savefig(path, dpi=180, bbox_inches="tight")
    plt.close(fig)


def _figure_structural(frame: pl.DataFrame, path: Path) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(13, 4.8))
    conditions = sorted(frame["condition"].unique().to_list())
    ratios = [frame.filter(pl.col("condition") == c)["pca8_over_struct8"].to_numpy() for c in conditions]
    axes[0].boxplot(ratios, showfliers=False)
    axes[0].set_xticks(range(1, len(conditions) + 1))
    axes[0].set_xticklabels(conditions, rotation=30, ha="right")
    axes[0].set_ylabel("PCA8 / structural8 residual")
    axes[0].set_title("Empirical vs exact structural rank-8")
    axes[0].grid(axis="y", alpha=0.3)
    means = [frame.filter(pl.col("condition") == c)["limb_rmse_uV"].mean() for c in conditions]
    axes[1].bar(range(len(conditions)), means)
    axes[1].set_xticks(range(len(conditions)))
    axes[1].set_xticklabels(conditions, rotation=30, ha="right")
    axes[1].set_ylabel("Mean limb residual RMSE (µV)")
    axes[1].set_title("Limb identity residuals")
    axes[1].grid(axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(path, dpi=180, bbox_inches="tight")
    plt.close(fig)


def _figure_patient(patient: pl.DataFrame, path: Path) -> None:
    fig, axis = plt.subplots(figsize=(10, 5))
    conditions = sorted(patient["condition"].unique().to_list())
    values = [patient.filter((pl.col("condition") == c) & (pl.col("k") == 8))["rmse_mean_uV"].to_numpy() for c in conditions]
    axis.boxplot(values, showfliers=False)
    axis.set_xticks(range(1, len(conditions) + 1))
    axis.set_xticklabels(conditions, rotation=30, ha="right")
    axis.set_ylabel("Patient-mean RMSE at k=8 (µV)")
    axis.set_title("Patient-level reconstruction error")
    axis.set_yscale("log")
    axis.grid(axis="y", alpha=0.3, which="both")
    fig.tight_layout()
    fig.savefig(path, dpi=180, bbox_inches="tight")
    plt.close(fig)


def _figure_split(split: pl.DataFrame, path: Path) -> None:
    fig, axis = plt.subplots(figsize=(10, 5))
    conditions = sorted(split["condition"].unique().to_list())
    splits = ["train", "validation", "test"]
    width = 0.8 / len(conditions)
    x = np.arange(len(splits))
    for index, condition in enumerate(conditions):
        values = [
            float(split.filter((pl.col("condition") == condition) & (pl.col("split") == s) & (pl.col("k") == 8) & (pl.col("metric") == "rmse_uV"))["median"].item())
            for s in splits
        ]
        axis.bar(x + (index - (len(conditions) - 1) / 2) * width, values, width=width, label=condition)
    axis.set_xticks(x)
    axis.set_xticklabels(splits)
    axis.set_ylabel("Median RMSE at k=8 (µV)")
    axis.set_title("Train / validation / test reconstruction error")
    axis.set_yscale("log")
    axis.grid(axis="y", alpha=0.3, which="both")
    axis.legend(fontsize=7)
    fig.tight_layout()
    fig.savefig(path, dpi=180, bbox_inches="tight")
    plt.close(fig)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", type=Path, default=None)
    parser.add_argument("--table-dir", type=Path, default=TABLES)
    parser.add_argument("--figure-dir", type=Path, default=FIGURES)
    parser.add_argument("--limit", type=int, default=None, help="smoke-test limit; do not use for report")
    args = parser.parse_args(argv)
    start = time.perf_counter()

    database = find_ptbxl_database(args.database)
    metadata = load_ptbxl_metadata(database)
    if args.limit is not None:
        metadata = metadata.head(args.limit)

    records = []
    for row in metadata.iter_rows(named=True):
        records.append(
            {
                "ecg_id": int(row["ecg_id"]),
                "patient_id": str(row["patient_id"]),
                "strat_fold": int(row["strat_fold"]),
                "split": _split_for_fold(int(row["strat_fold"])),
                "filename_lr": str(row["filename_lr"]),
                "filename_hr": str(row["filename_hr"]),
            }
        )
    cohort = pl.DataFrame(records)
    args.table_dir.mkdir(parents=True, exist_ok=True)
    args.figure_dir.mkdir(parents=True, exist_ok=True)
    cohort.write_csv(args.table_dir / "cohort_manifest.csv")

    split_patients = {
        split: set(cohort.filter(pl.col("split") == split)["patient_id"].to_list())
        for split in ["train", "validation", "test"]
    }
    overlaps = {
        "train_validation": len(split_patients["train"] & split_patients["validation"]),
        "train_test": len(split_patients["train"] & split_patients["test"]),
        "validation_test": len(split_patients["validation"] & split_patients["test"]),
    }
    if any(overlaps.values()):
        raise AssertionError(f"Patient overlap across official folds: {overlaps}")

    record_writers = {
        condition: BatchWriter(args.table_dir / f"record_metrics_{condition}.parquet", RECORD_SCHEMA)
        for condition in ["100_unfiltered", "100_filtered", "500_unfiltered", "500_filtered"]
    }
    struct_writer = BatchWriter(args.table_dir / "structural_metrics.parquet", STRUCT_SCHEMA)
    spectrum_writer = BatchWriter(args.table_dir / "spectrum.parquet", SPECTRUM_SCHEMA)

    calibration_checks = {}
    exclusions = []
    counts = {}
    for rate, filename_column in [(100, "filename_lr"), (500, "filename_hr")]:
        calibration_checks[rate] = []
        counts[rate] = 0
        for index, source in enumerate(records, start=1):
            try:
                signal = _load_digital_signal(database, source[filename_column], rate)
                if index <= 10:
                    calibration_checks[rate].append(
                        _calibration_probe(database, source[filename_column], rate)
                    )
                padlen = int(round(PADLEN_SECONDS * rate))
                filtered = bandpass_filter(
                    signal, fs=float(rate), low_hz=FILTER_SPEC["low_hz"],
                    high_hz=FILTER_SPEC["high_hz"], order=FILTER_SPEC["order"], padlen=padlen,
                )
                for filtering, values in [("unfiltered", signal), ("filtered", filtered)]:
                    condition = f"{rate}_{filtering}"
                    structural, spectrum, pca_rows = structural_vs_pca(
                        values, condition=condition, lead_names=LEADS,
                        k_values=K_VALUES, return_pca_rows=True,
                    )
                    base = {
                        "ecg_id": source["ecg_id"], "patient_id": source["patient_id"],
                        "strat_fold": source["strat_fold"], "split": source["split"],
                        "rate": rate, "filtering": filtering, "condition": condition,
                    }
                    for pca_row in pca_rows:
                        record_writers[condition].add({**base, **pca_row})
                    struct_writer.add({**base, **structural})
                    for item in spectrum:
                        spectrum_writer.add({
                            **base, "component": item["component"],
                            "singular_value": item["singular_value"],
                            "eigenvalue": item["eigenvalue"],
                            "explained_variance_ratio": item["explained_variance_ratio"],
                            "cumulative_explained_variance": item["cumulative_explained_variance"],
                        })
                counts[rate] += 1
            except Exception as exc:
                exclusions.append({"ecg_id": source["ecg_id"], "rate": rate, "error": f"{type(exc).__name__}: {exc}"})
            if index % 500 == 0:
                print(f"{rate} Hz: {index}/{len(records)}; exclusions={len(exclusions)}", flush=True)

    for writer in record_writers.values():
        writer.close()
    struct_writer.close()
    spectrum_writer.close()

    # Combine the four condition files into one record table.
    condition_paths = [args.table_dir / f"record_metrics_{condition}.parquet" for condition in record_writers]
    record_frame = pl.concat([pl.read_parquet(path) for path in condition_paths])
    record_frame.write_parquet(args.table_dir / "record_metrics.parquet")
    for path in condition_paths:
        path.unlink()

    structural_frame = pl.read_parquet(args.table_dir / "structural_metrics.parquet")
    spectrum_frame = pl.read_parquet(args.table_dir / "spectrum.parquet")

    # Distribution summaries.
    distribution_rows = []
    for metric in ["rmse_mV", "rmse_uV", "relative_frobenius", "evr_k", "cumulative_evr_k"]:
        distribution_rows.extend(_summary_rows(record_frame, ["condition", "k"], metric))
    distribution = pl.DataFrame(distribution_rows)
    distribution.write_csv(args.table_dir / "distribution_summary.csv")

    per_lead_rows = []
    for lead in LEADS:
        column = f"rmse_{lead}_uV"
        rows = _summary_rows(record_frame, ["condition", "k"], column)
        for row in rows:
            row["lead"] = lead
        per_lead_rows.extend(rows)
    per_lead = pl.DataFrame(per_lead_rows).drop("metric")
    per_lead.write_csv(args.table_dir / "per_lead_summary.csv")

    patient = (
        record_frame.group_by(["patient_id", "condition", "k"])
        .agg(
            pl.col("rmse_uV").mean().alias("rmse_mean_uV"),
            pl.col("rmse_uV").median().alias("rmse_median_uV"),
            pl.col("rmse_uV").max().alias("rmse_max_uV"),
            pl.col("relative_frobenius").mean().alias("relative_mean"),
            pl.len().alias("record_count"),
        )
        .sort(["patient_id", "condition", "k"])
    )
    patient.write_parquet(args.table_dir / "patient_metrics.parquet")

    split_rows = []
    for metric in ["rmse_uV", "relative_frobenius"]:
        grouped = record_frame.group_by(["split", "condition", "k"]).agg(
            pl.col(metric).mean().alias("mean"),
            pl.col(metric).median().alias("median"),
            pl.col(metric).std().alias("std"),
            (pl.col(metric).quantile(0.75) - pl.col(metric).quantile(0.25)).alias("iqr"),
        ).sort(["split", "condition", "k"])
        for row in grouped.iter_rows(named=True):
            split_rows.append({**row, "metric": metric})
    split_summary = pl.DataFrame(split_rows)
    split_summary.write_csv(args.table_dir / "split_summary.csv")

    rate_frames = []
    for filtering in ["unfiltered", "filtered"]:
        rate_frames.append(_paired_rate(record_frame, filtering))
    rate_pairs = pl.concat(rate_frames)
    rate_pairs.write_parquet(args.table_dir / "paired_rate_records.parquet")
    rate_rows = []
    for metric in ["rmse_uV_diff", "rel_diff"]:
        rate_rows.extend(_summary_rows(rate_pairs, ["filtering", "k"], metric))
    pl.DataFrame(rate_rows).write_csv(args.table_dir / "paired_rate_summary.csv")

    filter_frames = []
    for rate in [100, 500]:
        filter_frames.append(_paired_filter(record_frame, rate))
    filter_pairs = pl.concat(filter_frames)
    filter_pairs.write_parquet(args.table_dir / "paired_filter_records.parquet")
    filter_rows = []
    for metric in ["rmse_uV_diff", "rel_diff"]:
        filter_rows.extend(_summary_rows(filter_pairs, ["rate", "k"], metric))
    pl.DataFrame(filter_rows).write_csv(args.table_dir / "paired_filter_summary.csv")

    structural_rows = []
    for metric in [
        "struct8_rmse_uV", "struct8_relative_frobenius", "struct8_energy_captured",
        "limb_rmse_uV", "limb_max_uV", "pca6_rmse_uV", "pca8_rmse_uV",
        "pca12_rmse_uV", "pca8_minus_struct8_uV", "pca8_over_struct8",
        "pca8_tail_energy_fraction",
    ]:
        structural_rows.extend(_summary_rows(structural_frame, ["condition"], metric))
    structural_summary = pl.DataFrame(structural_rows)
    structural_summary.write_csv(args.table_dir / "structural_summary.csv")

    identity_rows = []
    for identity in ["III", "aVR", "aVL", "aVF"]:
        for metric in ["rmse_uV", "max_uV"]:
            column = f"limb_{identity}_{metric}"
            rows = _summary_rows(structural_frame, ["condition"], column)
            for row in rows:
                row["identity"] = identity
                row["limb_metric"] = metric
            identity_rows.extend(rows)
    identity_summary = pl.DataFrame(identity_rows).drop("metric")
    identity_summary.write_csv(args.table_dir / "limb_identity_summary.csv")

    spectrum_rows = []
    for condition in sorted(spectrum_frame["condition"].unique().to_list()):
        subset = spectrum_frame.filter(pl.col("condition") == condition)
        for component in range(1, 13):
            values = subset.filter(pl.col("component") == component)
            for field in ["singular_value", "explained_variance_ratio", "cumulative_explained_variance"]:
                s = summarise(values[field].to_numpy())
                spectrum_rows.append({"condition": condition, "component": component, "field": field, **s})
    pl.DataFrame(spectrum_rows).write_csv(args.table_dir / "spectrum_summary.csv")

    exclusions_frame = pl.DataFrame(exclusions, schema={"ecg_id": pl.Int64, "rate": pl.Int64, "error": pl.String}) if exclusions else pl.DataFrame({"ecg_id": [], "rate": [], "error": []}, schema={"ecg_id": pl.Int64, "rate": pl.Int64, "error": pl.String})
    exclusions_frame.write_csv(args.table_dir / "exclusions.csv")

    config = {
        "experiment": "full_cohort_pca_sampling_filter",
        "dataset": "PTB-XL 1.0.3",
        "dataset_path": str(database),
        "records": cohort.height,
        "patients": int(cohort["patient_id"].n_unique()),
        "splits": {"train_folds": [1, 2, 3, 4, 5, 6, 7, 8], "validation_fold": 9, "test_fold": 10},
        "patient_overlap": overlaps,
        "rates_hz": [100, 500],
        "filter": {
            **FILTER_SPEC,
            "padlen_seconds": PADLEN_SECONDS,
            "padlen_samples": {"100": 60, "500": 300},
        },
        "k_values": list(K_VALUES),
        "structural_rank": 8,
        "structural_basis": "I, II, V1..V6 with exact limb transform",
        "coefficient_domain": "SVD of each centred record; per-lead means restored",
        "calibration_sample_max_abs_diff_mV": {
            "100": max(calibration_checks[100]) if calibration_checks[100] else None,
            "500": max(calibration_checks[500]) if calibration_checks[500] else None,
        },
        "environment": collect_environment(Path(__file__).resolve().parent.parent),
    }
    (args.table_dir / "configuration.json").write_text(
        json.dumps(config, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    (args.table_dir / "run_summary.json").write_text(
        json.dumps({
            "records": cohort.height,
            "processed": counts,
            "exclusions": len(exclusions),
            "elapsed_seconds": time.perf_counter() - start,
        }, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )

    _figure_rmse(distribution, args.figure_dir / "rmse_vs_components.png")
    _figure_pairwise(rate_pairs, args.figure_dir / "sampling_rate_paired_rmse.png", "rate")
    _figure_pairwise(filter_pairs, args.figure_dir / "filtering_paired_rmse.png", "filtering")
    _figure_spectrum(pl.read_csv(args.table_dir / "spectrum_summary.csv"), args.figure_dir / "explained_variance.png")
    _figure_structural(structural_frame, args.figure_dir / "structural_vs_pca8.png")
    _figure_patient(patient, args.figure_dir / "patient_level_rmse.png")
    _figure_split(split_summary, args.figure_dir / "split_performance.png")

    print(json.dumps({
        "records": cohort.height,
        "processed": counts,
        "exclusions": len(exclusions),
        "elapsed_seconds": time.perf_counter() - start,
        "tables": str(args.table_dir),
        "figures": str(args.figure_dir),
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
