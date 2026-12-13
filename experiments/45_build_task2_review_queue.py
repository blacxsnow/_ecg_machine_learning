#!/usr/bin/env python3
"""Build the Workbench .queue for the 101 Task 2 manual candidates.

Maps benchmark window identifiers to native Workbench record ids, writes a
queue CSV plus index.json, and seeds the queue-specific note with the candidate
reason.  Record/lead flags are left untouched.
"""

from __future__ import annotations

import csv
import json
import sqlite3
from datetime import date
from pathlib import Path

import wfdb

PROJECT_ROOT = Path(__file__).resolve().parents[1]
CANDIDATES = PROJECT_ROOT / "results/tables/ventricular_localisation/manual_review_candidates.csv"
EVENTS = PROJECT_ROOT / "results/tables/ventricular_localisation/events_reconciled.csv"
PRIVATE = PROJECT_ROOT / "results/tables/ecg_feature_benchmark/local_only/mimic_cohort_private.csv"
MEASUREMENTS = PROJECT_ROOT / "datasets/mimic-iv-ecg-1.0/mimic-iv-ecg-diagnostic-electrocardiogram-matched-subset-1.0/machine_measurements.csv"
BATCH_DBS = [
    PROJECT_ROOT / "results/tables/mimic_full_localisation/batch1/checkpoint.sqlite",
    PROJECT_ROOT / "results/tables/mimic_full_localisation/batch2/checkpoint.sqlite",
]
MITDB_ROOT = PROJECT_ROOT / "datasets/mit-bih-arrhythmia-database-1.0.0"
OUT = PROJECT_ROOT / "results/tables/manual_review/queues"
QUEUE_ID = "task2_manual_candidates"
QUEUE_LABEL = "Task 2 manual candidates"


def choose_mitdb_lead(names: list[str]) -> tuple[str, int]:
    """Prefer MLII when present; otherwise use the record's first lead."""
    cleaned = [str(name).strip() for name in names]
    for index, name in enumerate(cleaned):
        if name.upper() in {"MLII", "ML II"}:
            return name, index
    if cleaned:
        return cleaned[0], 0
    return "MLII", 0


def mitdb_lead(record: str) -> tuple[str, int]:
    try:
        header = wfdb.rdheader(str(MITDB_ROOT / record))
        return choose_mitdb_lead([str(name) for name in header.sig_name])
    except Exception:
        return "MLII", 0


def native_record(dataset: str, record: str) -> tuple[str, int, str]:
    """Return (workbench_record, review_segment, window_start_s)."""
    if dataset == "mitdb":
        base, _, window = record.partition("@")
        seconds = int(window.rstrip("s")) if window else 0
        return base, seconds // 10, str(seconds)
    if dataset == "incart":
        base, _, window = record.partition("@")
        seconds = int(window.rstrip("s")) if window else 0
        return f"files/{base}", seconds // 10, str(seconds)
    if dataset == "ludb":
        return f"data/{record}", 0, "0"
    if dataset == "isp":
        split, _, name = record.partition(":")
        return f"{split}_data/{name}", 0, "0"
    return record, 0, "0"


def mimic_maps() -> tuple[dict[str, str], dict[str, float], dict[str, dict]]:
    cohort = {}
    with PRIVATE.open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            cohort[row["cohort_id"]] = row["path"]
    ref = {}
    with MEASUREMENTS.open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            try:
                rr = float((row.get("rr_interval") or "").strip())
            except ValueError:
                continue
            if 200 <= rr <= 3000:
                ref[row["study_id"]] = 60000.0 / rr
    batch = {}
    for db in BATCH_DBS:
        if not db.exists():
            continue
        conn = sqlite3.connect(db)
        for study, ref_hr, consensus_hr, events, flags in conn.execute(
            "SELECT study_id, ref_hr, consensus_hr, consensus_events, flags FROM records"
        ):
            batch[str(study)] = {
                "ref_hr": ref_hr, "consensus_hr": consensus_hr,
                "event_count": events, "flags": flags or "",
            }
        conn.close()
    return cohort, ref, batch


def main() -> int:
    rows = list(csv.DictReader(CANDIDATES.open(newline="", encoding="utf-8")))
    cohort, _, batch = mimic_maps()
    OUT.mkdir(parents=True, exist_ok=True)
    queue_rows = []
    for item in rows:
        dataset = item["dataset"]
        source_record = item["record"]
        if dataset == "mimic":
            record = cohort.get(source_record, source_record)
            study_id = record.split("/")[-1] if record else ""
            segment, start = 0, "0"
            extra = batch.get(study_id, {})
        else:
            record, segment, start = native_record(dataset, source_record)
            extra = {}
        if dataset == "mitdb":
            lead, lead_index = mitdb_lead(record)
        elif dataset in {"incart", "mimic"}:
            lead, lead_index = "II", 1
        else:
            lead, lead_index = "ii", 1
        queue_rows.append({
            "queue_id": QUEUE_ID,
            "queue_label": QUEUE_LABEL,
            "db": dataset,
            "record": record,
            "lead": lead,
            "lead_index": lead_index,
            "review_segment": segment,
            "window_start_s": start,
            "raw_duration_s": "",
            "audit_window": "benchmark 10 s window" if segment else "full record",
            "lead_default": "false",
            "units": "mV",
            "flags": "",
            "priority": "1" if item["priority"] == "high" else "0",
            "dataset": dataset,
            "record_uid": f"{dataset}:{source_record}",
            "reason": item["reason"],
            "note": item["reason"],
            "ref_hr": extra.get("ref_hr", ""),
            "consensus_hr": extra.get("consensus_hr", ""),
            "event_count": extra.get("event_count", ""),
            "flags_observed": extra.get("flags", ""),
            "overlay_full": item.get("full_plot", ""),
            "overlay_focus": item.get("focus_plot", ""),
        })
    # Event sidecar for native Workbench markers (no overlay PNGs needed).
    events = {}
    wanted = {f"{row['db']}::{row['record']}::{row['review_segment']}": row for row in queue_rows}
    if EVENTS.exists():
        with EVENTS.open(newline="", encoding="utf-8") as handle:
            for event in csv.DictReader(handle):
                dataset = event["dataset"]
                record = event["record"]
                if dataset == "mimic":
                    record = cohort.get(record, record)
                    segment = 0
                elif dataset == "mitdb":
                    base, _, win = record.partition("@")
                    record, segment = base, int(win.rstrip("s")) // 10 if win else 0
                elif dataset == "incart":
                    base, _, win = record.partition("@")
                    record, segment = f"files/{base}", int(win.rstrip("s")) // 10 if win else 0
                elif dataset == "ludb":
                    record, segment = f"data/{record}", 0
                elif dataset == "isp":
                    split, _, name = record.partition(":")
                    record, segment = f"{split}_data/{name}", 0
                else:
                    continue
                key = f"{dataset}::{record}::{segment}"
                if key not in wanted:
                    continue
                strategy = event["strategy"]
                if strategy not in {"consensus2", "xqrs", "neurokit2", "openecg_rpeak",
                                    "openecg_est", "yolo_est", "semiseg_est"}:
                    continue
                events.setdefault(key, {}).setdefault(strategy, []).append(round(float(event["time_ms"]), 1))
    events_path = OUT / f"{QUEUE_ID}.events.json"
    events_path.write_text(json.dumps(events, indent=1), encoding="utf-8")

    queue_path = OUT / f"{QUEUE_ID}.queue"
    with queue_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(queue_rows[0]))
        writer.writeheader()
        writer.writerows(queue_rows)
    entries = [{
        "id": QUEUE_ID,
        "label": f"{QUEUE_LABEL} · {len(queue_rows)}",
        "file": queue_path.name,
        "count": len(queue_rows),
        "created": date.today().isoformat(),
        "overlays": "results/figures/ventricular_localisation/overlays",
        "events": events_path.name,
        "description": "38 high / 63 medium Task 2 review candidates; priority and reason in the queue.",
    }]
    old_queue = PROJECT_ROOT / "results/tables/full_signal_audit/workbench_review_queue.csv"
    if old_queue.exists():
        entries.append({
            "id": "signal_audit",
            "label": "Signal audit queue · 36,216",
            "file": str(old_queue.resolve()),
            "count": 36216,
            "created": "2026-12-11",
            "overlays": "",
            "events": "",
            "description": "Original full signal-audit queue (priority rows decided).",
        })
    index = {"default": QUEUE_ID, "queues": entries}
    (OUT / "index.json").write_text(json.dumps(index, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"queue": str(queue_path), "index": str(OUT / "index.json"), "rows": len(queue_rows)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
