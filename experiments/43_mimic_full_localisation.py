#!/usr/bin/env python3
"""Full-cohort MIMIC-IV-ECG ventricular localisation and HR evaluation.

Streams lead II from every accessible MIMIC record, runs the production
detector/delineator set, applies the existing fusion and consensus policy,
and compares consensus/detector HR with the machine rr_interval.

The run is resumable and idempotent: per-record state lives in a local SQLite
manifest.  No waveform is copied or retained.  All outputs are local-only
because they contain MIMIC identifiers.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import os
import sqlite3
import sys
import time
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

MIMIC = PROJECT_ROOT / (
    "datasets/mimic-iv-ecg-1.0/"
    "mimic-iv-ecg-diagnostic-electrocardiogram-matched-subset-1.0"
)
OUT = PROJECT_ROOT / "results/tables/mimic_full_localisation"
DB = OUT / "checkpoint.sqlite"
REPORT = PROJECT_ROOT / "results/reports/mimic_full_localisation.md"
FIG = PROJECT_ROOT / "results/figures/mimic_full_localisation"
ALPHA_FIT = PROJECT_ROOT / "results/tables/qrs_rpeak_position/alpha_fit_excluding_benchmark_test.json"

MODELS = ("wfdb_xqrs", "neurokit2", "openecg", "yolo1d", "semiseg")
LOADED_MODELS = ("wfdb_xqrs", "openecg", "yolo1d", "semiseg")
STRATEGIES = (
    "xqrs", "neurokit2", "openecg_rpeak", "openecg_est",
    "yolo_est", "semiseg_est", "consensus2",
)
LEAD = "ii"
WINDOW_MS = 10000.0
RR_MIN_S = 0.30
RR_MAX_S = 2.00


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def in_batch(subject_id: str, batch_index: int, batch_count: int) -> bool:
    """Stable subject-level partition (1-based batch index)."""
    if batch_count <= 1:
        return True
    digest = hashlib.sha1(str(subject_id).encode()).hexdigest()[:8]
    return int(digest, 16) % batch_count == (batch_index - 1)


def load_m40():
    import importlib.util

    path = PROJECT_ROOT / "experiments" / "40_ventricular_localisation.py"
    spec = importlib.util.spec_from_file_location("ventricular_localisation", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


M40 = load_m40()


# ---------------------------------------------------------------------------
# Checkpoint database
# ---------------------------------------------------------------------------

SCHEMA = """
CREATE TABLE IF NOT EXISTS records (
    study_id TEXT PRIMARY KEY,
    subject_id TEXT,
    path TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending',
    attempts INTEGER NOT NULL DEFAULT 0,
    error TEXT,
    ref_rr_ms REAL,
    ref_hr REAL,
    n_samples INTEGER,
    nan_count INTEGER,
    p2p REAL,
    max_abs REAL,
    consensus_events INTEGER,
    consensus_hr REAL,
    consensus_rr REAL,
    event_times TEXT,
    strategy_times TEXT,
    model_counts TEXT,
    model_hr TEXT,
    model_errors TEXT,
    flags TEXT,
    processing_ms REAL,
    updated_at TEXT
);
CREATE INDEX IF NOT EXISTS records_status ON records(status);
CREATE TABLE IF NOT EXISTS meta (
    key TEXT PRIMARY KEY,
    value TEXT
);
"""


def init_db(limit: int = 0, reset: bool = False, sample_every: int = 0,
            batch_index: int = 1, batch_count: int = 1) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB)
    conn.executescript(SCHEMA)
    columns = [row[1] for row in conn.execute("PRAGMA table_info(records)")]
    if "strategy_times" not in columns:
        conn.execute("ALTER TABLE records ADD COLUMN strategy_times TEXT")
        conn.commit()
    if reset:
        conn.execute("DELETE FROM records")
        conn.commit()
    # Reference RR/HR.
    measurements = {}
    with (MIMIC / "machine_measurements.csv").open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            raw = (row.get("rr_interval") or "").strip()
            try:
                rr = float(raw)
            except ValueError:
                continue
            if 200.0 <= rr <= 3000.0:
                measurements[row["study_id"]] = rr
    existing = {row[0] for row in conn.execute("SELECT study_id FROM records")}
    conn.execute(
        "INSERT OR REPLACE INTO meta (key, value) VALUES ('sample_every', ?)",
        (str(sample_every),),
    )
    conn.execute(
        "INSERT OR REPLACE INTO meta (key, value) VALUES ('batch_index', ?)",
        (str(batch_index),),
    )
    conn.execute(
        "INSERT OR REPLACE INTO meta (key, value) VALUES ('batch_count', ?)",
        (str(batch_count),),
    )
    inserted = 0
    position = 0
    with (MIMIC / "record_list.csv").open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            if limit and inserted >= limit:
                break
            if sample_every and position % sample_every != 0:
                position += 1
                continue
            position += 1
            study = row["study_id"]
            if study in existing:
                continue
            if not in_batch(row.get("subject_id", ""), batch_index, batch_count):
                continue
            rr = measurements.get(study)
            conn.execute(
                "INSERT OR IGNORE INTO records (study_id, subject_id, path, ref_rr_ms, ref_hr) "
                "VALUES (?, ?, ?, ?, ?)",
                (study, row.get("subject_id"), row["path"], rr, 60000.0 / rr if rr else None),
            )
            inserted += 1
    conn.commit()
    conn.close()
    print(json.dumps({"inserted": inserted, "db": str(DB)}, indent=2))


def pending_rows(limit: int, retry_failed: bool = False) -> list[dict]:
    conn = sqlite3.connect(DB)
    statuses = "('pending')" if not retry_failed else "('pending','failed')"
    query = (
        "SELECT study_id, subject_id, path, ref_rr_ms, ref_hr FROM records "
        f"WHERE status IN {statuses} ORDER BY study_id"
    )
    if limit:
        query += f" LIMIT {int(limit)}"
    rows = [
        {"study_id": row[0], "subject_id": row[1], "path": row[2],
         "ref_rr_ms": row[3], "ref_hr": row[4]}
        for row in conn.execute(query)
    ]
    conn.close()
    return rows


def save_results(results: list[dict]) -> None:
    conn = sqlite3.connect(DB)
    now = utc_now()
    for row in results:
        conn.execute(
            """
            INSERT INTO records (
                study_id, subject_id, path, status, attempts, error,
                n_samples, nan_count, p2p, max_abs,
                consensus_events, consensus_hr, consensus_rr, event_times,
                strategy_times, model_counts, model_hr, model_errors, flags,
                processing_ms, updated_at
            ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            ON CONFLICT(study_id) DO UPDATE SET
                status=excluded.status, attempts=excluded.attempts, error=excluded.error,
                n_samples=excluded.n_samples, nan_count=excluded.nan_count,
                p2p=excluded.p2p, max_abs=excluded.max_abs,
                consensus_events=excluded.consensus_events,
                consensus_hr=excluded.consensus_hr, consensus_rr=excluded.consensus_rr,
                event_times=excluded.event_times, strategy_times=excluded.strategy_times,
                model_counts=excluded.model_counts,
                model_hr=excluded.model_hr, model_errors=excluded.model_errors,
                flags=excluded.flags, processing_ms=excluded.processing_ms,
                updated_at=excluded.updated_at
            """,
            (
                row["study_id"], row["subject_id"], row["path"], row["status"],
                row["attempts"], row["error"], row["n_samples"], row["nan_count"],
                row["p2p"], row["max_abs"], row["consensus_events"],
                row["consensus_hr"], row["consensus_rr"], row["event_times"],
                row.get("strategy_times", ""), row["model_counts"], row["model_hr"], row["model_errors"],
                row["flags"], row["processing_ms"], now,
            ),
        )
    conn.commit()
    conn.close()


# ---------------------------------------------------------------------------
# Worker
# ---------------------------------------------------------------------------

_WORKER = {}


def worker_init() -> None:
    os.environ.setdefault("OMP_NUM_THREADS", "1")
    os.environ.setdefault("MKL_NUM_THREADS", "1")
    import torch

    torch.set_num_threads(1)
    from ecg_ml.feature_bench.models import build_model
    import neurokit2 as nk

    fit = json.loads(ALPHA_FIT.read_text())
    models = {}
    for name in LOADED_MODELS:
        try:
            models[name] = build_model(name)
        except Exception as exc:  # pragma: no cover - defensive
            models[name] = exc
    _WORKER["fit"] = fit
    _WORKER["models"] = models
    _WORKER["nk"] = nk


def _feature_dict(feature) -> dict:
    return {"time_ms": float(feature.time_ms),
            "confidence": None if feature.confidence is None else float(feature.confidence)}


def process_record(row: dict) -> dict:
    started = time.perf_counter()
    result = {
        "study_id": row["study_id"], "subject_id": row.get("subject_id"),
        "path": row["path"], "status": "failed", "attempts": 1, "error": "",
        "n_samples": None, "nan_count": None, "p2p": None, "max_abs": None,
        "consensus_events": None, "consensus_hr": None, "consensus_rr": None,
        "event_times": "", "strategy_times": "", "model_counts": "",
        "model_hr": "", "model_errors": "", "flags": "", "processing_ms": None,
    }
    try:
        import wfdb

        path = str(MIMIC / row["path"])
        header = wfdb.rdheader(path)
        names = [str(name).strip().lower() for name in header.sig_name]
        if LEAD not in names:
            result["error"] = "lead_ii_missing"
            return result
        index = names.index(LEAD)
        record = wfdb.rdrecord(path, channels=[index])
        signal = np.asarray(record.p_signal[:, 0], dtype=float)
        fs = float(record.fs)
        if signal.size == 0 or not np.isfinite(fs) or fs <= 0:
            result["error"] = "empty_or_bad_fs"
            return result
        nan_count = int(np.isnan(signal).sum())
        finite = signal[np.isfinite(signal)]
        result.update({
            "n_samples": int(signal.size),
            "nan_count": nan_count,
            "p2p": float(np.ptp(finite)) if finite.size else None,
            "max_abs": float(np.max(np.abs(finite))) if finite.size else None,
        })
        if finite.size == 0:
            result["status"] = "skipped"
            result["error"] = "all_nonfinite"
            return result
        if finite.size < signal.size:
            signal = np.interp(np.arange(signal.size), np.flatnonzero(np.isfinite(signal)), finite)

        fit = _WORKER["fit"]
        grouped = defaultdict(lambda: {"R_peak": [], "QRS_onset": [], "QRS_offset": []})
        model_errors = {}
        counts = {}
        for name in MODELS:
            if name == "neurokit2":
                # Only R peaks are consumed by the production consensus; the
                # NeuroKit2 delineation step is unused and costs ~33 ms/record.
                # This path reproduces the wrapper's R_peak output exactly.
                try:
                    cleaned = _WORKER["nk"].ecg_clean(signal, sampling_rate=fs, method="neurokit")
                    _, info = _WORKER["nk"].ecg_peaks(cleaned, sampling_rate=fs, method="neurokit")
                    rpeaks = np.asarray(info["ECG_R_Peaks"], dtype=float)
                    count = 0
                    for sample in rpeaks[np.isfinite(rpeaks)]:
                        grouped[("mimic", row["study_id"], LEAD, name)]["R_peak"].append(
                            {"time_ms": float(sample) * 1000.0 / fs, "confidence": None}
                        )
                        count += 1
                    counts[name] = count
                except Exception as exc:
                    model_errors[name] = str(exc)
                continue
            model = _WORKER["models"].get(name)
            if isinstance(model, Exception):
                model_errors[name] = str(model)
                continue
            try:
                import torch

                with torch.inference_mode():
                    features = model.predict(signal, fs, LEAD)
            except Exception as exc:
                model_errors[name] = str(exc)
                continue
            count = 0
            for feature in features:
                if feature.feature in {"R_peak", "QRS_onset", "QRS_offset"}:
                    grouped[("mimic", row["study_id"], LEAD, name)][feature.feature].append(_feature_dict(feature))
                    count += 1
            counts[name] = count
        if not counts and model_errors:
            result["error"] = "all_models_failed"
            result["model_errors"] = json.dumps(model_errors)
            return result

        raw, unpaired = M40.build_raw_events(dict(grouped), fit)
        fused = M40.fuse_per_model(raw)
        reconciled = M40.reconcile(fused)
        by_strategy = defaultdict(list)
        for event in reconciled:
            by_strategy[event["strategy"]].append(float(event["time_ms"]))
        consensus = sorted(by_strategy.get("consensus2", []))
        stats = M40.rr_hr(consensus, WINDOW_MS, "all") if consensus else {}
        model_hr = {}
        for strategy in STRATEGIES:
            if strategy == "consensus2":
                continue
            values = by_strategy.get(strategy, [])
            model_hr[strategy] = M40.rr_hr(values, WINDOW_MS, "all").get("hr_from_median_rr") if values else None
        flags = []
        if result["p2p"] is not None and result["p2p"] < 0.01:
            flags.append("flatline")
        if result["max_abs"] is not None and result["max_abs"] >= 10.0:
            flags.append("possible_clipping")
        if nan_count:
            flags.append("nonfinite")
        if len(consensus) < 2:
            flags.append("insufficient_consensus_events")
        if stats.get("n_rr", 0) and stats.get("rr_min_s", 9) < RR_MIN_S:
            flags.append("short_rr")
        if stats.get("n_rr", 0) and stats.get("rr_max_s", 0) > RR_MAX_S:
            flags.append("long_rr")
        strategy_payload = {
            strategy: [round(value, 1) for value in sorted(by_strategy.get(strategy, []))]
            for strategy in STRATEGIES
        }
        result.update({
            "status": "done",
            "consensus_events": len(consensus),
            "consensus_hr": stats.get("hr_from_median_rr"),
            "consensus_rr": stats.get("rr_median_s"),
            "event_times": json.dumps([round(value, 1) for value in consensus]),
            "strategy_times": json.dumps(strategy_payload),
            "model_counts": json.dumps(counts),
            "model_hr": json.dumps(model_hr),
            "model_errors": json.dumps(model_errors),
            "flags": "|".join(flags),
        })
    except Exception as exc:  # pragma: no cover - defensive
        result["error"] = f"{type(exc).__name__}: {exc}"
    finally:
        result["processing_ms"] = (time.perf_counter() - started) * 1000.0
    return result


# ---------------------------------------------------------------------------
# Thermal / resource governor
# ---------------------------------------------------------------------------

def read_temperature() -> float | None:
    try:
        import psutil

        temperatures = psutil.sensors_temperatures()
    except Exception:
        return None
    values = []
    for entries in temperatures.values():
        for entry in entries:
            if entry.current is not None:
                values.append(float(entry.current))
    return max(values) if values else None


def governor(max_temp: float, pause_seconds: float = 10.0) -> float | None:
    temperature = read_temperature()
    if temperature is not None and temperature >= max_temp:
        time.sleep(pause_seconds)
    return temperature


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------

def _hr_metrics(pairs: list[tuple[float, float]]) -> dict:
    if not pairs:
        return {"n": 0}
    predicted = np.asarray([p for p, _ in pairs], dtype=float)
    reference = np.asarray([r for _, r in pairs], dtype=float)
    errors = predicted - reference
    bias = float(errors.mean())
    sd = float(errors.std(ddof=1)) if errors.size > 1 else 0.0
    return {
        "n": int(errors.size),
        "mae_bpm": float(np.abs(errors).mean()),
        "rmse_bpm": float(np.sqrt(np.mean(errors ** 2))),
        "bias_bpm": bias,
        "loa_low": bias - 1.96 * sd,
        "loa_high": bias + 1.96 * sd,
        "pearson_r": float(np.corrcoef(predicted, reference)[0, 1])
        if errors.size > 2 and np.std(predicted) > 0 and np.std(reference) > 0 else None,
    }


def write_report() -> None:
    import polars as pl

    OUT.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB)
    meta = dict(conn.execute("SELECT key, value FROM meta").fetchall())
    sample_every = int(meta.get("sample_every", 0) or 0)
    batch_index = int(meta.get("batch_index", 1) or 1)
    batch_count = int(meta.get("batch_count", 1) or 1)
    frame = pl.read_database(
        "SELECT study_id, subject_id, path, status, error, ref_hr, consensus_hr, "
        "consensus_events, event_times, strategy_times, nan_count, p2p, max_abs, "
        "model_hr, model_counts, flags, processing_ms FROM records",
        conn,
    )
    errors = {
        (row[0] or "unknown"): int(row[1])
        for row in conn.execute(
            "SELECT error, COUNT(*) FROM records WHERE status != 'done' GROUP BY error"
        )
    }
    conn.close()

    total = frame.height
    done = frame.filter(pl.col("status") == "done").height
    failed = frame.filter(pl.col("status") == "failed").height
    skipped = frame.filter(pl.col("status") == "skipped").height
    valid_ref = frame.filter(pl.col("ref_hr").is_not_null()).height
    consensus_with_events = frame.filter(pl.col("consensus_events") > 0).height
    consensus_with_hr = frame.filter(pl.col("consensus_hr").is_not_null()).height

    consensus_pairs = []
    model_pairs = defaultdict(list)
    model_with_events = Counter()
    model_with_hr = Counter()
    for record in frame.iter_rows(named=True):
        ref = record["ref_hr"]
        if ref is not None and record["consensus_hr"] is not None:
            consensus_pairs.append((float(record["consensus_hr"]), float(ref)))
        if not record["model_hr"]:
            continue
        try:
            payload = json.loads(record["model_hr"])
            counts = json.loads(record["model_counts"] or "{}")
        except Exception:
            continue
        count_map = {
            "xqrs": "wfdb_xqrs", "neurokit2": "neurokit2",
            "openecg_rpeak": "openecg", "openecg_est": "openecg",
            "yolo_est": "yolo1d", "semiseg_est": "semiseg",
        }
        for strategy, value in payload.items():
            if counts.get(count_map.get(strategy, strategy), 0) > 0:
                model_with_events[strategy] += 1
            if value is None:
                continue
            model_with_hr[strategy] += 1
            if ref is not None:
                model_pairs[strategy].append((float(value), float(ref)))

    rows = [{"strategy": "consensus2", **_hr_metrics(consensus_pairs)}]
    for strategy, values in sorted(model_pairs.items()):
        rows.append({"strategy": strategy, **_hr_metrics(values)})
    write_csv(OUT / "hr_metrics.csv", rows)

    # HR stratification.
    bins = [(0.0, 60.0, "<60"), (60.0, 100.0, "60-100"),
            (100.0, 140.0, "100-140"), (140.0, 1000.0, ">=140")]
    strata = []
    for strategy, values in [("consensus2", consensus_pairs)] + sorted(model_pairs.items()):
        for low, high, label in bins:
            subset = [(pred, ref) for pred, ref in values if low <= ref < high]
            metrics = _hr_metrics(subset)
            if metrics.get("n"):
                strata.append({"strategy": strategy, "reference_hr_bpm": label, **metrics})
    write_csv(OUT / "hr_strata.csv", strata)

    coverage = []
    for strategy in STRATEGIES:
        if strategy == "consensus2":
            events = consensus_with_events
            usable = consensus_with_hr
        else:
            events = model_with_events.get(strategy, 0)
            usable = model_with_hr.get(strategy, 0)
        coverage.append({
            "strategy": strategy,
            "records_with_events": events,
            "records_with_hr": usable,
            "records_total": total,
        })
    write_csv(OUT / "coverage.csv", coverage)

    # Failure modes and signal quality.
    failure_rows = [{"category": key, "records": value} for key, value in sorted(errors.items())]
    write_csv(OUT / "failure_modes.csv", failure_rows)

    flags = Counter()
    for value in frame["flags"].to_list():
        for flag in (value or "").split("|"):
            if flag:
                flags[flag] += 1
    quality = {
        "records": total,
        "done": done,
        "failed": failed,
        "skipped": skipped,
        "valid_reference_hr": valid_ref,
        "consensus_with_events": consensus_with_events,
        "consensus_with_hr": consensus_with_hr,
        "agreement_records": len(consensus_pairs),
        "sample_every": sample_every,
        "flags": dict(flags),
    }
    (OUT / "summary.json").write_text(json.dumps(quality, indent=2) + "\n")

    # Manifest export (local-only).
    manifest = frame.select(
        "study_id", "subject_id", "path", "status", "error", "ref_hr",
        "consensus_events", "consensus_hr", "event_times", "strategy_times",
        "nan_count", "p2p", "max_abs", "model_hr", "flags", "processing_ms",
    )
    manifest.write_parquet(OUT / "manifest.parquet")

    # Runtime/resource summary from the run log.
    resource_rows = []
    log_path = OUT / "run.log"
    if log_path.exists():
        temperatures = []
        rates = []
        processed = []
        for line in log_path.read_text().splitlines():
            for token in line.split():
                if token.startswith("rate="):
                    try: rates.append(float(token.split("=")[1]))
                    except ValueError: pass
                elif token.startswith("temp_c="):
                    raw = token.split("=")[1]
                    if raw not in {"None", "nan"}:
                        try: temperatures.append(float(raw))
                        except ValueError: pass
                elif token.startswith("processed="):
                    try: processed.append(int(token.split("=")[1].split("/")[0]))
                    except ValueError: pass
        if rates:
            resource_rows.append({
                "chunks": len(rates),
                "mean_rate_per_s": float(np.mean(rates)),
                "last_rate_per_s": rates[-1],
                "min_temp_c": min(temperatures) if temperatures else None,
                "max_temp_c": max(temperatures) if temperatures else None,
                "median_temp_c": float(np.median(temperatures)) if temperatures else None,
                "processed": processed[-1] if processed else 0,
            })
    write_csv(OUT / "resource_summary.csv", resource_rows)

    # Bland-Altman figure.
    try:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        FIG.mkdir(parents=True, exist_ok=True)
        panels = [("consensus2", consensus_pairs),
                  ("xqrs", model_pairs.get("xqrs", [])),
                  ("neurokit2", model_pairs.get("neurokit2", []))]
        fig, axes = plt.subplots(1, 3, figsize=(14, 4.2), dpi=140, sharey=True)
        for ax, (name, values) in zip(axes, panels):
            if not values:
                ax.set_visible(False)
                continue
            predicted = np.asarray([value[0] for value in values], dtype=float)
            reference = np.asarray([value[1] for value in values], dtype=float)
            mean = 0.5 * (predicted + reference)
            difference = predicted - reference
            bias = float(difference.mean())
            sd = float(difference.std(ddof=1)) if difference.size > 1 else 0.0
            ax.scatter(mean, difference, s=8, alpha=0.4, color="#1f77b4", edgecolor="none")
            ax.axhline(bias, color="#c62828", linewidth=1.0)
            ax.axhline(bias + 1.96 * sd, color="#777", linestyle="--", linewidth=0.8)
            ax.axhline(bias - 1.96 * sd, color="#777", linestyle="--", linewidth=0.8)
            ax.set_title(f"{name} (n={len(values):,})", fontsize=9)
            ax.set_xlabel("mean HR (bpm)")
            ax.grid(alpha=0.3)
        axes[0].set_ylabel("predicted - reference (bpm)")
        fig.suptitle("MIMIC: HR agreement with machine rr_interval", fontsize=11)
        fig.tight_layout()
        fig.savefig(FIG / "hr_bland_altman.png")
        plt.close(fig)
    except Exception:
        pass

    lines = [
        "# Full-cohort MIMIC-IV-ECG ventricular localisation and HR evaluation",
        "",
        "Production consensus policy, lead II, native WFDB streaming. No model",
        "training or repeated inference on benchmark datasets.",
        "",
        "## Coverage",
        "",
        (f"Stratified sample: every {sample_every}th record of the 800,035-record "
         f"accessible cohort; counts below refer to the checkpoint."
         if sample_every else
         f"Batch {batch_index} of {batch_count} (subject-hash partition of the "
         "800,035-record accessible cohort); counts below refer to this batch."
         if batch_count > 1 else
         "Full accessible cohort (800,035 records)."),
        "",
        "| Stage | Records |",
        "|---|---:|",
        f"| Records in checkpoint | {total:,} |",
        f"| Successfully processed (done) | {done:,} |",
        f"| Failed | {failed:,} |",
        f"| Skipped (no usable signal) | {skipped:,} |",
        f"| Valid machine reference HR | {valid_ref:,} |",
        f"| Consensus events present | {consensus_with_events:,} |",
        f"| Usable consensus HR | {consensus_with_hr:,} |",
        f"| Included in agreement analysis | {len(consensus_pairs):,} |",
        "",
        "## HR agreement with machine rr_interval",
        "",
        "| Strategy | n | MAE (bpm) | RMSE | Bias | 95% LoA | r |",
        "|---|---:|---:|---:|---:|---|---:|",
    ]
    for row in rows:
        if not row.get("n"):
            continue
        r_value = row.get("pearson_r")
        lines.append(
            f"| {row['strategy']} | {row['n']:,} | {row['mae_bpm']:.2f} | "
            f"{row['rmse_bpm']:.2f} | {row['bias_bpm']:+.2f} | "
            f"{row['loa_low']:+.1f} to {row['loa_high']:+.1f} | "
            f"{'n/a' if r_value is None else f'{r_value:.3f}'} |"
        )
    lines += [
        "",
        "MIMIC `rr_interval` is a machine measurement, not human-consensus",
        "ground truth. Agreement is computational reference agreement only.",
        "",
        "## HR stratification by reference rate",
        "",
        "| Strategy | Reference HR | n | MAE (bpm) | Bias |",
        "|---|---|---:|---:|---:|",
    ]
    for row in strata:
        lines.append(
            f"| {row['strategy']} | {row['reference_hr_bpm']} | {row['n']:,} | "
            f"{row['mae_bpm']:.2f} | {row['bias_bpm']:+.2f} |"
        )
    lines += [
        "",
        "## Coverage by detector",
        "",
        "| Strategy | Records with events | Records with HR | Total |",
        "|---|---:|---:|---:|",
    ]
    for row in coverage:
        lines.append(
            f"| {row['strategy']} | {row['records_with_events']:,} | "
            f"{row['records_with_hr']:,} | {row['records_total']:,} |"
        )
    lines += [
        "",
        "## Failure modes",
        "",
        "| Category | Records |",
        "|---|---:|",
    ]
    for row in failure_rows:
        lines.append(f"| {row['category']} | {row['records']:,} |")
    lines += ["", "### Signal-quality flags", "", "| Flag | Records |", "|---|---:|"]
    for flag, count in flags.most_common():
        lines.append(f"| `{flag}` | {count:,} |")
    lines += [
        "",
        "## Throughput and resources",
        "",
    ]
    if resource_rows:
        row = resource_rows[0]
        lines += [
            f"- Chunks logged: {row['chunks']}",
            f"- Mean throughput: {row['mean_rate_per_s']:.2f} records/s",
            f"- Last chunk throughput: {row['last_rate_per_s']:.2f} records/s",
            f"- Temperature: min {row['min_temp_c']} / median {row['median_temp_c']} / max {row['max_temp_c']} C",
            f"- Records processed in the logged run: {row['processed']:,}",
        ]
    else:
        lines.append("- No run log found.")
    lines += [
        "",
        "## Processing notes",
        "",
        "- Lead II only, matching the production MIMIC benchmark input.",
        "- Consensus is the production `consensus2`; the NeuroKit2 ablation is",
        "  not used.",
        "- Records without a valid reference HR are still processed and counted",
        "  in coverage.",
        "- Per-record state is in `checkpoint.sqlite`; `manifest.parquet` is the",
        "  machine-readable per-record manifest. Raw waveforms are not retained.",
        "- Row-level MIMIC outputs are local-only and must not be published.",
        "",
    ]
    REPORT.write_text("\n".join(lines) + "\n")


def write_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("")
        return
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)



# ---------------------------------------------------------------------------
# Driver
# ---------------------------------------------------------------------------

def run(workers: int, chunk_size: int, limit: int, max_temp: float,
        retry_failed: bool = False) -> None:
    import concurrent.futures as futures
    import multiprocessing as mp

    rows = pending_rows(limit, retry_failed=retry_failed)
    if not rows:
        print("no pending records")
        return
    started = time.time()
    processed = 0
    OUT.mkdir(parents=True, exist_ok=True)
    log_path = OUT / "run.log"
    context = mp.get_context("spawn")
    with futures.ProcessPoolExecutor(
        max_workers=workers, mp_context=context, initializer=worker_init
    ) as executor:
        for offset in range(0, len(rows), chunk_size):
            chunk = rows[offset : offset + chunk_size]
            temperature = governor(max_temp)
            results = list(executor.map(process_record, chunk, chunksize=1))
            save_results(results)
            processed += len(results)
            elapsed = time.time() - started
            rate = processed / elapsed if elapsed else 0.0
            eta_h = (len(rows) - processed) / rate / 3600.0 if rate else float("inf")
            try:
                import psutil

                rss = psutil.Process().memory_info().rss / 1e6
                available = psutil.virtual_memory().available / 1e6
            except Exception:
                rss = available = float("nan")
            line = (
                f"{utc_now()} processed={processed}/{len(rows)} "
                f"rate={rate:.2f}/s eta_h={eta_h:.2f} "
                f"rss_mb={rss:.0f} avail_mb={available:.0f} temp_c={temperature}"
            )
            print(line, flush=True)
            with log_path.open("a", encoding="utf-8") as handle:
                handle.write(line + "\n")
    write_report()


def main() -> int:
    global DB, OUT, REPORT
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument("--chunk-size", type=int, default=50)
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--init", action="store_true", help="initialise/continue the checkpoint database")
    parser.add_argument("--init-only", action="store_true", help="initialise the database and exit")
    parser.add_argument("--report-only", action="store_true")
    parser.add_argument("--retry-failed", action="store_true")
    parser.add_argument("--reset", action="store_true")
    parser.add_argument("--sample-every", type=int, default=0,
                        help="Insert every Nth record for a stratified sample (0 = full cohort).")
    parser.add_argument("--batch-index", type=int, default=1,
                        help="1-based subject-hash batch to process.")
    parser.add_argument("--batch-count", type=int, default=1,
                        help="Split the cohort into this many subject-hash batches.")
    parser.add_argument("--max-temp", type=float, default=88.0)
    parser.add_argument("--db", default=str(DB))
    parser.add_argument("--out", default=str(OUT))
    parser.add_argument("--report", default=str(REPORT))
    parser.add_argument("--device", choices=("cpu", "cuda"), default="cpu",
                        help="CPU is faster for this pipeline; GPU per-record overhead dominates.")
    args = parser.parse_args()
    OUT = Path(args.out)
    REPORT = Path(args.report)
    if args.device == "cpu":
        os.environ["CUDA_VISIBLE_DEVICES"] = ""
    DB = Path(args.db)

    if args.report_only:
        write_report()
        return 0
    if args.init or not DB.exists():
        init_db(limit=args.limit, reset=args.reset, sample_every=args.sample_every,
                batch_index=args.batch_index, batch_count=args.batch_count)
        if args.init_only:
            return 0
    run(args.workers, args.chunk_size, args.limit, args.max_temp, args.retry_failed)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
