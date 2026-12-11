"""Full-cohort filtering alteration pass (separate from PCA error)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import polars as pl
import wfdb

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from ecg_ml.io import LEADS, find_ptbxl_database, load_ptbxl_metadata
from experiments.pca_filtered_unfiltered import FILTER_SPEC, bandpass_filter, filter_difference, summarise

PADLEN_SECONDS = 0.6
TABLES = Path(__file__).resolve().parent.parent / "results/tables/full_cohort_pca_sampling_filter"
FIGURES = Path(__file__).resolve().parent.parent / "results/figures/full_cohort_pca_sampling_filter"
EXPECTED_NAMES = [lead.upper() for lead in LEADS]


def _load(database: Path, filename: str, fs: int) -> np.ndarray:
    record = wfdb.rdrecord(str(database / filename), physical=False)
    if int(record.fs) != fs:
        raise ValueError(f"expected {fs} Hz, got {record.fs}")
    if record.d_signal is None or record.n_sig != 12:
        raise ValueError("invalid record")
    if [str(name).upper() for name in record.sig_name] != EXPECTED_NAMES:
        raise ValueError("lead order mismatch")
    gain = np.asarray(record.adc_gain, dtype=float)
    baseline = np.asarray(record.baseline, dtype=float)
    if np.any(gain == 0):
        raise ValueError("zero gain")
    signal = (np.asarray(record.d_signal, dtype=float) - baseline) / gain
    expected = 1000 if fs == 100 else 5000
    if signal.shape != (expected, 12) or not np.isfinite(signal).all():
        raise ValueError("invalid physical signal")
    return signal


def _summary(frame: pl.DataFrame, group: str, column: str, label: str) -> list[dict]:
    rows = []
    for rate, subset in frame.group_by(group):
        rows.append({group: rate[0] if isinstance(rate, tuple) else rate, "metric": label, **summarise(subset[column].to_numpy())})
    return rows


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", type=Path, default=None)
    parser.add_argument("--table-dir", type=Path, default=TABLES)
    parser.add_argument("--figure-dir", type=Path, default=FIGURES)
    args = parser.parse_args(argv)

    database = find_ptbxl_database(args.database)
    metadata = load_ptbxl_metadata(database)
    rows = []
    for index, source in enumerate(metadata.iter_rows(named=True), start=1):
        for rate, column in [(100, "filename_lr"), (500, "filename_hr")]:
            signal = _load(database, str(source[column]), rate)
            filtered = bandpass_filter(
                signal, fs=float(rate), low_hz=FILTER_SPEC["low_hz"],
                high_hz=FILTER_SPEC["high_hz"], order=FILTER_SPEC["order"],
                padlen=int(round(PADLEN_SECONDS * rate)),
            )
            metrics = filter_difference(signal, filtered, lead_names=LEADS)
            row = {
                "ecg_id": int(source["ecg_id"]),
                "patient_id": str(source["patient_id"]),
                "strat_fold": int(source["strat_fold"]),
                "split": "train" if int(source["strat_fold"]) <= 8 else ("validation" if int(source["strat_fold"]) == 9 else "test"),
                "rate": rate,
                "filter_rmse_mV": metrics["filter_rmse_mV"],
                "filter_rmse_uV": metrics["filter_rmse_uV"],
                "filter_relative_frobenius": metrics["filter_relative_frobenius"],
            }
            for lead, value in metrics["filter_rmse_uV_per_lead"].items():
                row[f"filter_rmse_{lead}_uV"] = value
            rows.append(row)
        if index % 1000 == 0:
            print(f"filter pass {index}/{metadata.height}", flush=True)

    frame = pl.DataFrame(rows)
    frame.write_parquet(args.table_dir / "filter_metrics.parquet")
    summary_rows = []
    for rate in [100, 500]:
        subset = frame.filter(pl.col("rate") == rate)
        for metric, column in [
            ("filter_rmse_mV", "filter_rmse_mV"),
            ("filter_rmse_uV", "filter_rmse_uV"),
            ("filter_relative_frobenius", "filter_relative_frobenius"),
        ]:
            summary_rows.append({"rate": rate, "metric": metric, **summarise(subset[column].to_numpy())})
    pl.DataFrame(summary_rows).write_csv(args.table_dir / "filter_summary.csv")

    lead_rows = []
    for rate in [100, 500]:
        subset = frame.filter(pl.col("rate") == rate)
        for lead in LEADS:
            values = subset[f"filter_rmse_{lead}_uV"].to_numpy()
            lead_rows.append({"rate": rate, "lead": lead, **summarise(values)})
    pl.DataFrame(lead_rows).write_csv(args.table_dir / "filter_per_lead_summary.csv")

    # Paired 500-100 differences on the same ECG record.
    base = frame.filter(pl.col("rate") == 100).select(
        ["ecg_id", "filter_rmse_uV", "filter_relative_frobenius"]
    ).rename({"filter_rmse_uV": "rmse_100", "filter_relative_frobenius": "rel_100"})
    other = frame.filter(pl.col("rate") == 500).select(
        ["ecg_id", "filter_rmse_uV", "filter_relative_frobenius"]
    ).rename({"filter_rmse_uV": "rmse_500", "filter_relative_frobenius": "rel_500"})
    paired = base.join(other, on="ecg_id", how="inner").with_columns(
        (pl.col("rmse_500") - pl.col("rmse_100")).alias("filter_rmse_uV_diff"),
        (pl.col("rel_500") - pl.col("rel_100")).alias("filter_relative_frobenius_diff"),
    )
    paired.write_parquet(args.table_dir / "filter_paired_rate.parquet")
    paired_rows = []
    for metric in ["filter_rmse_uV_diff", "filter_relative_frobenius_diff"]:
        paired_rows.append({"metric": metric, **summarise(paired[metric].to_numpy())})
    pl.DataFrame(paired_rows).write_csv(args.table_dir / "filter_paired_rate_summary.csv")

    config = {
        "filter": {**FILTER_SPEC, "padlen_seconds": PADLEN_SECONDS,
                   "padlen_samples": {"100": 60, "500": 300}},
        "records": frame.height // 2,
        "rates": [100, 500],
        "note": "Filtering alteration is separate from PCA reconstruction error.",
    }
    (args.table_dir / "filter_configuration.json").write_text(
        json.dumps(config, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )

    fig, axes = plt.subplots(1, 2, figsize=(12, 4.5))
    data = [frame.filter(pl.col("rate") == r)["filter_rmse_uV"].to_numpy() for r in [100, 500]]
    axes[0].boxplot(data, labels=["100 Hz", "500 Hz"], showfliers=False)
    axes[0].set_ylabel("Filter alteration RMSE (µV)")
    axes[0].set_title("Filtering alteration by sampling rate")
    axes[0].grid(axis="y", alpha=0.3)
    for rate in [100, 500]:
        subset = frame.filter(pl.col("rate") == rate)
        means = [subset[f"filter_rmse_{lead}_uV"].mean() for lead in LEADS]
        axes[1].plot(LEADS, means, marker="o", label=f"{rate} Hz")
    axes[1].set_ylabel("Mean filter alteration (µV)")
    axes[1].set_title("Filtering alteration by lead")
    axes[1].tick_params(axis="x", rotation=45)
    axes[1].grid(axis="y", alpha=0.3)
    axes[1].legend()
    fig.tight_layout()
    path = args.figure_dir / "filter_alteration_full_cohort.png"
    fig.savefig(path, dpi=180, bbox_inches="tight")
    plt.close(fig)

    print(json.dumps({"rows": frame.height, "exclusions": 0, "figure": str(path)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
