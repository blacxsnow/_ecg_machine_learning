#!/usr/bin/env python3
"""Filtered-versus-unfiltered trace figures for the filter ablation.

Plots leads I, II and V1-V6 for INCART records, overlaying raw, monitoring
(0.5-40 Hz) and median-baseline filtered traces. Per-lead consensus >=2 events
are drawn as ticks under each panel so filter-induced events are visible.

Outputs (local-only):
    results/figures/filter_benchmark/*.png

Usage:
    python experiments/51_filter_figures.py
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import wfdb  # noqa: E402

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from ecg_ml.feature_bench.models import build_model  # noqa: E402

FILTER_MODULE = PROJECT_ROOT / "experiments/50_filter_benchmark.py"
OUT = PROJECT_ROOT / "results/figures/filter_benchmark"
INC = PROJECT_ROOT / "datasets/incartdb-1.0.0"

LEADS = ("I", "II", "V1", "V2", "V3", "V4", "V5", "V6")
FILTERS = ("raw", "monitor", "median")
COLOURS = {"raw": "#9a9a9a", "monitor": "#1f77b4", "median": "#d95f02"}
LABELS = {"raw": "raw", "monitor": "0.5-40 Hz + notch", "median": "median baseline + 40 Hz"}
EVENT_COLOURS = {"raw": "#2ca02c", "monitor": "#d62728", "median": "#8c564b"}
ZOOM_S = 2.5


def load_filter_module():
    spec = importlib.util.spec_from_file_location("f50", FILTER_MODULE)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def load_case(f50, record: str, start_s: float) -> dict:
    base = record
    r = wfdb.rdrecord(str(INC / "files" / base))
    fs = float(r.fs)
    names = [str(n).strip().upper() for n in r.sig_name]
    leads = {lead: names.index(lead) for lead in LEADS}
    ann = wfdb.rdann(str(INC / "files" / base), "atr")
    beats = np.array([s * 1000.0 / fs for s, sym in zip(ann.sample, ann.symbol)
                      if sym in f50.ds.BEAT_SYMBOLS])
    start_ms = start_s * 1000.0
    inside = beats[(beats >= start_ms) & (beats < start_ms + f50.WINDOW_MS)]
    return {"base": base, "fs": fs, "leads": leads, "signal": r.p_signal, "start_s": start_s,
            "refs_ms": inside - start_ms}


def model_events(f50, models, alpha_fit, x, fs, lead) -> dict[str, np.ndarray]:
    events = {}
    for name, model in models.items():
        features = model.predict(x, fs, lead)
        if name in {"xqrs", "neurokit2", "openecg"}:
            events[name] = np.array([float(f.time_ms) for f in features if f.feature == "R_peak"])
        else:
            onsets = [float(f.time_ms) for f in features if f.feature == "QRS_onset"]
            offsets = [float(f.time_ms) for f in features if f.feature == "QRS_offset"]
            fraction = f50.alpha_for(lead, alpha_fit)
            events[name] = np.array([o + fraction * (p - o)
                                     for o, p in f50.pair_qrs(onsets, offsets)])
    return events


def plot_case(f50, models, alpha_fit, case: dict, name: str, zoom_center_s: float,
              note: str) -> Path:
    fig, axes = plt.subplots(len(LEADS), 2, figsize=(16, 21))
    fs, start_s = case["fs"], case["start_s"]
    a = int(round(start_s * fs))
    b = a + int(round(f50.WINDOW_MS * fs / 1000.0))
    zoom_lo = max(0.0, (zoom_center_s - start_s - ZOOM_S / 2) * 1000.0)
    zoom_hi = zoom_lo + ZOOM_S * 1000.0
    summary = {}

    for row, lead in enumerate(LEADS):
        column = case["leads"][lead]
        raw_full = case["signal"][:, column].astype(np.float64)
        traces = {filt: f50.apply_filter(filt, raw_full, fs)[a:b] for filt in FILTERS}
        time_ms = np.arange(traces["raw"].size) / fs * 1000.0
        for filt, y in traces.items():
            events = model_events(f50, models, alpha_fit, y, fs, lead)
            summary[(lead, filt)] = f50.consensus_events(events)

        for col, (xlo, xhi) in enumerate(((0.0, 10000.0), (zoom_lo, zoom_hi))):
            ax = axes[row, col]
            mask = (time_ms >= xlo) & (time_ms <= xhi)
            shown = {}
            for filt in FILTERS:
                y = traces[filt][mask]
                # Zoom panels are per-trace median-centred so morphology lines up
                # despite the baseline offset that filtering removes.
                shown[filt] = y - np.median(y) if col == 1 else y
            lo = min(np.percentile(y, 0.5) for y in shown.values())
            hi = max(np.percentile(y, 99.5) for y in shown.values())
            pad = 0.12 * (hi - lo if hi > lo else 1.0)
            ylo, yhi = lo - pad, hi + pad
            for filt in FILTERS:
                ax.plot(time_ms[mask], shown[filt], color=COLOURS[filt],
                        lw=0.8 if filt == "raw" else 1.2,
                        ls="--" if filt == "median" else "-",
                        label=LABELS[filt], alpha=0.9)
            for ref in case["refs_ms"]:
                ax.axvline(float(ref), color="black", lw=0.5, alpha=0.25)
            for filt in ("raw", "monitor"):
                times = [t for t in summary[(lead, filt)] if xlo <= t <= xhi]
                if times:
                    ax.plot(times, [ylo + 0.05 * (yhi - ylo)] * len(times),
                            marker="|" if filt == "raw" else "v", ls="none",
                            ms=11 if filt == "raw" else 7, mew=2.2,
                            color=EVENT_COLOURS[filt], label=f"consensus {filt}")
            ax.set_xlim(xlo, xhi)
            ax.set_ylim(ylo, yhi)
            ax.grid(True, lw=0.3, alpha=0.35)
            if col == 0:
                ax.set_ylabel(lead, fontsize=11, fontweight="bold")
            if row == 0 and col == 0:
                ax.legend(loc="upper right", fontsize=7, ncol=2, framealpha=0.9)
            if row == 0 and col == 1:
                ax.set_title("2.5 s zoom, each trace median-centred", fontsize=9)
            if row == len(LEADS) - 1:
                ax.set_xlabel("time in window (ms)")

    # summary from lead II, the scored lead for INCART
    caption = []
    for filt in FILTERS:
        events = summary[("II", filt)]
        tp, fp, fn = f50.beat_metrics(events, case["refs_ms"])
        hr = f50.hr_from_median_rr(events, 2)
        caption.append(f"{filt}: TP/FP/FN {tp}/{fp}/{fn}"
                       + (f", HR {hr:.1f} bpm" if hr else ""))
    fig.suptitle(f"INCART {case['base']} @ {start_s:.0f} s - {note}\n" + "   |   ".join(caption),
                 fontsize=13, y=0.995)
    fig.tight_layout(rect=(0, 0, 1, 0.985))
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"{name}.png"
    fig.savefig(path, dpi=150)
    plt.close(fig)
    print(f"wrote {path}  [{caption[-1]}]")
    return path


def main() -> int:
    f50 = load_filter_module()
    alpha_fit = f50.load_alpha()
    import torch

    torch.set_num_threads(2)
    models = {}
    for name in f50.MODELS:
        model = build_model("wfdb_xqrs" if name == "xqrs" else name)
        if hasattr(model, "_load"):
            model._load()
        elif hasattr(model, "_get_codec"):
            model._get_codec()
        models[name] = model

    cases = (
        ("I26", 0.0, 1.078, "i26_0s_bradycardia_T_wave", "bradycardia, T-wave oversensing"),
        ("I05", 900.0, 904.988, "i05_900s_missed_pvc", "missed PVC, P/T oversensing on II"),
        ("I54", 600.0, 606.689, "i54_600s_noisy_window", "noisy window, filter raises TP and FP"),
        ("I26", 600.0, 605.3, "i26_600s_control", "control, filtering changes little"),
    )
    for record, start_s, zoom_center, name, note in cases:
        case = load_case(f50, record, start_s)
        plot_case(f50, models, alpha_fit, case, name, zoom_center, note)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
