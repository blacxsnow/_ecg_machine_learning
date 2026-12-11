"""Plot INCART non-finite / rail defects for manual validation.

The INCART ``.mat`` files store int16 samples.  Some channels contain the
int16 sentinel ``-32768`` (which WFDB exposes as NaN in ``p_signal``) and/or
the ``+32767`` rail.  This script scans all 74 INCART records, lists the
affected intervals, and produces full-record, boundary-zoom, and rail-mask
plots.
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import polars as pl
import wfdb

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from ecg_ml.config import FIGURES_DIR

DEFAULT_ROOT = Path("datasets/challenge-2020-1.0.2/training/st_petersburg_incart")
FIGURES = FIGURES_DIR / "incart_defects"
TABLES = FIGURES_DIR.parent / "tables" / "incart_defects"
REPORT = FIGURES_DIR.parent / "reports" / "incart_defects.md"


def _runs(mask: np.ndarray) -> list[tuple[int, int]]:
    edges = np.diff(np.r_[False, mask, False].astype(np.int8))
    starts = np.where(edges == 1)[0]
    ends = np.where(edges == -1)[0] - 1
    return list(zip(starts.tolist(), ends.tolist()))


@dataclass
class RecordData:
    record_name: str
    sig_name: list[str]
    fs: float
    sig_len: int
    p_signal: np.ndarray
    d_signal: np.ndarray


def _read(root: Path, record_id: str) -> RecordData:
    record_path = str(root / "g1" / record_id)
    physical = wfdb.rdrecord(record_path, physical=True)
    digital = wfdb.rdrecord(record_path, physical=False)
    return RecordData(
        record_name=str(physical.record_name),
        sig_name=[str(name) for name in physical.sig_name],
        fs=float(physical.fs),
        sig_len=int(physical.sig_len),
        p_signal=np.asarray(physical.p_signal, dtype=float),
        d_signal=np.asarray(digital.d_signal, dtype=np.int64),
    )


def _scan(root: Path) -> tuple[pl.DataFrame, pl.DataFrame]:
    records: list[dict] = []
    intervals: list[dict] = []
    headers = sorted(root.glob("g1/*.hea"))
    for index, header in enumerate(headers, start=1):
        rec = _read(root, header.stem)
        physical = rec.p_signal
        digital = rec.d_signal
        fs = float(rec.fs)
        for lead_index, lead in enumerate(rec.sig_name):
            nonfinite = ~np.isfinite(physical[:, lead_index])
            if not nonfinite.any():
                continue
            negative = digital[:, lead_index] == -32768
            positive = digital[:, lead_index] == 32767
            valid = ~nonfinite
            record_runs = _runs(nonfinite)
            records.append(
                {
                    "record_id": rec.record_name,
                    "lead": str(lead),
                    "fs": fs,
                    "n_samples": int(rec.sig_len),
                    "duration_s": rec.sig_len / fs,
                    "n_nonfinite": int(nonfinite.sum()),
                    "fraction_nonfinite": float(nonfinite.mean()),
                    "n_negative_rail": int(negative.sum()),
                    "n_positive_rail": int(positive.sum()),
                    "n_valid": int(valid.sum()),
                    "n_non_rail": int(
                        rec.sig_len - int(negative.sum()) - int(positive.sum())
                    ),
                    "n_runs": len(record_runs),
                    "first_bad_sample": int(np.argmax(nonfinite)),
                    "first_bad_s": float(np.argmax(nonfinite) / fs),
                    "last_bad_sample": int(rec.sig_len - 1 - np.argmax(nonfinite[::-1])),
                    "last_bad_s": float((rec.sig_len - 1 - np.argmax(nonfinite[::-1])) / fs),
                }
            )
            for run_index, (start, end) in enumerate(record_runs, start=1):
                intervals.append(
                    {
                        "record_id": rec.record_name,
                        "lead": str(lead),
                        "run_index": run_index,
                        "start_sample": int(start),
                        "end_sample": int(end),
                        "start_s": float(start / fs),
                        "end_s": float((end + 1) / fs),
                        "duration_s": float((end - start + 1) / fs),
                        "length_samples": int(end - start + 1),
                    }
                )
        if index % 10 == 0:
            print(f"scanned {index}/{len(headers)}", flush=True)
    return pl.DataFrame(records), pl.DataFrame(intervals)


def _load(root: Path, record_id: str) -> RecordData:
    return _read(root, record_id)


def _plot_overview(rec, lead_index: int, path: Path) -> None:
    physical = rec.p_signal
    fs = float(rec.fs)
    time = np.arange(rec.sig_len) / fs
    nonfinite = ~np.isfinite(physical[:, lead_index])
    fig, axes = plt.subplots(12, 1, figsize=(16, 22), sharex=True)
    for index, name in enumerate(rec.sig_name):
        axis = axes[index]
        colour = "tab:red" if index == lead_index else "black"
        axis.plot(time, physical[:, index], color=colour, linewidth=0.45)
        axis.set_ylabel(str(name), rotation=0, labelpad=18)
        axis.grid(alpha=0.2)
        if index == lead_index:
            for start, end in _runs(nonfinite):
                axis.axvspan(start / fs, (end + 1) / fs, color="tab:red", alpha=0.12)
    axes[0].set_title(
        f"INCART {rec.record_name} — 12-lead overview — affected lead "
        f"{rec.sig_name[lead_index]}"
    )
    axes[-1].set_xlabel("Time (s)")
    fig.tight_layout()
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)


def _plot_defect(rec, lead_index: int, path: Path) -> None:
    physical = rec.p_signal[:, lead_index]
    digital = rec.d_signal[:, lead_index]
    fs = float(rec.fs)
    time = np.arange(rec.sig_len) / fs
    nonfinite = ~np.isfinite(physical)
    bad_runs = _runs(nonfinite)
    valid_runs = _runs(~nonfinite)

    windows: list[tuple[int, int, str]] = []
    pad = int(10 * fs)
    if bad_runs:
        start, end = bad_runs[0]
        windows.append(
            (max(0, start - pad), min(rec.sig_len - 1, end + pad), "first non-finite run")
        )
        after = [pair for pair in valid_runs if pair[0] > end]
        if after:
            start, end = after[0]
            windows.append(
                (
                    max(0, start - pad),
                    min(rec.sig_len - 1, end + pad),
                    "first valid segment after defect",
                )
            )
        elif valid_runs:
            start, end = max(valid_runs, key=lambda pair: pair[1] - pair[0])
            windows.append(
                (
                    max(0, start - pad),
                    min(rec.sig_len - 1, end + pad),
                    "longest valid segment",
                )
            )
    while len(windows) < 2:
        windows.append((0, min(rec.sig_len - 1, 2 * pad), "record start"))

    fig, axes = plt.subplots(4, 1, figsize=(15, 15))
    axes[0].plot(time, physical, color="tab:red", linewidth=0.45)
    axes[0].set_title(
        f"{rec.record_name} {rec.sig_name[lead_index]} — full record "
        f"({rec.sig_len / fs:.0f} s)"
    )
    axes[0].set_ylabel("mV")
    axes[0].grid(alpha=0.25)
    for start, end in bad_runs:
        axes[0].axvspan(start / fs, (end + 1) / fs, color="tab:red", alpha=0.10)

    for axis, (start, end, title) in zip(axes[1:3], windows):
        segment_time = time[start : end + 1]
        axis.plot(segment_time, physical[start : end + 1], color="tab:red", linewidth=0.8)
        axis.set_title(f"{title} — physical")
        axis.set_ylabel("mV")
        axis.grid(alpha=0.25)
        twin = axis.twinx()
        twin.plot(
            segment_time,
            digital[start : end + 1],
            color="tab:blue",
            linewidth=0.6,
            alpha=0.7,
        )
        twin.set_ylabel("digital (int16)", color="tab:blue")
        twin.tick_params(axis="y", colors="tab:blue")
        twin.axhline(-32768, color="tab:red", linewidth=0.6, linestyle="--")
        twin.axhline(32767, color="tab:purple", linewidth=0.6, linestyle="--")

    values = np.asarray(digital, dtype=np.int64)
    axes[3].hist(values, bins=256, color="tab:blue", log=True)
    axes[3].axvline(-32768, color="tab:red", linestyle="--", label="-32768 (NaN)")
    axes[3].axvline(32767, color="tab:purple", linestyle="--", label="+32767 rail")
    axes[3].set_title("Digital value distribution")
    axes[3].set_xlabel("int16 value")
    axes[3].set_ylabel("count (log)")
    axes[3].legend()
    axes[3].grid(alpha=0.25)

    axes[-1].set_xlabel("Time (s)")
    fig.tight_layout()
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)


def _plot_mask(rec, path: Path) -> None:
    digital = rec.d_signal
    fs = float(rec.fs)
    code = np.zeros(digital.shape, dtype=np.uint8)
    code[digital == -32768] = 1
    code[digital == 32767] = 2

    target_columns = 5000
    n_samples = code.shape[0]
    factor = max(1, int(np.ceil(n_samples / target_columns)))
    if factor > 1:
        pad = (-n_samples) % factor
        if pad:
            code = np.pad(code, ((0, pad), (0, 0)), constant_values=0)
        blocks = code.reshape(-1, factor, code.shape[1])
        # Preserve the most severe code in each block.
        downsampled = np.zeros((blocks.shape[0], blocks.shape[2]), dtype=np.uint8)
        downsampled = np.where(blocks.max(axis=1) == 2, 2, downsampled)
        downsampled = np.where((blocks == 1).any(axis=1), np.maximum(downsampled, 1), downsampled)
        code = downsampled
        time = np.arange(code.shape[0]) * factor / fs
    else:
        time = np.arange(code.shape[0]) / fs

    from matplotlib.colors import ListedColormap

    cmap = ListedColormap(["#f2f2f2", "#d62728", "#9467bd"])
    fig, axis = plt.subplots(figsize=(16, 5))
    axis.imshow(
        code.T,
        aspect="auto",
        interpolation="nearest",
        cmap=cmap,
        vmin=0,
        vmax=2,
        origin="lower",
        extent=(time[0], time[-1], -0.5, 11.5),
    )
    axis.set_yticks(range(12))
    axis.set_yticklabels([str(name) for name in rec.sig_name])
    axis.set_xlabel("Time (s)")
    axis.set_title(
        f"INCART {rec.record_name} — rail mask "
        f"(red = -32768/NaN, purple = +32767, grey = valid)"
    )
    axis.set_xlim(0, rec.sig_len / fs)
    fig.tight_layout()
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)


def _write_report(records: pl.DataFrame, intervals: pl.DataFrame, path: Path) -> None:
    lines = [
        "# INCART Defect Plots — Manual Validation",
        "",
        f"- Records scanned: **74**",
        f"- Records with non-finite samples: **{records['record_id'].n_unique()}**",
        f"- Affected record-lead pairs: **{records.height}**",
        "",
        "The INCART files store int16 samples. WFDB maps the int16 sentinel "
        "`-32768` to NaN in `p_signal`. The `+32767` rail is also present in "
        "some affected leads and is plotted separately.",
        "",
        "## Affected records",
        "",
        "| Record | Lead | Non-finite | Fraction | -32768 | +32767 | Non-rail | Runs | First bad (s) | Last bad (s) |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for row in records.sort(["record_id", "lead"]).iter_rows(named=True):
        lines.append(
            f"| {row['record_id']} | {row['lead']} | {row['n_nonfinite']} | "
            f"{row['fraction_nonfinite']:.3f} | {row['n_negative_rail']} | "
            f"{row['n_positive_rail']} | {row['n_non_rail']} | {row['n_runs']} | "
            f"{row['first_bad_s']:.2f} | {row['last_bad_s']:.2f} |"
        )
    lines += [
        "",
        "## Figures",
        "",
    ]
    for row in records.sort(["record_id", "lead"]).iter_rows(named=True):
        record_id = row["record_id"]
        lead = row["lead"]
        lines += [
            f"### {record_id} — {lead}",
            "",
            f"- [12-lead overview](../figures/incart_defects/{record_id}_overview.png)",
            f"- [Defect detail and zoom](../figures/incart_defects/{record_id}_{lead}_defect.png)",
            f"- [Rail mask](../figures/incart_defects/{record_id}_rail_mask.png)",
            "",
        ]
    lines += [
        "## Interval table",
        "",
        "The full interval list is in `results/tables/incart_defects/incart_defect_intervals.csv`.",
        "",
        "## Interpretation caution",
        "",
        "These are source-data defects, not plotting artifacts. The affected leads "
        "must be masked or excluded before signal analysis. Do not interpolate or "
        "repair them without documenting the decision.",
    ]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    parser.add_argument("--figure-dir", type=Path, default=FIGURES)
    parser.add_argument("--table-dir", type=Path, default=TABLES)
    parser.add_argument("--report", type=Path, default=REPORT)
    args = parser.parse_args(argv)

    root = args.root.expanduser().resolve()
    args.figure_dir.mkdir(parents=True, exist_ok=True)
    args.table_dir.mkdir(parents=True, exist_ok=True)
    args.report.parent.mkdir(parents=True, exist_ok=True)

    records, intervals = _scan(root)
    records.write_csv(args.table_dir / "incart_defect_records.csv")
    intervals.write_csv(args.table_dir / "incart_defect_intervals.csv")

    for row in records.sort(["record_id", "lead"]).iter_rows(named=True):
        record_id = row["record_id"]
        lead = row["lead"]
        rec = _load(root, record_id)
        lead_index = [str(name) for name in rec.sig_name].index(lead)
        _plot_overview(rec, lead_index, args.figure_dir / f"{record_id}_overview.png")
        _plot_defect(
            rec,
            lead_index,
            args.figure_dir / f"{record_id}_{lead}_defect.png",
        )
        _plot_mask(rec, args.figure_dir / f"{record_id}_rail_mask.png")
        print(f"plotted {record_id} {lead}", flush=True)

    _write_report(records, intervals, args.report)
    print(
        f"wrote {records.height} record-lead pairs, "
        f"{len(list(args.figure_dir.glob('*.png')))} figures, and {args.report}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
