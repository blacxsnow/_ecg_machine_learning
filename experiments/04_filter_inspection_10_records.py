"""Generate 10 manual-inspection figures for filtered vs unfiltered PTB-XL leads.

One figure per record: 12 leads, two columns (full 10 s and a 2 s zoom around
the largest filtering difference).  Uses the fixed 100-record cohort and the
same 0.5–40 Hz zero-phase filter as the main experiment.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import polars as pl

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from ecg_ml.io import LEADS, find_ptbxl_database, load_ptbxl_metadata, load_ptbxl_record
from experiments.pca_filtered_unfiltered import FILTER_SPEC, bandpass_filter

COHORT = (
    Path(__file__).resolve().parent.parent
    / "results"
    / "tables"
    / "pca_filtered_unfiltered_100_records"
    / "cohort_manifest.csv"
)
DEFAULT_OUT = (
    Path(__file__).resolve().parent.parent
    / "results"
    / "figures"
    / "filter_inspection"
)
SEED = 20261210
N_RECORDS = 10


def _patient_label(value: object) -> str:
    text = str(value)
    if text.endswith(".0"):
        text = text[:-2]
    return text.replace(".", "_")


def _selection(cohort: pl.DataFrame, seed: int, n: int) -> pl.DataFrame:
    rng = np.random.default_rng(seed)
    indices = rng.choice(cohort.height, size=n, replace=False)
    return cohort[indices].with_row_index("inspection_order").with_columns(
        (pl.col("inspection_order") + 1).alias("inspection_order")
    )


def _zoom_window(difference: np.ndarray, fs: float = 100.0) -> tuple[float, float]:
    # Largest absolute filter alteration across all leads.
    sample = int(np.argmax(np.max(np.abs(difference), axis=1)))
    start = max(0.0, sample / fs - 1.0)
    end = start + 2.0
    if end > 10.0:
        end = 10.0
        start = 8.0
    return start, end


def _plot_record(
    ecg_id: int,
    patient_id: str,
    signal: np.ndarray,
    filtered: np.ndarray,
    out_dir: Path,
    *,
    zoom: tuple[float, float],
) -> Path:
    fs = 100.0
    time = np.arange(signal.shape[0]) / fs
    difference = signal - filtered
    fig, axes = plt.subplots(
        12,
        2,
        figsize=(18, 22),
        sharex="col",
        gridspec_kw={"width_ratios": [1.55, 1.0]},
    )
    for lead_index, lead in enumerate(LEADS):
        full_axis = axes[lead_index, 0]
        zoom_axis = axes[lead_index, 1]
        full_axis.plot(time, signal[:, lead_index], color="black", linewidth=0.8, label="Unfiltered")
        full_axis.plot(time, filtered[:, lead_index], color="tab:blue", linewidth=0.8, label="Filtered")
        zoom_axis.plot(time, signal[:, lead_index], color="black", linewidth=1.0, label="Unfiltered")
        zoom_axis.plot(time, filtered[:, lead_index], color="tab:blue", linewidth=1.0, label="Filtered")

        low = float(min(signal[:, lead_index].min(), filtered[:, lead_index].min()))
        high = float(max(signal[:, lead_index].max(), filtered[:, lead_index].max()))
        margin = 0.05 * (high - low) if high > low else 0.1
        for axis in (full_axis, zoom_axis):
            axis.set_ylim(low - margin, high + margin)
            axis.grid(alpha=0.25)
        zoom_axis.set_xlim(*zoom)
        full_axis.set_xlim(0.0, 10.0)
        full_axis.set_ylabel(f"{lead} (mV)", rotation=0, labelpad=18)
        if lead_index == 0:
            full_axis.set_title("Full 10 s")
            zoom_axis.set_title(f"2 s zoom: {zoom[0]:.1f}–{zoom[1]:.1f} s")
            full_axis.legend(loc="upper right", fontsize=8)

    axes[-1, 0].set_xlabel("Time (s)")
    axes[-1, 1].set_xlabel("Time (s)")
    fig.suptitle(
        f"PTB-XL ECG {ecg_id} — patient {_patient_label(patient_id)} — filtered vs unfiltered",
        fontsize=14,
    )
    fig.tight_layout(rect=(0, 0, 1, 0.985))
    path = out_dir / f"ecg_{ecg_id}_patient_{_patient_label(patient_id)}.png"
    fig.savefig(path, dpi=170, bbox_inches="tight")
    plt.close(fig)
    return path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument("--n-records", type=int, default=N_RECORDS)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--database", type=Path, default=None)
    args = parser.parse_args(argv)

    database = find_ptbxl_database(args.database)
    metadata = load_ptbxl_metadata(database)
    cohort = pl.read_csv(COHORT)
    selected = _selection(cohort, args.seed, args.n_records)
    args.output_dir.mkdir(parents=True, exist_ok=True)

    manifest_rows = []
    for row in selected.iter_rows(named=True):
        ecg_id = int(row["ecg_id"])
        patient_id = str(row["patient_id"])
        record = load_ptbxl_record(
            ecg_id, fs=100, database=database, metadata=metadata, validate=True
        )
        signal = np.asarray(record.p_signal, dtype=float)
        if signal.shape != (1000, 12):
            raise ValueError(f"ECG {ecg_id}: unexpected shape {signal.shape}")
        filtered = bandpass_filter(
            signal,
            fs=100.0,
            low_hz=FILTER_SPEC["low_hz"],
            high_hz=FILTER_SPEC["high_hz"],
            order=FILTER_SPEC["order"],
            padlen=FILTER_SPEC["padlen"],
        )
        difference = signal - filtered
        zoom = _zoom_window(difference, fs=100.0)
        path = _plot_record(ecg_id, patient_id, signal, filtered, args.output_dir, zoom=zoom)
        manifest_rows.append(
            {
                "inspection_order": int(row["inspection_order"]),
                "ecg_id": ecg_id,
                "patient_id": patient_id,
                "strat_fold": int(row["strat_fold"]),
                "filename_lr": str(row["filename_lr"]),
                "zoom_start_s": float(zoom[0]),
                "zoom_end_s": float(zoom[1]),
                "max_abs_filter_alteration_mV": float(np.max(np.abs(difference))),
                "figure": path.name,
            }
        )

    manifest = pl.DataFrame(manifest_rows)
    manifest.write_csv(args.output_dir / "selected_records.csv")
    print(f"Wrote {len(manifest_rows)} figures to {args.output_dir}")
    print(manifest.select(["ecg_id", "patient_id", "zoom_start_s", "zoom_end_s", "figure"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
