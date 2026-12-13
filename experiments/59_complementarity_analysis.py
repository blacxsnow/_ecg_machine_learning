#!/usr/bin/env python3
"""Record-level error complementarity across leads and inference streams.

Reads the per-unit evaluation tables (no inference, no model changes) and
quantifies how complementary the six streams and the twelve leads are.

Analyses
--------
1. Record-level performance for every record x lead x stream.
2. Pairwise missed-reference overlap, per record/lead, aggregated by lead and
   dataset. Misses come from the existing 100 ms one-to-one matching stored in
   ``reference_events.detected``.
3. Pairwise false-positive overlap. False positives are matched to each other
   with a separate, documented 100 ms optimal one-to-one matching.
4. Leave-one-stream-out and leave-one-lead-out ablation using an analysis-only,
   unweighted union rule: concatenate the selected streams' in-window events,
   single-link cluster at 100 ms, take the cluster median, then match to the
   reference with the shared 100 ms matcher. No weights and no production
   policy are introduced.
5. Record-level bootstrap CIs. The resampling unit is the native record: all
   windows, leads and streams of a sampled record are kept together.

Usage
-----
    python experiments/59_complementarity_analysis.py run
    python experiments/59_complementarity_analysis.py run --datasets ludb
    python experiments/59_complementarity_analysis.py run --bootstrap 500
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import polars as pl

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from ecg_ml.feature_bench.metrics import match_pairs  # noqa: E402

EVAL_ROOT = PROJECT_ROOT / "results/tables/per_unit_evaluation"
OUT = PROJECT_ROOT / "results/tables/complementarity_analysis"

ANNOTATED = ("ludb", "mitdb", "incart", "isp")
STREAMS = (
    ("wfdb_xqrs", "rpeak", "xqrs_r", "XQRS/R"),
    ("neurokit2", "rpeak", "neurokit2_r", "NeuroKit2/R"),
    ("openecg", "rpeak", "openecg_r", "OpenECG/R"),
    ("openecg", "qrs_estimate", "openecg_q", "OpenECG/Q"),
    ("yolo1d", "qrs_estimate", "yolo1d_q", "YOLO/Q"),
    ("semiseg", "qrs_estimate", "semiseg_q", "SemiSeg/Q"),
)
LABEL = {(model, stream): label for model, stream, _, label in STREAMS}
SHORT = {label: label for _, _, _, label in STREAMS}

MATCH_MS = 100.0          # reference-event matching (inherited from 58)
FP_MATCH_MS = 100.0       # false-positive to false-positive matching
UNION_MS = 100.0          # single-link clustering for the analysis-only union
DEFAULT_REPLICATES = 2000
DEFAULT_SEED = 20261214


def dataset_dir(dataset: str) -> Path:
    if dataset in {"isp", "mimic_eval"}:
        return EVAL_ROOT / "local_only" / dataset
    return EVAL_ROOT / dataset


def read_parts(directory: Path, name: str) -> pl.DataFrame:
    paths = sorted(directory.glob(f"{name}_*.parquet"))
    if not paths:
        raise FileNotFoundError(f"no {name} parts under {directory}")
    return pl.concat([pl.read_parquet(path) for path in paths], how="diagonal_relaxed")


def load_dataset(dataset: str):
    directory = dataset_dir(dataset)
    units = read_parts(directory, "unit_metrics")
    refs = read_parts(directory, "reference_events")
    preds = read_parts(directory, "predicted_events")
    return units, refs, preds


def cluster_times(times, tolerance: float = UNION_MS) -> list[float]:
    """Single-link clustering at ``tolerance`` ms; return cluster medians."""
    values = sorted(float(t) for t in times if np.isfinite(t))
    if not values:
        return []
    clusters = [[values[0]]]
    for value in values[1:]:
        if value - clusters[-1][-1] <= tolerance:
            clusters[-1].append(value)
        else:
            clusters.append([value])
    return [float(np.median(cluster)) for cluster in clusters]


def detection_metrics(tp: int, fp: int, fn: int) -> dict:
    sensitivity = tp / (tp + fn) if tp + fn else None
    ppv = tp / (tp + fp) if tp + fp else None
    f1 = 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else None
    return {"sensitivity": sensitivity, "ppv": ppv, "f1": f1}


def ratio(numerator: float, denominator: float):
    return float(numerator) / float(denominator) if denominator else None


def prepare(dataset: str):
    """Build in-memory lookups keyed by (record, lead, stream label)."""
    units, refs, preds = load_dataset(dataset)

    unit_meta = {}
    for row in units.select(
        ["unit_id", "evaluation_record_id", "native_record", "lead_standard",
         "model", "stream"]
    ).iter_rows(named=True):
        unit_meta[row["unit_id"]] = (
            row["evaluation_record_id"],
            row["native_record"],
            row["lead_standard"],
            LABEL[(row["model"], row["stream"])],
        )

    # Reference events: identical ids across the six streams of a lead.
    ref_times = defaultdict(list)
    ref_ids = defaultdict(list)
    refs_seen = set()
    refs_rows = refs.select(
        ["unit_id", "ref_event_id", "time_ms", "detected"]
    ).iter_rows(named=True)
    missed = defaultdict(set)
    for row in refs_rows:
        record, native, lead, label = unit_meta[row["unit_id"]]
        if row["ref_event_id"] not in refs_seen:
            refs_seen.add(row["ref_event_id"])
            ref_times[(record, lead)].append(float(row["time_ms"]))
            ref_ids[(record, lead)].append(row["ref_event_id"])
        if not row["detected"]:
            missed[(record, lead, label)].add(row["ref_event_id"])
    for key in ref_times:
        ref_times[key].sort()
    for key in ref_ids:
        ref_ids[key].sort()

    # In-window predictions and false positives.
    pred_times = defaultdict(list)
    fp_times = defaultdict(list)
    for row in preds.filter(
        pl.col("classification").is_in(["TP", "FP"])
    ).select(["unit_id", "time_ms", "classification"]).iter_rows(named=True):
        record, native, lead, label = unit_meta[row["unit_id"]]
        key = (record, lead, label)
        pred_times[key].append(float(row["time_ms"]))
        if row["classification"] == "FP":
            fp_times[key].append(float(row["time_ms"]))
    for key in pred_times:
        pred_times[key].sort()
    for key in fp_times:
        fp_times[key].sort()

    return {
        "dataset": dataset,
        "units": units,
        "ref_times": ref_times,
        "ref_ids": ref_ids,
        "unit_present": {
            (record, lead, label)
            for (record, native, lead, label) in unit_meta.values()
        },
        "missed": missed,
        "pred_times": pred_times,
        "fp_times": fp_times,
    }


def record_level_performance(dataset: str, units: pl.DataFrame) -> pl.DataFrame:
    frame = units.group_by(
        ["dataset", "evaluation_record_id", "native_record", "lead_standard",
         "model", "stream"]
    ).agg([
        pl.col("n_ref").sum().alias("n_ref"),
        pl.col("n_pred").sum().alias("n_pred"),
        pl.col("tp").sum().alias("tp"),
        pl.col("fp").sum().alias("fp"),
        pl.col("fn").sum().alias("fn"),
    ]).with_columns([
        (pl.col("tp") / (pl.col("tp") + pl.col("fn"))).alias("sensitivity"),
        (pl.col("tp") / (pl.col("tp") + pl.col("fp"))).alias("ppv"),
        (2 * pl.col("tp") / (2 * pl.col("tp") + pl.col("fp") + pl.col("fn"))).alias("f1"),
    ])
    label_expr = (
        pl.when((pl.col("model") == "openecg") & (pl.col("stream") == "qrs_estimate"))
        .then(pl.lit("OpenECG/Q"))
        .when(pl.col("model") == "openecg").then(pl.lit("OpenECG/R"))
        .when(pl.col("model") == "wfdb_xqrs").then(pl.lit("XQRS/R"))
        .when(pl.col("model") == "neurokit2").then(pl.lit("NeuroKit2/R"))
        .when(pl.col("model") == "yolo1d").then(pl.lit("YOLO/Q"))
        .when(pl.col("model") == "semiseg").then(pl.lit("SemiSeg/Q"))
        .otherwise(pl.lit(""))
    )
    return frame.with_columns(label_expr.alias("stream_label")).select([
        "dataset", "evaluation_record_id", "native_record", "lead_standard",
        "stream_label", "n_ref", "n_pred", "tp", "fp", "fn",
        "sensitivity", "ppv", "f1",
    ]).sort(["evaluation_record_id", "lead_standard", "stream_label"])


def missed_overlap(dataset: str, prep: dict) -> tuple[pl.DataFrame, pl.DataFrame]:
    missed = prep["missed"]
    ref_times = prep["ref_times"]
    labels = [label for _, _, _, label in STREAMS]
    rows = []
    groups = sorted({(record, lead) for record, lead in ref_times})
    for record, lead in groups:
        refs_n = len(ref_times[(record, lead)])
        sets = {label: missed.get((record, lead, label), set()) for label in labels}
        for i, a in enumerate(labels):
            for b in labels[i + 1:]:
                ma, mb = sets[a], sets[b]
                shared = len(ma & mb)
                union = len(ma | mb)
                unique_a = len(ma - mb)
                unique_b = len(mb - ma)
                rows.append({
                    "dataset": dataset,
                    "evaluation_record_id": record,
                    "native_record": prep["native"].get((record, lead), record),
                    "lead_standard": lead,
                    "stream_a": a,
                    "stream_b": b,
                    "n_ref": refs_n,
                    "missed_a": len(ma),
                    "missed_b": len(mb),
                    "shared_missed": shared,
                    "unique_missed_a": unique_a,
                    "unique_missed_b": unique_b,
                    "both_detected": refs_n - union,
                    "recovered_a_by_b": ratio(unique_a, len(ma)),
                    "recovered_b_by_a": ratio(unique_b, len(mb)),
                    "missed_jaccard": ratio(shared, union),
                })
    record = pl.DataFrame(rows, infer_schema_length=None)
    by_lead = (record.group_by(
        ["dataset", "lead_standard", "stream_a", "stream_b"]).agg([
            pl.col("n_ref").sum(),
            pl.col("missed_a").sum(),
            pl.col("missed_b").sum(),
            pl.col("shared_missed").sum(),
            pl.col("unique_missed_a").sum(),
            pl.col("unique_missed_b").sum(),
            pl.col("both_detected").sum(),
        ]).with_columns([
            (pl.col("unique_missed_a") / pl.col("missed_a")).alias("recovered_a_by_b"),
            (pl.col("unique_missed_b") / pl.col("missed_b")).alias("recovered_b_by_a"),
            (pl.col("shared_missed")
             / (pl.col("missed_a") + pl.col("missed_b") - pl.col("shared_missed")))
            .alias("missed_jaccard"),
        ]))
    by_dataset = (record.group_by(["dataset", "stream_a", "stream_b"]).agg([
        pl.col("n_ref").sum(),
        pl.col("missed_a").sum(),
        pl.col("missed_b").sum(),
        pl.col("shared_missed").sum(),
        pl.col("unique_missed_a").sum(),
        pl.col("unique_missed_b").sum(),
        pl.col("both_detected").sum(),
    ]).with_columns([
        (pl.col("unique_missed_a") / pl.col("missed_a")).alias("recovered_a_by_b"),
        (pl.col("unique_missed_b") / pl.col("missed_b")).alias("recovered_b_by_a"),
        (pl.col("shared_missed")
         / (pl.col("missed_a") + pl.col("missed_b") - pl.col("shared_missed")))
        .alias("missed_jaccard"),
    ]))
    return record, pl.concat([by_lead, by_dataset.with_columns(
        pl.lit("__all__").alias("lead_standard"))], how="diagonal_relaxed")


def fp_overlap(dataset: str, prep: dict) -> tuple[pl.DataFrame, pl.DataFrame]:
    fp_times = prep["fp_times"]
    labels = [label for _, _, _, label in STREAMS]
    keys = sorted({(record, lead) for record, lead in prep["ref_times"]})
    rows = []
    for record, lead in keys:
        sets = {label: fp_times.get((record, lead, label), []) for label in labels}
        for i, a in enumerate(labels):
            for b in labels[i + 1:]:
                ta, tb = sets[a], sets[b]
                if ta and tb:
                    shared = len(match_pairs(tb, ta, FP_MATCH_MS))
                else:
                    shared = 0
                rows.append({
                    "dataset": dataset,
                    "evaluation_record_id": record,
                    "native_record": prep["native"].get((record, lead), record),
                    "lead_standard": lead,
                    "stream_a": a,
                    "stream_b": b,
                    "fp_a": len(ta),
                    "fp_b": len(tb),
                    "shared_fp": shared,
                    "unique_fp_a": len(ta) - shared,
                    "unique_fp_b": len(tb) - shared,
                    "fp_union": len(ta) + len(tb) - shared,
                    "shared_frac_a": ratio(shared, len(ta)),
                    "shared_frac_b": ratio(shared, len(tb)),
                    "fp_jaccard": ratio(shared, len(ta) + len(tb) - shared),
                })
    record = pl.DataFrame(rows, infer_schema_length=None)
    agg = [
        pl.col("fp_a").sum(),
        pl.col("fp_b").sum(),
        pl.col("shared_fp").sum(),
        pl.col("unique_fp_a").sum(),
        pl.col("unique_fp_b").sum(),
        pl.col("fp_union").sum(),
    ]
    derived = [
        (pl.col("shared_fp") / pl.col("fp_a")).alias("shared_frac_a"),
        (pl.col("shared_fp") / pl.col("fp_b")).alias("shared_frac_b"),
        (pl.col("shared_fp") / pl.col("fp_union")).alias("fp_jaccard"),
    ]
    by_lead = record.group_by(
        ["dataset", "lead_standard", "stream_a", "stream_b"]
    ).agg(agg).with_columns(derived)
    by_dataset = record.group_by(
        ["dataset", "stream_a", "stream_b"]
    ).agg(agg).with_columns(derived)
    return record, pl.concat([by_lead, by_dataset.with_columns(
        pl.lit("__all__").alias("lead_standard"))], how="diagonal_relaxed")


def add_native(record: str, native_lookup: dict) -> str:
    return native_lookup.get(record, record)


def leave_one_out(dataset: str, prep: dict) -> tuple[pl.DataFrame, pl.DataFrame]:
    """Union ablations per record/lead.

    Returns (per-record/lead rows, per-dataset summary).
    """
    labels = [label for _, _, _, label in STREAMS]
    ref_times = prep["ref_times"]
    pred_times = prep["pred_times"]
    native_lookup = prep["native"]
    rows = []
    for (record, lead), refs in sorted(ref_times.items()):
        available = [label for label in labels
                     if (record, lead, label) in prep["unit_present"]]
        if not available:
            continue
        combos = [("none", available)]
        if len(available) > 1:
            combos += [(label, [x for x in available if x != label]) for label in available]
        for omitted, selected in combos:
            times = cluster_times(
                [t for label in selected for t in pred_times.get((record, lead, label), [])]
            )
            pairs = match_pairs(times, refs, MATCH_MS)
            tp = len(pairs)
            fp = len(times) - tp
            fn = len(refs) - tp
            rows.append({
                "dataset": dataset,
                "evaluation_record_id": record,
                "native_record": native_lookup.get((record, lead), record),
                "lead_standard": lead,
                "omitted_stream": omitted,
                "n_streams": len(selected),
                "n_ref": len(refs),
                "n_pred": len(times),
                "tp": tp,
                "fp": fp,
                "fn": fn,
            })
    record = pl.DataFrame(rows, infer_schema_length=None)
    summary = record.group_by(["dataset", "omitted_stream"]).agg([
        pl.col("n_ref").sum(), pl.col("n_pred").sum(),
        pl.col("tp").sum(), pl.col("fp").sum(), pl.col("fn").sum(),
    ]).with_columns([
        (pl.col("tp") / (pl.col("tp") + pl.col("fn"))).alias("sensitivity"),
        (pl.col("tp") / (pl.col("tp") + pl.col("fp"))).alias("ppv"),
        (2 * pl.col("tp") / (2 * pl.col("tp") + pl.col("fp") + pl.col("fn"))).alias("f1"),
    ])
    return record, summary


def stream_unique_contribution(dataset: str, prep: dict) -> pl.DataFrame:
    """Reference events and false positives attributable to one stream only."""
    labels = [label for _, _, _, label in STREAMS]
    rows = []
    for (record, lead), refs in sorted(prep["ref_times"].items()):
        ref_ids = prep["ref_ids"][(record, lead)]
        detected = {}
        for label in labels:
            missed = prep["missed"].get((record, lead, label), set())
            detected[label] = set(ref_ids) - missed
        fp_times = {label: prep["fp_times"].get((record, lead, label), []) for label in labels}
        for label in labels:
            others = [x for x in labels if x != label]
            union_detected = set().union(*(detected[x] for x in others)) if others else set()
            union_missed = set().union(*(prep["missed"].get((record, lead, x), set())
                                         for x in others)) if others else set()
            unique_detections = len(detected[label] - union_detected)
            unique_misses = len(prep["missed"].get((record, lead, label), set()) - union_missed)
            other_fp = sorted(t for x in others for t in fp_times[x])
            if other_fp:
                unique_fp = sum(
                    1 for t in fp_times[label]
                    if not any(abs(t - u) <= FP_MATCH_MS for u in other_fp)
                )
            else:
                unique_fp = len(fp_times[label])
            rows.append({
                "dataset": dataset,
                "evaluation_record_id": record,
                "native_record": prep["native"].get((record, lead), record),
                "lead_standard": lead,
                "stream": label,
                "n_ref": len(refs),
                "detected": len(detected[label]),
                "missed": len(prep["missed"].get((record, lead, label), set())),
                "unique_detections": unique_detections,
                "unique_misses": unique_misses,
                "fp": len(fp_times[label]),
                "unique_fp": unique_fp,
            })
    record = pl.DataFrame(rows, infer_schema_length=None)
    return record.group_by(["dataset", "stream"]).agg([
        pl.col("n_ref").sum(), pl.col("detected").sum(), pl.col("missed").sum(),
        pl.col("unique_detections").sum(), pl.col("unique_misses").sum(),
        pl.col("fp").sum(), pl.col("unique_fp").sum(),
    ]).with_columns([
        (pl.col("unique_detections") / pl.col("detected")).alias("unique_detection_frac"),
        (pl.col("unique_fp") / pl.col("fp")).alias("unique_fp_frac"),
    ]).sort("dataset")


# ------------------------------------------------------------------ bootstrap

def metric_f1(tp, fp, fn):
    denominator = 2 * tp + fp + fn
    return np.divide(2 * tp, denominator, out=np.full_like(tp, np.nan, dtype=float),
                     where=denominator != 0)


def metric_sensitivity(tp, fp, fn):
    denominator = tp + fn
    return np.divide(tp, denominator, out=np.full_like(tp, np.nan, dtype=float),
                     where=denominator != 0)


def metric_ppv(tp, fp, fn):
    denominator = tp + fp
    return np.divide(tp, denominator, out=np.full_like(tp, np.nan, dtype=float),
                     where=denominator != 0)


def records_matrix(dataset: str, records: list[str], rows: list[dict],
                   key_fields: tuple[str, ...], value_fields: tuple[str, ...]):
    index = {record: i for i, record in enumerate(records)}
    matrix = np.zeros((len(records), len(value_fields)), dtype=float)
    groups = defaultdict(lambda: np.zeros(len(value_fields), dtype=float))
    for row in rows:
        key = tuple(row[field] for field in key_fields)
        if len(key) == 1:
            key = key[0]
        groups[key] += np.asarray([float(row[field]) for field in value_fields])
    for key, values in groups.items():
        matrix[index[key]] = values
    return matrix


def bootstrap_dataset(dataset: str, prep: dict, union_record: pl.DataFrame,
                      missed_record: pl.DataFrame, fp_record: pl.DataFrame,
                      replicates: int, seed: int) -> pl.DataFrame:
    units = prep["units"]
    records = sorted(units["native_record"].unique().to_list())
    n_records = len(records)
    rng = np.random.default_rng(seed + sum(ord(c) for c in dataset))

    # record x lead -> native record for union rows
    union_rows = union_record.to_dicts()
    for row in union_rows:
        row["native_record"] = prep["native"].get(
            (row["evaluation_record_id"], row["lead_standard"]), row["native_record"])

    groups: list[dict] = []

    def add(analysis: str, component: str, matrix: np.ndarray, metrics: dict):
        groups.append({"analysis": analysis, "component": component,
                       "matrix": matrix, "metrics": metrics})

    # Standalone streams: sum over leads per native record.
    unit_rows = units.group_by(["native_record", "model", "stream"]).agg([
        pl.col("tp").sum(), pl.col("fp").sum(), pl.col("fn").sum()]).to_dicts()
    for label in SHORT:
        rows = [r for r in unit_rows if LABEL.get((r["model"], r["stream"])) == label]
        matrix = records_matrix(dataset, records, rows, ("native_record",),
                                ("tp", "fp", "fn"))
        add("stream", label, matrix, {
            "sensitivity": (lambda s: metric_sensitivity(s[:, 0], s[:, 1], s[:, 2]), None),
            "ppv": (lambda s: metric_ppv(s[:, 0], s[:, 1], s[:, 2]), None),
            "f1": (lambda s: metric_f1(s[:, 0], s[:, 1], s[:, 2]), None),
        })

    # Union full and leave-one-stream.
    full_matrix = None
    for omitted in ["none"] + [label for _, _, _, label in STREAMS]:
        rows = [r for r in union_rows if r["omitted_stream"] == omitted]
        matrix = records_matrix(dataset, records, rows, ("native_record",),
                                ("tp", "fp", "fn"))
        if omitted == "none":
            full_matrix = matrix
        if omitted == "none":
            metrics = {
                "sensitivity": (lambda s: metric_sensitivity(s[:, 0], s[:, 1], s[:, 2]), None),
                "ppv": (lambda s: metric_ppv(s[:, 0], s[:, 1], s[:, 2]), None),
                "f1": (lambda s: metric_f1(s[:, 0], s[:, 1], s[:, 2]), None),
            }
        else:
            matrix = np.hstack([full_matrix, matrix])
            metrics = {
                "sensitivity": (lambda s: metric_sensitivity(s[:, 3], s[:, 4], s[:, 5]), None),
                "ppv": (lambda s: metric_ppv(s[:, 3], s[:, 4], s[:, 5]), None),
                "f1": (lambda s: metric_f1(s[:, 3], s[:, 4], s[:, 5]), None),
                "delta_f1": (lambda s: metric_f1(s[:, 0], s[:, 1], s[:, 2])
                             - metric_f1(s[:, 3], s[:, 4], s[:, 5]), None),
                "delta_sensitivity": (lambda s: metric_sensitivity(s[:, 0], s[:, 1], s[:, 2])
                                      - metric_sensitivity(s[:, 3], s[:, 4], s[:, 5]), None),
                "delta_ppv": (lambda s: metric_ppv(s[:, 0], s[:, 1], s[:, 2])
                              - metric_ppv(s[:, 3], s[:, 4], s[:, 5]), None),
            }
        add("leave_stream" if omitted != "none" else "union", omitted, matrix, metrics)

    # Union leave-one-lead-out: total minus the removed lead.
    lead_rows = [r for r in union_rows if r["omitted_stream"] == "none"]
    index = {record: i for i, record in enumerate(records)}
    lead_sums = defaultdict(lambda: np.zeros(3, dtype=float))
    total = np.zeros((n_records, 3), dtype=float)
    for row in lead_rows:
        values = np.asarray([row["tp"], row["fp"], row["fn"]], dtype=float)
        total[index[row["native_record"]]] += values
        lead_sums[(row["lead_standard"], row["native_record"])] += values
    leads = sorted({row["lead_standard"] for row in lead_rows})
    for lead in leads:
        removed = np.zeros((n_records, 3), dtype=float)
        for i, record in enumerate(records):
            removed[i] = lead_sums.get((lead, record), np.zeros(3))
        matrix = np.hstack([total, total - removed])
        add("leave_lead", lead, matrix, {
            "f1": (lambda s: metric_f1(s[:, 3], s[:, 4], s[:, 5]), None),
            "delta_f1": (lambda s: metric_f1(s[:, 0], s[:, 1], s[:, 2])
                         - metric_f1(s[:, 3], s[:, 4], s[:, 5]), None),
            "delta_sensitivity": (lambda s: metric_sensitivity(s[:, 0], s[:, 1], s[:, 2])
                                  - metric_sensitivity(s[:, 3], s[:, 4], s[:, 5]), None),
        })

    # Pairwise missed overlap.
    missed_rows = missed_record.to_dicts()
    for pair in sorted({(r["stream_a"], r["stream_b"]) for r in missed_rows}):
        rows = [r for r in missed_rows if (r["stream_a"], r["stream_b"]) == pair]
        matrix = records_matrix(dataset, records, rows, ("native_record",),
                                ("shared_missed", "missed_a", "missed_b"))
        add("pair_missed", f"{pair[0]} | {pair[1]}", matrix, {
            "recovered_a_by_b": (lambda s: np.divide(
                s[:, 1] - s[:, 0], s[:, 1],
                out=np.full_like(s[:, 1], np.nan, dtype=float), where=s[:, 1] != 0), None),
            "recovered_b_by_a": (lambda s: np.divide(
                s[:, 2] - s[:, 0], s[:, 2],
                out=np.full_like(s[:, 2], np.nan, dtype=float), where=s[:, 2] != 0), None),
            "missed_jaccard": (lambda s: np.divide(
                s[:, 0], s[:, 1] + s[:, 2] - s[:, 0],
                out=np.full_like(s[:, 0], np.nan, dtype=float),
                where=(s[:, 1] + s[:, 2] - s[:, 0]) != 0), None),
        })

    # Pairwise false-positive overlap.
    fp_rows = fp_record.to_dicts()
    for pair in sorted({(r["stream_a"], r["stream_b"]) for r in fp_rows}):
        rows = [r for r in fp_rows if (r["stream_a"], r["stream_b"]) == pair]
        matrix = records_matrix(dataset, records, rows, ("native_record",),
                                ("shared_fp", "fp_a", "fp_b"))
        add("pair_fp", f"{pair[0]} | {pair[1]}", matrix, {
            "shared_frac_a": (lambda s: np.divide(
                s[:, 0], s[:, 1],
                out=np.full_like(s[:, 1], np.nan, dtype=float), where=s[:, 1] != 0), None),
            "shared_frac_b": (lambda s: np.divide(
                s[:, 0], s[:, 2],
                out=np.full_like(s[:, 2], np.nan, dtype=float), where=s[:, 2] != 0), None),
            "fp_jaccard": (lambda s: np.divide(
                s[:, 0], s[:, 1] + s[:, 2] - s[:, 0],
                out=np.full_like(s[:, 0], np.nan, dtype=float),
                where=(s[:, 1] + s[:, 2] - s[:, 0]) != 0), None),
        })

    indices = rng.integers(0, n_records, size=(replicates, n_records))
    output = []
    for group in groups:
        matrix = group["matrix"]
        sums = matrix[indices].sum(axis=1)
        for metric, (function, _) in group["metrics"].items():
            values = function(sums)
            estimate = float(function(matrix.sum(axis=0, keepdims=True))[0])
            finite = values[np.isfinite(values)]
            if finite.size == 0:
                low = high = None
            else:
                low, high = np.percentile(finite, [2.5, 97.5])
                low, high = float(low), float(high)
            output.append({
                "dataset": dataset,
                "analysis": group["analysis"],
                "component": group["component"],
                "metric": metric,
                "estimate": estimate,
                "ci_low": low,
                "ci_high": high,
                "n_records": n_records,
                "replicates": replicates,
                "seed": int(seed),
            })
    return pl.DataFrame(output)


# ------------------------------------------------------------------ reporting

def write_csv(frame: pl.DataFrame, path: Path) -> None:
    if frame.height:
        frame.write_csv(path)


def run(datasets: list[str], replicates: int, seed: int) -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    all_records, all_streams, all_lead_stream = [], [], []
    all_missed_record, all_missed_agg = [], []
    all_fp_record, all_fp_agg = [], []
    all_union_record, all_union_summary = [], []
    all_lead_out, all_lead_out_stream = [], []
    all_unique, all_bootstrap = [], []

    for dataset in datasets:
        print(f"=== {dataset} ===", flush=True)
        prep = prepare(dataset)
        prep["native"] = {}
        for row in prep["units"].select(
            ["evaluation_record_id", "lead_standard", "native_record"]
        ).unique().iter_rows(named=True):
            prep["native"][(row["evaluation_record_id"], row["lead_standard"])] = \
                row["native_record"]

        record_perf = record_level_performance(dataset, prep["units"])
        record_perf.write_parquet(OUT / f"record_level_performance_{dataset}.parquet")
        all_records.append(record_perf)

        streams = prep["units"].group_by(["dataset", "model", "stream"]).agg([
            pl.col("n_ref").sum(), pl.col("n_pred").sum(),
            pl.col("tp").sum(), pl.col("fp").sum(), pl.col("fn").sum(),
        ]).with_columns([
            (pl.col("tp") / (pl.col("tp") + pl.col("fn"))).alias("sensitivity"),
            (pl.col("tp") / (pl.col("tp") + pl.col("fp"))).alias("ppv"),
            (2 * pl.col("tp") / (2 * pl.col("tp") + pl.col("fp") + pl.col("fn"))).alias("f1"),
        ]).with_columns(
            pl.when(pl.col("model") == "openecg")
            .then(pl.when(pl.col("stream") == "qrs_estimate")
                  .then(pl.lit("OpenECG/Q")).otherwise(pl.lit("OpenECG/R")))
            .when(pl.col("model") == "wfdb_xqrs").then(pl.lit("XQRS/R"))
            .when(pl.col("model") == "neurokit2").then(pl.lit("NeuroKit2/R"))
            .when(pl.col("model") == "yolo1d").then(pl.lit("YOLO/Q"))
            .when(pl.col("model") == "semiseg").then(pl.lit("SemiSeg/Q"))
            .otherwise(pl.lit("")).alias("stream_label")
        ).select(["dataset", "stream_label", "n_ref", "n_pred", "tp", "fp", "fn",
                  "sensitivity", "ppv", "f1"])
        all_streams.append(streams)

        lead_stream = record_perf.group_by(
            ["dataset", "lead_standard", "stream_label"]).agg([
                pl.col("n_ref").sum(), pl.col("n_pred").sum(),
                pl.col("tp").sum(), pl.col("fp").sum(), pl.col("fn").sum(),
            ]).with_columns([
                (pl.col("tp") / (pl.col("tp") + pl.col("fn"))).alias("sensitivity"),
                (pl.col("tp") / (pl.col("tp") + pl.col("fp"))).alias("ppv"),
                (2 * pl.col("tp") / (2 * pl.col("tp") + pl.col("fp") + pl.col("fn"))).alias("f1"),
            ])
        all_lead_stream.append(lead_stream)

        missed_record, missed_agg = missed_overlap(dataset, prep)
        missed_record.write_parquet(OUT / f"missed_overlap_by_record_{dataset}.parquet")
        all_missed_record.append(missed_record)
        all_missed_agg.append(missed_agg)

        fp_record, fp_agg = fp_overlap(dataset, prep)
        fp_record.write_parquet(OUT / f"fp_overlap_by_record_{dataset}.parquet")
        all_fp_record.append(fp_record)
        all_fp_agg.append(fp_agg)

        union_record, union_summary = leave_one_out(dataset, prep)
        union_record.write_parquet(OUT / f"leave_one_out_by_record_{dataset}.parquet")
        all_union_record.append(union_record)
        all_union_summary.append(union_summary)

        # Leave-one-lead-out for the union and for each stream.
        union_none = union_record.filter(pl.col("omitted_stream") == "none")
        totals = union_none.group_by("lead_standard").agg([
            pl.col("n_ref").sum(), pl.col("n_pred").sum(),
            pl.col("tp").sum(), pl.col("fp").sum(), pl.col("fn").sum()])
        overall = union_none.select([
            pl.col("n_ref").sum(), pl.col("n_pred").sum(),
            pl.col("tp").sum(), pl.col("fp").sum(), pl.col("fn").sum()]).row(0, named=True)
        lead_rows = []
        for row in totals.iter_rows(named=True):
            tp = overall["tp"] - row["tp"]
            fp = overall["fp"] - row["fp"]
            fn = overall["fn"] - row["fn"]
            lead_rows.append({
                "dataset": dataset, "omitted_lead": row["lead_standard"],
                "n_ref": overall["n_ref"] - row["n_ref"],
                "n_pred": overall["n_pred"] - row["n_pred"],
                "tp": tp, "fp": fp, "fn": fn,
                **detection_metrics(tp, fp, fn),
            })
        all_lead_out.append(pl.DataFrame(lead_rows, infer_schema_length=None))

        stream_lead = record_perf.group_by(["dataset", "stream_label", "lead_standard"]).agg([
            pl.col("n_ref").sum(), pl.col("n_pred").sum(),
            pl.col("tp").sum(), pl.col("fp").sum(), pl.col("fn").sum()])
        stream_totals = stream_lead.group_by(["dataset", "stream_label"]).agg([
            pl.col("n_ref").sum(), pl.col("n_pred").sum(),
            pl.col("tp").sum(), pl.col("fp").sum(), pl.col("fn").sum()])
        srows = []
        for total in stream_totals.iter_rows(named=True):
            for part in stream_lead.filter(pl.col("stream_label") == total["stream_label"]).iter_rows(named=True):
                tp = total["tp"] - part["tp"]
                fp = total["fp"] - part["fp"]
                fn = total["fn"] - part["fn"]
                srows.append({
                    "dataset": dataset,
                    "stream": total["stream_label"],
                    "omitted_lead": part["lead_standard"],
                    "n_ref": total["n_ref"] - part["n_ref"],
                    "n_pred": total["n_pred"] - part["n_pred"],
                    "tp": tp, "fp": fp, "fn": fn,
                    **detection_metrics(tp, fp, fn),
                })
        all_lead_out_stream.append(pl.DataFrame(srows, infer_schema_length=None))

        all_unique.append(stream_unique_contribution(dataset, prep))

        print("  bootstrap", flush=True)
        all_bootstrap.append(bootstrap_dataset(
            dataset, prep, union_record, missed_record, fp_record, replicates, seed))

    # Write aggregates.
    pl.concat(all_records, how="diagonal_relaxed").write_parquet(
        OUT / "record_level_performance.parquet")
    pl.concat(all_streams, how="diagonal_relaxed").sort(
        ["dataset", "stream_label"]).write_csv(OUT / "stream_performance.csv")
    pl.concat(all_lead_stream, how="diagonal_relaxed").sort(
        ["dataset", "lead_standard", "stream_label"]).write_csv(
        OUT / "lead_stream_performance.csv")
    pl.concat(all_missed_record, how="diagonal_relaxed").write_parquet(
        OUT / "missed_overlap_by_record.parquet")
    pl.concat(all_missed_agg, how="diagonal_relaxed").sort(
        ["dataset", "lead_standard", "stream_a", "stream_b"]).write_csv(
        OUT / "missed_overlap.csv")
    pl.concat(all_fp_record, how="diagonal_relaxed").write_parquet(
        OUT / "fp_overlap_by_record.parquet")
    pl.concat(all_fp_agg, how="diagonal_relaxed").sort(
        ["dataset", "lead_standard", "stream_a", "stream_b"]).write_csv(
        OUT / "fp_overlap.csv")
    pl.concat(all_union_record, how="diagonal_relaxed").write_parquet(
        OUT / "leave_one_out_by_record.parquet")
    pl.concat(all_union_summary, how="diagonal_relaxed").sort(
        ["dataset", "omitted_stream"]).write_csv(OUT / "leave_one_stream_out.csv")
    pl.concat(all_lead_out, how="diagonal_relaxed").sort(
        ["dataset", "omitted_lead"]).write_csv(OUT / "leave_one_lead_out.csv")
    pl.concat(all_lead_out_stream, how="diagonal_relaxed").sort(
        ["dataset", "stream", "omitted_lead"]).write_csv(
        OUT / "leave_one_lead_out_by_stream.csv")
    pl.concat(all_unique, how="diagonal_relaxed").sort(
        ["dataset", "stream"]).write_csv(OUT / "stream_unique_contribution.csv")
    pl.concat(all_bootstrap, how="diagonal_relaxed").write_csv(OUT / "bootstrap_ci.csv")

    try:
        commit = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=PROJECT_ROOT, text=True).strip()
    except Exception:
        commit = ""
    config = {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "code": "experiments/59_complementarity_analysis.py",
        "git_commit": commit,
        "inputs": {dataset: str(dataset_dir(dataset)) for dataset in datasets},
        "datasets": datasets,
        "excluded_datasets": {
            "mimic_eval": "no human beat annotations",
            "ptbxl": "no human beat annotations",
        },
        "streams": [{"model": m, "stream": s, "label": l}
                    for m, s, _, l in STREAMS],
        "matching": {
            "reference_event_matching": "inherited from 58; optimal one-to-one",
            "reference_tolerance_ms": MATCH_MS,
            "matcher_version": "optimal_assignment_v1",
            "false_positive_matching": "optimal one-to-one on FP times only",
            "false_positive_tolerance_ms": FP_MATCH_MS,
            "union_rule": "analysis-only: concatenate selected streams, "
                          "single-link cluster at tolerance, use cluster median, "
                          "match to reference with the shared matcher",
            "union_cluster_tolerance_ms": UNION_MS,
            "weights": None,
        },
        "bootstrap": {
            "resampling_unit": "native_record",
            "preserves": "all windows, leads and streams of a sampled record",
            "replicates": replicates,
            "seed": seed,
            "ci": "percentile 2.5-97.5",
        },
        "notes": [
            "No inference was rerun and no model or consensus policy was changed.",
            "MIMIC and PTB-XL are excluded from detection complementarity.",
            "MIT-BIH and INCART windows belong to the same native record and are "
            "resampled together.",
            "The union rule is an analysis ablation, not a proposed detector.",
        ],
    }
    (OUT / "configuration.json").write_text(json.dumps(config, indent=2) + "\n")
    print(f"wrote {OUT}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    run_p = sub.add_parser("run")
    run_p.add_argument("--datasets", default="ludb,mitdb,incart,isp")
    run_p.add_argument("--bootstrap", type=int, default=DEFAULT_REPLICATES)
    run_p.add_argument("--seed", type=int, default=DEFAULT_SEED)
    args = parser.parse_args()
    datasets = [item.strip() for item in args.datasets.split(",") if item.strip()]
    unknown = [item for item in datasets if item not in ANNOTATED]
    if unknown:
        parser.error(f"unsupported datasets: {unknown}")
    return run(datasets, args.bootstrap, args.seed)


if __name__ == "__main__":
    raise SystemExit(main())
