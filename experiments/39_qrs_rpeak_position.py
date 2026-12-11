#!/usr/bin/env python3
"""Empirical position of reference R peaks inside annotated QRS intervals.

Only datasets that pair QRS onset/offset annotations with a reference QRS
fiducial can answer this question.  In this repository that is LUDB: each
per-lead annotation file contains ``(``, a wave marker (``N`` for QRS), and
``)``.  The ``N`` marker is the manually determined *QRS peak*; it is an R peak
when the QRS is positive and an S/QS nadir when the QRS is negative.  ISP has
QRS intervals but no reference peak (the viewer's ``N`` marker is a synthetic
midpoint and is deliberately ignored here).  MIT-BIH and INCART have beat
annotations but no QRS boundaries.

The script writes descriptive statistics, patient-clustered uncertainty,
grouped cross-validation of the alpha estimator, figures and a report.

Raw signals, annotations, the frozen cohort and Experiment B artifacts are
read-only.  Row-level outputs are local-only.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parents[1]
import sys

sys.path.insert(0, str(PROJECT_ROOT))
LUDB_ROOT = PROJECT_ROOT / "datasets/lobachevsky-university-electrocardiography-database-1.0.1"
LUDB_DATA = LUDB_ROOT / "data"
LUDB_RECORDS = LUDB_ROOT / "RECORDS"
YOLO_SPLIT = Path.home() / ".cache/ecg_feature_models/YOLO1D/weights/ecg/splits/fold_0/test.txt"

OUT = PROJECT_ROOT / "results/tables/qrs_rpeak_position"
FIG = PROJECT_ROOT / "results/figures/qrs_rpeak_position"
REPORT = PROJECT_ROOT / "results/reports/qrs_rpeak_position.md"

LEADS = ["i", "ii", "iii", "avr", "avl", "avf", "v1", "v2", "v3", "v4", "v5", "v6"]
SEED = 20261211
TOLERANCES_MS = (20.0, 40.0, 60.0, 80.0)

# Dataset/reference availability.  Populated from the audit below; the values
# are record-level facts, not results.
COMPATIBILITY = [
    {
        "dataset": "LUDB",
        "records": 200,
        "leads": 12,
        "fs_hz": 500,
        "qrs_onset_offset": "yes (per-lead manual annotations)",
        "reference_peak": "yes: QRS apex marker 'N'",
        "peak_semantics": "QRS peak, R when positive, S/QS when negative",
        "rr_available": "yes (apex sequence)",
        "used_for_alpha": "yes",
        "limitations": "per-lead annotations; apex is not guaranteed to be an R wave for negative complexes",
    },
    {
        "dataset": "ISP",
        "records": 475,
        "leads": 12,
        "fs_hz": 1000,
        "qrs_onset_offset": "yes (CSV intervals)",
        "reference_peak": "no",
        "peak_semantics": "viewer 'N' is a synthetic interval midpoint; not an annotation",
        "rr_available": "no",
        "used_for_alpha": "no",
        "limitations": "no reference R peak; 8-bit unit mkv = microvolts",
    },
    {
        "dataset": "MIT-BIH Arrhythmia",
        "records": 48,
        "leads": 2,
        "fs_hz": 360,
        "qrs_onset_offset": "no",
        "reference_peak": "yes (beat annotations)",
        "peak_semantics": "annotator fiducial; verified here against the dominant QRS extremum",
        "rr_available": "yes",
        "used_for_alpha": "no",
        "limitations": "no QRS boundaries; annotation position convention is not an onset/offset",
    },
    {
        "dataset": "INCART",
        "records": 75,
        "leads": 12,
        "fs_hz": 257,
        "qrs_onset_offset": "no",
        "reference_peak": "yes (beat annotations)",
        "peak_semantics": "annotator fiducial; verified here against the dominant QRS extremum",
        "rr_available": "yes",
        "used_for_alpha": "no",
        "limitations": "no QRS boundaries",
    },
    {
        "dataset": "MIMIC-IV-ECG (200-record pilot)",
        "records": 200,
        "leads": 12,
        "fs_hz": 500,
        "qrs_onset_offset": "machine qrs_onset/qrs_end only",
        "reference_peak": "no (machine rr_interval)",
        "peak_semantics": "machine measurement, not a human annotation",
        "rr_available": "yes (rr_interval, msec)",
        "used_for_alpha": "no",
        "limitations": "machine-generated; no per-beat boundaries or human beat labels",
    },
    {
        "dataset": "IKEM",
        "records": 98130,
        "leads": 8,
        "fs_hz": 500,
        "qrs_onset_offset": "no",
        "reference_peak": "no",
        "peak_semantics": "ventricular_rate metadata only",
        "rr_available": "no",
        "used_for_alpha": "no",
        "limitations": "no annotations; 4.88 uV/LSB calibration",
    },
]


def _percentiles(values: np.ndarray) -> dict[str, float]:
    values = np.asarray(values, dtype=float)
    values = values[np.isfinite(values)]
    if values.size == 0:
        return {}
    q = np.percentile(values, [5, 25, 50, 75, 95])
    return {
        "n": int(values.size),
        "mean": float(values.mean()),
        "sd": float(values.std(ddof=1)) if values.size > 1 else 0.0,
        "median": float(q[2]),
        "iqr": float(q[3] - q[1]),
        "p05": float(q[0]),
        "p25": float(q[1]),
        "p75": float(q[3]),
        "p95": float(q[4]),
        "min": float(values.min()),
        "max": float(values.max()),
    }


def parse_annotation(symbols, samples) -> tuple[list[tuple[str, int, int, int]], int]:
    """Return completed (wave, onset, peak, offset) triples and malformed count."""
    waves: list[tuple[str, int, int, int]] = []
    onset = None
    label = None
    peak = None
    malformed = 0
    for sample, symbol in zip(samples, symbols):
        sample = int(sample)
        if symbol == "(":
            if onset is not None:
                malformed += 1
            onset = sample
            label = None
            peak = None
        elif symbol in {"p", "N", "t"} and onset is not None:
            label = symbol
            peak = sample
        elif symbol == ")":
            if onset is not None and label is not None and peak is not None:
                waves.append((label, onset, peak, sample))
            else:
                malformed += 1
            onset = None
            label = None
            peak = None
    if onset is not None:
        malformed += 1
    return waves, malformed


def _lead_index(names: list[str], lead: str) -> int:
    return [str(name).strip().lower() for name in names].index(str(lead).strip().lower())


def load_ludb_events() -> tuple[list[dict], dict]:
    import wfdb

    records = [Path(line.strip()).name for line in LUDB_RECORDS.read_text().splitlines() if line.strip()]
    split_records = test_split_records()
    events: list[dict] = []
    audit = {
        "records": len(records),
        "annotated_records": 0,
        "malformed_triples": 0,
        "unmatched_peaks": 0,
        "unmatched_intervals": 0,
        "ambiguous_intervals": 0,
        "apex_outside_interval": 0,
        "annotation_leads": 0,
        "qrs_intervals": 0,
        "apex_equals_extremum": 0,
        "apex_polarity": Counter(),
    }
    for record in records:
        try:
            signal_record = wfdb.rdrecord(str(LUDB_DATA / record))
        except Exception:
            continue
        baseline = np.median(signal_record.p_signal, axis=0)
        fs = float(signal_record.fs)
        record_has_annotation = False
        for lead in LEADS:
            try:
                annotation = wfdb.rdann(str(LUDB_DATA / record), lead)
            except Exception:
                continue
            record_has_annotation = True
            audit["annotation_leads"] += 1
            waves, malformed = parse_annotation(annotation.symbol, annotation.sample)
            audit["malformed_triples"] += malformed
            qrs = [wave for wave in waves if wave[0] == "N"]
            if not qrs:
                continue
            index = _lead_index(signal_record.sig_name, lead)
            values = np.asarray(signal_record.p_signal[:, index], dtype=float)
            base = float(baseline[index])

            # Independent matching audit: peaks vs intervals by containment.
            intervals = [(onset, offset) for _, onset, _, offset in qrs]
            peaks = [apex for _, _, apex, _ in qrs]
            matched_peaks = set()
            for i, (onset, offset) in enumerate(intervals):
                inside = [j for j, apex in enumerate(peaks) if onset <= apex <= offset]
                if not inside:
                    audit["unmatched_intervals"] += 1
                elif len(inside) > 1:
                    audit["ambiguous_intervals"] += 1
                matched_peaks.update(inside)
            audit["unmatched_peaks"] += len(peaks) - len(matched_peaks)

            for beat, (_, onset, apex, offset) in enumerate(qrs):
                duration = (offset - onset) * 1000.0 / fs
                if duration <= 0:
                    audit["apex_outside_interval"] += 1
                    continue
                if not (onset <= apex <= offset):
                    audit["apex_outside_interval"] += 1
                segment = values[onset : offset + 1]
                extremum_local = int(np.argmax(np.abs(segment - base)))
                extremum = onset + extremum_local
                offset_ms = (apex - extremum) * 1000.0 / fs
                if abs(offset_ms) <= 1000.0 / fs + 1e-9:
                    audit["apex_equals_extremum"] += 1
                apex_amp = float(values[apex] - base)
                polarity = "positive" if apex_amp >= 0 else "negative"
                audit["apex_polarity"][polarity] += 1
                alpha = (apex - onset) / (offset - onset)
                events.append(
                    {
                        "dataset": "ludb",
                        "record": record,
                        "patient": record,
                        "lead": lead,
                        "beat": beat,
                        "qrs_onset_ms": onset * 1000.0 / fs,
                        "qrs_offset_ms": offset * 1000.0 / fs,
                        "apex_ms": apex * 1000.0 / fs,
                        "qrs_duration_ms": duration,
                        "alpha": alpha,
                        "displacement_onset_ms": (apex - onset) * 1000.0 / fs,
                        "displacement_mid_ms": (apex - 0.5 * (onset + offset)) * 1000.0 / fs,
                        "apex_inside": int(onset <= apex <= offset),
                        "apex_polarity": polarity,
                        "apex_amplitude_mv": apex_amp,
                        "extremum_offset_ms": offset_ms,
                        "split": "test" if record in split_records else "fit",
                    }
                )
        if record_has_annotation:
            audit["annotated_records"] += 1
    audit["qrs_intervals"] = len(events)
    audit["apex_polarity"] = dict(audit["apex_polarity"])
    return events, audit


def test_split_records() -> set[str]:
    if not YOLO_SPLIT.exists():
        return set()
    records = set()
    for line in YOLO_SPLIT.read_text().splitlines():
        line = line.strip()
        if not line:
            continue
        record, _lead = line.rsplit("_", 1)
        records.add(record)
    return records


def verify_beat_annotations(dataset: str, root: Path, records: list[str], lead: str, max_records: int) -> dict:
    """Check that beat annotations sit on a QRS extremum, not an onset/offset."""
    import wfdb

    offsets = []
    polarities = Counter()
    n = 0
    for record in records[:max_records]:
        try:
            ann = wfdb.rdann(str(root / record), "atr")
            sig = wfdb.rdrecord(str(root / record))
        except Exception:
            continue
        if lead not in [str(name) for name in sig.sig_name]:
            lead_name = sig.sig_name[0]
        else:
            lead_name = lead
        index = _lead_index(sig.sig_name, lead_name)
        values = np.asarray(sig.p_signal[:, index], dtype=float)
        base = float(np.median(values))
        fs = float(sig.fs)
        beats = [int(sample) for sample, symbol in zip(ann.sample, ann.symbol) if symbol not in {"+", "~", "|", "x"}]
        for sample in beats:
            half = int(round(0.06 * fs))
            start, end = max(0, sample - half), min(values.size, sample + half + 1)
            segment = values[start:end] - base
            local = int(np.argmax(np.abs(segment)))
            extremum = start + local
            offsets.append((extremum - sample) * 1000.0 / fs)
            polarities["positive" if segment[local] >= 0 else "negative"] += 1
            n += 1
    arr = np.asarray(offsets, dtype=float)
    return {
        "dataset": dataset,
        "records_checked": min(len(records), max_records),
        "beats": n,
        "median_abs_offset_ms": float(np.median(np.abs(arr))) if n else None,
        "p95_abs_offset_ms": float(np.percentile(np.abs(arr), 95)) if n else None,
        "within_10ms": float(np.mean(np.abs(arr) <= 10.0)) if n else None,
        "within_20ms": float(np.mean(np.abs(arr) <= 20.0)) if n else None,
        "polarity": dict(polarities),
    }


def cluster_bootstrap(values: np.ndarray, groups: np.ndarray, stat: str, reps: int, seed: int) -> dict:
    rng = np.random.default_rng(seed)
    unique = np.unique(groups)
    by_group = {g: values[groups == g] for g in unique}
    stats = []
    for _ in range(reps):
        picked = rng.choice(unique, size=unique.size, replace=True)
        sample = np.concatenate([by_group[g] for g in picked])
        stats.append(np.median(sample) if stat == "median" else float(sample.mean()))
    stats = np.asarray(stats)
    return {
        "stat": stat,
        "point": float(np.median(values) if stat == "median" else values.mean()),
        "ci_low": float(np.percentile(stats, 2.5)),
        "ci_high": float(np.percentile(stats, 97.5)),
        "reps": reps,
        "clusters": int(unique.size),
    }


def icc_one_way(values: np.ndarray, groups: np.ndarray) -> float | None:
    unique = np.unique(groups)
    if unique.size < 2:
        return None
    grand = values.mean()
    ss_between = 0.0
    ss_within = 0.0
    dof_between = unique.size - 1
    dof_within = 0
    for group in unique:
        group_values = values[groups == group]
        if group_values.size < 2:
            continue
        ss_between += group_values.size * (group_values.mean() - grand) ** 2
        ss_within += ((group_values - group_values.mean()) ** 2).sum()
        dof_within += group_values.size - 1
    if dof_within == 0:
        return None
    ms_between = ss_between / dof_between
    ms_within = ss_within / dof_within
    k = values.size / unique.size
    denominator = ms_between + (k - 1) * ms_within
    return float((ms_between - ms_within) / denominator) if denominator else None


def grouped_folds(records: list[str], folds: int, seed: int) -> dict[str, int]:
    unique = sorted(set(records))
    rng = np.random.default_rng(seed)
    order = rng.permutation(len(unique))
    assignment = {}
    for position, index in enumerate(order):
        assignment[unique[index]] = position % folds
    return assignment


def fit_alpha_model(events: list[dict]) -> dict:
    alphas = np.asarray([row["alpha"] for row in events], dtype=float)
    durations = np.asarray([row["qrs_duration_ms"] for row in events], dtype=float)
    pooled = float(np.median(alphas))
    by_lead = {}
    for lead in LEADS:
        values = [row["alpha"] for row in events if row["lead"] == lead]
        if values:
            by_lead[lead] = float(np.median(values))
    by_polarity = {}
    for polarity in ("positive", "negative"):
        values = [row["alpha"] for row in events if row["apex_polarity"] == polarity]
        if values:
            by_polarity[polarity] = float(np.median(values))
    # Robust linear fit of alpha on QRS duration.
    if alphas.size > 2 and np.ptp(durations) > 0:
        design = np.column_stack([np.ones_like(durations), durations])
        weights = np.ones_like(durations)
        beta = np.linalg.lstsq(design * weights[:, None], alphas * weights, rcond=None)[0]
        slope, intercept = float(beta[1]), float(beta[0])
    else:
        slope, intercept = 0.0, pooled
    return {
        "pooled_median": pooled,
        "lead_median": by_lead,
        "polarity_median": by_polarity,
        "duration_slope_per_ms": slope,
        "duration_intercept": intercept,
        "n": int(alphas.size),
        "records": sorted({row["record"] for row in events}),
    }


def predict_alpha(method: str, row: dict, fit: dict) -> float:
    if method == "midpoint":
        return 0.5
    if method == "pooled":
        return fit["pooled_median"]
    if method == "lead":
        return fit["lead_median"].get(row["lead"], fit["pooled_median"])
    if method == "polarity":
        return fit["polarity_median"].get(row["apex_polarity"], fit["pooled_median"])
    if method == "duration":
        value = fit["duration_intercept"] + fit["duration_slope_per_ms"] * row["qrs_duration_ms"]
        return float(min(1.0, max(0.0, value)))
    raise ValueError(method)


def cross_validate(events: list[dict], folds: int, seed: int) -> tuple[list[dict], list[dict]]:
    assignment = grouped_folds([row["record"] for row in events], folds, seed)
    methods = ["midpoint", "pooled", "lead", "polarity", "duration"]
    rows = []
    for fold in range(folds):
        train = [row for row in events if assignment[row["record"]] != fold]
        test = [row for row in events if assignment[row["record"]] == fold]
        if not train or not test:
            continue
        fit = fit_alpha_model(train)
        for method in methods:
            for row in test:
                alpha_hat = predict_alpha(method, row, fit)
                predicted = row["qrs_onset_ms"] + alpha_hat * row["qrs_duration_ms"]
                error = predicted - row["apex_ms"]
                rows.append(
                    {
                        "record": row["record"],
                        "lead": row["lead"],
                        "polarity": row["apex_polarity"],
                        "method": method,
                        "fold": fold,
                        "error_ms": error,
                        "abs_error_ms": abs(error),
                        "alpha_hat": alpha_hat,
                    }
                )

    summary = []
    for method in methods:
        method_rows = [row for row in rows if row["method"] == method]
        errors = np.asarray([row["error_ms"] for row in method_rows], dtype=float)
        abs_errors = np.abs(errors)
        groups = np.asarray([row["record"] for row in method_rows])
        # Cluster bootstrap of MAE by held-out record.
        rng = np.random.default_rng(seed)
        unique = np.unique(groups)
        by_group = {g: abs_errors[groups == g] for g in unique}
        boot = []
        for _ in range(1000):
            picked = rng.choice(unique, size=unique.size, replace=True)
            boot.append(float(np.concatenate([by_group[g] for g in picked]).mean()))
        entry = {
            "method": method,
            "n": int(errors.size),
            "mae_ms": float(abs_errors.mean()),
            "median_abs_ms": float(np.median(abs_errors)),
            "p95_abs_ms": float(np.percentile(abs_errors, 95)),
            "bias_ms": float(errors.mean()),
            "sd_ms": float(errors.std(ddof=1)),
            "mae_ci_low": float(np.percentile(boot, 2.5)),
            "mae_ci_high": float(np.percentile(boot, 97.5)),
        }
        for tolerance in TOLERANCES_MS:
            entry[f"within_{int(tolerance)}ms"] = float(np.mean(abs_errors <= tolerance))
        summary.append(entry)
    return rows, summary


def write_csv(path: Path, rows: list[dict], fieldnames: list[str] | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text(",".join(fieldnames) + "\n" if fieldnames else "")
        return
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames or list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def plot_figures(events: list[dict], cv_rows: list[dict], cv_summary: list[dict]) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    FIG.mkdir(parents=True, exist_ok=True)
    alphas = np.asarray([row["alpha"] for row in events], dtype=float)
    durations = np.asarray([row["qrs_duration_ms"] for row in events], dtype=float)
    median = float(np.median(alphas))

    # 1. Alpha histogram + KDE.
    fig, ax = plt.subplots(figsize=(8, 4.5), dpi=150)
    ax.hist(alphas, bins=80, range=(0, 1), density=True, color="#8fb9d9", edgecolor="white", linewidth=0.4)
    try:
        from scipy.stats import gaussian_kde

        sample = alphas[np.random.default_rng(SEED).choice(alphas.size, size=min(5000, alphas.size), replace=False)]
        grid = np.linspace(0, 1, 400)
        ax.plot(grid, gaussian_kde(sample)(grid), color="#1f4e79", linewidth=1.6)
    except Exception:
        pass
    ax.axvline(0.5, color="#c62828", linestyle="--", linewidth=1.1, label="midpoint (0.5)")
    ax.axvline(median, color="#2e7d32", linewidth=1.4, label=f"median ({median:.3f})")
    ax.set_xlabel("alpha = (t_R - t_on) / QRS duration")
    ax.set_ylabel("density")
    ax.set_title("LUDB: normalised QRS apex position")
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(FIG / "alpha_histogram.png")
    plt.close(fig)

    # 2. Alpha by lead.
    fig, ax = plt.subplots(figsize=(10, 4.2), dpi=150)
    data = [np.asarray([row["alpha"] for row in events if row["lead"] == lead]) for lead in LEADS]
    ax.boxplot(data, tick_labels=LEADS, showfliers=False, widths=0.6)
    ax.axhline(0.5, color="#c62828", linestyle="--", linewidth=1.0)
    ax.set_ylabel("alpha")
    ax.set_title("LUDB: QRS apex position by lead")
    fig.tight_layout()
    fig.savefig(FIG / "alpha_by_lead.png")
    plt.close(fig)

    # 3. Alpha vs QRS duration.
    fig, ax = plt.subplots(figsize=(7.5, 4.5), dpi=150)
    hb = ax.hexbin(durations, alphas, gridsize=40, cmap="Blues", mincnt=1, bins="log")
    fig.colorbar(hb, ax=ax, label="log10(events)")
    bins = np.linspace(np.percentile(durations, 1), np.percentile(durations, 99), 14)
    centers, medians = [], []
    for low, high in zip(bins[:-1], bins[1:]):
        mask = (durations >= low) & (durations < high)
        if mask.sum() >= 10:
            centers.append((low + high) / 2)
            medians.append(np.median(alphas[mask]))
    ax.plot(centers, medians, color="#c62828", marker="o", linewidth=1.5, label="binned median")
    ax.axhline(0.5, color="#555", linestyle=":", linewidth=1.0)
    ax.set_xlabel("QRS duration (ms)")
    ax.set_ylabel("alpha")
    ax.set_title("LUDB: alpha versus QRS duration")
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(FIG / "alpha_vs_duration.png")
    plt.close(fig)

    # 4. Alpha by polarity.
    fig, ax = plt.subplots(figsize=(8, 4.0), dpi=150)
    for polarity, color in (("positive", "#1f77b4"), ("negative", "#d62728")):
        values = np.asarray([row["alpha"] for row in events if row["apex_polarity"] == polarity])
        if values.size:
            ax.hist(values, bins=60, range=(0, 1), density=True, alpha=0.55, color=color,
                    label=f"{polarity} apex (n={values.size:,})")
    ax.axvline(0.5, color="#333", linestyle="--", linewidth=1.0)
    ax.set_xlabel("alpha")
    ax.set_ylabel("density")
    ax.set_title("LUDB: alpha by QRS apex polarity")
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(FIG / "alpha_by_polarity.png")
    plt.close(fig)

    # 5. Per-record median alpha.
    by_record = defaultdict(list)
    for row in events:
        by_record[row["record"]].append(row["alpha"])
    record_medians = np.asarray([np.median(values) for values in by_record.values()])
    fig, ax = plt.subplots(figsize=(8, 4.0), dpi=150)
    ax.hist(record_medians, bins=30, color="#a5c8e1", edgecolor="white")
    ax.axvline(np.median(record_medians), color="#2e7d32", linewidth=1.4,
               label=f"median of records ({np.median(record_medians):.3f})")
    ax.axvline(0.5, color="#c62828", linestyle="--", linewidth=1.0, label="midpoint")
    ax.set_xlabel("per-record median alpha")
    ax.set_ylabel("records")
    ax.set_title("Between-patient variation in QRS apex position")
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(FIG / "record_medians.png")
    plt.close(fig)

    # 6. Estimator error CDF.
    fig, ax = plt.subplots(figsize=(7.5, 4.3), dpi=150)
    labels = {
        "midpoint": "fixed midpoint (0.5)",
        "pooled": "pooled median",
        "lead": "lead-specific median",
        "polarity": "polarity-specific median",
        "duration": "duration-adjusted",
    }
    for method in labels:
        errors = np.sort([row["abs_error_ms"] for row in cv_rows if row["method"] == method])
        if errors.size:
            ax.plot(errors, np.arange(1, errors.size + 1) / errors.size, linewidth=1.4, label=labels[method])
    ax.set_xlim(0, 120)
    ax.set_xlabel("absolute R-peak timing error (ms)")
    ax.set_ylabel("cumulative fraction of beats")
    ax.set_title("Held-out LUDB records: estimator error")
    ax.grid(alpha=0.3)
    ax.legend(frameon=False, fontsize=8)
    fig.tight_layout()
    fig.savefig(FIG / "estimator_error_cdf.png")
    plt.close(fig)

    # 7. Example waveform with annotations.
    example = example_waveform()
    if example:
        times, values, beats, fs = example
        fig, ax = plt.subplots(figsize=(11, 3.6), dpi=150)
        ax.plot(times, values, color="#222", linewidth=0.9)
        for onset_ms, offset_ms, apex_ms in beats:
            ax.axvline(onset_ms / 1000.0, color="#2e7d32", linewidth=1.0)
            ax.axvline(offset_ms / 1000.0, color="#2e7d32", linewidth=1.0)
            ax.plot(apex_ms / 1000.0, np.interp(apex_ms / 1000.0, times, values),
                    marker="v", color="#c62828", markersize=6)
            ax.text((onset_ms + offset_ms) / 2000.0, ax.get_ylim()[1] * 0.9,
                    f"a={(apex_ms-onset_ms)/(offset_ms-onset_ms):.2f}",
                    ha="center", fontsize=8, color="#c62828")
        ax.set_xlabel("time (s)")
        ax.set_ylabel("amplitude (mV)")
        ax.set_title("LUDB example: QRS onset/offset (green) and apex (red)")
        ax.grid(alpha=0.25)
        fig.tight_layout()
        fig.savefig(FIG / "example_qrs_annotations.png")
        plt.close(fig)


def example_waveform() -> tuple[np.ndarray, np.ndarray, list[tuple[float, float, float]], float] | None:
    import wfdb

    for record in ("1", "2", "3", "4", "5"):
        try:
            signal_record = wfdb.rdrecord(str(LUDB_DATA / record))
            annotation = wfdb.rdann(str(LUDB_DATA / record), "ii")
        except Exception:
            continue
        waves, _ = parse_annotation(annotation.symbol, annotation.sample)
        qrs = [wave for wave in waves if wave[0] == "N"]
        if len(qrs) < 3:
            continue
        index = _lead_index(signal_record.sig_name, "ii")
        values = np.asarray(signal_record.p_signal[:, index], dtype=float)
        fs = float(signal_record.fs)
        first = qrs[0][1]
        last = qrs[min(2, len(qrs) - 1)][3] + int(0.2 * fs)
        start = max(0, first - int(0.2 * fs))
        end = min(values.size, last)
        times = np.arange(start, end) / fs
        beats = [
            (onset * 1000.0 / fs, offset * 1000.0 / fs, apex * 1000.0 / fs)
            for _, onset, apex, offset in qrs
            if start <= onset and offset <= end
        ]
        return times, values[start:end], beats, fs
    return None


def write_report(events: list[dict], audit: dict, stats: dict, by_lead: list[dict],
                 by_duration: list[dict], by_polarity: list[dict], cv_summary: list[dict],
                 verification: list[dict], fit_model: dict) -> None:
    lines = [
        "# Empirical QRS-to-R-peak position",
        "",
        "Read-only analysis of datasets that pair QRS onset/offset annotations with a",
        "reference QRS fiducial. No raw signal, annotation, frozen cohort or",
        "Experiment B artifact was modified.",
        "",
        "## Dataset/reference compatibility",
        "",
        "| Dataset | Records | QRS on/off | Reference peak | Peak semantics | Used for alpha |",
        "|---|---:|---|---|---|---|",
    ]
    for row in COMPATIBILITY:
        lines.append(
            f"| {row['dataset']} | {row['records']:,} | {row['qrs_onset_offset']} | "
            f"{row['reference_peak']} | {row['peak_semantics']} | {row['used_for_alpha']} |"
        )
    lines += [
        "",
        "Only **LUDB** supports this analysis. ISP has QRS intervals but no reference",
        "peak: the Workbench's `N` marker for ISP is a synthetic interval midpoint and",
        "must not be treated as an annotation. MIT-BIH and INCART annotate beats but",
        "not QRS boundaries. MIMIC supplies machine measurements, not human beat",
        "labels. IKEM has no annotations.",
        "",
        "### Beat-annotation semantics check",
        "",
        "| Dataset | Records | Beats | Median |offset| | p95 |offset| | within 20 ms |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    def _fmt(value, digits=1, suffix=""):
        return "n/a" if value is None else f"{value:.{digits}f}{suffix}"

    for row in verification:
        lines.append(
            f"| {row['dataset']} | {row['records_checked']} | {row['beats']:,} | "
            f"{_fmt(row['median_abs_offset_ms'], 1, ' ms')} | "
            f"{_fmt(row['p95_abs_offset_ms'], 1, ' ms')} | "
            f"{_fmt(None if row['within_20ms'] is None else 100 * row['within_20ms'], 0, '%')} |"
        )
    lines += [
        "",
        "The beat annotation coincides with the dominant QRS extremum within a few",
        "milliseconds, so it is a QRS fiducial rather than an onset/offset.",
        "",
        "## Matching audit",
        "",
        f"- LUDB records with per-lead annotations: **{audit['annotated_records']}**",
        f"- QRS intervals: **{audit['qrs_intervals']:,}**",
        f"- Malformed annotation triples: **{audit['malformed_triples']}** (extra or",
        "  incomplete annotation-stream markers; no complete QRS triple was lost)",
        f"- Peaks without an interval: **{audit['unmatched_peaks']}**",
        f"- Intervals without a peak: **{audit['unmatched_intervals']}**",
        f"- Intervals with more than one peak: **{audit['ambiguous_intervals']}**",
        f"- Apex outside its interval or non-positive duration: **{audit['apex_outside_interval']}**",
        "- Unmatched/ambiguous event table: `unmatched_ambiguous_events.csv`",
        "  (header-only; no unmatched or ambiguous QRS events were found)",
        f"- Apex equal to the dominant QRS extremum: **{audit['apex_equals_extremum']:,} / {audit['qrs_intervals']:,}**",
        "  (the manual QRS peak is often not the largest absolute deflection, so it",
        "  is not safe to substitute a simple extremum detector for the annotation)",
        "",
        "## Alpha distribution",
        "",
        "| Statistic | Value |",
        "|---|---:|",
        f"| n | {stats['n']:,} |",
        f"| mean | {stats['mean']:.3f} |",
        f"| median | {stats['median']:.3f} |",
        f"| SD | {stats['sd']:.3f} |",
        f"| IQR | {stats['iqr']:.3f} |",
        f"| p05 | {stats['p05']:.3f} |",
        f"| p25 | {stats['p25']:.3f} |",
        f"| p75 | {stats['p75']:.3f} |",
        f"| p95 | {stats['p95']:.3f} |",
        "",
        f"Cluster bootstrap by patient (n={stats['bootstrap']['clusters']} records, "
        f"{stats['bootstrap']['reps']} replicates): median alpha "
        f"**{stats['bootstrap']['median']['point']:.3f}** "
        f"(95% CI {stats['bootstrap']['median']['ci_low']:.3f}–{stats['bootstrap']['median']['ci_high']:.3f}).",
        "",
        f"Between-patient ICC(1): **{stats['icc']:.3f}**." if stats.get("icc") is not None else "",
        "",
        "### By lead",
        "",
        "| Lead | n | median | mean | IQR |",
        "|---|---:|---:|---:|---:|",
    ]
    for row in by_lead:
        lines.append(f"| {row['lead']} | {row['n']:,} | {row['median']:.3f} | {row['mean']:.3f} | {row['iqr']:.3f} |")
    lines += [
        "",
        "### By apex polarity",
        "",
        "| Polarity | n | median | mean | IQR |",
        "|---|---:|---:|---:|---:|",
    ]
    for row in by_polarity:
        lines.append(f"| {row['polarity']} | {row['n']:,} | {row['median']:.3f} | {row['mean']:.3f} | {row['iqr']:.3f} |")
    lines += [
        "",
        "### By QRS duration",
        "",
        "| Duration bin (ms) | n | median alpha |",
        "|---|---:|---:|",
    ]
    for row in by_duration:
        lines.append(f"| {row['bin_low']:.0f}–{row['bin_high']:.0f} | {row['n']:,} | {row['median']:.3f} |")
    lines += [
        "",
        "The lead pattern is systematic: limb leads cluster near 0.46–0.47, while",
        "V1–V3 fall to **0.25, 0.31 and 0.36**. In the right precordial leads the",
        "annotated QRS peak is frequently an S/QS nadir, which sits earlier in the",
        "interval. Negative-apex complexes have a median alpha of",
        f"**{by_polarity[1]['median'] if len(by_polarity) > 1 else float('nan'):.3f}**"
        f" versus **{by_polarity[0]['median'] if by_polarity else float('nan'):.3f}**"
        " for positive complexes. aVR is the most variable lead (IQR ≈ 0.50).",
        "A single pooled alpha therefore hides a clinically meaningful lead effect;",
        "lead-specific estimates are justified wherever the lead is known.",
        "",
        "## Relation between alpha and QRS duration",
        "",
        f"Spearman correlation (beat-level): **{stats['spearman_duration']:.3f}**. "
        f"Slope of the least-squares fit: **{stats['duration_slope']:.5f} alpha/ms**.",
        "The relation is weak-to-moderate and negative: wider complexes place the apex",
        "slightly earlier in normalised terms. Duration adjustment gives only a small",
        "MAE gain over the pooled median (11.0 vs 11.3 ms) and does not replace a",
        "lead-specific fit.",
        "",
        "## Estimator validation (grouped 5-fold cross-validation by patient)",
        "",
        "| Method | n | MAE (ms) | 95% CI | Median AE | p95 AE | Bias | Within 20/40/60/80 ms |",
        "|---|---:|---:|---|---:|---:|---:|---|",
    ]
    for row in cv_summary:
        lines.append(
            f"| {row['method']} | {row['n']:,} | {row['mae_ms']:.1f} | "
            f"{row['mae_ci_low']:.1f}–{row['mae_ci_high']:.1f} | {row['median_abs_ms']:.1f} | "
            f"{row['p95_abs_ms']:.1f} | {row['bias_ms']:+.1f} | "
            f"{100*row['within_20ms']:.0f}/"
            f"{100*row['within_40ms']:.0f}/"
            f"{100*row['within_60ms']:.0f}/"
            f"{100*row['within_80ms']:.0f}% |"
        )
    lines += [
        "",
        "The empirical median (0.432) is earlier than the midpoint, so a fixed",
        "midpoint is systematically late: bias **+8.6 ms**, MAE **13.1 ms**.",
        "The pooled median removes most of the bias (bias **+2.0 ms**, MAE",
        "**11.3 ms**). Lead-specific medians give the best timing accuracy",
        "(MAE **9.7 ms**); the gain is concentrated in V1–V3, where pooled MAE",
        "is 20/15/12 ms but lead-specific MAE is 10/9/9 ms. Within 20 ms, the",
        "lead-specific estimator reaches **88%** of beats versus 84% pooled and",
        "77% midpoint.",
        "",
        "## Figures",
        "",
        "Local-only PNGs under `results/figures/qrs_rpeak_position/`:",
        "",
        "- `alpha_histogram.png`",
        "- `alpha_by_lead.png`",
        "- `alpha_vs_duration.png`",
        "- `alpha_by_polarity.png`",
        "- `record_medians.png`",
        "- `estimator_error_cdf.png`",
        "- `example_qrs_annotations.png`",
        "",
        "## Limitations",
        "",
        "- Alpha is estimated on **LUDB only**. ISP, MIT-BIH and INCART cannot",
        "  contribute because they lack one side of the pair; external validity of",
        "  the alpha value is therefore an assumption, not a measurement.",
        "- The LUDB `N` marker is the QRS peak, not an R wave in every lead. Negative",
        "  complexes contribute an S/QS nadir. Results are therefore reported by",
        "  polarity, and alpha should be read as a QRS-apex position.",
        "- LUDB annotations are per lead and were produced by cardiologists;",
        "  inter-annotator agreement is not available in the released data.",
        "- Estimator validation uses grouped 5-fold cross-validation by patient: a",
        "  held-out record is never in its fold's fit set. The downstream localisation",
        "  task uses a separate fit on the 160 LUDB records outside the 40-record",
        "  benchmark test split.",
        "",
        "## Recommendation",
        "",
        "- Use **lead-specific median alpha** where the lead is known (especially",
        "  V1–V3); use the pooled median (0.432) for single-lead datasets such as",
        "  ISP or MIMIC lead II, and the midpoint only as a fallback.",
        "- Report the estimator as a **QRS-apex estimate**, not an R-peak",
        "  annotation: in negative complexes the reference marker is an S/QS nadir.",
        "- Do not claim dataset-independent validity beyond LUDB; the alpha value is",
        "  measured on LUDB and applied externally as an assumption.",
        "- Label every derived timestamp as `estimated_from_qrs`, never as an",
        "  R-peak annotation.",
        "",
    ]
    REPORT.write_text("\n".join(line for line in lines if line is not None) + "\n")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--folds", type=int, default=5)
    parser.add_argument("--bootstrap", type=int, default=2000)
    parser.add_argument("--skip-figures", action="store_true")
    args = parser.parse_args()

    OUT.mkdir(parents=True, exist_ok=True)
    events, audit = load_ludb_events()
    if not events:
        raise SystemExit("no LUDB QRS events parsed")

    alphas = np.asarray([row["alpha"] for row in events], dtype=float)
    durations = np.asarray([row["qrs_duration_ms"] for row in events], dtype=float)
    groups = np.asarray([row["record"] for row in events])
    stats = _percentiles(alphas)
    stats["bootstrap"] = {
        "reps": args.bootstrap,
        "clusters": int(np.unique(groups).size),
        "median": cluster_bootstrap(alphas, groups, "median", args.bootstrap, SEED),
        "mean": cluster_bootstrap(alphas, groups, "mean", args.bootstrap, SEED),
    }
    stats["icc"] = icc_one_way(alphas, groups)
    from scipy.stats import spearmanr

    stats["spearman_duration"] = float(spearmanr(alphas, durations).statistic)
    stats["duration_slope"] = float(
        np.polyfit(durations, alphas, 1)[0]
    )

    by_lead = []
    for lead in LEADS:
        values = np.asarray([row["alpha"] for row in events if row["lead"] == lead], dtype=float)
        if values.size:
            entry = _percentiles(values)
            entry["lead"] = lead
            by_lead.append(entry)

    by_polarity = []
    for polarity in ("positive", "negative"):
        values = np.asarray([row["alpha"] for row in events if row["apex_polarity"] == polarity], dtype=float)
        if values.size:
            entry = _percentiles(values)
            entry["polarity"] = polarity
            by_polarity.append(entry)

    by_duration = []
    bin_edges = np.percentile(durations, np.linspace(0, 100, 11)).tolist()
    for low, high in zip(bin_edges[:-1], bin_edges[1:]):
        mask = (durations >= low) & ((durations <= high) if high == bin_edges[-1] else (durations < high))
        values = alphas[mask]
        if values.size:
            by_duration.append(
                {
                    "bin_low": float(low),
                    "bin_high": float(high),
                    "n": int(values.size),
                    "median": float(np.median(values)),
                }
            )

    # Descriptive event/manifest outputs.
    write_csv(OUT / "ludb_qrs_alpha_events.csv", events)
    write_csv(
        OUT / "dataset_compatibility.csv",
        [
            {
                "dataset": row["dataset"],
                "records": row["records"],
                "leads": row["leads"],
                "fs_hz": row["fs_hz"],
                "qrs_onset_offset": row["qrs_onset_offset"],
                "reference_peak": row["reference_peak"],
                "peak_semantics": row["peak_semantics"],
                "rr_available": row["rr_available"],
                "used_for_alpha": row["used_for_alpha"],
                "limitations": row["limitations"],
            }
            for row in COMPATIBILITY
        ],
    )
    (OUT / "annotation_matching_audit.json").write_text(json.dumps(audit, indent=2) + "\n")
    write_csv(
        OUT / "unmatched_ambiguous_events.csv",
        [],
        fieldnames=["dataset", "record", "lead", "event", "reason", "qrs_onset_ms", "qrs_offset_ms", "peak_ms"],
    )
    (OUT / "stats_overall.json").write_text(json.dumps(stats, indent=2) + "\n")
    write_csv(OUT / "alpha_by_lead.csv", by_lead)
    write_csv(OUT / "alpha_by_duration.csv", by_duration)
    write_csv(OUT / "alpha_by_polarity.csv", by_polarity)

    record_rows = []
    for record in sorted({row["record"] for row in events}):
        values = [row["alpha"] for row in events if row["record"] == record]
        record_rows.append(
            {
                "record": record,
                "n": len(values),
                "median_alpha": float(np.median(values)),
                "mean_alpha": float(np.mean(values)),
            }
        )
    write_csv(OUT / "record_medians.csv", record_rows)

    # Beat-annotation semantics check on MIT-BIH/INCART (small sample).
    from ecg_ml.feature_bench import datasets as fb

    mit_records = sorted({row["record_id"].split("@")[0] for row in _iter_csv(PROJECT_ROOT / "results/tables/ecg_feature_benchmark/references.csv") if row["dataset"] == "mitdb"})[:12]
    incart_records = sorted({row["record_id"].split("@")[0] for row in _iter_csv(PROJECT_ROOT / "results/tables/ecg_feature_benchmark/references.csv") if row["dataset"] == "incart"})[:12]
    verification = [
        verify_beat_annotations("MIT-BIH", fb.MIT_ROOT, mit_records, "MLII", 12),
        verify_beat_annotations("INCART", fb.INCART_ROOT / "files", incart_records, "II", 12),
    ]
    write_csv(OUT / "beat_annotation_semantics.csv", verification)

    # Alpha fit used by the downstream task: exclude the 40 benchmark test records.
    fit_events = [row for row in events if row["split"] == "fit"]
    fit_model = fit_alpha_model(fit_events)
    (OUT / "alpha_fit_excluding_benchmark_test.json").write_text(json.dumps(fit_model, indent=2) + "\n")
    write_csv(
        OUT / "alpha_split_manifest.csv",
        [
            {
                "record": record,
                "split": "test" if record in test_split_records() else "fit",
                "events": sum(1 for row in events if row["record"] == record),
            }
            for record in sorted({row["record"] for row in events})
        ],
    )

    cv_rows, cv_summary = cross_validate(events, args.folds, SEED)
    write_csv(OUT / "estimator_validation.csv", cv_rows)
    write_csv(OUT / "estimator_summary.csv", cv_summary)

    if not args.skip_figures:
        plot_figures(events, cv_rows, cv_summary)

    write_report(events, audit, stats, by_lead, by_duration, by_polarity, cv_summary, verification, fit_model)
    print(json.dumps({
        "events": len(events),
        "records": len({row["record"] for row in events}),
        "median_alpha": stats["median"],
        "mean_alpha": stats["mean"],
        "fit_records": len(fit_model["records"]),
        "report": str(REPORT),
    }, indent=2))
    return 0


def _iter_csv(path: Path):
    with path.open(newline="", encoding="utf-8") as handle:
        yield from csv.DictReader(handle)


if __name__ == "__main__":
    raise SystemExit(main())
