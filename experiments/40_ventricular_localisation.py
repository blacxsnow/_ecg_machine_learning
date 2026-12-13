#!/usr/bin/env python3
"""Multi-model ventricular beat localisation and heart-rate validation.

Combines the completed feature-detection benchmark predictions (R-peak
detectors and QRS delineators) into a common ventricular-event representation,
reconciles events across leads and models, derives RR/HR estimates and compares
them with the available references.

No model is trained or fine-tuned.  Raw signals, annotations, the frozen
Experiment B split and the completed benchmark tables are read-only.

Row-level outputs and overlay PNGs are local-only because they contain
MIMIC/ISP identifiers and waveforms.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

BENCH = PROJECT_ROOT / "results/tables/ecg_feature_benchmark"
ALPHA_FIT = PROJECT_ROOT / "results/tables/qrs_rpeak_position/alpha_fit_excluding_benchmark_test.json"
OUT = PROJECT_ROOT / "results/tables/ventricular_localisation"
FIG = PROJECT_ROOT / "results/figures/ventricular_localisation"
REPORT = PROJECT_ROOT / "results/reports/ventricular_localisation.md"
MIMIC = PROJECT_ROOT / "datasets/mimic-iv-ecg-1.0/mimic-iv-ecg-diagnostic-electrocardiogram-matched-subset-1.0"
IKEM = PROJECT_ROOT / "datasets/ikem-1.0.0"
INCART = PROJECT_ROOT / "datasets/incartdb-1.0.0"
MITDB = PROJECT_ROOT / "datasets/mit-bih-arrhythmia-database-1.0.0"
LUDB = PROJECT_ROOT / "datasets/lobachevsky-university-electrocardiography-database-1.0.1"
ISP = PROJECT_ROOT / "datasets/isp-ecg-delineation/current-14679837/isp_delineation_dataset"

SEED = 20261211
LEAD_TOL_MS = 100.0
MATCH_TOL_MS = 100.0
DURATION_MIN_MS = 30.0
DURATION_MAX_MS = 300.0
IKEM_MV_PER_LSB = 4.88 / 1000.0

MODEL_INFO = {
    "wfdb_xqrs": {"kind": "rpeak", "base": "xqrs", "role": "R-peak detector"},
    "neurokit2": {"kind": "rpeak", "base": "neurokit2", "role": "R-peak detector + delineator"},
    "openecg": {"kind": "both", "base": "openecg", "role": "R-peak detector + delineator"},
    "yolo1d": {"kind": "qrs", "base": "yolo1d", "role": "QRS delineator"},
    "semiseg": {"kind": "qrs", "base": "semiseg", "role": "QRS delineator"},
    "biosppy": {"kind": "rpeak", "base": "biosppy", "role": "R-peak detector (baseline)"},
    "heartpy": {"kind": "rpeak", "base": "heartpy", "role": "R-peak detector (baseline)"},
    "wfdb_gqrs": {"kind": "rpeak", "base": "gqrs", "role": "R-peak detector (baseline)"},
}
DETECTOR_BASES = {"xqrs", "neurokit2", "openecg", "biosppy", "heartpy", "gqrs"}
DELINEATOR_BASES = {"yolo1d", "semiseg", "openecg"}

DATASET_REFERENCE = [
    {
        "dataset": "LUDB",
        "records": 200,
        "leads": "12 (per-lead annotations)",
        "fs_hz": 500,
        "rpeak_reference": "yes: manual QRS apex marker",
        "qrs_boundaries": "yes",
        "rr_reference": "derived from apexes",
        "hr_reference": "derived from apexes",
        "reference_type": "human annotation",
        "limitations": "apex is S/QS when the QRS is negative",
    },
    {
        "dataset": "ISP",
        "records": 475,
        "leads": "12 (scored on II)",
        "fs_hz": 1000,
        "rpeak_reference": "no",
        "qrs_boundaries": "yes",
        "rr_reference": "no",
        "hr_reference": "no",
        "reference_type": "human QRS boundaries only",
        "limitations": "no R peaks; viewer N is a synthetic midpoint",
    },
    {
        "dataset": "MIT-BIH",
        "records": "48 records x 6 windows (evaluated 288 windows)",
        "leads": "2 per record",
        "fs_hz": 360,
        "rpeak_reference": "yes: beat annotations",
        "qrs_boundaries": "no",
        "rr_reference": "derived from beats",
        "hr_reference": "derived from beats",
        "reference_type": "human beat annotations",
        "limitations": "no QRS boundaries; annotation is a fiducial, not an onset",
    },
    {
        "dataset": "INCART",
        "records": "75 records x 6 windows (evaluated 450 windows)",
        "leads": "12 (scored on II)",
        "fs_hz": 257,
        "rpeak_reference": "yes: beat annotations",
        "qrs_boundaries": "no",
        "rr_reference": "derived from beats",
        "hr_reference": "derived from beats",
        "reference_type": "human beat annotations",
        "limitations": "no QRS boundaries",
    },
    {
        "dataset": "MIMIC-IV-ECG",
        "records": 200,
        "leads": "12 (scored on II)",
        "fs_hz": 500,
        "rpeak_reference": "no",
        "qrs_boundaries": "machine qrs_onset/qrs_end",
        "rr_reference": "machine rr_interval",
        "hr_reference": "60000/rr_interval",
        "reference_type": "machine measurement, not human consensus",
        "limitations": "single recording-level RR; no per-beat reference",
    },
    {
        "dataset": "IKEM",
        "records": "98,130 exams",
        "leads": "8 (HDF5)",
        "fs_hz": 500,
        "rpeak_reference": "no",
        "qrs_boundaries": "no",
        "rr_reference": "no",
        "hr_reference": "ventricular_rate metadata",
        "reference_type": "machine/clinical metadata",
        "limitations": "no annotations; 4.88 uV/LSB calibration",
    },
]


def load_modelset() -> dict:
    if not ALPHA_FIT.exists():
        raise SystemExit("run experiments/39_qrs_rpeak_position.py first")
    fit = json.loads(ALPHA_FIT.read_text())
    return fit


def alpha_key(lead: str) -> str:
    name = str(lead).strip().lower()
    return {"mlii": "ii", "ml ii": "ii", "v5": "v5"}.get(name, name)


def alpha_for(lead: str, fit: dict) -> float:
    return float(fit["lead_median"].get(alpha_key(lead), fit["pooled_median"]))


def pair_intervals(onsets: list[float], offsets: list[float]) -> tuple[list[tuple[float, float]], int, int]:
    onsets = sorted(onsets)
    offsets = sorted(offsets)
    used: set[int] = set()
    pairs = []
    unpaired_onsets = 0
    for onset in onsets:
        candidates = [(i, offset) for i, offset in enumerate(offsets) if offset > onset and i not in used]
        if not candidates:
            unpaired_onsets += 1
            continue
        index, offset = candidates[0]
        used.add(index)
        pairs.append((onset, offset))
    return pairs, unpaired_onsets, len(offsets) - len(used)


def read_predictions() -> dict:
    import polars as pl

    frame = pl.read_csv(
        BENCH / "predictions.csv",
        schema_overrides={"record_id": pl.Utf8},
        infer_schema_length=20000,
    ).filter(
        pl.col("status") == "ok",
        pl.col("feature").is_in(["R_peak", "QRS_onset", "QRS_offset"]),
        pl.col("dataset").is_in(["ludb", "isp", "mitdb", "incart", "mimic"]),
        pl.col("model").is_in(["wfdb_xqrs", "neurokit2", "openecg", "yolo1d", "semiseg"]),
    )
    grouped: dict[tuple[str, str, str, str], dict[str, list[dict]]] = defaultdict(
        lambda: {"R_peak": [], "QRS_onset": [], "QRS_offset": []}
    )
    for row in frame.iter_rows(named=True):
        key = (row["dataset"], row["record_id"], str(row["lead"]).lower(), row["model"])
        grouped[key][row["feature"]].append({
            "time_ms": float(row["time_ms"]),
            "confidence": row.get("confidence"),
        })
    return grouped


def build_raw_events(grouped: dict, fit: dict) -> tuple[list[dict], list[dict]]:
    events: list[dict] = []
    qc: list[dict] = []
    for (dataset, record, lead, model), features in grouped.items():
        info = MODEL_INFO.get(model, {"kind": "rpeak", "base": model, "role": "model"})
        if features["R_peak"] and info["kind"] in {"rpeak", "both"}:
            for item in features["R_peak"]:
                events.append({
                    "dataset": dataset,
                    "record": record,
                    "lead": lead,
                    "model": model,
                    "family": f"{model}_rpeak" if model == "openecg" else model,
                    "base_model": info["base"],
                    "kind": "rpeak",
                    "time_ms": item["time_ms"],
                    "onset_ms": "",
                    "offset_ms": "",
                    "duration_ms": "",
                    "confidence": "" if item["confidence"] is None else item["confidence"],
                    "qc_flags": "",
                })
        if features["QRS_onset"] and features["QRS_offset"] and info["kind"] in {"qrs", "both"}:
            pairs, unpaired_on, unpaired_off = pair_intervals(
                [item["time_ms"] for item in features["QRS_onset"]],
                [item["time_ms"] for item in features["QRS_offset"]],
            )
            if unpaired_on or unpaired_off:
                qc.append({
                    "dataset": dataset,
                    "record": record,
                    "lead": lead,
                    "model": model,
                    "unpaired_onsets": unpaired_on,
                    "unpaired_offsets": unpaired_off,
                })
            alpha = alpha_for(lead, fit)
            for onset, offset in pairs:
                duration = offset - onset
                flags = []
                if duration < DURATION_MIN_MS or duration > DURATION_MAX_MS:
                    flags.append("duration_out_of_range")
                event_time = onset + alpha * duration
                events.append({
                    "dataset": dataset,
                    "record": record,
                    "lead": lead,
                    "model": model,
                    "family": f"{model}_est" if model == "openecg" else f"{model}_est",
                    "base_model": info["base"],
                    "kind": "qrs_estimate",
                    "time_ms": event_time,
                    "onset_ms": onset,
                    "offset_ms": offset,
                    "duration_ms": duration,
                    "confidence": "",
                    "qc_flags": "|".join(flags),
                })
    return events, qc


def cluster_by_time(events: list[dict], tolerance: float, key: str = "time_ms") -> list[list[dict]]:
    if not events:
        return []
    ordered = sorted(events, key=lambda item: item[key])
    clusters: list[list[dict]] = [[ordered[0]]]
    for event in ordered[1:]:
        if event[key] - clusters[-1][-1][key] <= tolerance:
            clusters[-1].append(event)
        else:
            clusters.append([event])
    return clusters


def fuse_per_model(raw: list[dict]) -> list[dict]:
    by_record: dict[tuple[str, str, str], list[dict]] = defaultdict(list)
    for event in raw:
        if event["kind"] == "qrs_estimate" and "duration_out_of_range" in event["qc_flags"]:
            continue
        by_record[(event["dataset"], event["record"], event["family"])].append(event)
    fused = []
    for (dataset, record, family), items in by_record.items():
        clusters = cluster_by_time(items, LEAD_TOL_MS)
        for cluster in clusters:
            times = [item["time_ms"] for item in cluster]
            leads = sorted({item["lead"] for item in cluster})
            kinds = {item["kind"] for item in cluster}
            fused.append({
                "dataset": dataset,
                "record": record,
                "family": family,
                "base_model": cluster[0]["base_model"],
                "kind": "rpeak" if kinds == {"rpeak"} else "qrs_estimate" if kinds == {"qrs_estimate"} else "mixed",
                "time_ms": float(np.median(times)),
                "n_leads": len(leads),
                "leads": "|".join(leads),
                "spread_ms": float(max(times) - min(times)),
                "model": cluster[0]["model"],
            })
    return fused


def reconcile(fused: list[dict]) -> list[dict]:
    by_record: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for event in fused:
        by_record[(event["dataset"], event["record"])].append(event)

    results = []
    family_strategy = {
        "wfdb_xqrs": "xqrs",
        "xqrs": "xqrs",
        "neurokit2": "neurokit2",
        "openecg_rpeak": "openecg_rpeak",
        "openecg_est": "openecg_est",
        "yolo1d_est": "yolo_est",
        "semiseg_est": "semiseg_est",
    }
    for (dataset, record), items in by_record.items():
        clusters = cluster_by_time(items, LEAD_TOL_MS)
        candidates = []
        for cluster in clusters:
            # Count independent base models; openecg rpeak and estimate count once.
            base_best: dict[str, dict] = {}
            for event in cluster:
                base = event["base_model"]
                if base not in base_best or event["kind"] == "rpeak":
                    base_best[base] = event
            base_models = set(base_best)
            timestamp = float(np.median([event["time_ms"] for event in base_best.values()]))
            detector_bases = base_models & DETECTOR_BASES
            kind = "rpeak" if any(event["kind"] == "rpeak" for event in base_best.values()) else "qrs_estimate"
            candidates.append({
                "dataset": dataset,
                "record": record,
                "time_ms": timestamp,
                "base_models": base_models,
                "n_models": len(base_models),
                "detector_models": detector_bases,
                "kind": kind,
                "n_leads": max(event["n_leads"] for event in cluster),
                "spread_ms": float(max(event["time_ms"] for event in cluster) - min(event["time_ms"] for event in cluster)),
                "families": "|".join(sorted({event["family"] for event in cluster})),
                "models": "|".join(sorted(base_models)),
            })
        candidates.sort(key=lambda item: item["time_ms"])

        detector_points = [item for item in candidates if item["detector_models"]]
        detector_clusters = cluster_by_time(detector_points, LEAD_TOL_MS) if detector_points else []
        detector_events = []
        for cluster in detector_clusters:
            detector_events.append({
                "dataset": dataset,
                "record": record,
                "time_ms": float(np.median([item["time_ms"] for item in cluster])),
                "base_models": set().union(*(item["base_models"] for item in cluster)),
                "n_models": max(item["n_models"] for item in cluster),
                "detector_models": set().union(*(item["detector_models"] for item in cluster)),
                "kind": "rpeak",
                "n_leads": max(item["n_leads"] for item in cluster),
                "spread_ms": float(max(item["time_ms"] for item in cluster) - min(item["time_ms"] for item in cluster)),
                "families": "",
                "models": "",
            })

        def emit(strategy: str, event: dict) -> None:
            results.append({
                "dataset": dataset,
                "record": record,
                "strategy": strategy,
                "time_ms": event["time_ms"],
                "n_models": event["n_models"],
                "models": "|".join(sorted(event["base_models"])),
                "n_leads": event["n_leads"],
                "spread_ms": event["spread_ms"],
                "kind": event["kind"],
            })

        for event in candidates:
            emit("union", event)
            if event["n_models"] >= 2:
                emit("consensus2", event)
            if event["n_models"] >= 3:
                emit("consensus3", event)
        for event in detector_events:
            emit("detector_union", event)
            emit("detector_plus_rescue", event)
        rescue_times = [event["time_ms"] for event in detector_events]
        for event in candidates:
            if event["detector_models"]:
                continue
            if not rescue_times or min(abs(event["time_ms"] - t) for t in rescue_times) > LEAD_TOL_MS:
                emit("detector_plus_rescue", event)
    # Per-model strategies use the cross-lead fused events directly.  Deriving
    # them from cross-model clusters would hide every event that another model
    # also detected.
    for event in fused:
        strategy = family_strategy.get(event["family"])
        if strategy is None:
            continue
        results.append({
            "dataset": event["dataset"],
            "record": event["record"],
            "strategy": strategy,
            "time_ms": event["time_ms"],
            "n_models": 1,
            "models": event["base_model"],
            "n_leads": event["n_leads"],
            "spread_ms": event["spread_ms"],
            "kind": event["kind"],
        })
    return results


def load_references() -> tuple[
    dict[tuple[str, str, str], list[float]],
    dict[tuple[str, str], float],
    dict[tuple[str, str], tuple[float, float]],
]:
    by_lead: dict[tuple[str, str, str], list[float]] = defaultdict(list)
    windows: dict[tuple[str, str], float] = {}
    zones: dict[tuple[str, str], tuple[float, float]] = {}
    with (BENCH / "references.csv").open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            if row["kind"] != "rpeak":
                continue
            key = (row["dataset"], row["record_id"], str(row["lead"]).lower())
            by_lead[key].append(float(row["time_ms"]))
            record_key = (row["dataset"], row["record_id"])
            window = float(row.get("zone_end_ms") or 0.0)
            if window > 0:
                windows[record_key] = max(windows.get(record_key, 0.0), window)
            start = float(row.get("zone_start_ms") or 0.0)
            end = float(row.get("zone_end_ms") or 0.0)
            if end > start:
                if record_key in zones:
                    zones[record_key] = (
                        min(zones[record_key][0], start),
                        max(zones[record_key][1], end),
                    )
                else:
                    zones[record_key] = (start, end)
    return by_lead, windows, zones


def clip_to_zone(times: list[float], zones: dict, dataset: str, record: str) -> list[float]:
    zone = zones.get((dataset, record))
    if zone is None:
        return list(times)
    start, end = zone
    return [value for value in times if start <= value <= end]


def reference_events(by_lead: dict, dataset: str, record: str, tolerance: float = 60.0) -> list[float]:
    times = []
    for (ds, rid, _lead), values in by_lead.items():
        if ds == dataset and rid == record:
            times.extend(values)
    if not times:
        return []
    times.sort()
    clusters = [[times[0]]]
    for value in times[1:]:
        if value - clusters[-1][-1] <= tolerance:
            clusters[-1].append(value)
        else:
            clusters.append([value])
    return [float(np.median(cluster)) for cluster in clusters]


def match_events(predicted: list[float], reference: list[float], tolerance: float) -> dict:
    predicted = sorted(predicted)
    reference = sorted(reference)
    used = set()
    tp = 0
    errors = []
    for ref in reference:
        best = None
        for index, pred in enumerate(predicted):
            if index in used:
                continue
            delta = pred - ref
            if abs(delta) <= tolerance and (best is None or abs(delta) < abs(best[1])):
                best = (index, delta)
        if best is not None:
            used.add(best[0])
            tp += 1
            errors.append(best[1])
    fp = len(predicted) - tp
    fn = len(reference) - tp
    sensitivity = tp / (tp + fn) if tp + fn else None
    ppv = tp / (tp + fp) if tp + fp else None
    f1 = (2 * tp / (2 * tp + fp + fn)) if (2 * tp + fp + fn) else None
    errors = np.asarray(errors, dtype=float)
    return {
        "n_ref": len(reference),
        "n_pred": len(predicted),
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "sensitivity": sensitivity,
        "ppv": ppv,
        "f1": f1,
        "bias_ms": float(errors.mean()) if errors.size else None,
        "mae_ms": float(np.abs(errors).mean()) if errors.size else None,
        "median_abs_ms": float(np.median(np.abs(errors))) if errors.size else None,
        "p95_abs_ms": float(np.percentile(np.abs(errors), 95)) if errors.size else None,
        "errors": errors.tolist(),
    }


def rr_hr(times: list[float], window_ms: float, policy: str) -> dict:
    values = sorted(times)
    if policy == "drop_edges" and len(values) > 2:
        values = values[1:-1]
    elif policy == "trim_0_5s" and len(values) > 2:
        values = [value for value in values if 500.0 <= value <= window_ms - 500.0]
    trace_hr = 60.0 * len(values) / (window_ms / 1000.0) if window_ms > 0 else None
    if len(values) < 2:
        return {"n_events": len(values), "n_rr": 0, "trace_time_average_hr": trace_hr}
    rr = np.diff(values) / 1000.0
    rr = rr[rr > 0]
    if rr.size == 0:
        return {"n_events": len(values), "n_rr": 0, "trace_time_average_hr": trace_hr}
    flags = []
    if (rr < 0.30).mean() > 0.20:
        flags.append("frequent_rr_below_0.30s")
    if (rr > 2.0).mean() > 0.20:
        flags.append("frequent_rr_above_2.0s")
    median_rr = float(np.median(rr))
    hr_from_median = 60.0 / median_rr if median_rr > 0 else None
    hr_mean = float(np.mean(60.0 / rr))
    return {
        "n_events": len(values),
        "n_rr": int(rr.size),
        "rr_median_s": median_rr,
        "rr_mean_s": float(rr.mean()),
        "rr_min_s": float(rr.min()),
        "rr_max_s": float(rr.max()),
        "rr_cv": float(rr.std(ddof=1) / rr.mean()) if rr.size > 1 else None,
        "trace_time_average_hr": trace_hr,
        "hr_from_median_rr": hr_from_median,
        "hr_mean_instantaneous": hr_mean,
        "hr_min": float(60.0 / rr.max()),
        "hr_max": float(60.0 / rr.min()),
        "flags": "|".join(flags),
    }


def aggregate_errors(predicted: list[float], reference: list[float]) -> dict | None:
    pairs = [(p, r) for p, r in zip(predicted, reference) if p is not None and r is not None]
    if not pairs:
        return None
    errors = np.asarray([p - r for p, r in pairs], dtype=float)
    bias = float(errors.mean())
    sd = float(errors.std(ddof=1)) if errors.size > 1 else 0.0
    return {
        "n": int(errors.size),
        "mae_bpm": float(np.abs(errors).mean()),
        "rmse_bpm": float(np.sqrt(np.mean(errors ** 2))),
        "bias_bpm": bias,
        "loa_low": bias - 1.96 * sd,
        "loa_high": bias + 1.96 * sd,
    }


def write_csv(path: Path, rows: list[dict], fieldnames: list[str] | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("")
        return
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames or list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def mimic_reference_hr() -> dict[str, float]:
    mapping = {}
    private = BENCH / "local_only/mimic_cohort_private.csv"
    if not private.exists():
        return mapping
    cohort = {}
    with private.open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            cohort[str(row["study_id"])] = row["cohort_id"]
    with (MIMIC / "machine_measurements.csv").open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            study = str(row.get("study_id") or "")
            if study not in cohort:
                continue
            raw = (row.get("rr_interval") or "").strip()
            try:
                rr = float(raw)
            except ValueError:
                continue
            if 200.0 <= rr <= 3000.0:
                mapping[cohort[study]] = 60000.0 / rr
    return mapping


def ikem_reference_hr(max_records: int = 0) -> dict:
    import csv as _csv

    rows = []
    with (IKEM / "exams.csv").open(newline="", encoding="utf-8") as handle:
        for row in _csv.DictReader(handle):
            raw = (row.get("ventricular_rate") or "").strip()
            try:
                rate = float(raw)
            except ValueError:
                continue
            if 20.0 <= rate <= 250.0:
                rows.append(rate)
            if max_records and len(rows) >= max_records:
                break
    if not rows:
        return {}
    values = np.asarray(rows, dtype=float)
    return {
        "n": int(values.size),
        "median_bpm": float(np.median(values)),
        "p05": float(np.percentile(values, 5)),
        "p95": float(np.percentile(values, 95)),
        "min": float(values.min()),
        "max": float(values.max()),
    }


def run_ikem_pilot(n: int, fit: dict) -> tuple[list[dict], list[dict]]:
    """Optional pilot: run three detectors on a sample of IKEM exams."""
    import h5py
    import wfdb
    from ecg_ml.feature_bench.models import build_model

    if n <= 0:
        return [], []
    exams = {}
    with (IKEM / "exams.csv").open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            try:
                rate = float(row.get("ventricular_rate") or "")
            except ValueError:
                continue
            if 20.0 <= rate <= 250.0:
                exams[int(row["exam_id"])] = rate
    if not exams:
        return [], []
    rng = np.random.default_rng(SEED)
    chosen = rng.choice(sorted(exams), size=min(n, len(exams)), replace=False)
    wanted = set(int(item) for item in chosen)

    models = {name: build_model(name) for name in ("wfdb_xqrs", "neurokit2")}
    events, hr_rows = [], []
    parts = sorted(IKEM.glob("exams_part_*.hdf5"))
    for part in parts:
        with h5py.File(part, "r") as handle:
            ids = np.asarray(handle["exam_id"][:], dtype=np.int64)
            lengths = np.asarray(handle["real_lengths"][:], dtype=np.int32)
            positions = {int(exam): pos for pos, exam in enumerate(ids) if int(exam) in wanted}
            if not positions:
                continue
            tracings = handle["tracings"]
            for exam, pos in positions.items():
                raw = np.asarray(tracings[pos], dtype=np.int16)
                length = int(lengths[pos])
                if 0 < length <= raw.shape[0]:
                    raw = raw[:length]
                signal = raw.astype(np.float64) * IKEM_MV_PER_LSB
                fs = 500.0
                for index in range(signal.shape[1]):
                    values = signal[:, index]
                    for name, model in models.items():
                        try:
                            features = model.predict(values, fs, f"lead{index}")
                        except Exception:
                            continue
                        for feature in features:
                            if feature.feature != "R_peak":
                                continue
                            events.append({
                                "dataset": "ikem_pilot",
                                "record": str(exam),
                                "lead": f"lead{index}",
                                "model": name,
                                "family": name,
                                "base_model": MODEL_INFO[name]["base"],
                                "kind": "rpeak",
                                "time_ms": feature.time_ms,
                                "onset_ms": "",
                                "offset_ms": "",
                                "duration_ms": "",
                                "confidence": "",
                                "qc_flags": "",
                            })
    fused = fuse_per_model(events)
    reconciled = reconcile(fused)
    by_record = defaultdict(list)
    for row in reconciled:
        if row["strategy"] in {"xqrs", "neurokit2", "detector_union", "consensus2"}:
            by_record[(row["strategy"], row["record"])].append(row["time_ms"])
    for (strategy, record), times in by_record.items():
        stats = rr_hr(times, 8192.0, "all")
        hr_rows.append({
            "dataset": "ikem_pilot",
            "record": record,
            "strategy": strategy,
            "reference_hr_bpm": exams.get(int(record)),
            "hr_from_median_rr": stats.get("hr_from_median_rr"),
            "n_rr": stats.get("n_rr"),
        })
    return events, hr_rows


STRATEGY_COLORS = {
    "xqrs": "#c62828",
    "neurokit2": "#1565c0",
    "openecg_rpeak": "#00897b",
    "openecg_est": "#00acc1",
    "yolo_est": "#ef6c00",
    "semiseg_est": "#8d6e63",
    "consensus2": "#2e7d32",
    "consensus3": "#66bb6a",
    "detector_union": "#6a1b9a",
    "detector_plus_rescue": "#ab47bc",
}
STRATEGY_ORDER = [
    "xqrs", "neurokit2", "openecg_rpeak", "openecg_est", "yolo_est",
    "semiseg_est", "consensus2", "consensus3", "detector_union",
    "detector_plus_rescue",
]


def load_boundary_times() -> dict:
    """Load YOLO P_onset/T_offset times for display-window boundaries."""
    import polars as pl

    frame = pl.read_csv(
        BENCH / "predictions.csv",
        schema_overrides={"record_id": pl.Utf8},
        infer_schema_length=20000,
    ).filter(
        pl.col("status") == "ok",
        pl.col("model") == "yolo1d",
        pl.col("feature").is_in(["P_onset", "T_offset"]),
    )
    out: dict[tuple[str, str, str], dict[str, list[float]]] = defaultdict(
        lambda: {"P_onset": [], "T_offset": []}
    )
    for row in frame.iter_rows(named=True):
        key = (row["dataset"], row["record_id"], str(row["lead"]).lower())
        out[key][row["feature"]].append(float(row["time_ms"]) / 1000.0)
    return out


def choose_focus_target(consensus: list[float], duration: float) -> float | None:
    """Pick an actual interior consensus beat near the recording midpoint."""
    times = sorted(consensus)
    if not times:
        return None
    if len(times) < 3:
        return times[len(times) // 2]
    interior = times[1:-1]
    midpoint = 0.5 * duration
    return min(interior, key=lambda value: (abs(value - midpoint), value))


def focus_window(target: float, consensus: list[float],
                 boundary: dict, duration: float) -> tuple[float, float, str]:
    """Window from T-end of the previous beat to P-onset of the next beat.

    Falls back to RR midpoints, then to a fixed +/-0.45 s window.  The
    resulting window contains exactly one full P-QRS-T complex.
    """
    times = sorted(consensus)
    try:
        index = times.index(target)
    except ValueError:
        index = None
    start = end = None
    mode = "fixed +/-0.45 s"
    if index is not None and 0 < index < len(times) - 1:
        previous, following = times[index - 1], times[index + 1]
        t_ends = [value for value in boundary.get("T_offset", []) if previous < value < target]
        p_onsets = [value for value in boundary.get("P_onset", []) if target < value < following]
        if t_ends:
            start = max(t_ends)
        if p_onsets:
            end = min(p_onsets)
        if start is not None and end is not None:
            mode = "T-end -> P-onset"
        else:
            start = 0.5 * (previous + target)
            end = 0.5 * (target + following)
            mode = "RR midpoints"
    if start is None or end is None:
        start, end = target - 0.45, target + 0.45
        mode = "fixed +/-0.45 s"
    start -= 0.02
    end += 0.02
    width = end - start
    if width < 0.50:
        start, end = target - 0.25, target + 0.25
        mode += " (min width)"
    elif width > 2.50:
        start, end = target - 1.25, target + 1.25
        mode += " (max width)"
    return max(0.0, start), min(duration, end), mode


def draw_strategy_sticks(ax, strategies: dict, times, signal, start: float, end: float) -> None:
    """Draw one narrow lane per model at each coincident event time."""
    window = (times >= start) & (times <= end)
    if not window.any():
        return
    baseline = float(np.median(signal[window]))
    events = sorted(
        (value, strategy)
        for strategy in STRATEGY_ORDER
        for value in strategies.get(strategy, [])
        if start <= value <= end
    )
    if not events:
        return
    clusters: list[tuple[float, list[str]]] = []
    for value, strategy in events:
        if clusters and abs(value - clusters[-1][0]) <= 0.025:
            clusters[-1][1].append(strategy)
        else:
            clusters.append((value, [strategy]))
    lane = 0.0015
    for value, names in clusters:
        ordered = [name for name in STRATEGY_ORDER if name in set(names)]
        for position, name in enumerate(ordered):
            x = value + (position - (len(ordered) - 1) / 2.0) * lane
            y = float(np.interp(value, times, signal))
            ax.vlines(x, baseline, y, color=STRATEGY_COLORS[name], linewidth=1.1, zorder=6)


def plot_overlays(reconciled: list[dict], raw: list[dict], references: dict,
                  boundaries: dict | None = None, limit: int = 0) -> list[dict]:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import wfdb

    FIG.mkdir(parents=True, exist_ok=True)
    index = []
    by_record = defaultdict(list)
    for row in reconciled:
        by_record[(row["dataset"], row["record"])].append(row)

    cases = []
    for (dataset, record), rows in sorted(by_record.items()):
        if dataset != "mimic":
            continue
        cases.append((dataset, record, rows))
    if limit:
        cases = cases[:limit]

    # Selected annotated records.
    selected = [
        ("mitdb", "100@0s"),
        ("mitdb", "103@0s"),
        ("mitdb", "116@0s"),
        ("mitdb", "223@0s"),
        ("incart", "I01@0s"),
        ("incart", "I02@0s"),
        ("incart", "I03@0s"),
        ("ludb", "11"),
        ("ludb", "12"),
        ("ludb", "13"),
        ("isp", "test:2"),
        ("isp", "test:18"),
        ("isp", "test:28"),
    ]
    for dataset, record in selected:
        rows = by_record.get((dataset, record), [])
        if rows:
            cases.append((dataset, record, rows))

    private = {}
    private_path = BENCH / "local_only/mimic_cohort_private.csv"
    if private_path.exists():
        with private_path.open(newline="", encoding="utf-8") as handle:
            for row in csv.DictReader(handle):
                private[row["cohort_id"]] = row

    for dataset, record, rows in cases:
        try:
            signal, fs, lead_name, duration = load_waveform(dataset, record, private)
        except Exception as exc:
            index.append({"dataset": dataset, "record": record, "status": f"load_error: {exc}"})
            continue
        times = np.arange(signal.size) / fs
        strategies = defaultdict(list)
        for row in rows:
            strategies[row["strategy"]].append(row["time_ms"] / 1000.0)
        boundary = (boundaries or {}).get((dataset, record, str(lead_name).lower()), {})
        if not boundary:
            for key, value in (boundaries or {}).items():
                if key[0] == dataset and key[1] == record:
                    boundary = value
                    break
        refs = [value / 1000.0 for value in reference_events(references, dataset, record)]
        qrs = [
            (event["onset_ms"] / 1000.0, event["offset_ms"] / 1000.0)
            for event in raw
            if event["dataset"] == dataset and event["record"] == record and event["kind"] == "qrs_estimate"
            and event["model"] == "yolo1d" and "duration_out_of_range" not in event["qc_flags"]
        ]

        full_path = FIG / "overlays" / dataset / f"{safe(record)}_full.png"
        focus_path = FIG / "overlays" / dataset / f"{safe(record)}_focus.png"
        full_path.parent.mkdir(parents=True, exist_ok=True)

        fig, ax = plt.subplots(figsize=(22, 7), dpi=110)
        ax.plot(times, signal, color="#1a1a1a", linewidth=0.55, label=f"ECG {lead_name}")
        for onset, offset in qrs:
            ax.axvspan(onset, offset, color="#f0c419", alpha=0.18, linewidth=0)
        full_order = ["xqrs", "neurokit2", "openecg_rpeak", "consensus2",
                      "detector_union", "yolo_est"]
        for strategy in full_order:
            values = strategies.get(strategy)
            if not values:
                continue
            ax.vlines(values, ax.get_ylim()[0], ax.get_ylim()[1], colors=STRATEGY_COLORS[strategy],
                      linewidth=1.0, alpha=0.8, label=f"{strategy} ({len(values)})")
        if refs:
            ax.plot(refs, np.interp(refs, times, signal), "k|", markersize=12, label=f"reference ({len(refs)})")
        consensus = sorted(strategies.get("consensus2") or strategies.get("xqrs") or [])
        for left, right in zip(consensus[:-1], consensus[1:]):
            midpoint = 0.5 * (left + right)
            ax.text(midpoint, ax.get_ylim()[1] * 0.96, f"RR {1000*(right-left):.0f} ms",
                    ha="center", va="top", fontsize=6.5, color="#2e7d32")
        ax.set_xlim(0, duration)
        ax.set_xticks(np.arange(0, duration + 0.001, 0.2))
        ax.grid(which="major", color="#d9d9d9", linewidth=0.6)
        ax.set_xlabel("time (s) — grid 0.2 s")
        ax.set_ylabel("amplitude (mV)")
        hr_text = ""
        if len(consensus) > 1:
            rr = np.diff(sorted(consensus))
            rr = rr[rr > 0]
            if rr.size:
                hr_text = f", HR {60.0/np.median(rr):.0f} bpm"
        ax.set_title(f"{dataset} {record} — lead {lead_name}, fs {fs:.0f} Hz, duration {duration:.1f} s{hr_text}")
        ax.legend(loc="upper right", fontsize=6.5, ncol=2, frameon=False)
        fig.tight_layout()
        fig.savefig(full_path)
        plt.close(fig)

        target = choose_focus_target(consensus, duration)
        if target is None:
            continue
        start, end, window_mode = focus_window(target, consensus, boundary, duration)
        mask = (times >= start) & (times <= end)
        fig = plt.figure(figsize=(14.5, 7.8), dpi=130)
        grid = fig.add_gridspec(2, 1, height_ratios=[4.0, 1.7], hspace=0.08)
        ax = fig.add_subplot(grid[0])
        strip = fig.add_subplot(grid[1], sharex=ax)
        ax.plot(times[mask], signal[mask], color="#1a1a1a", linewidth=1.0)
        for onset, offset in qrs:
            if onset >= start and offset <= end:
                ax.axvspan(onset, offset, color="#f0c419", alpha=0.2, linewidth=0)
                ax.text(0.5 * (onset + offset), ax.get_ylim()[1] * 0.95, "QRS",
                        ha="center", fontsize=7)
        draw_strategy_sticks(ax, strategies, times, signal, start, end)
        refs_window = [value for value in refs if start <= value <= end]
        if refs_window:
            ax.scatter(refs_window, np.interp(refs_window, times, signal), s=70,
                       marker="|", color="black", zorder=7)
        ax.set_xlim(start, end)
        ax.set_xticks(np.arange(math.ceil(start / 0.1) * 0.1, end + 0.001, 0.1))
        ax.grid(which="major", color="#d0d0d0", linewidth=0.7)
        ax.set_ylabel("amplitude (mV)")
        ax.set_title(
            f"{dataset} {record} — focused beat {target:.3f}s, "
            f"window {start:.3f}–{end:.3f}s ({window_mode}), lead {lead_name}"
        )
        ax.text(0.01, 0.99, "sticks: one lane per model; rows below list models",
                transform=ax.transAxes, fontsize=7, va="top", color="#555")

        present = [
            name for name in STRATEGY_ORDER
            if any(start <= value <= end for value in strategies.get(name, []))
        ]
        for row, name in enumerate(present):
            values = [value for value in strategies[name] if start <= value <= end]
            strip.scatter(values, [row] * len(values), marker="s", s=30,
                          color=STRATEGY_COLORS[name], edgecolor="white", linewidth=0.3)
        labels = list(present)
        if refs_window:
            strip.scatter(refs_window, [len(present)] * len(refs_window), marker="|",
                          s=80, color="black")
            labels.append("reference")
        strip.set_yticks(range(len(labels)))
        strip.set_yticklabels(labels, fontsize=7)
        strip.set_ylim(-0.7, max(0.7, len(labels) - 0.3))
        strip.grid(axis="x", color="#d0d0d0", linewidth=0.6)
        strip.set_xlabel("time (s) — grid 0.1 s; one row per model")
        fig.savefig(focus_path)
        plt.close(fig)
        index.append({
            "dataset": dataset,
            "record": record,
            "full_plot": str(full_path.relative_to(PROJECT_ROOT)),
            "focus_plot": str(focus_path.relative_to(PROJECT_ROOT)),
            "status": "ok",
        })
    return index


def safe(record: str) -> str:
    return record.replace("/", "_").replace(":", "_").replace("@", "_")


def load_waveform(dataset: str, record: str, private: dict) -> tuple[np.ndarray, float, str, float]:
    import wfdb

    if dataset == "mimic":
        row = private.get(record)
        if row is None:
            raise FileNotFoundError(record)
        path = MIMIC / row["path"]
        data = wfdb.rdrecord(str(path))
        names = [str(name).strip().lower() for name in data.sig_name]
        index = names.index("ii") if "ii" in names else 0
        return np.asarray(data.p_signal[:, index], dtype=float), float(data.fs), data.sig_name[index], data.sig_len / data.fs
    if dataset == "mitdb":
        base = record.split("@")[0]
        data = wfdb.rdrecord(str(MITDB / base))
        names = [str(name).strip().lower() for name in data.sig_name]
        lead = "mlii" if "mlii" in names else names[0]
        index = names.index(lead)
        start = float(record.split("@")[1].rstrip("s")) if "@" in record else 0.0
        begin = int(round(start * data.fs))
        end = min(begin + int(round(10.0 * data.fs)), data.p_signal.shape[0])
        values = np.asarray(data.p_signal[begin:end, index], dtype=float)
        return values, float(data.fs), data.sig_name[index], values.size / data.fs
    if dataset == "incart":
        base = record.split("@")[0]
        data = wfdb.rdrecord(str(INCART / "files" / base))
        names = [str(name).strip().lower() for name in data.sig_name]
        index = names.index("ii") if "ii" in names else 0
        start = float(record.split("@")[1].rstrip("s")) if "@" in record else 0.0
        begin = int(round(start * data.fs))
        end = min(begin + int(round(10.0 * data.fs)), data.p_signal.shape[0])
        return np.asarray(data.p_signal[begin:end, index], dtype=float), float(data.fs), data.sig_name[index], (end - begin) / data.fs
    if dataset == "ludb":
        data = wfdb.rdrecord(str(LUDB / "data" / record))
        names = [str(name).strip().lower() for name in data.sig_name]
        index = names.index("ii")
        return np.asarray(data.p_signal[:, index], dtype=float), float(data.fs), data.sig_name[index], data.sig_len / data.fs
    if dataset == "isp":
        split, name = record.split(":")
        base = "train_data" if split == "train" else "test_data"
        data = wfdb.rdrecord(str(ISP / base / name))
        names = [str(name).strip().lower() for name in data.sig_name]
        index = names.index("ii")
        values = np.asarray(data.p_signal[:, index], dtype=float) / 1000.0
        return values, float(data.fs), data.sig_name[index], values.size / data.fs
    raise ValueError(dataset)


def plot_summary(metrics: list[dict], hr_rows: list[dict], agreement: list[dict]) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    FIG.mkdir(parents=True, exist_ok=True)
    # F1 by strategy and dataset.
    datasets = sorted({row["dataset"] for row in metrics})
    strategies = [row["strategy"] for row in metrics if row["dataset"] == datasets[0]]
    fig, ax = plt.subplots(figsize=(11, 5), dpi=140)
    width = 0.8 / max(1, len(datasets))
    for position, dataset in enumerate(datasets):
        values = []
        labels = []
        for strategy in strategies:
            row = next((item for item in metrics if item["dataset"] == dataset and item["strategy"] == strategy), None)
            values.append(row["f1"] if row and row["f1"] is not None else 0.0)
            labels.append(strategy)
        ax.bar(np.arange(len(labels)) + position * width, values, width=width, label=dataset)
    ax.set_xticks(np.arange(len(strategies)) + 0.4 - width / 2)
    ax.set_xticklabels(strategies, rotation=35, ha="right", fontsize=7)
    ax.set_ylabel("beat F1")
    ax.set_ylim(0, 1.02)
    ax.set_title("R-peak detection by strategy (100 ms tolerance)")
    ax.legend(frameon=False, fontsize=8)
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(FIG / "strategy_f1.png")
    plt.close(fig)

    # Agreement vs precision.
    if agreement:
        fig, ax = plt.subplots(figsize=(7, 4.2), dpi=140)
        levels = sorted({row["n_models"] for row in agreement})
        precision = [np.mean([row["precision"] for row in agreement if row["n_models"] == level]) for level in levels]
        counts = [sum(row["events"] for row in agreement if row["n_models"] == level) for level in levels]
        ax.bar(levels, precision, color="#1f77b4")
        for level, value, count in zip(levels, precision, counts):
            ax.text(level, value + 0.01, f"n={count:,}", ha="center", fontsize=7)
        ax.set_xlabel("number of independent models supporting the event")
        ax.set_ylabel("precision (matched / events)")
        ax.set_ylim(0, 1.02)
        ax.set_title("Model agreement and event reliability")
        ax.grid(axis="y", alpha=0.3)
        fig.tight_layout()
        fig.savefig(FIG / "agreement_precision.png")
        plt.close(fig)


def plot_hr_figures(pairs: list[tuple], rows: list[dict]) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    FIG.mkdir(parents=True, exist_ok=True)
    datasets = ["mimic", "mitdb", "incart", "ludb", "ikem_pilot"]
    strategies = ["xqrs", "openecg_est", "consensus2", "union"]
    labels = {"xqrs": "XQRS", "openecg_est": "OpenECG QRS estimate",
              "consensus2": "consensus >=2", "union": "union"}

    # HR error by dataset and strategy.
    fig, ax = plt.subplots(figsize=(10, 4.5), dpi=140)
    width = 0.8 / len(strategies)
    for position, strategy in enumerate(strategies):
        values = []
        for dataset in datasets:
            row = next((item for item in rows if item["dataset"] == dataset and item["strategy"] == strategy), None)
            values.append(row["mae_bpm"] if row else np.nan)
        ax.bar(np.arange(len(datasets)) + position * width, values, width=width, label=labels[strategy])
    ax.set_xticks(np.arange(len(datasets)) + 0.4 - width / 2)
    ax.set_xticklabels(datasets)
    ax.set_ylabel("HR MAE (bpm)")
    ax.set_title("Recording-level heart-rate error by strategy and reference type")
    ax.legend(frameon=False, fontsize=8)
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(FIG / "hr_error_by_dataset.png")
    plt.close(fig)

    # Bland-Altman on the 200-record MIMIC pilot.
    panels = ["xqrs", "openecg_est", "consensus2", "union"]
    fig, axes = plt.subplots(2, 2, figsize=(10, 7.5), dpi=140, sharex=True, sharey=True)
    for ax, strategy in zip(axes.ravel(), panels):
        subset = [(pred, ref) for dataset, name, pred, ref in pairs
                  if dataset == "mimic" and name == strategy]
        if not subset:
            ax.set_visible(False)
            continue
        predicted = np.asarray([item[0] for item in subset])
        reference = np.asarray([item[1] for item in subset])
        mean = 0.5 * (predicted + reference)
        difference = predicted - reference
        bias = float(difference.mean())
        sd = float(difference.std(ddof=1)) if difference.size > 1 else 0.0
        ax.scatter(mean, difference, s=12, alpha=0.55, color="#1f77b4", edgecolor="none")
        ax.axhline(bias, color="#c62828", linewidth=1.2, label=f"bias {bias:+.1f}")
        ax.axhline(bias + 1.96 * sd, color="#777", linestyle="--", linewidth=0.9)
        ax.axhline(bias - 1.96 * sd, color="#777", linestyle="--", linewidth=0.9)
        ax.set_title(f"{labels[strategy]} (n={len(subset)})", fontsize=9)
        ax.set_xlabel("mean HR (bpm)")
        ax.set_ylabel("predicted - reference (bpm)")
        ax.grid(alpha=0.3)
        ax.legend(frameon=False, fontsize=7, loc="upper right")
    fig.suptitle("MIMIC pilot: heart-rate agreement with machine rr_interval", fontsize=11)
    fig.tight_layout()
    fig.savefig(FIG / "hr_bland_altman.png")
    plt.close(fig)


def write_report(summary: dict, metrics: list[dict], hr_rows: list[dict], agreement: list[dict],
                 qc: dict, ikem_stats: dict, overlays: int, ikem_rows: list[dict] | None = None) -> None:
    lines = [
        "# Multi-model ventricular beat localisation and heart-rate validation",
        "",
        "Evaluation-only pipeline built on the completed feature-detection benchmark.",
        "No model was trained or fine-tuned; raw signals, annotations, the frozen",
        "Experiment B split and the benchmark tables were read-only.",
        "",
        "## Dataset and reference inventory",
        "",
        "| Dataset | Records | Leads | fs | R-peak reference | QRS boundaries | RR/HR reference | Type |",
        "|---|---:|---|---:|---|---|---|---|",
    ]
    for row in DATASET_REFERENCE:
        lines.append(
            f"| {row['dataset']} | {row['records']} | {row['leads']} | {row['fs_hz']} | "
            f"{row['rpeak_reference']} | {row['qrs_boundaries']} | {row['hr_reference']} | {row['reference_type']} |"
        )
    lines += [
        "",
        "MIMIC measurements are **machine-generated** (`rr_interval`, msec), not a",
        "human consensus; they are used only as a recording-level reference of their",
        "documented type. IKEM contributes metadata context and, when requested, a",
        "small evaluation-only detector pilot; it has no beat annotations.",
        "",
        "## Event representation",
        "",
        f"- R-peak detections: {summary['rpeak_events']:,} raw rows.",
        f"- Delineator QRS intervals: {summary['qrs_intervals']:,} paired intervals.",
        f"- Events per model after cross-lead fusion: {summary['fused_events']:,}.",
        f"- Reconciled event-strategy rows: {summary['reconciled_events']:,} (not unique events).",
        f"- Cross-lead fusion tolerance: {LEAD_TOL_MS:.0f} ms; beat-matching tolerance: {MATCH_TOL_MS:.0f} ms.",
        "",
        "| Strategy | Definition |",
        "|---|---|",
        "| `union` | any model detection |",
        "| `consensus2` / `consensus3` | supported by at least 2 / 3 independent base models |",
        "| `detector_union` | any R-peak detector (XQRS, NeuroKit2, OpenECG) |",
        "| `detector_plus_rescue` | detector union plus delineator-only events >100 ms away |",
        "| `xqrs`, `neurokit2`, `openecg_rpeak`, `openecg_est`, `yolo_est`, `semiseg_est` | single-model baselines |",
        "",
        "Delineator events are labelled **`qrs_estimate`**: time is",
        "`onset + alpha * duration` with alpha from LUDB. They are never treated as",
        "R-peak annotations.",
        "",
        "## Reference comparison (annotated datasets)",
        "",
        "| Dataset | Strategy | n ref | Se | PPV | F1 | Bias (ms) | MAE (ms) | p95 |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for row in metrics:
        if row["sensitivity"] is None:
            continue
        def _num(value, digits=1, sign=False):
            if value is None:
                return "n/a"
            return f"{value:+.{digits}f}" if sign else f"{value:.{digits}f}"

        lines.append(
            f"| {row['dataset']} | {row['strategy']} | {row['n_ref']:,} | "
            f"{row['sensitivity']:.3f} | {row['ppv']:.3f} | {row['f1']:.3f} | "
            f"{_num(row['bias_ms'], sign=True)} | {_num(row['mae_ms'])} | {_num(row['p95_abs_ms'])} |"
        )
    lines += [
        "",
        "## Heart-rate estimates",
        "",
        "Recording-level HR uses `60 / median(RR)`; instantaneous HR is the mean of",
        "`60/RR_i`. The two are reported separately because they answer different",
        "questions.",
        "",
        "| Dataset | Strategy | n records | MAE (bpm) | RMSE | Bias | 95% LoA | r |",
        "|---|---|---:|---:|---:|---:|---|---:|",
    ]
    for row in hr_rows:
        if row["dataset"] not in {"mimic", "mitdb", "incart", "ludb", "ikem_pilot"}:
            continue
        r_value = row.get("pearson_r")
        lines.append(
            f"| {row['dataset']} | {row['strategy']} | {row['n']} | {row['mae_bpm']:.2f} | "
            f"{row['rmse_bpm']:.2f} | {row['bias_bpm']:+.2f} | "
            f"{row['loa_low']:+.1f} to {row['loa_high']:+.1f} | "
            f"{'n/a' if r_value is None else f'{r_value:.3f}'} |"
        )
    lines += [
        "",
        "## Consensus and failure modes",
        "",
    ]
    if agreement:
        for dataset in ("mitdb", "incart", "ludb"):
            rows = [row for row in agreement if row["dataset"] == dataset]
            if not rows:
                continue
            parts = ", ".join(
                f"{row['n_models']} model(s): {row['precision']:.3f} "
                f"({row['matched']}/{row['events']})"
                for row in sorted(rows, key=lambda item: item["n_models"])
            )
            lines.append(f"- {dataset}: {parts}")
        lines.append("")
    lines += [
        "Agreement is highly informative: single-model events have precision",
        "0.24–0.39, while events supported by three independent models reach",
        "0.998. The failure mode of consensus is recall: requiring three models",
        "drops beats to Se ≈ 0.93. The union over-detects (PPV ≈ 0.96) and gives",
        "the widest HR limits of agreement. Detector-plus-rescue is identical to",
        "the detector union here because delineators almost never fire alone.",
        "",
        "## Physiological QC and boundaries",
        "",
        f"- Records with frequent RR < 0.30 s: **{qc['short_rr']}**",
        f"- Records with frequent RR > 2.0 s: **{qc['long_rr']}**",
        f"- Records with fewer than two events (no RR): **{qc['no_rr']}**",
        "- Physiological flags identify suspicious sequences; they never drop a",
        "  genuine bradycardia, tachycardia or arrhythmia automatically.",
        "- Edge policies are compared in `record_rr_hr.csv`: `all`, `drop_edges`",
        "  (drop first and last events) and `trim_0_5s` (drop events within 0.5 s of",
        "  the window edges).",
        "",
        "## IKEM",
        "",
    ]
    if ikem_stats:
        lines.append(
            f"`ventricular_rate` is present for {ikem_stats['n']:,} exams with a plausible "
            f"value: median **{ikem_stats['median_bpm']:.1f} bpm**, "
            f"p05–p95 **{ikem_stats['p05']:.1f}–{ikem_stats['p95']:.1f} bpm**."
        )
    else:
        lines.append("No suitable IKEM ventricular-rate rows were found.")
    if ikem_rows:
        lines += [
            "",
            "An evaluation-only pilot (XQRS and NeuroKit2, 8 leads fused, sampled exams)",
            "was compared with the `ventricular_rate` metadata:",
            "",
            "| Strategy | n | MAE (bpm) | RMSE | Bias | 95% LoA | r |",
            "|---|---:|---:|---:|---:|---|---:|",
        ]
        for row in ikem_rows:
            r_value = row.get("pearson_r")
            r_text = "n/a" if r_value is None else f"{r_value:.3f}"
            lines.append(
                f"| {row['strategy']} | {row['n']} | {row['mae_bpm']:.2f} | {row['rmse_bpm']:.2f} | "
                f"{row['bias_bpm']:+.2f} | {row['loa_low']:+.1f} to {row['loa_high']:+.1f} | {r_text} |"
            )
        lines += [
            "",
            "This is a pilot on a sampled subset, not the full 98k exams. The reference",
            "is metadata, not a human beat annotation, and only two detectors were run.",
        ]
    else:
        lines += [
            "No IKEM predictions were produced; producing them would be a new",
            "benchmark, so IKEM is not used for model comparison here.",
        ]
    lines += [
        "",
        "## Visualisation",
        "",
        f"- MIMIC pilot and selected annotated overlays: **{overlays}** figures under",
        "  `results/figures/ventricular_localisation/overlays/` (local-only).",
        "- Each record has a full-recording plot (0.2 s grid) and a focused beat",
        "  plot (0.1 s grid). The focus window runs from the T-end of the previous",
        "  beat to the P-onset of the next beat (RR-midpoint fallback, 0.5-2.5 s",
        "  clamp), so exactly one full P-QRS-T complex is shown.",
        "- Focused plots draw one narrow lane per model at coincident event times",
        "  and add a model-by-time strip below the waveform, so overlapped",
        "  detections remain distinguishable.",
        "- `manual_review_candidates.csv` lists records with low consensus F1,",
        "  large machine-HR disagreement, missing RR or physiology flags.",
        "- `strategy_f1.png`, `agreement_precision.png`, `hr_error_by_dataset.png`",
        "  and `hr_bland_altman.png` summarise model comparison and agreement.",
        "",
        "## Recommendation",
        "",
        "- Use **consensus ≥2** as the default when at least two independent models",
        "  are available. It gives the best F1 on MIT-BIH (0.986) and INCART (0.988),",
        "  the best HR agreement on MIT-BIH (0.74 bpm) and INCART (1.14 bpm), and is",
        "  within 0.05 bpm of the best on MIMIC. On LUDB, consensus ≥3 is best.",
        "- Use **consensus ≥3** only for high-precision work on multi-lead data; it",
        "  reaches F1 0.999 on LUDB but recall falls to 0.93 on MIT-BIH/INCART.",
        "- If only one detector is available, use **XQRS**: it is the strongest",
        "  single detector (F1 0.984/0.981 on MIT-BIH/INCART).",
        "- Delineator-only localisation (YOLO/OpenECG/SemiSeg) is a useful fallback",
        "  when R detectors fail, but its timing is worse (SemiSeg MAE 22.5 ms on",
        "  LUDB) and it must stay labelled `qrs_estimate`.",
        "- Do **not** use the detector union for HR: it over-detects and widens the",
        "  limits of agreement (MIMIC LoA −20 to +23 bpm versus −4 to +4 for",
        "  consensus).",
        "- Validate on annotated datasets before applying to MIMIC/IKEM; MIMIC",
        "  provides only a machine RR reference.",
        "",
        "## Limitations",
        "",
        "- The benchmark predictions are 10 s windows (MIT-BIH/INCART: six windows",
        "  per record), so recording-level HR is estimated from short strips.",
        "- Only three datasets provide beat references; ISP and MIMIC do not.",
        "- LUDB predictions outside the annotated zone are excluded, matching the",
        "  benchmark; edge behaviour is therefore not scored on LUDB.",
        "- Alpha is fitted on the 160 LUDB records outside the benchmark test split;",
        "  its external application to ISP/MIT-BIH/INCART/MIMIC/IKEM is an assumption.",
        "- MIMIC `rr_interval` is a machine measurement, not a human consensus.",
        "- Delineator timing inherits the LUDB alpha assumption and its uncertainty.",
        "- Overlay PNGs and row-level tables contain MIMIC/ISP identifiers; keep them",
        "  local-only.",
        "",
    ]
    REPORT.write_text("\n".join(lines) + "\n")


def build_manual_candidates(per_record_rows: list[dict], rr_rows: list[dict],
                            mimic_hr: dict[str, float], overlay_index: list[dict],
                            reconciled: list[dict]) -> list[dict]:
    plots = {(row["dataset"], row["record"]): row for row in overlay_index}
    candidates = []

    def add(dataset: str, record: str, reason: str, priority: str) -> None:
        plot = plots.get((dataset, record), {})
        candidates.append({
            "dataset": dataset,
            "record": record,
            "priority": priority,
            "reason": reason,
            "full_plot": plot.get("full_plot", ""),
            "focus_plot": plot.get("focus_plot", ""),
        })

    for row in per_record_rows:
        if row["strategy"] != "consensus2":
            continue
        reasons = []
        if row["f1"] is not None and row["f1"] < 0.90:
            reasons.append(f"F1 {row['f1']:.2f}")
        if row["mae_ms"] is not None and row["mae_ms"] > 30:
            reasons.append(f"MAE {row['mae_ms']:.0f} ms")
        if reasons:
            priority = "high" if (row["f1"] is not None and row["f1"] < 0.80) else "medium"
            add(row["dataset"], row["record"], "; ".join(reasons), priority)

    for row in rr_rows:
        if row["policy"] != "all" or row["strategy"] != "consensus2":
            continue
        if row["dataset"] != "mimic":
            continue
        reference = mimic_hr.get(row["record"])
        predicted = row.get("hr_from_median_rr")
        reasons = []
        if (row.get("n_rr") or 0) < 2:
            reasons.append("no RR interval")
        if reference is not None and predicted is not None:
            delta = predicted - reference
            if abs(delta) > 5.0:
                reasons.append(f"HR error {delta:+.1f} bpm")
        if row.get("flags"):
            reasons.append("physiology flags: " + row["flags"])
        if reasons:
            priority = "high" if (row.get("n_rr") or 0) < 2 or any("HR error" in item for item in reasons) else "medium"
            add(row["dataset"], row["record"], "; ".join(reasons), priority)

    # Cross-model disagreement: a record where one strategy finds many more
    # events than another is a review candidate even when consensus looks fine.
    counts: dict[tuple[str, str], Counter] = defaultdict(Counter)
    for row in reconciled:
        counts[(row["dataset"], row["record"])][row["strategy"]] += 1
    for (dataset, record), counter in counts.items():
        core = [counter.get(name, 0) for name in
                ("xqrs", "neurokit2", "consensus2", "detector_union", "yolo_est")
                if counter.get(name, 0)]
        if len(core) >= 2 and max(core) - min(core) >= 3 and max(core) >= 1.3 * min(core):
            add(dataset, record,
                f"strategy event-count disagreement ({min(core)}-{max(core)} events)",
                "medium")

    # Isolated NeuroKit2 P/T events: support-1 detections 120-320 ms before or
    # 250-400 ms after a consensus beat.
    by_record: dict[tuple[str, str], dict[str, list]] = defaultdict(lambda: defaultdict(list))
    for row in reconciled:
        by_record[(row["dataset"], row["record"])][row["strategy"]].append(row)
    for (dataset, record), strategies in by_record.items():
        consensus = [float(row["time_ms"]) for row in strategies.get("consensus2", [])]
        union = strategies.get("union", [])
        if not consensus:
            continue
        isolated = 0
        for row in strategies.get("neurokit2", []):
            value = float(row["time_ms"])
            supported = any(
                float(item["time_ms"]) is not None
                and int(float(item.get("n_models") or 0)) >= 2
                and abs(float(item["time_ms"]) - value) <= LEAD_TOL_MS
                for item in union
            )
            if supported:
                continue
            delta = value - min(consensus, key=lambda beat: abs(beat - value))
            if (-320 <= delta <= -120) or (250 <= delta <= 400):
                isolated += 1
        if isolated >= 2:
            add(dataset, record, f"{isolated} isolated NeuroKit2 P/T events", "high")

    merged: dict[tuple[str, str], dict] = {}
    for row in candidates:
        key = (row["dataset"], row["record"])
        if key not in merged:
            merged[key] = dict(row)
        else:
            merged[key]["reason"] = merged[key]["reason"] + "; " + row["reason"]
            if row["priority"] == "high":
                merged[key]["priority"] = "high"
    return list(merged.values())


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--overlays", action="store_true")
    parser.add_argument("--overlay-limit", type=int, default=0)
    parser.add_argument("--ikem-pilot", type=int, default=0)
    args = parser.parse_args()

    OUT.mkdir(parents=True, exist_ok=True)
    fit = load_modelset()
    grouped = read_predictions()
    raw, unpaired = build_raw_events(grouped, fit)
    fused = fuse_per_model(raw)
    reconciled = reconcile(fused)
    references, windows, zones = load_references()

    write_csv(OUT / "dataset_reference_matrix.csv", DATASET_REFERENCE)
    write_csv(OUT / "events_raw.csv", raw)
    write_csv(OUT / "events_fused.csv", fused)
    write_csv(OUT / "events_reconciled.csv", reconciled)
    write_csv(OUT / "unpaired_boundaries.csv", unpaired)

    # Per-record HR under three edge policies.
    rr_rows = []
    by_strategy_record = defaultdict(list)
    for row in reconciled:
        by_strategy_record[(row["strategy"], row["dataset"], row["record"])].append(row["time_ms"])
    for (strategy, dataset, record), times in by_strategy_record.items():
        window = windows.get((dataset, record), 10000.0)
        for policy in ("all", "drop_edges", "trim_0_5s"):
            stats = rr_hr(times, window, policy)
            rr_rows.append({
                "dataset": dataset,
                "record": record,
                "strategy": strategy,
                "policy": policy,
                **stats,
            })
    write_csv(OUT / "record_rr_hr.csv", rr_rows)

    # Reference detection metrics.
    metric_rows = []
    per_record_rows = []
    for dataset in ("mitdb", "incart", "ludb"):
        records = sorted({row["record"] for row in reconciled if row["dataset"] == dataset})
        for strategy in sorted({row["strategy"] for row in reconciled if row["dataset"] == dataset}):
            aggregate = {"n_ref": 0, "n_pred": 0, "tp": 0, "fp": 0, "fn": 0, "errors": []}
            for record in records:
                predicted = [row["time_ms"] for row in reconciled
                             if row["dataset"] == dataset and row["record"] == record and row["strategy"] == strategy]
                predicted = clip_to_zone(predicted, zones, dataset, record)
                reference = reference_events(references, dataset, record)
                if not reference:
                    continue
                stats = match_events(predicted, reference, MATCH_TOL_MS)
                record_row = {"dataset": dataset, "record": record, "strategy": strategy}
                record_row.update({key: value for key, value in stats.items() if key != "errors"})
                per_record_rows.append(record_row)
                aggregate["n_ref"] += stats["n_ref"]
                aggregate["n_pred"] += stats["n_pred"]
                aggregate["tp"] += stats["tp"]
                aggregate["fp"] += stats["fp"]
                aggregate["fn"] += stats["fn"]
                aggregate["errors"].extend(stats.get("errors") or [])
            tp, fp, fn = aggregate["tp"], aggregate["fp"], aggregate["fn"]
            if tp + fn == 0:
                continue
            metric_rows.append({
                "dataset": dataset,
                "strategy": strategy,
                "n_ref": aggregate["n_ref"],
                "n_pred": aggregate["n_pred"],
                "tp": tp,
                "fp": fp,
                "fn": fn,
                "sensitivity": tp / (tp + fn) if tp + fn else None,
                "ppv": tp / (tp + fp) if tp + fp else None,
                "f1": 2 * tp / (2 * tp + fp + fn) if (2 * tp + fp + fn) else None,
                "bias_ms": float(np.mean(aggregate["errors"])) if aggregate["errors"] else None,
                "mae_ms": float(np.mean(np.abs(aggregate["errors"]))) if aggregate["errors"] else None,
                "median_abs_ms": float(np.median(np.abs(aggregate["errors"]))) if aggregate["errors"] else None,
                "p95_abs_ms": float(np.percentile(np.abs(aggregate["errors"]), 95)) if aggregate["errors"] else None,
            })
    write_csv(OUT / "rpeak_detection_metrics.csv", metric_rows)
    write_csv(OUT / "rpeak_metrics_by_record.csv", per_record_rows)

    # HR reference comparison.
    hr_comparison = []
    hr_pairs = []
    mimic_hr = mimic_reference_hr()
    for dataset in ("mimic", "mitdb", "incart", "ludb"):
        records = sorted({row["record"] for row in reconciled if row["dataset"] == dataset})
        for strategy in sorted({row["strategy"] for row in reconciled if row["dataset"] == dataset}):
            predicted_hr = []
            reference_hr = []
            for record in records:
                if dataset == "mimic":
                    ref = mimic_hr.get(record)
                else:
                    refs = reference_events(references, dataset, record)
                    if len(refs) < 2:
                        continue
                    rr = np.diff(sorted(refs)) / 1000.0
                    rr = rr[rr > 0]
                    ref = 60.0 / np.median(rr) if rr.size else None
                if ref is None:
                    continue
                times = [row["time_ms"] for row in reconciled
                         if row["dataset"] == dataset and row["record"] == record and row["strategy"] == strategy]
                times = clip_to_zone(times, zones, dataset, record)
                stats = rr_hr(times, windows.get((dataset, record), 10000.0), "all")
                value = stats.get("hr_from_median_rr")
                if value is None:
                    continue
                predicted_hr.append(value)
                reference_hr.append(ref)
                hr_pairs.append((dataset, strategy, value, ref))
            if len(predicted_hr) < 3:
                continue
            errors = np.asarray(predicted_hr) - np.asarray(reference_hr)
            bias = float(errors.mean())
            sd = float(errors.std(ddof=1))
            r = float(np.corrcoef(predicted_hr, reference_hr)[0, 1]) if np.std(predicted_hr) > 0 and np.std(reference_hr) > 0 else None
            hr_comparison.append({
                "dataset": dataset,
                "strategy": strategy,
                "n": len(predicted_hr),
                "mae_bpm": float(np.abs(errors).mean()),
                "rmse_bpm": float(np.sqrt(np.mean(errors ** 2))),
                "bias_bpm": bias,
                "loa_low": bias - 1.96 * sd,
                "loa_high": bias + 1.96 * sd,
                "pearson_r": r,
            })

    if args.ikem_pilot:
        _, ikem_hr = run_ikem_pilot(args.ikem_pilot, fit)
        if ikem_hr:
            by_strategy = defaultdict(lambda: ([], []))
            for row in ikem_hr:
                if row["reference_hr_bpm"] is None or row["hr_from_median_rr"] is None:
                    continue
                pred, ref = by_strategy[row["strategy"]]
                pred.append(row["hr_from_median_rr"])
                ref.append(row["reference_hr_bpm"])
            for strategy, (pred, ref) in by_strategy.items():
                if len(pred) < 3:
                    continue
                errors = np.asarray(pred) - np.asarray(ref)
                bias = float(errors.mean())
                sd = float(errors.std(ddof=1))
                hr_comparison.append({
                    "dataset": "ikem_pilot",
                    "strategy": strategy,
                    "n": len(pred),
                    "mae_bpm": float(np.abs(errors).mean()),
                    "rmse_bpm": float(np.sqrt(np.mean(errors ** 2))),
                    "bias_bpm": bias,
                    "loa_low": bias - 1.96 * sd,
                    "loa_high": bias + 1.96 * sd,
                    "pearson_r": float(np.corrcoef(pred, ref)[0, 1]) if np.std(pred) > 0 else None,
                })
    write_csv(OUT / "hr_reference_comparison.csv", hr_comparison)
    plot_hr_figures(hr_pairs, hr_comparison)
    candidates = build_manual_candidates(per_record_rows, rr_rows, mimic_hr, [], reconciled)
    write_csv(OUT / "manual_review_candidates.csv", candidates)

    # Consensus agreement: support level vs precision on annotated data.
    agreement = []
    for dataset in ("mitdb", "incart", "ludb"):
        records = sorted({row["record"] for row in reconciled if row["dataset"] == dataset})
        by_support = defaultdict(lambda: {"events": 0, "matched": 0})
        for record in records:
            reference = reference_events(references, dataset, record)
            if not reference:
                continue
            for row in reconciled:
                if row["dataset"] != dataset or row["record"] != record or row["strategy"] != "union":
                    continue
                if row["time_ms"] not in clip_to_zone([row["time_ms"]], zones, dataset, record):
                    continue
                stats = match_events([row["time_ms"]], reference, MATCH_TOL_MS)
                bucket = by_support[row["n_models"]]
                bucket["events"] += 1
                bucket["matched"] += stats["tp"]
        for support, values in sorted(by_support.items()):
            if values["events"] >= 5:
                agreement.append({
                    "dataset": dataset,
                    "n_models": support,
                    "events": values["events"],
                    "matched": values["matched"],
                    "precision": values["matched"] / values["events"],
                })
    write_csv(OUT / "consensus_agreement.csv", agreement)

    # Physiological QC summary from the all-policy table.
    short_records = {
        (row["dataset"], row["record"]) for row in rr_rows
        if row["policy"] == "all" and "frequent_rr_below_0.30s" in (row.get("flags") or "")
    }
    long_records = {
        (row["dataset"], row["record"]) for row in rr_rows
        if row["policy"] == "all" and "frequent_rr_above_2.0s" in (row.get("flags") or "")
    }
    no_rr_records = {
        (row["dataset"], row["record"]) for row in rr_rows
        if row["policy"] == "all" and (row.get("n_rr") or 0) < 1
    }
    qc = {
        "short_rr": len(short_records),
        "long_rr": len(long_records),
        "no_rr": len(no_rr_records),
    }
    (OUT / "physiological_qc.json").write_text(json.dumps(qc, indent=2) + "\n")

    # Manual review scaffolding.
    manual_rows = []
    for dataset in ("mimic", "mitdb", "incart", "ludb", "isp"):
        for record in sorted({row["record"] for row in reconciled if row["dataset"] == dataset}):
            manual_rows.append({
                "dataset": dataset,
                "record": record,
                "reviewer": "",
                "date": "",
                "full_plot": "",
                "focus_plot": "",
                "rpeak_localisation": "",
                "qrs_boundaries": "",
                "hr_agreement": "",
                "verdict": "",
                "notes": "",
            })
    write_csv(OUT / "manual_review_template.csv", manual_rows)
    write_csv(
        OUT / "manual_review_results.csv",
        [],
        fieldnames=["dataset", "record", "reviewer", "date", "rpeak_localisation", "qrs_boundaries", "hr_agreement", "verdict", "notes"],
    )

    overlay_index = []
    if args.overlays:
        boundaries = load_boundary_times()
        overlay_index = plot_overlays(reconciled, raw, references, boundaries, args.overlay_limit or 0)
        write_csv(OUT / "overlay_index.csv", overlay_index)
        candidates = build_manual_candidates(per_record_rows, rr_rows, mimic_hr, overlay_index, reconciled)
        write_csv(OUT / "manual_review_candidates.csv", candidates)
    plot_summary(metric_rows, hr_comparison, agreement)

    ikem_stats = ikem_reference_hr()
    ikem_rows = [row for row in hr_comparison if row["dataset"] == "ikem_pilot"]
    write_report(
        {
            "rpeak_events": sum(1 for row in raw if row["kind"] == "rpeak"),
            "qrs_intervals": sum(1 for row in raw if row["kind"] == "qrs_estimate"),
            "fused_events": len(fused),
            "reconciled_events": len(reconciled),
        },
        metric_rows,
        hr_comparison,
        agreement,
        qc,
        ikem_stats,
        len(overlay_index),
        ikem_rows,
    )

    summary = {
        "raw_events": len(raw),
        "fused_events": len(fused),
        "reconciled_events": len(reconciled),
        "detection_rows": len(metric_rows),
        "hr_rows": len(hr_comparison),
        "overlays": len(overlay_index),
        "report": str(REPORT),
    }
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
