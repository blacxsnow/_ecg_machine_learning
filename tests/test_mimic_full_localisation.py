"""Tests for the full-cohort MIMIC localisation manifest and metrics."""

from __future__ import annotations

import importlib.util
import sqlite3
from pathlib import Path

import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = PROJECT_ROOT / "experiments" / "43_mimic_full_localisation.py"
spec = importlib.util.spec_from_file_location("mimic_full_localisation", SCRIPT)
assert spec and spec.loader
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def _row(study_id: str, status: str = "done") -> dict:
    return {
        "study_id": study_id,
        "subject_id": "s",
        "path": f"files/{study_id}",
        "status": status,
        "attempts": 1,
        "error": "",
        "n_samples": 5000,
        "nan_count": 0,
        "p2p": 1.0,
        "max_abs": 1.0,
        "consensus_events": 10,
        "consensus_hr": 60.0,
        "consensus_rr": 1.0,
        "event_times": "[]",
        "strategy_times": "{}",
        "model_counts": "{}",
        "model_hr": "{}",
        "model_errors": "{}",
        "flags": "",
        "processing_ms": 10.0,
    }


def test_checkpoint_is_idempotent_and_resumable(tmp_path, monkeypatch):
    db = tmp_path / "checkpoint.sqlite"
    monkeypatch.setattr(module, "DB", db)
    conn = sqlite3.connect(db)
    conn.executescript(module.SCHEMA)
    conn.execute("INSERT INTO records (study_id, subject_id, path) VALUES ('1','s','p1')")
    conn.execute("INSERT INTO records (study_id, subject_id, path) VALUES ('2','s','p2')")
    conn.commit()
    conn.close()

    module.save_results([_row("1")])
    pending = module.pending_rows(10)
    assert [row["study_id"] for row in pending] == ["2"]

    # Re-saving the same record updates rather than duplicating it.
    module.save_results([_row("1")])
    conn = sqlite3.connect(db)
    assert conn.execute("SELECT COUNT(*) FROM records").fetchone()[0] == 2
    assert conn.execute("SELECT status FROM records WHERE study_id='1'").fetchone()[0] == "done"
    conn.close()


def test_hr_metrics_calculation():
    metrics = module._hr_metrics([(60.0, 60.0), (62.0, 60.0), (58.0, 60.0)])
    assert metrics["n"] == 3
    assert abs(metrics["bias_bpm"] - 0.0) < 1e-9
    assert abs(metrics["mae_bpm"] - 4.0 / 3.0) < 1e-9
    assert metrics["rmse_bpm"] > 0
    assert metrics["loa_low"] < metrics["loa_high"]


def test_hr_metrics_empty():
    assert module._hr_metrics([]) == {"n": 0}


def test_temperature_reader_is_optional():
    value = module.read_temperature()
    assert value is None or isinstance(value, float)

def test_write_report_smoke(tmp_path, monkeypatch):
    db = tmp_path / "checkpoint.sqlite"
    monkeypatch.setattr(module, "DB", db)
    monkeypatch.setattr(module, "OUT", tmp_path / "out")
    monkeypatch.setattr(module, "REPORT", tmp_path / "report.md")
    monkeypatch.setattr(module, "FIG", tmp_path / "fig")
    conn = sqlite3.connect(db)
    conn.executescript(module.SCHEMA)
    conn.execute("INSERT INTO meta (key, value) VALUES ('sample_every','0')")
    conn.execute(
        "INSERT INTO records (study_id, subject_id, path, status, ref_hr, consensus_hr, "
        "consensus_events, event_times, strategy_times, model_hr, model_counts, flags) "
        "VALUES ('1','s','p','done',60.0,61.0,10,'[]','{}',?,?, '')",
        ('{"xqrs": 61.0}', '{"wfdb_xqrs": 10}'),
    )
    conn.commit()
    conn.close()
    module.write_report()
    assert (tmp_path / "out" / "summary.json").exists()
    assert (tmp_path / "out" / "hr_metrics.csv").exists()
    assert (tmp_path / "out" / "manifest.parquet").exists()
    assert (tmp_path / "report.md").exists()

def test_subject_batch_partition_is_stable_and_complete():
    subjects = [f"subject-{index}" for index in range(200)]
    first = {s for s in subjects if module.in_batch(s, 1, 2)}
    second = {s for s in subjects if module.in_batch(s, 2, 2)}
    assert first
    assert second
    assert first.isdisjoint(second)
    assert first | second == set(subjects)
    assert module.in_batch("subject-0", 1, 1) is True

