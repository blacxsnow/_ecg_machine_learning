#!/usr/bin/env python3
"""Model window-position sensitivity benchmark.

Measures how YOLO-1D, OpenECG and SemiSeg respond when the same QRS complex
appears at different positions inside their 10 s input window.

Two arms:

long
    MIT-BIH / INCART 30 min records.  The same annotated beat is slid through
    a 10 s window without padding.

tiled
    LUDB / ISP 10 s annotated records.  The record is periodically tiled
    ``[S, S, S]`` and a 10 s window is slid across the copy at +10 s.  The
    target QRS is selected from the 3-7 s part of the record so the join is
    at least 3 s away.

No models are retrained or modified.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from ecg_ml.feature_bench import datasets as ds  # noqa: E402
from ecg_ml.feature_bench.models import YOLO_ROOT, build_model  # noqa: E402

OUT = PROJECT_ROOT / "results/tables/window_position_benchmark"
FIG = PROJECT_ROOT / "results/figures/window_position_benchmark"
REPORT = PROJECT_ROOT / "results/reports/window_position_benchmark.md"
ALPHA_FIT = PROJECT_ROOT / "results/tables/qrs_rpeak_position/alpha_fit_excluding_benchmark_test.json"

MODELS = ("yolo1d", "openecg", "semiseg")
POSITIONS = tuple(round(0.5 + 0.25 * i, 2) for i in range(37))
WINDOW_MS = 10000.0
RPEAK_TOL_MS = 100.0
BOUNDARY_TOL_MS = 50.0
QRS_MIN_MS = 30.0
QRS_MAX_MS = 300.0
TILE_COPIES = 3
TILE_OFFSET_MS = 10000.0


def _alpha_key(lead: str) -> str:
    return {"mlii": "ii", "ml ii": "ii", "v5": "v5"}.get(str(lead).strip().lower(), str(lead).strip().lower())


def load_fit():
    return json.loads(ALPHA_FIT.read_text())


def alpha_for(lead: str, fit: dict) -> float:
    return float(fit["lead_median"].get(_alpha_key(lead), fit["pooled_median"]))


def pair_qrs(onsets, offsets):
    onsets = sorted(float(v) for v in onsets)
    offsets = sorted(float(v) for v in offsets)
    used = set()
    pairs = []
    for onset in onsets:
        candidates = [(i, offset) for i, offset in enumerate(offsets)
                      if offset > onset and i not in used]
        if not candidates:
            continue
        index, offset = candidates[0]
        used.add(index)
        duration = offset - onset
        if QRS_MIN_MS <= duration <= QRS_MAX_MS:
            pairs.append((onset, offset))
    return pairs


def qrs_pairs_from_reference(reference) -> list[tuple[float, float]]:
    return pair_qrs(reference.waves.get("QRS_onset", []),
                    reference.waves.get("QRS_offset", []))


def qrs_pairs_from_features(features) -> list[tuple[float, float, float]]:
    onsets = []
    offsets = []
    confidence = []
    for feature in features:
        if feature.feature == "QRS_onset":
            onsets.append((float(feature.time_ms), feature.confidence))
        elif feature.feature == "QRS_offset":
            offsets.append((float(feature.time_ms), feature.confidence))
    onsets.sort()
    offsets.sort()
    used = set()
    pairs = []
    for onset, conf_on in onsets:
        candidates = [(i, offset, conf_off) for i, (offset, conf_off) in enumerate(offsets)
                      if offset > onset and i not in used]
        if not candidates:
            continue
        index, offset, conf_off = candidates[0]
        duration = offset - onset
        if QRS_MIN_MS <= duration <= QRS_MAX_MS:
            used.add(index)
            values = [v for v in (conf_on, conf_off) if v is not None]
            pairs.append((onset, offset, float(np.mean(values)) if values else None))
    return pairs


def _window_id(arm: str, dataset: str, record: str, target_id: str, position: float) -> str:
    safe = record.replace("/", "_")
    return f"{arm}|{dataset}|{safe}|{target_id}|{position:.2f}"


def _target_label(dataset: str, record: str, time_ms: float) -> str:
    try:
        import wfdb
        if dataset == "mitdb":
            path = ds.MIT_ROOT / record
        elif dataset == "incart":
            path = ds.INCART_ROOT / "files" / record
        else:
            return ""
        ann = wfdb.rdann(str(path), "atr")
        fs = 360.0 if dataset == "mitdb" else 257.0
        best = min(
            ((abs(sample / fs * 1000.0 - time_ms), symbol)
             for sample, symbol in zip(ann.sample, ann.symbol)),
            default=(None, ""),
        )
        return best[1] if best[0] is not None and best[0] <= 100.0 else ""
    except Exception:
        return ""


def prepare(records_per_dataset: int, targets_per_record: int, datasets: list[str]) -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    windows = []
    references = []
    targets = []

    # Arm A: long records, no padding.
    if "mitdb" in datasets:
        for record in ds.mit_records()[:records_per_dataset]:
            signal, fs, lead, ref = ds.mit_signal_reference(record)
            duration_ms = signal.size * 1000.0 / fs
            candidates = [v for v in ref.rpeaks_ms
                          if 10000.0 <= v <= duration_ms - 15000.0]
            if not candidates:
                continue
            start = min(candidates, key=lambda v: abs(v - 300000.0))
            selected = [v for v in candidates if v >= start][:targets_per_record]
            for index, target in enumerate(selected):
                target_id = f"{record}@{int(target)}ms#{index}"
                target_label = _target_label("mitdb", record, target)
                for p in POSITIONS:
                    window_start = target - p * 1000.0
                    if window_start < 0 or window_start + WINDOW_MS > duration_ms:
                        continue
                    wid = _window_id("long", "mitdb", record, target_id, p)
                    windows.append({
                        "window_id": wid, "arm": "long", "dataset": "mitdb",
                        "record": record, "lead": lead, "fs": fs,
                        "source_duration_ms": duration_ms,
                        "target_id": target_id, "target_label": target_label,
                        "target_global_ms": target,
                        "target_onset_ms": "", "target_offset_ms": "",
                        "target_peak_ms": target,
                        "position_s": p, "window_start_ms": window_start,
                        "window_end_ms": window_start + WINDOW_MS,
                        "seam_distance_ms": "", "tile_offset_ms": "",
                    })
                    for value in ref.rpeaks_ms:
                        if window_start <= value <= window_start + WINDOW_MS:
                            references.append({
                                "window_id": wid, "event_type": "R_peak",
                                "global_ms": value, "onset_ms": "", "offset_ms": "",
                                "label": "",
                            })
                targets.append({"target_id": target_id, "arm": "long",
                                "dataset": "mitdb", "record": record,
                                "lead": lead, "target_ms": target,
                                "target_label": target_label})

    if "incart" in datasets:
        for record in ds.incart_records()[:records_per_dataset]:
            signal, fs, lead, ref = ds.incart_signal_reference(record)
            duration_ms = signal.size * 1000.0 / fs
            candidates = [v for v in ref.rpeaks_ms
                          if 10000.0 <= v <= duration_ms - 15000.0]
            if not candidates:
                continue
            start = min(candidates, key=lambda v: abs(v - 300000.0))
            selected = [v for v in candidates if v >= start][:targets_per_record]
            for index, target in enumerate(selected):
                target_id = f"{record}@{int(target)}ms#{index}"
                target_label = _target_label("incart", record, target)
                for p in POSITIONS:
                    window_start = target - p * 1000.0
                    if window_start < 0 or window_start + WINDOW_MS > duration_ms:
                        continue
                    wid = _window_id("long", "incart", record, target_id, p)
                    windows.append({
                        "window_id": wid, "arm": "long", "dataset": "incart",
                        "record": record, "lead": lead, "fs": fs,
                        "source_duration_ms": duration_ms,
                        "target_id": target_id, "target_label": target_label,
                        "target_global_ms": target,
                        "target_onset_ms": "", "target_offset_ms": "",
                        "target_peak_ms": target,
                        "position_s": p, "window_start_ms": window_start,
                        "window_end_ms": window_start + WINDOW_MS,
                        "seam_distance_ms": "", "tile_offset_ms": "",
                    })
                    for value in ref.rpeaks_ms:
                        if window_start <= value <= window_start + WINDOW_MS:
                            references.append({
                                "window_id": wid, "event_type": "R_peak",
                                "global_ms": value, "onset_ms": "", "offset_ms": "",
                                "label": "",
                            })
                targets.append({"target_id": target_id, "arm": "long",
                                "dataset": "incart", "record": record,
                                "lead": lead, "target_ms": target,
                                "target_label": target_label})

    # Arm B: periodic tiling, QRS boundary labels.
    if "ludb" in datasets:
        split = YOLO_ROOT / "weights/ecg/splits/fold_0/test.txt"
        examples = ds.ludb_test_examples(split)
        seen = set()
        records = []
        for record, lead in examples:
            if lead != "ii" or record in seen:
                continue
            seen.add(record)
            records.append(record)
        for record in records[:records_per_dataset]:
            try:
                signal, fs, lead = ds.ludb_signal(record, "ii")
                reference = ds.ludb_reference(record, "ii")
            except Exception:
                continue
            pairs = qrs_pairs_from_reference(reference)
            pairs = [(on, off) for on, off in pairs if 3000.0 <= (on + off) / 2.0 <= 7000.0]
            if not pairs:
                continue
            for index, (on, off) in enumerate(pairs[:targets_per_record]):
                center = (on + off) / 2.0
                target_id = f"{record}@qrs{index}"
                target_global = center + TILE_OFFSET_MS
                seam_distance = min(center, WINDOW_MS - center)
                for p in POSITIONS:
                    window_start = target_global - p * 1000.0
                    if window_start < 0 or window_start + WINDOW_MS > TILE_COPIES * WINDOW_MS:
                        continue
                    wid = _window_id("tiled", "ludb", record, target_id, p)
                    windows.append({
                        "window_id": wid, "arm": "tiled", "dataset": "ludb",
                        "record": record, "lead": lead, "fs": fs,
                        "source_duration_ms": WINDOW_MS,
                        "target_id": target_id, "target_label": "QRS",
                        "target_global_ms": target_global,
                        "target_onset_ms": on + TILE_OFFSET_MS,
                        "target_offset_ms": off + TILE_OFFSET_MS,
                        "target_peak_ms": "",
                        "position_s": p, "window_start_ms": window_start,
                        "window_end_ms": window_start + WINDOW_MS,
                        "seam_distance_ms": seam_distance,
                        "tile_offset_ms": TILE_OFFSET_MS,
                    })
                    for k in range(TILE_COPIES):
                        for ref_on, ref_off in qrs_pairs_from_reference(reference):
                            g_on = ref_on + k * TILE_OFFSET_MS
                            g_off = ref_off + k * TILE_OFFSET_MS
                            center_k = (g_on + g_off) / 2.0
                            if window_start <= center_k <= window_start + WINDOW_MS:
                                references.append({
                                    "window_id": wid, "event_type": "QRS",
                                    "global_ms": center_k, "onset_ms": g_on,
                                    "offset_ms": g_off, "label": "QRS",
                                })
                targets.append({"target_id": target_id, "arm": "tiled",
                                "dataset": "ludb", "record": record,
                                "lead": lead, "target_ms": target_global,
                                "target_label": "QRS"})

    if "isp" in datasets:
        for row in ds.isp_rows()[:records_per_dataset]:
            try:
                signal, fs, lead = ds.isp_signal(row, "ii", units="native")
                reference = ds.isp_reference(row, "ii")
            except Exception:
                continue
            pairs = qrs_pairs_from_reference(reference)
            pairs = [(on, off) for on, off in pairs if 3000.0 <= (on + off) / 2.0 <= 7000.0]
            if not pairs:
                continue
            record_id = f"{row['split']}:{row['file_name']}"
            for index, (on, off) in enumerate(pairs[:targets_per_record]):
                center = (on + off) / 2.0
                target_id = f"{record_id}@qrs{index}"
                target_global = center + TILE_OFFSET_MS
                seam_distance = min(center, WINDOW_MS - center)
                for p in POSITIONS:
                    window_start = target_global - p * 1000.0
                    if window_start < 0 or window_start + WINDOW_MS > TILE_COPIES * WINDOW_MS:
                        continue
                    wid = _window_id("tiled", "isp", record_id, target_id, p)
                    windows.append({
                        "window_id": wid, "arm": "tiled", "dataset": "isp",
                        "record": record_id, "lead": lead, "fs": fs,
                        "source_duration_ms": WINDOW_MS,
                        "target_id": target_id, "target_label": "QRS",
                        "target_global_ms": target_global,
                        "target_onset_ms": on + TILE_OFFSET_MS,
                        "target_offset_ms": off + TILE_OFFSET_MS,
                        "target_peak_ms": "",
                        "position_s": p, "window_start_ms": window_start,
                        "window_end_ms": window_start + WINDOW_MS,
                        "seam_distance_ms": seam_distance,
                        "tile_offset_ms": TILE_OFFSET_MS,
                    })
                    for k in range(TILE_COPIES):
                        for ref_on, ref_off in qrs_pairs_from_reference(reference):
                            g_on = ref_on + k * TILE_OFFSET_MS
                            g_off = ref_off + k * TILE_OFFSET_MS
                            center_k = (g_on + g_off) / 2.0
                            if window_start <= center_k <= window_start + WINDOW_MS:
                                references.append({
                                    "window_id": wid, "event_type": "QRS",
                                    "global_ms": center_k, "onset_ms": g_on,
                                    "offset_ms": g_off, "label": "QRS",
                                })
                targets.append({"target_id": target_id, "arm": "tiled",
                                "dataset": "isp", "record": record_id,
                                "lead": lead, "target_ms": target_global,
                                "target_label": "QRS"})

    for name, rows in (("windows.csv", windows), ("references.csv", references),
                       ("targets.csv", targets)):
        with (OUT / name).open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
    print(json.dumps({
        "windows": len(windows), "references": len(references),
        "targets": len(targets), "out": str(OUT),
    }, indent=2))
    return 0


def _load_signal(row: dict, cache: dict):
    key = (row["arm"], row["dataset"], row["record"], row["lead"], row["fs"])
    if key in cache:
        return cache[key]
    if row["arm"] == "long":
        if row["dataset"] == "mitdb":
            signal, fs, lead, _ = ds.mit_signal_reference(row["record"])
        else:
            signal, fs, lead, _ = ds.incart_signal_reference(row["record"])
    else:
        if row["dataset"] == "ludb":
            signal, fs, lead = ds.ludb_signal(row["record"], "ii")
        else:
            split, _, name = row["record"].partition(":")
            isp_row = next(
                (item for item in ds.isp_rows()
                 if item["split"] == split and item["file_name"] == name),
                None,
            )
            if isp_row is None:
                raise RuntimeError(f"ISP row not found: {row['record']}")
            signal, fs, lead = ds.isp_signal(isp_row, "ii", units="native")
        signal = np.tile(signal, TILE_COPIES)
    cache[key] = (signal, fs, lead)
    return cache[key]


def run_model(model_name: str, limit: int = 0) -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "predictions").mkdir(exist_ok=True)
    import torch
    torch.set_num_threads(2)
    fit = load_fit()
    model = build_model(model_name)
    if hasattr(model, "_load"):
        model._load()
    elif hasattr(model, "_get_codec"):
        model._get_codec()

    windows = list(csv.DictReader((OUT / "windows.csv").open(newline="", encoding="utf-8")))
    if limit:
        windows = windows[:limit]
    cache = {}
    predictions = []
    started = time.perf_counter()
    for index, row in enumerate(windows, 1):
        try:
            signal, fs, lead = _load_signal(row, cache)
            start = int(round(float(row["window_start_ms"]) * fs / 1000.0))
            end = start + int(round(WINDOW_MS * fs / 1000.0))
            window = signal[start:end]
            if window.size < int(0.9 * WINDOW_MS * fs / 1000.0):
                continue
            with torch.inference_mode():
                features = model.predict(window, fs, lead)
            for feature in features:
                if feature.feature == "R_peak":
                    global_ms = float(row["window_start_ms"]) + float(feature.time_ms)
                    predictions.append({
                        "window_id": row["window_id"], "model": model_name,
                        "event_type": "R_peak", "local_ms": float(feature.time_ms),
                        "global_ms": global_ms, "onset_ms": "", "offset_ms": "",
                        "peak_ms": global_ms, "center_ms": global_ms,
                        "confidence": "" if feature.confidence is None else float(feature.confidence),
                    })
            for onset, offset, confidence in qrs_pairs_from_features(features):
                global_on = float(row["window_start_ms"]) + onset
                global_off = float(row["window_start_ms"]) + offset
                duration = offset - onset
                peak = global_on + alpha_for(lead, fit) * duration
                predictions.append({
                    "window_id": row["window_id"], "model": model_name,
                    "event_type": "QRS", "local_ms": onset,
                    "global_ms": (global_on + global_off) / 2.0,
                    "onset_ms": global_on, "offset_ms": global_off,
                    "peak_ms": peak, "center_ms": (global_on + global_off) / 2.0,
                    "confidence": "" if confidence is None else float(confidence),
                })
        except Exception as exc:
            predictions.append({
                "window_id": row["window_id"], "model": model_name,
                "event_type": "ERROR", "local_ms": "", "global_ms": "",
                "onset_ms": "", "offset_ms": "", "peak_ms": "", "center_ms": "",
                "confidence": "", "error": str(exc),
            })
        if index % 100 == 0:
            print(f"{model_name}: {index}/{len(windows)} windows "
                  f"({time.perf_counter() - started:.1f}s)", flush=True)

    path = OUT / "predictions" / f"{model_name}.csv"
    fieldnames = ["window_id", "model", "event_type", "local_ms", "global_ms",
                  "onset_ms", "offset_ms", "peak_ms", "center_ms", "confidence", "error"]
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(predictions)
    print(json.dumps({
        "model": model_name, "windows": len(windows),
        "predictions": len(predictions), "seconds": round(time.perf_counter() - started, 1),
        "path": str(path),
    }, indent=2))
    return 0


def run_variable() -> int:
    """OpenECG native variable-length context sweep.

    The same target is presented in 5, 10, 20 and 30 s inputs.  This checks
    whether OpenECG's variable-length mode changes detection/localisation
    relative to the fixed 10 s arm.
    """
    OUT.mkdir(parents=True, exist_ok=True)
    import torch
    torch.set_num_threads(2)
    model = build_model("openecg")
    if hasattr(model, "_get_codec"):
        model._get_codec()
    targets = list(csv.DictReader((OUT / "targets.csv").open(newline="", encoding="utf-8")))
    windows = list(csv.DictReader((OUT / "windows.csv").open(newline="", encoding="utf-8")))
    target_refs = {}
    for row in windows:
        key = (row["arm"], row["dataset"], row["target_id"])
        target_refs[key] = row
    cache = {}
    rows = []
    for index, target in enumerate(targets, 1):
        key = (target["arm"], target["dataset"], target["record"], target["lead"])
        if key not in cache:
            if target["arm"] == "long":
                if target["dataset"] == "mitdb":
                    signal, fs, lead, _ = ds.mit_signal_reference(target["record"])
                else:
                    signal, fs, lead, _ = ds.incart_signal_reference(target["record"])
            else:
                if target["dataset"] == "ludb":
                    signal, fs, lead = ds.ludb_signal(target["record"], "ii")
                else:
                    split, _, name = target["record"].partition(":")
                    isp_row = next(
                        (item for item in ds.isp_rows()
                         if item["split"] == split and item["file_name"] == name),
                        None,
                    )
                    if isp_row is None:
                        continue
                    signal, fs, lead = ds.isp_signal(isp_row, "ii", units="native")
                signal = np.tile(signal, TILE_COPIES)
            cache[key] = (signal, fs, lead)
        signal, fs, lead = cache[key]
        target_global = float(target["target_ms"])
        ref_row = target_refs.get((target["arm"], target["dataset"], target["target_id"]))
        target_onset = float(ref_row["target_onset_ms"]) if ref_row and ref_row["target_onset_ms"] else None
        target_offset = float(ref_row["target_offset_ms"]) if ref_row and ref_row["target_offset_ms"] else None
        buffer_ms = signal.size * 1000.0 / fs
        for context_s in (5, 10, 20, 30):
            context_ms = context_s * 1000.0
            start_ms = target_global - context_ms / 2.0
            start_ms = max(0.0, min(start_ms, buffer_ms - context_ms))
            if start_ms < 0 or start_ms + context_ms > buffer_ms:
                continue
            start = int(round(start_ms * fs / 1000.0))
            end = start + int(round(context_ms * fs / 1000.0))
            window = signal[start:end]
            try:
                with torch.inference_mode():
                    features = model.predict(window, fs, lead)
            except Exception:
                rows.append({
                    "model": "openecg", "arm": target["arm"], "dataset": target["dataset"],
                    "target_id": target["target_id"], "context_s": context_s,
                    "target_hit": 0, "strict_hit": 0,
                    "center_error_ms": "", "onset_error_ms": "", "offset_error_ms": "",
                    "status": "error",
                })
                continue
            peaks = []
            qrs = []
            for feature in features:
                if feature.feature == "R_peak":
                    peaks.append(float(feature.time_ms) + start_ms)
            for on, off, confidence in qrs_pairs_from_features(features):
                g_on = on + start_ms
                g_off = off + start_ms
                qrs.append((g_on, g_off))
            hit = False
            strict = False
            center_error = None
            onset_error = None
            offset_error = None
            if target["arm"] == "long":
                candidates = peaks + [(on + off) / 2.0 for on, off in qrs]
                if candidates:
                    center_error = min(abs(value - target_global) for value in candidates)
                    hit = center_error <= RPEAK_TOL_MS
            else:
                if qrs and target_onset is not None and target_offset is not None:
                    center = (target_onset + target_offset) / 2.0
                    best = min(qrs, key=lambda pair: abs((pair[0] + pair[1]) / 2.0 - center))
                    center_error = abs((best[0] + best[1]) / 2.0 - center)
                    hit = center_error <= RPEAK_TOL_MS
                    onset_error = abs(best[0] - target_onset)
                    offset_error = abs(best[1] - target_offset)
                    strict = onset_error <= BOUNDARY_TOL_MS and offset_error <= BOUNDARY_TOL_MS
            rows.append({
                "model": "openecg", "arm": target["arm"], "dataset": target["dataset"],
                "target_id": target["target_id"], "context_s": context_s,
                "target_hit": int(hit), "strict_hit": int(strict),
                "center_error_ms": center_error if center_error is not None else "",
                "onset_error_ms": onset_error if onset_error is not None else "",
                "offset_error_ms": offset_error if offset_error is not None else "",
                "status": "ok",
            })
        if index % 20 == 0:
            print(f"openecg-variable: {index}/{len(targets)} targets", flush=True)
    with (OUT / "variable_context.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    grouped = defaultdict(list)
    for row in rows:
        grouped[(row["arm"], row["dataset"], row["context_s"])].append(row)
    summary = []
    for (arm, dataset, context_s), items in sorted(grouped.items()):
        n = len(items)
        center = [float(r["center_error_ms"]) for r in items if r["center_error_ms"] != ""]
        onset = [float(r["onset_error_ms"]) for r in items if r["onset_error_ms"] != ""]
        offset = [float(r["offset_error_ms"]) for r in items if r["offset_error_ms"] != ""]
        summary.append({
            "model": "openecg", "arm": arm, "dataset": dataset, "context_s": context_s,
            "n": n, "target_sensitivity": sum(r["target_hit"] for r in items) / n,
            "strict_sensitivity": sum(r["strict_hit"] for r in items) / n,
            "center_mae_ms": float(np.mean(center)) if center else "",
            "onset_mae_ms": float(np.mean(onset)) if onset else "",
            "offset_mae_ms": float(np.mean(offset)) if offset else "",
        })
    with (OUT / "variable_summary.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(summary[0]))
        writer.writeheader()
        writer.writerows(summary)
    print(json.dumps({"rows": len(rows), "summary": summary}, indent=2))
    return 0


def evaluate() -> int:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    windows = {row["window_id"]: row for row in
               csv.DictReader((OUT / "windows.csv").open(newline="", encoding="utf-8"))}
    references = defaultdict(lambda: defaultdict(list))
    for row in csv.DictReader((OUT / "references.csv").open(newline="", encoding="utf-8")):
        references[row["window_id"]][row["event_type"]].append(row)
    predictions = defaultdict(lambda: defaultdict(list))
    for model in MODELS:
        path = OUT / "predictions" / f"{model}.csv"
        if not path.exists():
            continue
        for row in csv.DictReader(path.open(newline="", encoding="utf-8")):
            predictions[model][row["window_id"]].append(row)

    per_position = []
    target_consistency = defaultdict(lambda: defaultdict(list))
    for model, by_window in predictions.items():
        for wid, preds in by_window.items():
            row = windows.get(wid)
            if not row:
                continue
            arm = row["arm"]
            target_peak = float(row["target_peak_ms"]) if row["target_peak_ms"] else None
            target_onset = float(row["target_onset_ms"]) if row["target_onset_ms"] else None
            target_offset = float(row["target_offset_ms"]) if row["target_offset_ms"] else None
            ref = references.get(wid, {})

            target_hit = False
            strict_hit = False
            center_error = None
            onset_error = None
            offset_error = None
            confidence = None
            matched_pred = None

            if arm == "long":
                candidates = [p for p in preds if p["event_type"] in {"R_peak", "QRS"}]
                best = None
                for pred in candidates:
                    value = float(pred["peak_ms"]) if pred["peak_ms"] else float(pred["center_ms"])
                    delta = abs(value - target_peak)
                    if delta <= RPEAK_TOL_MS and (best is None or delta < best[0]):
                        best = (delta, pred, value)
                if best is not None:
                    target_hit = True
                    center_error = best[0]
                    matched_pred = best[1]
                    if best[1]["confidence"] != "":
                        confidence = float(best[1]["confidence"])
            else:
                candidates = [p for p in preds if p["event_type"] == "QRS"]
                best = None
                for pred in candidates:
                    center = float(pred["center_ms"])
                    delta = abs(center - ((target_onset + target_offset) / 2.0))
                    if delta <= RPEAK_TOL_MS and (best is None or delta < best[0]):
                        best = (delta, pred, center)
                if best is not None:
                    target_hit = True
                    matched_pred = best[1]
                    center_error = best[0]
                    onset_error = abs(float(matched_pred["onset_ms"]) - target_onset)
                    offset_error = abs(float(matched_pred["offset_ms"]) - target_offset)
                    strict_hit = onset_error <= BOUNDARY_TOL_MS and offset_error <= BOUNDARY_TOL_MS
                    if matched_pred["confidence"] != "":
                        confidence = float(matched_pred["confidence"])

            # FPR: unmatched predicted events in the window.
            ref_events = ref.get("R_peak" if arm == "long" else "QRS", [])
            ref_times = [float(item["global_ms"]) for item in ref_events]
            fp = 0
            for pred in preds:
                if pred["event_type"] == "ERROR":
                    continue
                value = float(pred["peak_ms"]) if arm == "long" and pred["peak_ms"] else float(pred["center_ms"])
                if not ref_times or min(abs(value - t) for t in ref_times) > RPEAK_TOL_MS:
                    fp += 1
            per_position.append({
                "model": model, "arm": arm, "dataset": row["dataset"],
                "position_s": float(row["position_s"]), "window_id": wid,
                "target_id": row["target_id"],
                "target_hit": int(target_hit), "strict_hit": int(strict_hit),
                "center_error_ms": center_error if center_error is not None else "",
                "onset_error_ms": onset_error if onset_error is not None else "",
                "offset_error_ms": offset_error if offset_error is not None else "",
                "confidence": confidence if confidence is not None else "",
                "fp": fp, "window_seconds": WINDOW_MS / 1000.0,
                "seam_distance_ms": row["seam_distance_ms"],
            })
            if target_hit and matched_pred is not None:
                value = float(matched_pred["peak_ms"]) if arm == "long" and matched_pred["peak_ms"] else float(matched_pred["center_ms"])
                key = f"{model}|{arm}|{row['dataset']}|{row['target_id']}"
                target_consistency[key][row["position_s"]].append(value)

    # Aggregate by model/arm/dataset/position.
    grouped = defaultdict(list)
    for row in per_position:
        grouped[(row["model"], row["arm"], row["dataset"], row["position_s"])].append(row)
    metrics = []
    for (model, arm, dataset, position), rows in sorted(grouped.items(), key=lambda x: (x[0][0], x[0][1], x[0][2], x[0][3])):
        n = len(rows)
        hits = sum(r["target_hit"] for r in rows)
        strict = sum(r["strict_hit"] for r in rows)
        fps = sum(r["fp"] for r in rows)
        center_errors = [float(r["center_error_ms"]) for r in rows if r["center_error_ms"] != ""]
        onset_errors = [float(r["onset_error_ms"]) for r in rows if r["onset_error_ms"] != ""]
        offset_errors = [float(r["offset_error_ms"]) for r in rows if r["offset_error_ms"] != ""]
        confidences = [float(r["confidence"]) for r in rows if r["confidence"] != ""]
        metrics.append({
            "model": model, "arm": arm, "dataset": dataset, "position_s": position,
            "n": n, "target_sensitivity": hits / n if n else None,
            "strict_sensitivity": strict / n if n else None,
            "fp_per_window": fps / n if n else None,
            "fp_per_min": (fps / n) * (60.0 / (WINDOW_MS / 1000.0)) if n else None,
            "center_mae_ms": float(np.mean(center_errors)) if center_errors else "",
            "onset_mae_ms": float(np.mean(onset_errors)) if onset_errors else "",
            "offset_mae_ms": float(np.mean(offset_errors)) if offset_errors else "",
            "confidence_mean": float(np.mean(confidences)) if confidences else "",
            "confidence_median": float(np.median(confidences)) if confidences else "",
        })
    with (OUT / "metrics_by_position.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(metrics[0]))
        writer.writeheader()
        writer.writerows(metrics)

    # Timestamp consistency.
    consistency_rows = []
    for key, positions in target_consistency.items():
        model, arm, dataset, target_id = key.split("|", 3)
        values = [v for items in positions.values() for v in items]
        if len(values) < 2:
            continue
        consistency_rows.append({
            "model": model, "arm": arm, "dataset": dataset, "target_id": target_id,
            "n_positions": len(values), "std_ms": float(np.std(values)),
            "range_ms": float(max(values) - min(values)),
            "mean_ms": float(np.mean(values)),
        })
    with (OUT / "timestamp_consistency.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(consistency_rows[0]) if consistency_rows else ["model"])
        if consistency_rows:
            writer.writeheader()
            writer.writerows(consistency_rows)

    # Boundary context: compare edge positions to centre.
    def localisation_mae(row):
        if row["arm"] == "tiled" and row["onset_mae_ms"] != "" and row["offset_mae_ms"] != "":
            return (float(row["onset_mae_ms"]) + float(row["offset_mae_ms"])) / 2.0
        if row["center_mae_ms"] != "":
            return float(row["center_mae_ms"])
        return None

    def contiguous_centre_run(positions, safe):
        ordered = sorted(positions)
        runs = []
        current = []
        for value in ordered:
            if value in safe:
                current.append(value)
            else:
                if current:
                    runs.append(current)
                    current = []
        if current:
            runs.append(current)
        if not runs:
            return []
        containing = [run for run in runs if run[0] <= 5.0 <= run[-1]]
        return max(containing or runs, key=len)

    context_rows = []
    for model in MODELS:
        for arm in ("long", "tiled"):
            for dataset in ("mitdb", "incart", "ludb", "isp"):
                rows = [m for m in metrics if m["model"] == model and m["arm"] == arm and m["dataset"] == dataset]
                if not rows:
                    continue
                centre = [m for m in rows if 4.0 <= float(m["position_s"]) <= 6.0 and m["target_sensitivity"] is not None]
                if not centre:
                    continue
                centre_sens = float(np.mean([float(m["target_sensitivity"]) for m in centre]))
                centre_values = [localisation_mae(m) for m in centre]
                centre_values = [v for v in centre_values if v is not None]
                centre_mae = float(np.mean(centre_values)) if centre_values else None
                positions = [float(m["position_s"]) for m in rows]
                safe_sens = set()
                safe_mae = set()
                safe_both = set()
                for m in rows:
                    if m["target_sensitivity"] is None:
                        continue
                    p = float(m["position_s"])
                    sens_ok = float(m["target_sensitivity"]) >= 0.95 * centre_sens
                    value = localisation_mae(m)
                    mae_ok = value is not None and (
                        value <= max(1.2 * centre_mae, 20.0)
                        if centre_mae is not None else False
                    )
                    if sens_ok:
                        safe_sens.add(p)
                    if mae_ok:
                        safe_mae.add(p)
                    if sens_ok and mae_ok:
                        safe_both.add(p)

                def margin_for(safe, fallback=5.0):
                    run = contiguous_centre_run(positions, safe)
                    if not run:
                        return fallback
                    return max(run[0], WINDOW_MS / 1000.0 - run[-1])

                sens_margin = margin_for(safe_sens)
                mae_margin = margin_for(safe_mae)
                margin = max(sens_margin, mae_margin)
                context_rows.append({
                    "model": model, "arm": arm, "dataset": dataset,
                    "centre_sensitivity": centre_sens,
                    "centre_mae_ms": centre_mae if centre_mae is not None else "",
                    "sensitivity_margin_s": sens_margin,
                    "localisation_margin_s": mae_margin,
                    "required_margin_s": margin,
                    "recommended_overlap_s": 2.0 * margin + 0.3,
                })
    with (OUT / "boundary_context_summary.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(context_rows[0]) if context_rows else ["model"])
        if context_rows:
            writer.writeheader()
            writer.writerows(context_rows)

    # Figures: position curves.
    FIG.mkdir(parents=True, exist_ok=True)
    for model in MODELS:
        for arm, datasets in (("long", ("mitdb", "incart")), ("tiled", ("ludb", "isp"))):
            fig, axes = plt.subplots(2, 1, figsize=(9, 6), sharex=True)
            for dataset in datasets:
                rows = [m for m in metrics if m["model"] == model and m["arm"] == arm and m["dataset"] == dataset]
                if not rows:
                    continue
                x = [m["position_s"] for m in rows]
                axes[0].plot(x, [m["target_sensitivity"] for m in rows], marker="o", label=dataset)
                axes[1].plot(x, [m["center_mae_ms"] if m["center_mae_ms"] != "" else np.nan for m in rows], marker="o", label=dataset)
            axes[0].set_ylabel("Target sensitivity")
            axes[1].set_ylabel("Centre MAE (ms)")
            axes[1].set_xlabel("QRS position in 10 s window (s)")
            for axis in axes:
                handles, labels = axis.get_legend_handles_labels()
                if handles:
                    axis.legend()
                axis.grid(True, alpha=0.3)
            fig.suptitle(f"{model} — {arm} window-position sensitivity")
            fig.tight_layout()
            fig.savefig(FIG / f"{model}_{arm}_position.png", dpi=150)
            plt.close(fig)

    # Representative overlays: same target near 1 s, 5 s and 9 s.
    (FIG / "overlays").mkdir(parents=True, exist_ok=True)
    for model, by_window in predictions.items():
        for arm, datasets in (("long", ("mitdb", "incart")), ("tiled", ("ludb", "isp"))):
            for dataset in datasets:
                rows = [row for row in windows.values()
                        if row["arm"] == arm and row["dataset"] == dataset]
                by_target = defaultdict(list)
                for row in rows:
                    by_target[row["target_id"]].append(row)
                chosen = None
                for target_id, target_rows in by_target.items():
                    positions = {round(float(row["position_s"]), 2): row for row in target_rows}
                    if all(any(abs(p - wanted) < 0.13 for p in positions) for wanted in (1.0, 5.0, 9.0)):
                        chosen = (target_id, positions)
                        break
                if chosen is None:
                    continue
                target_id, positions = chosen
                fig, axes = plt.subplots(3, 1, figsize=(10, 7), sharex=False)
                for axis, wanted in zip(axes, (1.0, 5.0, 9.0)):
                    actual = min(positions, key=lambda p: abs(p - wanted))
                    row = positions[actual]
                    try:
                        signal, fs, lead = _load_signal(row, {})
                        start = int(round(float(row["window_start_ms"]) * fs / 1000.0))
                        end = start + int(round(WINDOW_MS * fs / 1000.0))
                        window = signal[start:end]
                    except Exception:
                        continue
                    t = np.arange(window.size) / fs
                    axis.plot(t, window, color="#333", linewidth=0.7)
                    # reference target
                    if row["target_peak_ms"]:
                        axis.axvline(float(row["target_peak_ms"]) / 1000.0 - float(row["window_start_ms"]) / 1000.0,
                                     color="#2e7d32", linestyle="--", label="reference")
                    if row["target_onset_ms"] and row["target_offset_ms"]:
                        axis.axvspan(
                            float(row["target_onset_ms"]) / 1000.0 - float(row["window_start_ms"]) / 1000.0,
                            float(row["target_offset_ms"]) / 1000.0 - float(row["window_start_ms"]) / 1000.0,
                            color="#2e7d32", alpha=0.15, label="reference QRS",
                        )
                    for pred in by_window.get(row["window_id"], []):
                        if pred["event_type"] not in {"R_peak", "QRS"}:
                            continue
                        if pred["event_type"] == "R_peak":
                            x = float(pred["global_ms"]) / 1000.0 - float(row["window_start_ms"]) / 1000.0
                            axis.axvline(x, color="#c62828", linewidth=1.0)
                        else:
                            on = float(pred["onset_ms"]) / 1000.0 - float(row["window_start_ms"]) / 1000.0
                            off = float(pred["offset_ms"]) / 1000.0 - float(row["window_start_ms"]) / 1000.0
                            axis.axvspan(on, off, color="#1565c0", alpha=0.20)
                    axis.set_ylabel(f"{actual:.2f} s")
                    axis.set_xlim(0, WINDOW_MS / 1000.0)
                axes[-1].set_xlabel("Time in window (s)")
                fig.suptitle(f"{model} — {arm}/{dataset} — target {target_id}")
                fig.tight_layout()
                fig.savefig(FIG / "overlays" / f"{model}_{arm}_{dataset}.png", dpi=150)
                plt.close(fig)

    summary = {
        "windows": len(windows),
        "models": list(predictions),
        "metrics_rows": len(metrics),
        "context": context_rows,
        "output": str(OUT),
    }
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")

    lines = [
        "# Model window-position sensitivity benchmark",
        "",
        "Measures the same annotated QRS/beat at different positions inside a 10 s input.",
        "",
        "## Arms",
        "",
        "- **long**: MIT-BIH / INCART 30 min records; the same beat is slid through a 10 s window without padding.",
        "- **tiled**: LUDB / ISP 10 s records; `[S, S, S]` periodic tiling, target selected from 3–7 s so the join is at least 3 s away.",
        "",
        "## Boundary context and recommended overlap",
        "",
        "| Model | Arm | Dataset | Centre sensitivity | Sensitivity margin | Localisation margin | Required margin | Recommended overlap |",
        "|---|---|---|---:|---:|---:|---:|---:|",
    ]
    for row in context_rows:
        lines.append(
            f"| {row['model']} | {row['arm']} | {row['dataset']} | "
            f"{float(row['centre_sensitivity']):.3f} | "
            f"{float(row['sensitivity_margin_s']):.2f} s | "
            f"{float(row['localisation_margin_s']):.2f} s | "
            f"{float(row['required_margin_s']):.2f} s | "
            f"{float(row['recommended_overlap_s']):.2f} s |"
        )
    lines += [
        "",
        "## Position summary",
        "",
        "| Model | Arm | Dataset | Edge sensitivity | Centre sensitivity | Min sensitivity | Max centre MAE |",
        "|---|---|---|---:|---:|---:|---:|",
    ]
    for model in MODELS:
        for arm, datasets in (("long", ("mitdb", "incart")), ("tiled", ("ludb", "isp"))):
            for dataset in datasets:
                rows = [m for m in metrics if m["model"] == model and m["arm"] == arm and m["dataset"] == dataset]
                if not rows:
                    continue
                edge = [float(m["target_sensitivity"]) for m in rows
                        if m["target_sensitivity"] is not None and (float(m["position_s"]) <= 1.0 or float(m["position_s"]) >= 9.0)]
                centre = [float(m["target_sensitivity"]) for m in rows
                          if m["target_sensitivity"] is not None and 4.0 <= float(m["position_s"]) <= 6.0]
                maes = [float(m["center_mae_ms"]) for m in rows if m["center_mae_ms"] != ""]
                lines.append(
                    f"| {model} | {arm} | {dataset} | "
                    f"{np.mean(edge):.3f} | {np.mean(centre):.3f} | "
                    f"{min(float(m['target_sensitivity']) for m in rows if m['target_sensitivity'] is not None):.3f} | "
                    f"{max(maes) if maes else float('nan'):.2f} |"
                )
    variable_path = OUT / "variable_summary.csv"
    if variable_path.exists():
        variable_rows = list(csv.DictReader(variable_path.open(newline="", encoding="utf-8")))
        lines += [
            "",
            "## OpenECG variable-length context control",
            "",
            "| Arm | Dataset | Context | Target sensitivity | Centre MAE |",
            "|---|---|---:|---:|---:|",
        ]
        for row in variable_rows:
            lines.append(
                f"| {row['arm']} | {row['dataset']} | {row['context_s']} s | "
                f"{float(row['target_sensitivity']):.3f} | "
                f"{float(row['center_mae_ms']):.2f} |"
            )
    lines += [
        "",
        "## Files",
        "",
        "- `metrics_by_position.csv`",
        "- `timestamp_consistency.csv`",
        "- `boundary_context_summary.csv`",
        "- `variable_summary.csv` (OpenECG variable-length control)",
        "- `figures/window_position_benchmark/`",
        "",
        "All row-level outputs remain local-only where required.",
    ]
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    p_prepare = sub.add_parser("prepare")
    p_prepare.add_argument("--records-per-dataset", type=int, default=20)
    p_prepare.add_argument("--targets-per-record", type=int, default=1)
    p_prepare.add_argument("--datasets", default="mitdb,incart,ludb,isp")
    p_run = sub.add_parser("run")
    p_run.add_argument("--model", required=True, choices=MODELS)
    p_run.add_argument("--limit", type=int, default=0)
    sub.add_parser("run-variable")
    sub.add_parser("evaluate")
    args = parser.parse_args()
    if args.command == "prepare":
        datasets = [item for item in args.datasets.split(",") if item]
        return prepare(args.records_per_dataset, args.targets_per_record, datasets)
    if args.command == "run":
        return run_model(args.model, args.limit)
    if args.command == "run-variable":
        return run_variable()
    if args.command == "evaluate":
        return evaluate()
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
