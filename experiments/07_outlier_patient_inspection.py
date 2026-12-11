"""Visual inspection of the top structural/limb outlier patients.

Top patients are ranked by the maximum exact rank-8 structural residual across
the full-cohort four-condition run.  One worst record is selected per patient.
"""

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
from ecg_ml.leads import limb_residuals
from experiments.pca_filtered_unfiltered import FILTER_SPEC, bandpass_filter
from experiments.structural_rank import structural_basis

TABLES = Path(__file__).resolve().parent.parent / "results/tables/full_cohort_pca_sampling_filter"
OUT = Path(__file__).resolve().parent.parent / "results/figures/outlier_patients_structural"
REPORT = Path(__file__).resolve().parent.parent / "results/reports/outlier_patients_structural.md"
PADLEN_SECONDS = 0.6


def _label(patient_id: str) -> str:
    return patient_id[:-2] if patient_id.endswith(".0") else patient_id


def _load(database: Path, filename: str, fs: int) -> np.ndarray:
    record = wfdb.rdrecord(str(database / filename), physical=False)
    gain = np.asarray(record.adc_gain, dtype=float)
    baseline = np.asarray(record.baseline, dtype=float)
    if int(record.fs) != fs or record.d_signal is None or record.n_sig != 12:
        raise ValueError(f"invalid record {filename}")
    if np.any(gain == 0):
        raise ValueError(f"zero gain {filename}")
    signal = (np.asarray(record.d_signal, dtype=float) - baseline) / gain
    expected = 1000 if fs == 100 else 5000
    if signal.shape != (expected, 12) or not np.isfinite(signal).all():
        raise ValueError(f"invalid signal {filename}")
    return signal


def _project(signal: np.ndarray) -> np.ndarray:
    q = structural_basis()[1]
    centred = signal - signal.mean(axis=0)
    return centred @ q @ q.T + signal.mean(axis=0)


def _waveforms(patient, ecg_id, signals, filtered, path: Path) -> None:
    time = {100: np.arange(1000) / 100.0, 500: np.arange(5000) / 500.0}
    fig, axes = plt.subplots(12, 2, figsize=(18, 22), sharex="col")
    for row, lead in enumerate(LEADS):
        for col, rate in enumerate([100, 500]):
            axis = axes[row, col]
            axis.plot(time[rate], signals[rate][:, row], color="black", linewidth=0.8, label="Raw")
            axis.plot(time[rate], filtered[rate][:, row], color="tab:blue", linewidth=0.8, label="Filtered")
            axis.set_ylabel(f"{lead} (mV)", rotation=0, labelpad=18)
            axis.grid(alpha=0.25)
            if row == 0:
                axis.set_title(f"{rate} Hz")
                axis.legend(fontsize=8)
        axes[row, 0].set_xlim(0, 10)
        axes[row, 1].set_xlim(0, 10)
    axes[-1, 0].set_xlabel("Time (s)")
    axes[-1, 1].set_xlabel("Time (s)")
    fig.suptitle(f"Outlier patient {_label(patient)} — ECG {ecg_id} — raw vs filtered")
    fig.tight_layout(rect=(0, 0, 1, 0.985))
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)


def _structural_residual(patient, ecg_id, signals, path: Path) -> None:
    time = {100: np.arange(1000) / 100.0, 500: np.arange(5000) / 500.0}
    fig, axes = plt.subplots(12, 2, figsize=(18, 22), sharex="col")
    for row, lead in enumerate(LEADS):
        for col, rate in enumerate([100, 500]):
            axis = axes[row, col]
            residual = (signals[rate] - _project(signals[rate]))[:, row] * 1000.0
            axis.plot(time[rate], residual, color="tab:red", linewidth=0.8)
            axis.axhline(0, color="black", linewidth=0.5, linestyle="--")
            axis.set_ylabel(f"{lead} (µV)", rotation=0, labelpad=18)
            axis.grid(alpha=0.25)
            if row == 0:
                axis.set_title(f"{rate} Hz")
        axes[row, 0].set_xlim(0, 10)
        axes[row, 1].set_xlim(0, 10)
    axes[-1, 0].set_xlabel("Time (s)")
    axes[-1, 1].set_xlabel("Time (s)")
    fig.suptitle(f"Outlier patient {_label(patient)} — ECG {ecg_id} — structural rank-8 residual")
    fig.tight_layout(rect=(0, 0, 1, 0.985))
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)


def _limb_residuals(patient, ecg_id, signals, path: Path) -> None:
    time = {100: np.arange(1000) / 100.0, 500: np.arange(5000) / 500.0}
    names = ["III", "aVR", "aVL", "aVF"]
    fig, axes = plt.subplots(4, 2, figsize=(16, 12), sharex="col")
    for row, name in enumerate(names):
        for col, rate in enumerate([100, 500]):
            axis = axes[row, col]
            residual = limb_residuals(signals[rate][:, :6])[name] * 1000.0
            axis.plot(time[rate], residual, color="tab:purple", linewidth=0.9)
            axis.axhline(0, color="black", linewidth=0.5, linestyle="--")
            axis.set_ylabel(f"{name} (µV)", rotation=0, labelpad=15)
            axis.grid(alpha=0.25)
            if row == 0:
                axis.set_title(f"{rate} Hz")
        axes[row, 0].set_xlim(0, 10)
        axes[row, 1].set_xlim(0, 10)
    axes[-1, 0].set_xlabel("Time (s)")
    axes[-1, 1].set_xlabel("Time (s)")
    fig.suptitle(f"Outlier patient {_label(patient)} — ECG {ecg_id} — limb identity residuals")
    fig.tight_layout(rect=(0, 0, 1, 0.97))
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--top", type=int, default=10)
    parser.add_argument("--database", type=Path, default=None)
    args = parser.parse_args(argv)
    database = find_ptbxl_database(args.database)
    metadata = load_ptbxl_metadata(database)
    structural = pl.read_parquet(TABLES / "structural_metrics.parquet")

    patient_scores = structural.group_by("patient_id").agg(
        pl.col("ecg_id").n_unique().alias("records"),
        pl.col("struct8_rmse_uV").max().alias("max_structural8_uV"),
        pl.col("limb_rmse_uV").max().alias("max_limb_rmse_uV"),
        pl.col("pca8_rmse_uV").max().alias("max_pca8_uV"),
        pl.col("pca8_over_struct8").min().alias("min_pca8_over_struct8"),
    ).sort("max_structural8_uV", descending=True)
    top = patient_scores.head(args.top)

    rows = []
    for rank, score in enumerate(top.iter_rows(named=True), start=1):
        patient = score["patient_id"]
        worst = (
            structural.filter(pl.col("patient_id") == patient)
            .sort("struct8_rmse_uV", descending=True)
            .head(1)
            .row(0, named=True)
        )
        ecg_id = int(worst["ecg_id"])
        record = metadata.filter(pl.col("ecg_id") == ecg_id).row(0, named=True)
        signals = {
            100: _load(database, str(record["filename_lr"]), 100),
            500: _load(database, str(record["filename_hr"]), 500),
        }
        filtered = {
            100: bandpass_filter(signals[100], fs=100.0, low_hz=FILTER_SPEC["low_hz"], high_hz=FILTER_SPEC["high_hz"], order=FILTER_SPEC["order"], padlen=60),
            500: bandpass_filter(signals[500], fs=500.0, low_hz=FILTER_SPEC["low_hz"], high_hz=FILTER_SPEC["high_hz"], order=FILTER_SPEC["order"], padlen=300),
        }
        label = _label(patient)
        base = OUT / f"rank{rank:02d}_patient_{label}_ecg_{ecg_id}"
        _waveforms(patient, ecg_id, signals, filtered, Path(str(base) + "_raw_filtered.png"))
        _structural_residual(patient, ecg_id, signals, Path(str(base) + "_structural_residual.png"))
        _limb_residuals(patient, ecg_id, signals, Path(str(base) + "_limb_residuals.png"))
        rows.append({
            "rank": rank,
            "patient_id": patient,
            "ecg_id": ecg_id,
            "records_for_patient": int(score["records"]),
            "worst_condition": worst["condition"],
            "max_structural8_uV": float(score["max_structural8_uV"]),
            "max_limb_rmse_uV": float(score["max_limb_rmse_uV"]),
            "max_pca8_uV": float(score["max_pca8_uV"]),
            "min_pca8_over_struct8": float(score["min_pca8_over_struct8"]),
            "waveform_figure": Path(str(base) + "_raw_filtered.png").name,
            "structural_figure": Path(str(base) + "_structural_residual.png").name,
            "limb_figure": Path(str(base) + "_limb_residuals.png").name,
        })
        print(f"rank {rank}: patient {patient} ECG {ecg_id} {worst['condition']}")

    manifest = pl.DataFrame(rows)
    manifest.write_csv(OUT / "top10_outliers.csv")

    fig, axes = plt.subplots(1, 3, figsize=(15, 5))
    y = np.arange(len(rows))[::-1]
    axes[0].barh(y, [row["max_structural8_uV"] for row in rows])
    axes[0].set_yticks(y); axes[0].set_yticklabels([f"{_label(r['patient_id'])} / {r['ecg_id']}" for r in rows])
    axes[0].set_xscale("log"); axes[0].set_xlabel("Max structural8 RMSE (µV)"); axes[0].set_title("Structural outlier score")
    axes[1].barh(y, [row["max_limb_rmse_uV"] for row in rows])
    axes[1].set_yticks(y); axes[1].set_yticklabels([])
    axes[1].set_xscale("log"); axes[1].set_xlabel("Max limb residual RMSE (µV)"); axes[1].set_title("Limb-identity residual")
    axes[2].barh(y, [row["max_pca8_uV"] for row in rows])
    axes[2].set_yticks(y); axes[2].set_yticklabels([])
    axes[2].set_xscale("log"); axes[2].set_xlabel("Max PCA8 RMSE (µV)"); axes[2].set_title("Empirical PCA8 residual")
    for axis in axes:
        axis.grid(axis="x", alpha=0.3, which="both")
    fig.suptitle("Top structural/limb outlier patients")
    fig.tight_layout()
    fig.savefig(OUT / "top10_outlier_findings.png", dpi=180, bbox_inches="tight")
    plt.close(fig)

    lines = [
        "# Top Structural Outlier Patients",
        "",
        "Ranked by maximum exact structural rank-8 residual across all four full-cohort conditions.",
        "One worst record per patient is used for waveform inspection.",
        "",
        "| Rank | Patient | ECG | Worst condition | Max structural8 (µV) | Max limb (µV) | Max PCA8 (µV) | Min PCA8/struct8 |",
        "|---:|---:|---:|---|---:|---:|---:|---:|",
    ]
    for row in rows:
        lines.append(f"| {row['rank']} | {_label(row['patient_id'])} | {row['ecg_id']} | {row['worst_condition']} | {row['max_structural8_uV']:.3f} | {row['max_limb_rmse_uV']:.3f} | {row['max_pca8_uV']:.3f} | {row['min_pca8_over_struct8']:.4f} |")
    lines += ["", "## Figures", ""]
    for row in rows:
        lines.append(f"### Rank {row['rank']}: patient {_label(row['patient_id'])}, ECG {row['ecg_id']}")
        lines.append("")
        lines.append(f"- [Raw vs filtered](../figures/outlier_patients_structural/{row['waveform_figure']})")
        lines.append(f"- [Structural rank-8 residual](../figures/outlier_patients_structural/{row['structural_figure']})")
        lines.append(f"- [Limb identity residuals](../figures/outlier_patients_structural/{row['limb_figure']})")
        lines.append("")
    lines += [
        "## Interpretation caution",
        "",
        "These are infrastructure/structural diagnostics, not clinical findings. Large limb residuals may reflect lead inconsistency, artifact, or calibration/derivation issues. No diagnostic interpretation should be made without reviewing the raw waveforms and source metadata.",
    ]
    REPORT.write_text("\n".join(lines) + "\n")
    print(f"Wrote {len(rows)} patients and {len(rows)*3} figures to {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
