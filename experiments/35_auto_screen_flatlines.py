#!/usr/bin/env python3
"""Auto-screen exact flatline / no-signal leads from the review queue.

The Workbench queue carries the audit's exact flatline lead list.  This script
converts those leads into ``EXCLUDE`` decisions with ``auto_screened=true`` and
writes separate manifests for:

* records that are completely flat/no-signal (all leads affected);
* partial records (some leads affected, others still usable later).

Human decisions in the Workbench decision file are never overwritten.
"""

from __future__ import annotations

import argparse
import csv
import importlib.util
import json
import os
import tempfile
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_QUEUE = PROJECT_ROOT / "results/tables/full_signal_audit/workbench_review_queue.csv"
DEFAULT_OUT = PROJECT_ROOT / "results/tables/lead_decisions"
DEFAULT_MANIFEST = PROJECT_ROOT / "results/tables/experiment_a/cohort_manifest.parquet"
DEFAULT_DECISIONS = Path.home() / ".config/ecg-workbench/lead_decisions.json"

SPEC = importlib.util.spec_from_file_location(
    "build_review_queue", PROJECT_ROOT / "experiments/33_build_review_queue.py"
)
assert SPEC and SPEC.loader
QUEUE_MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(QUEUE_MODULE)

AUGMENTED_LEADS = {"III", "AVR", "AVL", "AVF"}
LIMB_SOURCES = ("I", "II")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def _split(value: str | None) -> list[str]:
    return [item for item in (value or "").split("|") if item]


def _truthy(value: str | None) -> bool:
    return (value or "").strip().lower() in {"1", "true", "yes", "y"}


def _lead_key(db: str, record: str, lead_index: int) -> str:
    return f"{db}::{record}::#{lead_index}"


def _available_leads(db: str) -> list[str]:
    names = QUEUE_MODULE.LEAD_NAMES.get(db, QUEUE_MODULE.DEFAULT_12)
    return list(names)


def _augmented(
    lead: str,
    available: list[str],
    flagged: set[str],
    flat_indices: set[int],
    decisions: dict[str, dict],
    db: str,
    record: str,
) -> tuple[bool, str]:
    name = lead.upper()
    if name not in AUGMENTED_LEADS:
        return False, "not an augmented limb lead"
    available_upper = [item.upper() for item in available]
    if not all(source in available_upper for source in LIMB_SOURCES):
        return False, "missing source lead I or II"
    if set(LIMB_SOURCES) & flagged:
        return False, "source lead I or II is flagged"
    for source in LIMB_SOURCES:
        index = available_upper.index(source)
        if index in flat_indices:
            return False, f"source lead {source} is flatline"
        entry = decisions.get(_lead_key(db, record, index))
        if entry and entry.get("decision") == "exclude":
            return False, f"source lead {source} is excluded"
    return True, "reconstructable from I and II"


def _load_existing(path: Path) -> dict:
    try:
        with path.open() as handle:
            data = json.load(handle)
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        return {"schema_version": 1, "updated_at": None, "leads": {}}
    if not isinstance(data, dict) or not isinstance(data.get("leads"), dict):
        return {"schema_version": 1, "updated_at": None, "leads": {}}
    return data


def _write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".auto-screen-", suffix=".json", dir=path.parent)
    try:
        with os.fdopen(fd, "w") as handle:
            json.dump(data, handle, indent=2)
            handle.write("\n")
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def _manifest_map(path: Path) -> dict[str, dict[str, str]]:
    if not path.exists():
        return {}
    try:
        import polars as pl
    except ImportError:
        return {}
    frame = pl.read_parquet(path).select("record_uid", "source", "split")
    return {
        str(row["record_uid"]): {
            "source": str(row["source"]),
            "split": str(row["split"]),
        }
        for row in frame.iter_rows(named=True)
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--queue", default=str(DEFAULT_QUEUE))
    parser.add_argument("--decisions", default=str(DEFAULT_DECISIONS))
    parser.add_argument("--out", default=str(DEFAULT_OUT))
    parser.add_argument("--manifest", default=str(DEFAULT_MANIFEST))
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    queue_path = Path(args.queue)
    decisions_path = Path(args.decisions).expanduser()
    out_dir = Path(args.out)
    if not queue_path.exists():
        raise SystemExit(f"queue not found: {queue_path}")

    with queue_path.open(newline="", encoding="utf-8") as handle:
        queue_rows = list(csv.DictReader(handle))
    manifest = _manifest_map(Path(args.manifest))

    data = _load_existing(decisions_path)
    entries = data.setdefault("leads", {})
    now = _now()

    auto_rows: list[dict[str, str]] = []
    complete_rows: list[dict[str, str]] = []
    partial_rows: list[dict[str, str]] = []
    preserved = 0
    written = 0

    for row in queue_rows:
        flat_indices = [
            int(value)
            for value in _split(row.get("flatline_lead_indices"))
            if value.lstrip("-").isdigit()
        ]
        if not flat_indices:
            continue

        db = (row.get("db") or "").strip()
        record = (row.get("record") or "").strip()
        record_uid = (row.get("record_uid") or "").strip()
        dataset = (row.get("dataset") or db).strip()
        available = _available_leads(db)
        flat_names = _split(row.get("flatline_leads"))
        if not flat_names:
            flat_names = [
                available[index]
                for index in flat_indices
                if 0 <= index < len(available)
            ]
        flagged = {name.upper() for name in _split(row.get("flagged_leads"))}
        flat_set = set(flat_indices)
        n_leads = int(row["n_leads"]) if (row.get("n_leads") or "").isdigit() else len(available)
        complete = _truthy(row.get("all_zero")) or (
            n_leads > 0 and len(set(flat_indices)) >= n_leads
        )
        record_class = "complete_drop" if complete else "partial"

        for index, lead in zip(flat_indices, flat_names):
            key = _lead_key(db, record, index)
            existing = entries.get(key)
            if existing and not existing.get("auto_screened"):
                preserved += 1
                continue
            augmented, reason = _augmented(
                lead, available, flagged, flat_set, entries, db, record
            )
            entries[key] = {
                "db": db,
                "record": record,
                "record_uid": record_uid,
                "dataset": dataset,
                "lead": lead,
                "lead_index": index,
                "flags": (row.get("flags") or "flatline"),
                "decision": "exclude",
                "augmented": augmented,
                "augment_reason": reason,
                "auto_status": "confirmed",
                "auto_detail": "auto-screened: exact flatline (p2p=0)",
                "auto_screened": True,
                "auto_record_class": record_class,
                "review_segment": int(row.get("review_segment") or 0),
                "window_start_s": row.get("window_start_s") or "",
                "confirmed": True,
                "confirmed_at": now,
                "available_leads": available,
                "flagged_leads": sorted(flagged),
                "updated_at": now,
            }
            written += 1
            auto_rows.append({
                "db": db,
                "record": record,
                "record_uid": record_uid,
                "dataset": dataset,
                "lead": lead,
                "lead_index": str(index),
                "flags": row.get("flags") or "",
                "augmented": "true" if augmented else "false",
                "class": record_class,
                "review_segment": row.get("review_segment") or "0",
                "window_start_s": row.get("window_start_s") or "0",
            })

        other_flags = sorted(
            set(_split(row.get("flags"))) - {"flatline", "all_zero"}
        )
        record_info = {
            "db": db,
            "record": record,
            "record_uid": record_uid,
            "dataset": dataset,
            "source": manifest.get(record_uid, {}).get("source", ""),
            "split": manifest.get(record_uid, {}).get("split", ""),
            "n_leads": str(n_leads),
            "flatline_leads": "|".join(flat_names),
            "valid_lead_count": str(max(0, n_leads - len(set(flat_indices)))),
            "other_flags": "|".join(other_flags),
            "review_segment": row.get("review_segment") or "0",
            "window_start_s": row.get("window_start_s") or "0",
            "raw_duration_s": row.get("raw_duration_s") or "",
            "audit_window": row.get("audit_window") or "",
        }
        if complete:
            complete_rows.append({**record_info, "reason": "all leads flatline/all-zero"})
        else:
            partial_rows.append({**record_info, "can_use_later": "true"})

    data["schema_version"] = 1
    data["updated_at"] = now
    if not args.dry_run:
        _write_json(decisions_path, data)

        out_dir.mkdir(parents=True, exist_ok=True)
        fields = [
            "db", "record", "record_uid", "dataset", "lead", "lead_index",
            "flags", "augmented", "class", "review_segment", "window_start_s",
        ]
        with (out_dir / "auto_screened_flatlines.csv").open(
            "w", newline="", encoding="utf-8"
        ) as handle:
            writer = csv.DictWriter(handle, fieldnames=fields)
            writer.writeheader()
            writer.writerows(auto_rows)

        with (out_dir / "complete_drop_records.csv").open(
            "w", newline="", encoding="utf-8"
        ) as handle:
            writer = csv.DictWriter(handle, fieldnames=list(complete_rows[0]) if complete_rows else [
                "db", "record", "record_uid", "dataset", "source", "split",
                "n_leads", "flatline_leads", "valid_lead_count", "other_flags",
                "review_segment", "window_start_s", "raw_duration_s", "audit_window",
                "reason",
            ])
            writer.writeheader()
            writer.writerows(complete_rows)

        with (out_dir / "partial_records.csv").open(
            "w", newline="", encoding="utf-8"
        ) as handle:
            writer = csv.DictWriter(handle, fieldnames=list(partial_rows[0]) if partial_rows else [
                "db", "record", "record_uid", "dataset", "source", "split",
                "n_leads", "flatline_leads", "valid_lead_count", "other_flags",
                "review_segment", "window_start_s", "raw_duration_s", "audit_window",
                "can_use_later",
            ])
            writer.writeheader()
            writer.writerows(partial_rows)

        summary = {
            "records_with_flatline": len(complete_rows) + len(partial_rows),
            "complete_drop_records": len(complete_rows),
            "partial_records": len(partial_rows),
            "auto_screened_leads": len(auto_rows),
            "preserved_human_decisions": preserved,
            "decisions_written": written,
            "decisions_path": str(decisions_path),
        }
        (out_dir / "auto_screen_summary.json").write_text(
            json.dumps(summary, indent=2) + "\n"
        )
    else:
        summary = {
            "records_with_flatline": len(complete_rows) + len(partial_rows),
            "complete_drop_records": len(complete_rows),
            "partial_records": len(partial_rows),
            "auto_screened_leads": len(auto_rows),
            "preserved_human_decisions": preserved,
            "decisions_written": written,
            "dry_run": True,
        }

    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
