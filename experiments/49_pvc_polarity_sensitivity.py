#!/usr/bin/env python3
"""PVC/VPB/VT detection sensitivity split by QRS polarity.

Question: do the candidate models reject ventricular beats whose main
deflection is inverted relative to the record's normal QRS?

Method
------
For each record, build a median normal-QRS template from up to 120 annotated
normal beats (fixed 241 ms window centred on the annotation). Every annotated
``N``/``V`` beat is then compared with that template by Pearson correlation of
the same fixed window. A beat with a negative correlation is classed as
``*_inv`` (inverted polarity); otherwise ``*_same``. V beats inside a
``(VT`` ... ``)`` annotation block are labelled ``VT_*``.

Detection is scored per reference beat (deduplicated across overlapping
windows) with a 100 ms R-peak tolerance. Delineating models emit QRS
onset/offset pairs; a beat centre is derived with the project's alpha mapping.

Outputs are aggregates only (no row-level waveforms):
    results/tables/pvc_polarity_sensitivity/summary.{csv,json}

Usage:
    python experiments/49_pvc_polarity_sensitivity.py run
    python experiments/49_pvc_polarity_sensitivity.py report
"""

from __future__ import annotations

import argparse
import csv
import importlib.util
import json
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import wfdb

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from ecg_ml.feature_bench import datasets as ds  # noqa: E402
from ecg_ml.feature_bench.models import build_model  # noqa: E402

OUT = PROJECT_ROOT / "results/tables/pvc_polarity_sensitivity"
ALPHA_FIT = PROJECT_ROOT / "results/tables/qrs_rpeak_position/alpha_fit_excluding_benchmark_test.json"
MIT = PROJECT_ROOT / "datasets/mit-bih-arrhythmia-database-1.0.0"
INC = PROJECT_ROOT / "datasets/incartdb-1.0.0/files"

# Ventricular-beat-rich records. MIT-BIH: 30 min, MLII. INCART: 30 min, lead II.
RECORDS = (
    ("mitdb", "203", MIT / "203"),
    ("mitdb", "223", MIT / "223"),
    ("mitdb", "233", MIT / "233"),
    ("mitdb", "200", MIT / "200"),
    ("mitdb", "205", MIT / "205"),
    ("incart", "I42", INC / "I42"),
    ("incart", "I31", INC / "I31"),
    ("incart", "I43", INC / "I43"),
    ("incart", "I53", INC / "I53"),
    ("incart", "I19", INC / "I19"),
)
MODELS = ("xqrs", "neurokit2", "openecg", "yolo1d", "semiseg")
RADIUS_S = 0.12
MATCH_TOL_MS = 100.0
WINDOW_MS = 10_000.0
PER_LABEL = 4


def fixed_segment(signal, fs, time_ms, radius_s=RADIUS_S):
    """Fixed-length window centred on ``time_ms``; None when it would run off."""
    center = int(round(time_ms * fs / 1000.0))
    radius = int(round(radius_s * fs))
    start = center - radius
    end = center + radius + 1
    if start < 0 or end > signal.size:
        return None
    values = signal[start:end].astype(np.float64)
    values = values - np.median(values)
    std = np.std(values)
    if not np.isfinite(std) or std < 1e-12:
        return None
    return values / std


def dominant_sign(template):
    return float(template[int(np.argmax(np.abs(template)))])


def classify_record(dsname, record, path):
    ann = wfdb.rdann(str(path), "atr")
    fs_native = 360.0 if dsname == "mitdb" else 257.0
    vt_intervals = []
    vt_start = None
    beats = []
    for sample, symbol, note in zip(ann.sample, ann.symbol, ann.aux_note):
        note = (note or "").strip()
        if note.startswith("(VT"):
            vt_start = sample
        elif vt_start is not None and note:
            vt_intervals.append((vt_start, int(sample)))
            vt_start = None
        if symbol in ds.BEAT_SYMBOLS:
            beats.append((float(sample) / fs_native * 1000.0, symbol, int(sample)))
    if vt_start is not None:
        vt_intervals.append((vt_start, int(ann.sample[-1])))

    if dsname == "mitdb":
        signal, fs, lead, _ = ds.mit_signal_reference(record)
    else:
        signal, fs, lead, _ = ds.incart_signal_reference(record)

    normal_segments = []
    n_beats = [b for b in beats if b[1] == "N"]
    rng = random.Random(17)
    for _, _, sample in rng.sample(n_beats, min(120, len(n_beats))):
        seg = fixed_segment(signal, fs, sample * 1000.0 / fs)
        if seg is not None:
            normal_segments.append(seg)
    if not normal_segments:
        return None
    template = np.median(np.vstack(normal_segments), axis=0)

    def in_vt(sample):
        return any(a <= sample <= b for a, b in vt_intervals)

    beats_out = []
    for time_ms, symbol, sample in beats:
        if symbol not in {"N", "V"}:
            continue
        seg = fixed_segment(signal, fs, time_ms)
        corr = None
        sign = None
        if seg is not None and seg.size == template.size:
            corr = float(np.dot(seg, template) / (np.linalg.norm(seg) * np.linalg.norm(template) + 1e-12))
            sign = dominant_sign(seg)
        label = "N"
        if symbol == "V":
            inverted = bool(corr is not None and corr < 0.0)
            if in_vt(sample):
                label = "VT_inv" if inverted else "VT_same"
            else:
                label = "V_inv" if inverted else "V_same"
        beats_out.append({
            "dataset": dsname, "record": record, "lead": lead, "fs": fs,
            "sample": sample, "time_ms": time_ms, "symbol": symbol,
            "label": label, "corr": corr, "sign": sign,
            "in_vt": bool(in_vt(sample)),
        })
    return {"dataset": dsname, "record": record, "lead": lead, "fs": fs,
            "signal": signal, "beats": beats_out}


def select_windows(records):
    windows = []
    rng = random.Random(2026)
    for dataset, record, _ in RECORDS:
        rec = records.get((dataset, record))
        if rec is None:
            continue
        duration_ms = rec["signal"].size * 1000.0 / rec["fs"]
        pools = defaultdict(list)
        for beat in rec["beats"]:
            if 6000.0 <= beat["time_ms"] <= duration_ms - 6000.0:
                pools[beat["label"]].append(beat)
        chosen = []
        for label in ("V_inv", "V_same", "VT_inv", "VT_same", "N"):
            values = list(pools.get(label, []))
            rng.shuffle(values)
            chosen.extend(values[:PER_LABEL])
        for beat in chosen:
            start = beat["time_ms"] - WINDOW_MS / 2.0
            if start < 0 or start + WINDOW_MS > duration_ms:
                continue
            windows.append({
                "dataset": dataset, "record": record, "lead": rec["lead"],
                "fs": rec["fs"], "start_ms": start, "end_ms": start + WINDOW_MS,
                "target_label": beat["label"], "target_time_ms": beat["time_ms"],
            })
    return windows


def alpha_for(lead, fit):
    key = {"mlii": "ii", "ml ii": "ii"}.get(str(lead).strip().lower(), str(lead).strip().lower())
    return float(fit["lead_median"].get(key, fit["pooled_median"]))


def pair_qrs(onsets, offsets):
    onsets = sorted(float(v) for v in onsets)
    offsets = sorted(float(v) for v in offsets)
    used = set()
    pairs = []
    for onset in onsets:
        candidates = [(i, off) for i, off in enumerate(offsets) if off > onset and i not in used]
        if not candidates:
            continue
        index, off = candidates[0]
        if 30.0 <= (off - onset) <= 300.0:
            used.add(index)
            pairs.append((onset, off))
    return pairs


def run():
    OUT.mkdir(parents=True, exist_ok=True)
    records = {}
    for dataset, record, path in RECORDS:
        classified = classify_record(dataset, record, path)
        if classified is not None:
            records[(dataset, record)] = classified
    windows = select_windows(records)
    for window in windows:
        rec = records[(window["dataset"], window["record"])]
        window["refs"] = [b for b in rec["beats"]
                          if window["start_ms"] <= b["time_ms"] <= window["end_ms"]]

    import torch
    torch.set_num_threads(2)
    fit = json.loads(ALPHA_FIT.read_text())
    results = {model: {} for model in MODELS}
    window_errors = Counter()
    for model_name in MODELS:
        model = build_model("wfdb_xqrs" if model_name == "xqrs" else model_name)
        if hasattr(model, "_load"):
            model._load()
        elif hasattr(model, "_get_codec"):
            model._get_codec()
        for window in windows:
            rec = records[(window["dataset"], window["record"])]
            start = int(round(window["start_ms"] * window["fs"] / 1000.0))
            end = start + int(round(WINDOW_MS * window["fs"] / 1000.0))
            signal = rec["signal"][start:end]
            try:
                with torch.inference_mode():
                    features = model.predict(signal, window["fs"], window["lead"])
            except Exception:
                features = []
                window_errors[model_name] += 1
            events = []
            if model_name in {"xqrs", "neurokit2", "openecg"}:
                events = [(window["start_ms"] + float(f.time_ms), f.confidence)
                          for f in features if f.feature == "R_peak"]
            else:
                onsets = [float(f.time_ms) for f in features if f.feature == "QRS_onset"]
                offsets = [float(f.time_ms) for f in features if f.feature == "QRS_offset"]
                peak_fraction = alpha_for(window["lead"], fit)
                events = [(window["start_ms"] + onset + peak_fraction * (offset - onset), None)
                          for onset, offset in pair_qrs(onsets, offsets)]
            for beat in window["refs"]:
                key = (window["dataset"], window["record"], beat["sample"])
                entry = results[model_name].setdefault(
                    key, {"label": beat["label"], "detected": False, "confidence": []})
                near = [event for event in events
                        if abs(event[0] - beat["time_ms"]) <= MATCH_TOL_MS]
                if near:
                    entry["detected"] = True
                    event = min(near, key=lambda item: abs(item[0] - beat["time_ms"]))
                    if event[1] is not None:
                        entry["confidence"].append(float(event[1]))
        print(f"finished {model_name}", flush=True)

    groups = ("N", "V_same", "V_inv", "V_all", "VT_same", "VT_inv", "VT_all")
    summary = []
    for model_name in MODELS:
        buckets = defaultdict(list)
        for entry in results[model_name].values():
            buckets[entry["label"]].append(entry)
        for label in groups:
            if label == "V_all":
                entries = buckets["V_same"] + buckets["V_inv"]
            elif label == "VT_all":
                entries = buckets["VT_same"] + buckets["VT_inv"]
            else:
                entries = buckets[label]
            if not entries:
                continue
            confidence = [c for entry in entries for c in entry["confidence"]]
            detected = sum(entry["detected"] for entry in entries)
            summary.append({
                "model": model_name, "label": label, "n": len(entries),
                "detected": detected, "sensitivity": detected / len(entries),
                "confidence": float(np.mean(confidence)) if confidence else None,
            })

    (OUT / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    with (OUT / "summary.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(summary[0]))
        writer.writeheader()
        writer.writerows(summary)
    print(json.dumps(summary, indent=2))
    return 0


def report():
    print((OUT / "summary.csv").read_text())
    return 0


def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("run")
    sub.add_parser("report")
    args = parser.parse_args()
    return run() if args.command == "run" else report()


if __name__ == "__main__":
    raise SystemExit(main())
