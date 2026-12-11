"""Population PCA and reconstruction at 100 Hz.

This is a runnable extraction of the exploratory ``ptb_full_pca.ipynb``
analysis.  It fits covariance and correlation PCA bases on the training folds
(1-8), evaluates validation fold 9, and writes tabular results plus provenance.
It does not promote any result to a scientific finding.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import polars as pl

from ecg_ml.config import TABLES_DIR
from ecg_ml.io import LEADS, load_ptbxl_metadata, load_ptbxl_record, split_by_fold
from ecg_ml.linear_algebra import covariance_matrix, eigen_desc
from ecg_ml.pca import PCAModel
from ecg_ml.reproducibility import collect_environment


def estimate_population_covariance(metadata: pl.DataFrame, fs: int) -> tuple[np.ndarray, int]:
    total = np.zeros((len(LEADS), len(LEADS)), dtype=float)
    count = 0

    for row in metadata.select(["ecg_id", "filename_lr" if fs == 100 else "filename_hr"]).iter_rows(named=True):
        record = load_ptbxl_record(row["ecg_id"], fs=fs, metadata=metadata)
        if record.p_signal is None:
            continue
        total += covariance_matrix(record.p_signal)
        count += 1
        if count % 250 == 0:
            print(f"processed {count} training recordings")

    if count == 0:
        raise RuntimeError("No training recordings were processed")
    return total / count, count


def build_models(covariance: np.ndarray) -> tuple[PCAModel, PCAModel]:
    std = np.sqrt(np.diag(covariance))
    if np.any(std <= 0):
        raise ValueError("invalid lead variance in population covariance")
    correlation = covariance / np.outer(std, std)
    covariance_model = PCAModel.from_covariance(covariance, method="covariance")
    correlation_model = PCAModel.from_covariance(
        correlation, method="correlation", scale=std
    )
    return covariance_model, correlation_model


def evaluate(
    metadata: pl.DataFrame,
    models: dict[str, PCAModel],
    k_values: list[int],
    fs: int,
) -> pl.DataFrame:
    rows: list[dict[str, object]] = []

    for index, row in enumerate(metadata.select(["ecg_id", "patient_id"]).iter_rows(named=True), start=1):
        record = load_ptbxl_record(row["ecg_id"], fs=fs, metadata=metadata)
        if record.p_signal is None:
            continue
        signal = record.p_signal

        for method, model in models.items():
            for k in k_values:
                evaluation = model.evaluate(
                    signal, k, lead_names=LEADS, per_recording=True
                )
                result: dict[str, object] = {
                    "ecg_id": row["ecg_id"],
                    "patient_id": row["patient_id"],
                    "k": k,
                    "method": method,
                    "rmse_mV": evaluation["rmse"],
                    "rmse_uV": float(evaluation["rmse"]) * 1000.0,
                    "relative_error": evaluation["relative_error"],
                }
                for lead, value in evaluation["per_lead_rmse"].items():
                    result[f"rmse_{lead}_uV"] = value * 1000.0
                rows.append(result)

        if index % 250 == 0:
            print(f"evaluated {index}/{metadata.height} validation recordings")

    return pl.DataFrame(rows)


def summarise(results: pl.DataFrame) -> pl.DataFrame:
    return (
        results.group_by(["k", "method"])
        .agg(
            pl.col("rmse_uV").mean().alias("mean_rmse_uV"),
            pl.col("rmse_uV").median().alias("median_rmse_uV"),
            pl.col("rmse_uV").std().alias("sd_rmse_uV"),
            pl.col("relative_error").mean().alias("mean_relative_error"),
            pl.len().alias("recordings"),
        )
        .sort(["k", "method"])
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fs", type=int, choices=[100, 500], default=100)
    parser.add_argument("--max-train", type=int, default=None)
    parser.add_argument("--max-validation", type=int, default=None)
    parser.add_argument("--k", type=int, nargs="+", default=[2, 3, 5, 6, 8])
    parser.add_argument("--output-dir", type=Path, default=TABLES_DIR)
    args = parser.parse_args(argv)

    metadata = load_ptbxl_metadata()
    folds = split_by_fold(metadata)
    train = folds["train"]
    validation = folds["validation"]
    if args.max_train is not None:
        train = train.head(args.max_train)
    if args.max_validation is not None:
        validation = validation.head(args.max_validation)

    covariance, n_train = estimate_population_covariance(train, args.fs)
    covariance_model, correlation_model = build_models(covariance)
    results = evaluate(
        validation,
        {"covariance": covariance_model, "correlation": correlation_model},
        args.k,
        args.fs,
    )
    summary = summarise(results)

    args.output_dir.mkdir(parents=True, exist_ok=True)
    stem = f"pca_reconstruction_{args.fs}hz"
    results.write_csv(args.output_dir / f"{stem}.csv")
    summary.write_csv(args.output_dir / f"{stem}_summary.csv")

    eigenvalues, _ = eigen_desc(covariance)
    payload = {
        "fs": args.fs,
        "n_train": n_train,
        "n_validation": results["ecg_id"].n_unique(),
        "k_values": args.k,
        "covariance_eigenvalues": eigenvalues.tolist(),
        "environment": collect_environment(Path(__file__).resolve().parent.parent),
        "summary": summary.to_dicts(),
    }
    (args.output_dir / f"{stem}_summary.json").write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )

    print(summary)
    print(f"Wrote results to {args.output_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
