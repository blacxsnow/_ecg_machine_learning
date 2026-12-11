"""Structural rank-8 lead geometry versus empirical PCA rank.

Uses the fixed 100-record cohort from the filtered/unfiltered PCA experiment.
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

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from ecg_ml.config import FIGURES_DIR
from ecg_ml.io import LEADS, find_ptbxl_database, load_ptbxl_metadata, load_ptbxl_record
from ecg_ml.reproducibility import collect_environment, sha256_file
from experiments.pca_filtered_unfiltered import FILTER_SPEC, K_VALUES, bandpass_filter, summarise
from experiments.structural_rank import (
    STRUCTURAL_RANK,
    limb_identity_metrics,
    paired_condition_summary,
    structural_basis,
    structural_projection_metrics,
    structural_vs_pca,
    summarize_structural,
)

TABLES = FIGURES_DIR.parent / "tables" / "structural_rank_vs_pca_100_records"
FIGURES = FIGURES_DIR / "structural_rank_vs_pca"
COHORT = FIGURES_DIR.parent / "tables" / "pca_filtered_unfiltered_100_records" / "cohort_manifest.csv"


def _load_records(metadata: pl.DataFrame, cohort: pl.DataFrame, database: Path):
    records = []
    for row in cohort.iter_rows(named=True):
        record = load_ptbxl_record(
            int(row["ecg_id"]), fs=100, database=database, metadata=metadata, validate=True
        )
        signal = np.asarray(record.p_signal, dtype=float)
        if signal.shape != (1000, 12):
            raise ValueError(f"ECG {row['ecg_id']}: unexpected shape {signal.shape}")
        records.append(
            {
                "ecg_id": int(row["ecg_id"]),
                "patient_id": str(row["patient_id"]),
                "unfiltered": signal,
                "filtered": bandpass_filter(
                    signal,
                    fs=100.0,
                    low_hz=FILTER_SPEC["low_hz"],
                    high_hz=FILTER_SPEC["high_hz"],
                    order=FILTER_SPEC["order"],
                    padlen=FILTER_SPEC["padlen"],
                ),
            }
        )
    return records


def _figure_scatter(metrics: pl.DataFrame, out: Path) -> Path:
    fig, axis = plt.subplots(figsize=(7, 6))
    for condition, color in [("unfiltered", "tab:blue"), ("filtered", "tab:orange")]:
        subset = metrics.filter(pl.col("condition") == condition)
        axis.scatter(
            subset["struct8_rmse_uV"].to_numpy(),
            subset["pca8_rmse_uV"].to_numpy(),
            s=18,
            alpha=0.7,
            label=condition,
            color=color,
        )
    lower = min(
        float(metrics["struct8_rmse_uV"].min()),
        float(metrics["pca8_rmse_uV"].min()),
    )
    upper = max(
        float(metrics["struct8_rmse_uV"].max()),
        float(metrics["pca8_rmse_uV"].max()),
    )
    axis.plot([lower, upper], [lower, upper], "k--", linewidth=1, label="identity")
    axis.set_xlabel("Exact structural rank-8 residual RMSE (µV)")
    axis.set_ylabel("Best empirical PCA rank-8 residual RMSE (µV)")
    axis.set_title("PCA rank-8 residual versus exact lead-structure residual")
    axis.grid(alpha=0.3)
    axis.legend()
    fig.tight_layout()
    path = out / "structural_vs_pca8.png"
    fig.savefig(path, dpi=180, bbox_inches="tight")
    plt.close(fig)
    return path


def _figure_residual_vs_k(metrics: pl.DataFrame, out: Path) -> Path:
    fig, axis = plt.subplots(figsize=(9, 5))
    for condition, color in [("unfiltered", "tab:blue"), ("filtered", "tab:orange")]:
        subset = metrics.filter(pl.col("condition") == condition)
        means = []
        for k in K_VALUES:
            key = f"pca{k}_rmse_uV"
            means.append(float(subset[key].mean()))
        axis.plot(K_VALUES, means, marker="o", label=f"{condition} PCA", color=color)
        structural_mean = float(subset["struct8_rmse_uV"].mean())
        axis.axhline(
            structural_mean,
            linestyle="--",
            color=color,
            alpha=0.7,
            label=f"{condition} structural rank-8",
        )
    axis.set_xlabel("Number of PCA components")
    axis.set_ylabel("Mean reconstruction RMSE (µV)")
    axis.set_title("Empirical PCA residual versus exact structural rank-8 residual")
    axis.grid(alpha=0.3)
    axis.legend(fontsize=8)
    fig.tight_layout()
    path = out / "residual_vs_k.png"
    fig.savefig(path, dpi=180, bbox_inches="tight")
    plt.close(fig)
    return path


def _figure_limb_identity(metrics: pl.DataFrame, out: Path) -> Path:
    identities = ["III", "aVR", "aVL", "aVF"]
    fig, axis = plt.subplots(figsize=(10, 5))
    width = 0.2
    x = np.arange(len(identities))
    for offset, condition in [(-1.5, "unfiltered"), (1.5, "filtered")]:
        subset = metrics.filter(pl.col("condition") == condition)
        means = [
            float(subset[f"limb_{name}_rmse_uV"].mean()) for name in identities
        ]
        axis.bar(x + offset * width, means, width=width, label=condition)
    axis.set_xticks(x)
    axis.set_xticklabels(identities)
    axis.set_ylabel("Mean residual RMSE (µV)")
    axis.set_title("Limb-lead identity residuals")
    axis.grid(axis="y", alpha=0.3)
    axis.legend()
    fig.tight_layout()
    path = out / "limb_identity_residuals.png"
    fig.savefig(path, dpi=180, bbox_inches="tight")
    plt.close(fig)
    return path


def _figure_metric_distributions(metrics: pl.DataFrame, out: Path) -> Path:
    metrics_to_plot = [
        ("limb_rmse_uV", "Limb identities"),
        ("struct8_rmse_uV", "Structural rank-8"),
        ("pca6_rmse_uV", "PCA k=6"),
        ("pca8_rmse_uV", "PCA k=8"),
    ]
    fig, axis = plt.subplots(figsize=(12, 5))
    positions = []
    data = []
    labels = []
    for i, condition in enumerate(["unfiltered", "filtered"]):
        for j, (metric, _) in enumerate(metrics_to_plot):
            positions.append(i * 10 + j)
            data.append(
                metrics.filter(pl.col("condition") == condition)[metric].to_numpy()
            )
            labels.append(f"{condition[:3]}\n{metrics_to_plot[j][1]}")
    axis.boxplot(data, positions=positions, widths=0.7, showfliers=False)
    axis.set_xticks(positions)
    axis.set_xticklabels(labels, rotation=90, fontsize=7)
    axis.set_ylabel("Residual RMSE (µV)")
    axis.set_title("Residual distributions: limb identities, structural, PCA")
    axis.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    path = out / "residual_metric_distributions.png"
    fig.savefig(path, dpi=180, bbox_inches="tight")
    plt.close(fig)
    return path


def _figure_ratio(metrics: pl.DataFrame, out: Path) -> Path:
    fig, axis = plt.subplots(figsize=(8, 4.5))
    for condition, color in [("unfiltered", "tab:blue"), ("filtered", "tab:orange")]:
        values = metrics.filter(pl.col("condition") == condition)["pca8_over_struct8"].to_numpy()
        axis.hist(values, bins=20, alpha=0.45, label=condition, color=color)
    axis.set_xlabel("PCA k=8 residual / exact structural rank-8 residual")
    axis.set_ylabel("Records")
    axis.set_title("How much does empirical PCA improve on the structural subspace?")
    axis.grid(alpha=0.3)
    axis.legend()
    fig.tight_layout()
    path = out / "pca8_over_struct8_distribution.png"
    fig.savefig(path, dpi=180, bbox_inches="tight")
    plt.close(fig)
    return path


def _figure_representative(records, out: Path) -> Path:
    first = records[0]
    q = structural_basis()[1]
    signal = first["unfiltered"]
    centred = signal - signal.mean(axis=0)
    structural = centred @ q @ q.T + signal.mean(axis=0)
    residual = signal - structural
    time = np.arange(1000) / 100.0
    lead_index = LEADS.index("II")
    fig, axes = plt.subplots(2, 1, figsize=(14, 6), sharex=True)
    axes[0].plot(time, signal[:, lead_index], label="Original")
    axes[0].plot(time, structural[:, lead_index], label="Exact structural projection")
    axes[0].set_ylabel("Lead II (mV)")
    axes[0].legend()
    axes[0].grid(alpha=0.3)
    axes[1].plot(time, residual[:, lead_index], color="tab:red")
    axes[1].axhline(0, linestyle="--", linewidth=0.8)
    axes[1].set_ylabel("Residual (mV)")
    axes[1].set_xlabel("Time (s)")
    axes[1].grid(alpha=0.3)
    fig.suptitle(f"ECG {first['ecg_id']} — exact rank-8 structural projection")
    fig.tight_layout()
    path = out / "representative_structural_residual.png"
    fig.savefig(path, dpi=180, bbox_inches="tight")
    plt.close(fig)
    return path


def _figure_spectrum(spectrum: pl.DataFrame, out: Path) -> Path:
    fig, axis = plt.subplots(figsize=(8, 5))
    for condition in ["unfiltered", "filtered"]:
        subset = spectrum.filter(pl.col("condition") == condition)
        means = []
        for component in range(1, 13):
            values = subset.filter(pl.col("component") == component)[
                "singular_value"
            ].to_numpy()
            means.append(float(np.mean(values)))
        axis.semilogy(range(1, 13), means, marker="o", label=condition)
    axis.set_xlabel("Component")
    axis.set_ylabel("Mean singular value (mV·samples^0.5)")
    axis.set_title("Mean singular-value spectrum")
    axis.grid(alpha=0.3, which="both")
    axis.legend()
    fig.tight_layout()
    path = out / "singular_value_spectrum.png"
    fig.savefig(path, dpi=180, bbox_inches="tight")
    plt.close(fig)
    return path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", type=Path, default=None)
    parser.add_argument("--table-dir", type=Path, default=TABLES)
    parser.add_argument("--figure-dir", type=Path, default=FIGURES)
    args = parser.parse_args(argv)

    database = find_ptbxl_database(args.database)
    metadata = load_ptbxl_metadata(database)
    cohort = pl.read_csv(COHORT)
    if cohort.height != 100 or cohort["patient_id"].n_unique() != 100:
        raise ValueError("Expected the fixed 100-record, 100-patient cohort")
    records = _load_records(metadata, cohort, database)

    metric_rows = []
    spectrum_rows = []
    for record in records:
        for condition in ["unfiltered", "filtered"]:
            row, spectrum = structural_vs_pca(
                record[condition],
                condition=condition,
                lead_names=LEADS,
                k_values=K_VALUES,
            )
            row["ecg_id"] = record["ecg_id"]
            row["patient_id"] = record["patient_id"]
            metric_rows.append(row)
            for item in spectrum:
                spectrum_rows.append(
                    {
                        "ecg_id": record["ecg_id"],
                        "patient_id": record["patient_id"],
                        "condition": condition,
                        **item,
                    }
                )

    metrics = pl.DataFrame(metric_rows)
    spectrum = pl.DataFrame(spectrum_rows)
    structural_summary = pl.DataFrame(summarize_structural(metric_rows))
    paired_summary = pl.DataFrame(paired_condition_summary(metric_rows))

    identity_rows = []
    for condition in ["unfiltered", "filtered"]:
        subset = metrics.filter(pl.col("condition") == condition)
        for identity in ["III", "aVR", "aVL", "aVF"]:
            for metric, column in [
                ("rmse_uV", f"limb_{identity}_rmse_uV"),
                ("max_uV", f"limb_{identity}_max_uV"),
            ]:
                identity_rows.append(
                    {
                        "identity": identity,
                        "condition": condition,
                        "metric": metric,
                        **summarise(subset[column].to_numpy()),
                    }
                )
    identity_summary = pl.DataFrame(identity_rows)

    spectrum_summary_rows = []
    for condition in ["unfiltered", "filtered"]:
        for component in range(1, 13):
            values = spectrum.filter(
                (pl.col("condition") == condition)
                & (pl.col("component") == component)
            )["singular_value"].to_numpy()
            spectrum_summary_rows.append(
                {"condition": condition, "component": component, **summarise(values)}
            )
    spectrum_summary = pl.DataFrame(spectrum_summary_rows)

    args.table_dir.mkdir(parents=True, exist_ok=True)
    args.figure_dir.mkdir(parents=True, exist_ok=True)
    metrics.write_csv(args.table_dir / "structural_metrics.csv")
    spectrum.write_csv(args.table_dir / "pca_spectrum.csv")
    structural_summary.write_csv(args.table_dir / "structural_summary.csv")
    paired_summary.write_csv(args.table_dir / "paired_condition_summary.csv")
    identity_summary.write_csv(args.table_dir / "limb_identity_summary.csv")
    spectrum_summary.write_csv(args.table_dir / "spectrum_summary.csv")

    config = {
        "experiment": "structural_rank_vs_empirical_pca",
        "dataset": "PTB-XL 1.0.3",
        "cohort_manifest": str(COHORT),
        "cohort_manifest_sha256": sha256_file(COHORT),
        "n_records": 100,
        "n_patients": 100,
        "sampling_hz": 100,
        "leads": LEADS,
        "structural_rank": STRUCTURAL_RANK,
        "structural_basis": "columns: I, II, V1..V6; limb rows generated by the exact Einthoven/Goldberger transform",
        "filter": FILTER_SPEC,
        "k_values": list(K_VALUES),
        "environment": collect_environment(Path(__file__).resolve().parent.parent),
    }
    (args.table_dir / "configuration.json").write_text(
        json.dumps(config, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )

    figures = [
        _figure_scatter(metrics, args.figure_dir),
        _figure_residual_vs_k(metrics, args.figure_dir),
        _figure_limb_identity(metrics, args.figure_dir),
        _figure_metric_distributions(metrics, args.figure_dir),
        _figure_ratio(metrics, args.figure_dir),
        _figure_representative(records, args.figure_dir),
        _figure_spectrum(spectrum, args.figure_dir),
    ]
    print(
        json.dumps(
            {
                "records": len(records),
                "tables": str(args.table_dir),
                "figures": [str(path) for path in figures],
                "structural_summary": structural_summary.to_dicts(),
                "paired_summary": paired_summary.to_dicts(),
            },
            indent=2,
            default=str,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
