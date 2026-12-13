#!/usr/bin/env python3
"""Eight-gap-beat all-lead re-evaluation and overlays (Part A supplement).

For each previously missed beat, runs the five core models on every lead of a
10 s window centred on the beat (the record start is used when the beat is
closer than 5 s to it), fuses events across leads within each model, and
reports whether each model and the consensus recover the beat.

Outputs:
    results/tables/alllead_fusion/gap_beats.csv
    results/figures/alllead_fusion/gap_<dataset>_<record>_<beat>.png (local-only)
"""

from __future__ import annotations

import csv
import importlib.util
import sys
from collections import defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import wfdb  # noqa: E402

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

MIT = PROJECT_ROOT / "datasets/mit-bih-arrhythmia-database-1.0.0"
INC = PROJECT_ROOT / "datasets/incartdb-1.0.0/files"
OUT = PROJECT_ROOT / "results/tables/alllead_fusion"
FIG = PROJECT_ROOT / "results/figures/alllead_fusion"

GAPS = (
    ("mitdb", "205", 303.200),
    ("incart", "I05", 904.988),
    ("incart", "I63", 1.837),
    ("incart", "I54", 8.027),
    ("incart", "I08", 1206.451),
    ("incart", "I31", 309.058),
    ("incart", "I43", 606.658),
    ("incart", "I54", 606.689),
)
MODELS = ("xqrs", "neurokit2", "openecg", "yolo1d", "semiseg")
COLORS = {"xqrs": "#1f77b4", "neurokit2": "#ff7f0e", "openecg": "#2ca02c",
          "yolo1d": "#d62728", "semiseg": "#9467bd"}


def load_module():
    spec = importlib.util.spec_from_file_location(
        "alllead", PROJECT_ROOT / "experiments/52_alllead_fusion_benchmark.py")
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def run() -> int:
    module = load_module()
    fit = module.load_alpha()
    models = module.load_models()
    OUT.mkdir(parents=True, exist_ok=True)
    FIG.mkdir(parents=True, exist_ok=True)

    rows = []
    for dataset, record, beat_s in GAPS:
        handle = wfdb.rdrecord(str((MIT / record) if dataset == "mitdb" else (INC / record)))
        fs = float(handle.fs)
        leads = [str(n).strip() for n in handle.sig_name]
        signal = handle.p_signal.astype(np.float64)
        duration_s = signal.shape[0] / fs
        start_s = max(0.0, min(beat_s - 5.0, duration_s - 10.0))
        a = int(round(start_s * fs))
        b = a + int(round(10.0 * fs))
        target_ms = (beat_s - start_s) * 1000.0

        per_lead = defaultdict(list)
        for index, lead in enumerate(leads):
            alpha = module.alpha_for(lead, fit)
            x = signal[a:b, index]
            for model_name in MODELS:
                status = "ok"
                try:
                    events = module.predict_events(model_name, models[model_name], x, fs, lead, alpha)
                except Exception as exc:
                    events = []
                    status = f"error:{type(exc).__name__}"
                hit = any(abs(e["time_ms"] - target_ms) <= module.MATCH_MS for e in events)
                per_lead[model_name].extend({**e, "lead": lead, "base_model": model_name}
                                            for e in events)
                rows.append({"dataset": dataset, "record": record, "beat_s": f"{beat_s:.3f}",
                             "window_start_s": f"{start_s:.2f}", "lead": lead, "model": model_name,
                             "n_events": len(events), "target_detected": int(hit),
                             "status": status})

        # fused per model across leads
        fused = {}
        for model_name in MODELS:
            clusters = module.cluster_events(per_lead[model_name])
            fused[model_name] = clusters
            hit = any(abs(c["time_ms"] - target_ms) <= module.MATCH_MS for c in clusters)
            rows.append({"dataset": dataset, "record": record, "beat_s": f"{beat_s:.3f}",
                         "window_start_s": f"{start_s:.2f}", "lead": "ALL", "model": model_name,
                         "n_events": len(clusters), "target_detected": int(hit)})

        all_clusters = sorted([c for clusters in fused.values() for c in clusters],
                              key=lambda c: c["time_ms"])
        for name, minimum in (("consensus2", 2), ("consensus3", 3)):
            consensus = module.consensus_from(all_clusters, minimum)
            hit = any(abs(c["time_ms"] - target_ms) <= module.MATCH_MS for c in consensus)
            rows.append({"dataset": dataset, "record": record, "beat_s": f"{beat_s:.3f}",
                         "window_start_s": f"{start_s:.2f}", "lead": "ALL", "model": name,
                         "n_events": len(consensus), "target_detected": int(hit)})

        # compact overlay: all leads, ±1 s around the target
        n = len(leads)
        fig, axes = plt.subplots(n, 1, figsize=(10, 1.5 * n), sharex=True)
        if n == 1:
            axes = [axes]
        t = np.arange(signal[a:b, 0].size) / fs + start_s
        for index, lead in enumerate(leads):
            ax = axes[index]
            ax.plot(t, signal[a:b, index], color="#444444", lw=0.7)
            ax.axvline(beat_s, color="black", lw=0.8, alpha=0.6)
            for model_name in MODELS:
                times = [beat_s + 0.0 for _ in ()]
                detected = [r for r in rows if r["dataset"] == dataset and r["record"] == record
                            and r["beat_s"] == f"{beat_s:.3f}" and r["lead"] == lead
                            and r["model"] == model_name and r["target_detected"] == 1]
                if detected:
                    y = np.max(signal[a:b, index]) * 0.95
                    ax.plot([beat_s], [y], marker="|", color=COLORS[model_name],
                            ms=14, mew=2.5, ls="none")
            ax.set_ylabel(lead, fontsize=8, rotation=0, labelpad=18)
            ax.set_yticks([])
            ax.grid(True, lw=0.2, alpha=0.3)
        axes[-1].set_xlim(beat_s - 1.0, beat_s + 1.0)
        axes[-1].set_xlabel("absolute time (s)")
        handles = [plt.Line2D([], [], color=COLORS[m], marker="|", ls="none", ms=12, mew=2.5,
                              label=m) for m in MODELS]
        fig.legend(handles=handles, loc="upper right", fontsize=8, ncol=5)
        fig.suptitle(f"{dataset} {record} - gap beat at {beat_s:.3f} s (all-lead detections)",
                     fontsize=11)
        fig.tight_layout(rect=(0, 0, 1, 0.96))
        path = FIG / f"gap_{dataset}_{record}_{beat_s:.0f}s.png"
        fig.savefig(path, dpi=150)
        plt.close(fig)
        print(f"wrote {path}", flush=True)

    with (OUT / "gap_beats.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print("wrote", OUT / "gap_beats.csv")
    return 0


if __name__ == "__main__":
    raise SystemExit(run())
