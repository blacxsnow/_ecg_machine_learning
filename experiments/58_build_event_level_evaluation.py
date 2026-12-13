#!/usr/bin/env python3
"""Build the per-record x per-lead x per-model evaluation dataset.

Reads the existing inference cache (the all-model/all-lead run and the
per-unit PTB-XL/MIMIC run), rebuilds reference events from annotations,
matches predictions one-to-one with the shared optimal matcher, and writes
event-level tables plus unit metrics.

No consensus or weighting is applied. OpenECG retains both streams.

Usage:
    python experiments/58_build_event_level_evaluation.py run
    python experiments/58_build_event_level_evaluation.py run --datasets ludb --max-records 2
"""

from __future__ import annotations

import argparse
import csv
import glob
import hashlib
import importlib.util
import json
import re
import shutil
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
import polars as pl
import wfdb

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from ecg_ml.feature_bench import datasets as ds  # noqa: E402
from ecg_ml.feature_bench.metrics import match_pairs  # noqa: E402

SPEC = importlib.util.spec_from_file_location(
    "allmodel56", PROJECT_ROOT / "experiments/56_all_model_all_lead.py")
M56 = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(M56)

OUT = PROJECT_ROOT / "results/tables/per_unit_evaluation"
CACHE = M56.CACHE
PER_UNIT_CACHE = CACHE / "per_unit"
LOCAL = OUT / "local_only"
MATCH_MS = 100.0
_MIMIC_EVAL = None
_PTBXL = None


def mimic_eval_rows():
    global _MIMIC_EVAL
    if _MIMIC_EVAL is None:
        _MIMIC_EVAL = {row["cohort_id"]: row for row in M56.mimic_eval_manifest()}
    return _MIMIC_EVAL


def ptbxl_rows():
    global _PTBXL
    if _PTBXL is None:
        _PTBXL = {str(row["ecg_id"]): row for row in M56.ptbxl_manifest()}
    return _PTBXL

CORE = ("wfdb_xqrs", "neurokit2", "openecg", "yolo1d", "semiseg")
STREAMS = {
    "wfdb_xqrs": ("rpeak",),
    "neurokit2": ("rpeak",),
    "openecg": ("rpeak", "qrs_estimate"),
    "yolo1d": ("qrs_estimate",),
    "semiseg": ("qrs_estimate",),
}
PRIMARY_OPENECG = {
    "ludb": "qrs_estimate", "mitdb": "rpeak", "incart": "rpeak",
    "isp": "qrs_estimate", "mimic_eval": "qrs_estimate", "ptbxl": "qrs_estimate",
}
LEADS = ("I", "II", "III", "aVR", "aVL", "aVF", "V1", "V2", "V3", "V4", "V5", "V6")
DATASET_REFERENCE = {
    "ludb": "human_qrs_apex", "mitdb": "human_beat_annotation",
    "incart": "human_beat_annotation", "isp": "derived_qrs_centre",
    "mimic_eval": "machine_rr", "ptbxl": "12sl_hr",
}


def standard_lead(name: str) -> str:
    key = str(name).strip().lower()
    mapping = {
        "mlii": "II", "ml ii": "II", "i": "I", "ii": "II", "iii": "III",
        "avr": "aVR", "avl": "aVL", "avf": "aVF",
        "v1": "V1", "v2": "V2", "v3": "V3", "v4": "V4", "v5": "V5", "v6": "V6",
    }
    return mapping.get(key, str(name).strip())


def unit_id(dataset: str, record: str, lead: str, model: str, stream: str) -> str:
    raw = f"{dataset}|{record}|{lead}|{model}|{stream}"
    return hashlib.sha1(raw.encode()).hexdigest()[:16]


def cache_root(dataset: str) -> Path:
    return PER_UNIT_CACHE if dataset in {"mimic_eval", "ptbxl"} else CACHE


def read_dataset_cache(dataset: str):
    root = cache_root(dataset)
    calls = pl.concat([pl.read_parquet(p) for p in sorted(root.glob(f"calls_{dataset}_*.parquet"))])
    calls = calls.filter(pl.col("model").is_in(CORE))
    events = pl.concat([pl.read_parquet(p) for p in sorted(root.glob(f"events_{dataset}_*.parquet"))])
    events = events.filter(pl.col("model").is_in(CORE))
    call_map = {(r["record"], int(r["offset_s"]), r["lead"], r["model"]): r
                for r in calls.iter_rows(named=True)}
    event_map = defaultdict(list)
    for r in events.iter_rows(named=True):
        event_map[(r["record"], int(r["offset_s"]), r["lead"], r["model"], r["kind"])].append(
            float(r["time_ms"]))
    for key in event_map:
        event_map[key].sort()
    provenance = {}
    path = root / "provenance.json"
    if path.exists():
        provenance = json.loads(path.read_text())
    return call_map, event_map, provenance


def parse_record(dataset: str, record: str):
    if dataset in {"mitdb", "incart"}:
        base, _, offset = record.partition("@")
        return base, float(offset.rstrip("s"))
    return record, 0.0


def load_signal_bundle(dataset: str, record: str):
    """Return lead original -> dict(signal, fs, units, scale, split, repair, path)."""
    base, offset = parse_record(dataset, record)
    if dataset == "ludb":
        path = PROJECT_ROOT / "datasets/lobachevsky-university-electrocardiography-database-1.0.1/data" / base
        handle = wfdb.rdrecord(str(path))
        units = [str(u).strip() for u in (handle.units or [])]
        return {str(name).strip(): {"signal": handle.p_signal[:, i].astype(float),
                                    "fs": float(handle.fs),
                                    "units": units[i] if i < len(units) else "",
                                    "scale": 1.0, "split": "test", "repair": "none",
                                    "path": str(path)}
                for i, name in enumerate(handle.sig_name)}
    if dataset in {"mitdb", "incart"}:
        root = (PROJECT_ROOT / "datasets/mit-bih-arrhythmia-database-1.0.0") if dataset == "mitdb" \
            else (PROJECT_ROOT / "datasets/incartdb-1.0.0/files")
        path = root / base
        handle = wfdb.rdrecord(str(path))
        fs = float(handle.fs)
        a = int(round(offset * fs))
        b = a + int(round(10.0 * fs))
        units = [str(u).strip() for u in (handle.units or [])]
        return {str(name).strip(): {"signal": handle.p_signal[a:b, i].astype(float),
                                    "fs": fs, "units": units[i] if i < len(units) else "",
                                    "scale": 1.0, "split": dataset, "repair": "none",
                                    "path": str(path)}
                for i, name in enumerate(handle.sig_name)}
    if dataset == "isp":
        row = next(r for r in ds.isp_rows()
                   if f"{r['split']}:{r['file_name']}" == record)
        path = (ds.ISP_ROOT / ("train_data" if row["split"] == "train" else "test_data")
                / str(row["file_name"]))
        handle = wfdb.rdrecord(str(path))
        units = [str(u).strip() for u in (handle.units or [])]
        return {str(name).strip().lower(): {
            "signal": handle.p_signal[:, i].astype(float) * ds.isp_lead_scale(units, i),
            "fs": float(handle.fs), "units": units[i] if i < len(units) else "",
            "scale": ds.isp_lead_scale(units, i), "split": row["split"],
            "repair": "unit_scale" if ds.isp_lead_scale(units, i) != 1.0 else "none",
            "path": str(path)} for i, name in enumerate(handle.sig_name)}
    if dataset == "mimic_eval":
        row = mimic_eval_rows()[record]
        path = M56.MIMIC / row["path"]
        handle = wfdb.rdrecord(str(path))
        units = [str(u).strip() for u in (handle.units or [])]
        return {str(name).strip(): {"signal": handle.p_signal[:int(round(10.0 * handle.fs)), i].astype(float),
                                    "fs": float(handle.fs),
                                    "units": units[i] if i < len(units) else "",
                                    "scale": 1.0, "split": "cohort", "repair": "truncate_10s",
                                    "path": str(path)} for i, name in enumerate(handle.sig_name)}
    if dataset == "ptbxl":
        row = ptbxl_rows()[str(record)]
        path = M56.PTBXL / row["filename_hr"]
        handle = wfdb.rdrecord(str(path))
        units = [str(u).strip() for u in (handle.units or [])]
        return {str(name).strip(): {"signal": handle.p_signal[:int(round(10.0 * handle.fs)), i].astype(float),
                                    "fs": float(handle.fs),
                                    "units": units[i] if i < len(units) else "",
                                    "scale": 1.0, "split": str(row["strat_fold"]), "repair": "none",
                                    "path": str(path)} for i, name in enumerate(handle.sig_name)}
    raise ValueError(dataset)


def reference_events(dataset: str, record: str, lead_std: str):
    """Return (events, reference_type, manifest_hr, zone_ms).

    ``events`` is a sorted list of ``(time_ms, sample, label, onset, offset)``.
    ``zone_ms`` is the annotated analysis window; predictions outside it are
    reported separately rather than counted as false positives.
    """
    base, offset = parse_record(dataset, record)
    if dataset == "ludb":
        lead = None
        for name in ds.LUDB_LEADS:
            if standard_lead(name) == lead_std:
                lead = name
                break
        if lead is None:
            return [], "human_qrs_apex", None, (0.0, 10000.0)
        reference = ds.ludb_reference(base, lead)
        times = sorted(float(t) for t in reference.rpeaks_ms)
        fs = float(reference.fs)
        return ([(t, int(round(t * fs / 1000.0)), "QRS_apex", None, None) for t in times],
                "human_qrs_apex", None, tuple(float(v) for v in reference.zone_ms))
    if dataset in {"mitdb", "incart"}:
        root = (PROJECT_ROOT / "datasets/mit-bih-arrhythmia-database-1.0.0") if dataset == "mitdb" \
            else (PROJECT_ROOT / "datasets/incartdb-1.0.0/files")
        fs = 360.0 if dataset == "mitdb" else 257.0
        ann = wfdb.rdann(str(root / base), "atr")
        start = offset * 1000.0
        rows = []
        for sample, symbol in zip(ann.sample, ann.symbol):
            if symbol not in ds.BEAT_SYMBOLS:
                continue
            time_ms = sample * 1000.0 / fs
            if start <= time_ms < start + 10000.0:
                rows.append((time_ms - start, int(sample - round(start * fs / 1000.0)), str(symbol),
                             None, None))
        rows.sort(key=lambda item: item[0])
        return rows, "human_beat_annotation", None, (0.0, 10000.0)
    if dataset == "isp":
        row = next(r for r in ds.isp_rows() if f"{r['split']}:{r['file_name']}" == record)
        reference = ds.isp_reference(row, "ii")
        onsets = reference.waves.get("QRS_onset", [])
        offsets = reference.waves.get("QRS_offset", [])
        pooled = float(M56.load_alpha()["pooled_median"])
        rows = []
        for onset, offset in zip(onsets, offsets):
            centre = onset + pooled * (offset - onset)
            rows.append((centre, int(round(centre * reference.fs / 1000.0)), "QRS_centre",
                         onset, offset))
        rows.sort(key=lambda item: item[0])
        return rows, "derived_qrs_centre", None, tuple(float(v) for v in reference.zone_ms)
    if dataset == "mimic_eval":
        row = mimic_eval_rows()[record]
        return [], "machine_rr", float(row["ref_hr"]), (0.0, 10000.0)
    if dataset == "ptbxl":
        row = ptbxl_rows()[str(record)]
        return [], "12sl_hr", float(row["ref_hr"]), (0.0, 10000.0)
    raise ValueError(dataset)


def hr_stats(times):
    values = np.sort(np.asarray(times, dtype=float))
    out = {"n": int(values.size)}
    if values.size >= 2:
        rr = np.diff(values) / 1000.0
        rr = rr[(rr > 0.2) & (rr < 4.0)]
        if rr.size:
            out.update({"median": float(60.0 / np.median(rr)),
                        "trace": float(np.mean(60.0 / rr)),
                        "low": float(60.0 / np.max(rr)),
                        "high": float(60.0 / np.min(rr))})
    return out


def signal_quality(signal, fs, units, scale, split, repair):
    values = np.asarray(signal, dtype=float)
    finite = values[np.isfinite(values)]
    if finite.size:
        p1, p99 = np.percentile(finite, [1, 99])
        qc = {"p2p": float(np.ptp(finite)), "rms": float(np.sqrt(np.mean(finite ** 2))),
              "max_abs": float(np.max(np.abs(finite))), "p1": float(p1), "p99": float(p99),
              "median": float(np.median(finite))}
    else:
        qc = {key: None for key in ("p2p", "rms", "max_abs", "p1", "p99", "median")}
    qc.update({"nonfinite_samples": int(values.size - finite.size),
               "flatline_fraction": M56.flatline_run_fraction(values, fs)})
    return qc


def iter_records(dataset: str, max_records: int | None):
    if dataset == "ludb":
        records = M56.ludb_records()
    elif dataset == "mitdb":
        records = [f"{record}@{offset}s" for record in ds.mit_records()
                   for offset in M56.OFFSETS_S]
    elif dataset == "incart":
        records = [f"{record}@{offset}s" for record in ds.incart_records()
                   for offset in M56.OFFSETS_S]
    elif dataset == "isp":
        records = [f"{row['split']}:{row['file_name']}" for row in ds.isp_rows()]
    elif dataset == "mimic_eval":
        records = list(mimic_eval_rows())
    elif dataset == "ptbxl":
        records = list(ptbxl_rows())
    else:
        raise ValueError(dataset)
    return records[:max_records] if max_records else records


def dataset_dir(dataset: str) -> Path:
    base = LOCAL if dataset in {"isp", "mimic_eval"} else OUT
    path = base / dataset
    path.mkdir(parents=True, exist_ok=True)
    return path


def write_parts(directory: Path, name: str, rows: list[dict], size: int = 100_000):
    if not rows:
        return []
    paths = []
    for index in range(0, len(rows), size):
        part = directory / f"{name}_{index // size:03d}.parquet"
        pl.DataFrame(rows[index:index + size]).write_parquet(part)
        paths.append(part)
    return paths


def build_dataset(dataset: str, max_records: int | None = None) -> dict:
    call_map, event_map, provenance = read_dataset_cache(dataset)
    records = iter_records(dataset, max_records)
    directory = dataset_dir(dataset)
    if directory.exists():
        shutil.rmtree(directory)
    directory.mkdir(parents=True, exist_ok=True)
    alpha = M56.load_alpha()
    manifest_rows, availability_rows, signal_rows = [], [], []
    unit_rows, reference_rows, predicted_rows, match_rows = [], [], [], []
    hr_rows = []

    for index, record in enumerate(records, 1):
        bundle = load_signal_bundle(dataset, record)
        _, offset = parse_record(dataset, record)
        native, _ = parse_record(dataset, record)
        leads = {standard_lead(name): (name, payload) for name, payload in bundle.items()}
        base, _ = parse_record(dataset, record)
        if dataset in {"mitdb", "incart"}:
            header = wfdb.rdheader(str(
                (PROJECT_ROOT / "datasets/mit-bih-arrhythmia-database-1.0.0" if dataset == "mitdb"
                 else PROJECT_ROOT / "datasets/incartdb-1.0.0/files") / base))
            duration = 10.0
            patient = base if dataset == "mitdb" else ""
            if dataset == "incart":
                for comment in header.comments:
                    match = re.search(r"<patient\s*(\d+)>", comment or "")
                    if match:
                        patient = f"patient{match.group(1)}"
                        break
        else:
            duration = 10.0
            patient = record
        if dataset == "mimic_eval":
            row = mimic_eval_rows()[record]
            patient, split = row["subject_id"], "cohort"
        elif dataset == "ptbxl":
            row = ptbxl_rows()[str(record)]
            patient, split = row["patient_id"], str(row["strat_fold"])
        elif dataset == "isp":
            split = record.split(":", 1)[0]
        else:
            split = "test" if dataset == "ludb" else dataset

        manifest_rows.append({"dataset": dataset, "evaluation_record_id": record,
                              "native_record": native, "patient_id": patient,
                              "window_start_s": offset, "duration_s": duration,
                              "n_leads_available": len(leads), "split": split,
                              "reference_type": DATASET_REFERENCE[dataset],
                              "reference_hr": (mimic_eval_rows()[record]["ref_hr"]
                                               if dataset == "mimic_eval" else
                                               ptbxl_rows()[str(record)]["ref_hr"]
                                               if dataset == "ptbxl" else ""),
                              "hr_reference_type": DATASET_REFERENCE[dataset],
                              "source_cache": str(cache_root(dataset))})
        for standard in LEADS:
            original = leads[standard][0] if standard in leads else ""
            availability_rows.append({"dataset": dataset, "evaluation_record_id": record,
                                      "lead_standard": standard, "lead_original": original,
                                      "available": standard in leads})

        for standard, (original, payload) in leads.items():
            signal_rows.append({"dataset": dataset, "evaluation_record_id": record,
                                "lead_standard": standard, "lead_original": original,
                                "fs": payload["fs"], "n_samples": int(payload["signal"].size),
                                "units": payload["units"], "unit_scale": payload["scale"],
                                "split": payload["split"], "repair": payload["repair"],
                                **signal_quality(payload["signal"], payload["fs"],
                                                 payload["units"], payload["scale"],
                                                 payload["split"], payload["repair"])})
            refs, reference_type, manifest_hr, zone = reference_events(dataset, record, standard)
            refs = [item for item in refs if zone[0] <= item[0] <= zone[1]]
            ref_times = [item[0] for item in refs]
            ref_hr = None
            if len(ref_times) >= 3:
                ref_hr = hr_stats(ref_times).get("median")
            if ref_hr is None:
                ref_hr = manifest_hr
            ref_ids = [f"{dataset}:{record}:{standard}:r{i}" for i in range(len(refs))]
            for model in CORE:
                for stream in STREAMS[model]:
                    cache_record = base
                    key = (cache_record, int(offset), original, model)
                    call = call_map.get(key)
                    status = call["inference_status"] if call else "missing_call"
                    detail = call["delineation_status"] if call else ""
                    pred_all = sorted(event_map.get(
                        (cache_record, int(offset), original, model, stream), []))
                    window_indices = [i for i, t in enumerate(pred_all) if zone[0] <= t <= zone[1]]
                    window_index = {all_index: k for k, all_index in enumerate(window_indices)}
                    pred_times = [pred_all[i] for i in window_indices]
                    n_outside = len(pred_all) - len(pred_times)
                    uid = unit_id(dataset, record, standard, model, stream)
                    pairs = match_pairs(pred_times, ref_times, MATCH_MS)
                    matched_ref = {r: (c, err) for r, c, err in pairs}
                    matched_pred = {c: (r, err) for r, c, err in pairs}
                    for all_index, time_ms in enumerate(pred_all):
                        pred_index = window_index.get(all_index)
                        pair = matched_pred.get(pred_index) if pred_index is not None else None
                        classification = ("outside_reference_window" if pred_index is None
                                          else "unreferenced" if not refs
                                          else ("TP" if pair else "FP"))
                        predicted_rows.append({"pred_event_id": f"{uid}:p{all_index}",
                                               "unit_id": uid, "dataset": dataset,
                                               "evaluation_record_id": record,
                                               "lead_standard": standard, "model": model,
                                               "stream": stream,
                                               "sample": int(round(time_ms * payload["fs"] / 1000.0)),
                                               "time_ms": time_ms, "confidence": None,
                                               "matched_ref_id": ref_ids[pair[0]] if pair else "",
                                               "classification": classification,
                                               "error_ms": pair[1] if pair else None})
                    for ref_index, ref_id in enumerate(ref_ids):
                        time_ms, sample, label, onset, offset_ms = refs[ref_index]
                        pair = matched_ref.get(ref_index)
                        reference_rows.append({
                            "unit_id": uid, "ref_event_id": ref_id, "dataset": dataset,
                            "evaluation_record_id": record, "lead_standard": standard,
                            "sample": sample, "time_ms": time_ms, "label": label,
                            "reference_type": reference_type, "ref_onset_ms": onset,
                            "ref_offset_ms": offset_ms,
                            "matched_pred_id": f"{uid}:p{window_indices[pair[0]]}" if pair else "",
                            "detected": bool(pair),
                            "signed_error_ms": pair[1] if pair else None,
                            "abs_error_ms": abs(pair[1]) if pair else None})
                    for ref_index, pred_index, error in pairs:
                        match_rows.append({"unit_id": uid, "ref_event_id": ref_ids[ref_index],
                                           "pred_event_id": f"{uid}:p{window_indices[pred_index]}",
                                           "signed_error_ms": error,
                                           "abs_error_ms": abs(error)})
                    tp = len(pairs)
                    fp = len(pred_times) - tp
                    fn = len(refs) - tp
                    errors = np.asarray([error for _, _, error in pairs], dtype=float)
                    has_ref = bool(refs)
                    if not has_ref:
                        # No reference beats: report detections as unreferenced,
                        # not as false positives.
                        fp = 0
                        fn = 0
                    detection = {
                        "n_ref": len(refs), "n_pred": len(pred_times), "tp": tp, "fp": fp, "fn": fn,
                        "n_unreferenced": len(pred_times) if not has_ref else 0,
                        "sensitivity": tp / len(refs) if has_ref else None,
                        "ppv": tp / len(pred_times) if has_ref and pred_times else None,
                        "f1": 2 * tp / (2 * tp + fp + fn) if has_ref and (2 * tp + fp + fn) else None,
                        "detection_coverage": tp / len(refs) if has_ref else None,
                        "unmatched_ref": fn if has_ref else None,
                        "unmatched_pred": fp if has_ref else None,
                    }
                    timing = {
                        "timing_mean_signed_ms": float(errors.mean()) if errors.size else None,
                        "timing_median_signed_ms": float(np.median(errors)) if errors.size else None,
                        "timing_mean_abs_ms": float(np.abs(errors).mean()) if errors.size else None,
                        "timing_median_abs_ms": float(np.median(np.abs(errors))) if errors.size else None,
                        "timing_sd_ms": float(errors.std(ddof=1)) if errors.size > 1 else None,
                        "timing_p90_abs_ms": float(np.percentile(np.abs(errors), 90)) if errors.size else None,
                        "timing_p95_abs_ms": float(np.percentile(np.abs(errors), 95)) if errors.size else None,
                        "timing_max_abs_ms": float(np.abs(errors).max()) if errors.size else None,
                    }
                    pred_hr = hr_stats(pred_times)
                    estimated = pred_hr.get("median")
                    error = (estimated - ref_hr) if (estimated is not None and ref_hr is not None) else None
                    reason = ""
                    if refs and len(refs) < 3:
                        reason = "insufficient_reference_events"
                    elif len(pred_times) < 3:
                        reason = "insufficient_predicted_events"
                    unit_rows.append({"unit_id": uid, "dataset": dataset,
                                      "evaluation_record_id": record, "native_record": native,
                                      "patient_id": patient, "window_start_s": offset,
                                      "lead_standard": standard, "lead_original": original,
                                      "model": model, "stream": stream,
                                      "primary_stream": (stream == PRIMARY_OPENECG[dataset]
                                                         if model == "openecg" else True),
                                      "config_id": provenance.get("config_id", ""),
                                      "reference_type": reference_type,
                                      "inference_status": status, "delineation_status": detail,
                                      "window_start_ms": zone[0], "window_end_ms": zone[1],
                                      "analysed_duration_ms": zone[1] - zone[0],
                                      "n_ref": len(refs), "n_pred": len(pred_times),
                                      "n_pred_total": len(pred_all), "n_outside_window": n_outside,
                                      "tp": tp, "fp": fp, "fn": fn,
                                      **{k: v for k, v in detection.items() if k not in
                                         {"n_ref", "n_pred", "tp", "fp", "fn"}},
                                      **timing,
                                      "estimated_hr": estimated,
                                      "reference_hr": ref_hr,
                                      "hr_error": error,
                                      "hr_error_abs": abs(error) if error is not None else None,
                                      "hr_reference_type": reference_type,
                                      "hr_reason": reason})
                    hr_rows.append({"unit_id": uid, "dataset": dataset,
                                    "evaluation_record_id": record, "lead_standard": standard,
                                    "model": model, "stream": stream,
                                    "pred_n": pred_hr.get("n", 0),
                                    "ref_n": len(refs),
                                    "estimated_hr": estimated,
                                    "reference_hr": ref_hr,
                                    "hr_error": error,
                                    "hr_error_abs": abs(error) if error is not None else None,
                                    "hr_median": estimated,
                                    "hr_trace": pred_hr.get("trace"),
                                    "hr_low": pred_hr.get("low"),
                                    "hr_high": pred_hr.get("high"),
                                    "reference_type": reference_type,
                                    "reference_basis": reference_type,
                                    "reason": reason})
        if index % 100 == 0:
            print(f"  {dataset}: {index}/{len(records)} records", flush=True)

    write_parts(directory, "manifest", manifest_rows)
    write_parts(directory, "lead_availability", availability_rows)
    write_parts(directory, "signal_quality", signal_rows)
    write_parts(directory, "reference_events", reference_rows)
    write_parts(directory, "predicted_events", predicted_rows)
    write_parts(directory, "matches", match_rows)
    write_parts(directory, "unit_metrics", unit_rows)
    write_parts(directory, "hr_metrics", hr_rows)
    return {"dataset": dataset, "records": len(records), "units": len(unit_rows),
            "reference_events": len(reference_rows), "predicted_events": len(predicted_rows),
            "matches": len(match_rows)}


def _aggregate(rows, key_fields):
    acc = {}
    for row in rows:
        key = tuple(row[field] for field in key_fields)
        bucket = acc.setdefault(key, {"units": 0, "n_ref": 0, "n_pred": 0,
                                      "tp": 0, "fp": 0, "fn": 0, "n_outside": 0,
                                      "n_unreferenced": 0,
                                      "hr_n": 0, "hr_abs": 0.0, "hr_sq": 0.0, "hr_signed": 0.0})
        bucket["units"] += 1
        bucket["n_ref"] += int(row["n_ref"])
        bucket["n_pred"] += int(row["n_pred"])
        bucket["n_outside"] += int(row.get("n_outside_window") or 0)
        bucket["n_unreferenced"] += int(row.get("n_unreferenced") or 0)
        bucket["tp"] += int(row["tp"])
        bucket["fp"] += int(row["fp"])
        bucket["fn"] += int(row["fn"])
        if row.get("hr_error_abs") is not None:
            bucket["hr_n"] += 1
            bucket["hr_abs"] += float(row["hr_error_abs"])
            bucket["hr_sq"] += float(row["hr_error_abs"]) ** 2
            bucket["hr_signed"] += float(row["hr_error"] or 0.0)
    out = []
    for key, b in acc.items():
        row = {field: value for field, value in zip(key_fields, key)}
        has_ref = b["n_ref"] > 0
        row.update({"units": b["units"], "n_ref": b["n_ref"], "n_pred": b["n_pred"],
                    "n_outside_window": b["n_outside"],
                    "n_unreferenced": b["n_unreferenced"],
                    "tp": b["tp"], "fp": b["fp"], "fn": b["fn"],
                    "sensitivity": (b["tp"] / (b["tp"] + b["fn"])
                                    if has_ref and b["tp"] + b["fn"] else None),
                    "ppv": (b["tp"] / (b["tp"] + b["fp"])
                            if has_ref and b["tp"] + b["fp"] else None),
                    "f1": (2 * b["tp"] / (2 * b["tp"] + b["fp"] + b["fn"])
                           if has_ref and (2 * b["tp"] + b["fp"] + b["fn"]) else None),
                    "hr_n": b["hr_n"],
                    "hr_mae": b["hr_abs"] / b["hr_n"] if b["hr_n"] else None,
                    "hr_rmse": (b["hr_sq"] / b["hr_n"]) ** 0.5 if b["hr_n"] else None,
                    "hr_bias": b["hr_signed"] / b["hr_n"] if b["hr_n"] else None})
        out.append(row)
    return out


def summarize(datasets: list[str], summaries: list[dict]) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    unit_rows = []
    hr_rows = []
    provenance = {"matching": {"algorithm": "optimal_assignment",
                               "implementation": "ecg_ml.feature_bench.metrics.match_pairs",
                               "version": "optimal_assignment_v1",
                               "tolerance_ms": MATCH_MS, "one_to_one": True},
                  "datasets": {}}
    for dataset in datasets:
        directory = dataset_dir(dataset)
        unit_paths = sorted(directory.glob("unit_metrics_*.parquet"))
        hr_paths = sorted(directory.glob("hr_metrics_*.parquet"))
        if unit_paths:
            unit_rows.extend(pl.concat([pl.read_parquet(path) for path in unit_paths])
                             .iter_rows(named=True))
        if hr_paths:
            hr_rows.extend(pl.concat([pl.read_parquet(path) for path in hr_paths])
                           .iter_rows(named=True))
        prov_path = cache_root(dataset) / "provenance.json"
        provenance["datasets"][dataset] = {
            "cache": str(cache_root(dataset)),
            "config_id": (json.loads(prov_path.read_text()).get("config_id")
                          if prov_path.exists() else ""),
        }

    by_model = _aggregate(unit_rows, ("dataset", "model", "stream"))
    by_lead = _aggregate(unit_rows, ("dataset", "lead_standard"))
    by_model_lead = _aggregate(unit_rows, ("dataset", "model", "stream", "lead_standard"))
    for name, rows in (("summary_by_dataset_model.csv", by_model),
                       ("summary_by_dataset_lead.csv", by_lead),
                       ("summary_by_dataset_model_lead.csv", by_model_lead)):
        with (OUT / name).open("w", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)

    with (OUT / "dataset_summary.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(summaries[0]))
        writer.writeheader()
        writer.writerows(summaries)
    (OUT / "matching_config.json").write_text(
        json.dumps(provenance["matching"], indent=2) + "\n")
    (OUT / "provenance.json").write_text(json.dumps(provenance, indent=2) + "\n")
    print(json.dumps(summaries, indent=2))


def validate(datasets: list[str]) -> int:
    """Check event-table invariants and reconcile unit totals."""
    failures = []
    for dataset in datasets:
        directory = dataset_dir(dataset)
        unit_paths = sorted(directory.glob("unit_metrics_*.parquet"))
        if not unit_paths:
            continue
        units = pl.concat([pl.read_parquet(path) for path in unit_paths])
        pred_paths = sorted(directory.glob("predicted_events_*.parquet"))
        ref_paths = sorted(directory.glob("reference_events_*.parquet"))
        match_paths = sorted(directory.glob("matches_*.parquet"))
        preds = pl.concat([pl.read_parquet(path) for path in pred_paths]) if pred_paths else None
        refs = pl.concat([pl.read_parquet(path) for path in ref_paths]) if ref_paths else None
        matches = pl.concat([pl.read_parquet(path) for path in match_paths]) if match_paths else None
        if matches is not None:
            per_unit = matches.group_by("unit_id").agg([
                pl.len().alias("rows"),
                pl.col("pred_event_id").n_unique().alias("pred_unique"),
                pl.col("ref_event_id").n_unique().alias("ref_unique")])
            if per_unit.filter(pl.col("rows") != pl.col("pred_unique")).height:
                failures.append(f"{dataset}: duplicate matched prediction within a unit")
            if per_unit.filter(pl.col("rows") != pl.col("ref_unique")).height:
                failures.append(f"{dataset}: duplicate matched reference within a unit")
        tp_sum = int(units["tp"].sum())
        if matches is not None and matches.height != tp_sum:
            failures.append(f"{dataset}: matches {matches.height} != TP {tp_sum}")
        if refs is not None:
            for row in units.iter_rows(named=True):
                subset = refs.filter(pl.col("unit_id") == row["unit_id"])
                if subset.height != row["n_ref"]:
                    failures.append(f"{dataset}: {row['unit_id']} ref count mismatch")
                    break
                if subset["detected"].sum() != row["tp"]:
                    failures.append(f"{dataset}: {row['unit_id']} detected != TP")
                    break
        if preds is not None:
            counts = preds.group_by("unit_id").agg([
                (pl.col("classification") == "TP").sum().alias("tp"),
                (pl.col("classification") == "FP").sum().alias("fp"),
                (pl.col("classification") == "outside_reference_window").sum().alias("outside"),
                (pl.col("classification") != "outside_reference_window").sum().alias("in_window")])
            joined = units.join(counts, on="unit_id", how="left").fill_null(0)
            bad_tp = joined.filter((pl.col("n_ref") > 0) & (pl.col("tp") != pl.col("tp_right")))
            bad_fp = joined.filter((pl.col("n_ref") > 0) & (pl.col("fp") != pl.col("fp_right")))
            bad_window = joined.filter(pl.col("n_pred") != pl.col("in_window"))
            bad_outside = joined.filter(pl.col("n_outside_window") != pl.col("outside"))
            if bad_tp.height:
                failures.append(f"{dataset}: {bad_tp.height} units with predicted TP mismatch")
            if bad_fp.height:
                failures.append(f"{dataset}: {bad_fp.height} units with predicted FP mismatch")
            if bad_window.height:
                failures.append(f"{dataset}: {bad_window.height} units with in-window count mismatch")
            if bad_outside.height:
                failures.append(f"{dataset}: {bad_outside.height} units with outside-window count mismatch")
        print(f"{dataset}: units={units.height} tp={tp_sum} "
              f"refs={0 if refs is None else refs.height} "
              f"preds={0 if preds is None else preds.height} "
              f"matches={0 if matches is None else matches.height}")
    if failures:
        raise SystemExit("validation failed:\n- " + "\n- ".join(failures))
    print("validation OK")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    run_p = sub.add_parser("run")
    run_p.add_argument("--datasets", default="ludb,mitdb,incart,isp,mimic_eval,ptbxl")
    run_p.add_argument("--max-records", type=int, default=None)
    val_p = sub.add_parser("validate")
    val_p.add_argument("--datasets", default="ludb,mitdb,incart,isp,mimic_eval,ptbxl")
    args = parser.parse_args()
    datasets = [item.strip() for item in args.datasets.split(",") if item.strip()]
    if args.command == "validate":
        return validate(datasets)
    summaries = []
    for dataset in datasets:
        print(f"=== {dataset} ===", flush=True)
        summaries.append(build_dataset(dataset, args.max_records))
    summarize(datasets, summaries)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
