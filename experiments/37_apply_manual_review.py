#!/usr/bin/env python3
"""Apply structured manual-review decisions to the running Workbench.

Reads ``results/tables/manual_review/decisions.csv`` and calls the local
Workbench API for binary lead decisions and record flags.  This does not modify
source waveforms; split/zero actions are recorded for a later processing pass.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path

import requests

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DECISIONS = PROJECT_ROOT / "results/tables/manual_review/decisions.csv"
QUEUE = PROJECT_ROOT / "results/tables/full_signal_audit/workbench_review_queue.csv"
REPORT = PROJECT_ROOT / "results/tables/manual_review/applied.json"
BASE = "http://127.0.0.1:5001"


def _truthy(value: str | None) -> bool:
    return (value or "").strip().lower() in {"1", "true", "yes", "y"}


def _lead_info(db: str, record: str) -> list[str]:
    response = requests.get(
        f"{BASE}/api/leads_info",
        params={"db": db, "record": record},
        timeout=120,
    )
    if response.status_code != 200:
        return []
    return list(response.json().get("leads") or [])


def main() -> int:
    queue_uids: dict[tuple[str, str], str] = {}
    if QUEUE.exists():
        with QUEUE.open(newline="", encoding="utf-8") as handle:
            for row in csv.DictReader(handle):
                queue_uids[(row.get("db", ""), row.get("record", ""))] = row.get("record_uid", "")

    applied = []
    with DECISIONS.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))

    for row in rows:
        db = (row.get("dataset") or "").strip()
        record = (row.get("record") or "").strip()
        decision = (row.get("decision") or "").strip()
        flag = _truthy(row.get("flag"))
        lead = (row.get("lead") or "").strip()
        raw_index = (row.get("lead_index") or "").strip()
        leads = _lead_info(db, record)
        if not leads:
            applied.append({"db": db, "record": record, "status": "leads_info_failed"})
            continue

        if raw_index.isdigit():
            index = int(raw_index)
            if index >= len(leads):
                applied.append({"db": db, "record": record, "status": "lead_index_out_of_range"})
                continue
            lead_name = leads[index] if not lead else lead
        else:
            if not lead:
                index = 1 if len(leads) > 1 else 0
                lead_name = leads[index]
            else:
                lookup = {name.lower(): i for i, name in enumerate(leads)}
                if lead.lower() not in lookup:
                    applied.append({"db": db, "record": record, "status": "lead_not_found"})
                    continue
                index = lookup[lead.lower()]
                lead_name = leads[index]

        result = {
            "db": db,
            "record": record,
            "lead": lead_name,
            "lead_index": index,
            "decision": decision,
            "flag": flag,
            "action": row.get("action") or "",
            "split_s": row.get("split_s") or "",
            "notes": row.get("notes") or "",
        }

        if decision in {"include", "exclude"}:
            response = requests.post(
                f"{BASE}/api/review/lead",
                json={
                    "db": db,
                    "record": record,
                    "lead": lead_name,
                    "lead_index": index,
                    "flags": "manual review",
                    "record_uid": queue_uids.get((db, record), ""),
                    "dataset": "cohort" if db in {
                        "chapman", "cpsc_2018", "cpsc_2018_extra", "georgia",
                        "ptb_local", "ptbxl_local", "incart",
                    } else db,
                    "available_leads": leads,
                    "flagged_leads": [],
                    "decision": decision,
                    "confirm": decision == "exclude",
                    "mark_reviewed": True,
                },
                timeout=120,
            )
            result["decision_status"] = response.status_code
            if response.status_code != 200:
                result["decision_error"] = response.text[:300]

        if flag or decision == "investigate":
            response = requests.post(
                f"{BASE}/api/flags",
                json={"db": db, "record": record, "flagged": True},
                timeout=60,
            )
            result["flag_status"] = response.status_code
            if response.status_code != 200:
                result["flag_error"] = response.text[:300]

        applied.append(result)
        print(
            f"{db:22s} {record:72s} {lead_name:4s} "
            f"{decision:11s} flag={flag}"
        )

    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps(applied, indent=2) + "\n")
    print(f"wrote {REPORT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
