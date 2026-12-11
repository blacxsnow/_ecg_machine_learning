#!/usr/bin/env python3
"""Auto-screen NaN/-32768 sentinel leads in the review queue.

MIMIC-IV-ECG writes missing samples as the 16-bit ``-32768`` sentinel.  WFDB
decodes those samples as NaN.  The original full-signal audit used raw digital
codes and therefore tagged the records as ``digital_rail``.  This pass checks
the physical signal, reclassifies the affected leads as ``nonfinite``, and
writes complete/partial manifests plus a combined queue drop list.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import tempfile
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import wfdb

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_QUEUE = PROJECT_ROOT / "results/tables/full_signal_audit/workbench_review_queue_with_flatlines.csv"
DEFAULT_OUT = PROJECT_ROOT / "results/tables/lead_decisions"
DEFAULT_MANIFEST = PROJECT_ROOT / "results/tables/experiment_a/cohort_manifest.parquet"
DEFAULT_DECISIONS = Path.home() / ".config/ecg-workbench/lead_decisions.json"

WFDB_DBS = {"mimic", "isp", "mitdb", "incart", "brugada", "ludb"}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def _split(value: str | None) -> list[str]:
    return [item for item in (value or "").split("|") if item]


def _lead_key(db: str, record: str, lead_index: int) -> str:
    return f"{db}::{record}::#{lead_index}"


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
    fd, tmp = tempfile.mkstemp(prefix=".nonfinite-", suffix=".json", dir=path.parent)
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
    partial_rows: list[dict[str, str]] = []
    complete_rows: list[dict[str, str]] = []
    record_uids: set[str] = set()
    preserved = 0
    written = 0
    checked = 0

    for row in queue_rows:
        flags = set(_split(row.get("flags")))
        if "digital_rail" not in flags:
            continue
        db = (row.get("db") or "").strip()
        if db not in WFDB_DBS:
            continue
        record = (row.get("record") or "").strip()
        record_uid = (row.get("record_uid") or "").strip()
        source_path = (row.get("source_path") or "").strip()
        if not source_path:
            continue
        base = str(Path(source_path).with_suffix(""))
        checked += 1
        try:
            rec = wfdb.rdrecord(base, physical=True)
            physical = np.asarray(rec.p_signal, dtype=float)
            names = [str(name) for name in rec.sig_name]
        except Exception:
            continue
        nan_mask = np.isnan(physical)
        if not nan_mask.any():
            continue
        nan_leads = [
            index for index in range(physical.shape[1])
            if nan_mask[:, index].any()
        ]
        if not nan_leads:
            continue

        complete = len(nan_leads) == physical.shape[1]
        record_class = "complete_drop" if complete else "partial"
        record_uids.add(record_uid)

        for index in nan_leads:
            key = _lead_key(db, record, index)
            existing = entries.get(key)
            if existing and not existing.get("auto_screened"):
                preserved += 1
                continue
            entries[key] = {
                "db": db,
                "record": record,
                "record_uid": record_uid,
                "dataset": (row.get("dataset") or db).strip(),
                "lead": names[index],
                "lead_index": index,
                "flags": row.get("flags") or "",
                "decision": "exclude",
                "augmented": False,
                "augment_reason": "nonfinite lead",
                "auto_status": "confirmed",
                "auto_detail": "auto-screened: NaN / -32768 sentinel",
                "auto_screened": True,
                "auto_record_class": record_class,
                "confirmed": True,
                "confirmed_at": now,
                "updated_at": now,
            }
            written += 1
            auto_rows.append({
                "db": db,
                "record": record,
                "record_uid": record_uid,
                "dataset": (row.get("dataset") or db).strip(),
                "lead": names[index],
                "lead_index": str(index),
                "nan_samples": str(int(nan_mask[:, index].sum())),
                "class": record_class,
            })

        record_info = {
            "db": db,
            "record": record,
            "record_uid": record_uid,
            "dataset": (row.get("dataset") or db).strip(),
            "source": manifest.get(record_uid, {}).get("source", ""),
            "split": manifest.get(record_uid, {}).get("split", ""),
            "n_leads": str(physical.shape[1]),
            "nonfinite_leads": "|".join(names[index] for index in nan_leads),
            "valid_lead_count": str(physical.shape[1] - len(nan_leads)),
            "other_flags": "|".join(flags - {"digital_rail", "nonfinite"}),
            "review_segment": row.get("review_segment") or "0",
            "window_start_s": row.get("window_start_s") or "0",
            "raw_duration_s": row.get("raw_duration_s") or "",
            "audit_window": row.get("audit_window") or "",
        }
        if complete:
            complete_rows.append({**record_info, "reason": "all leads nonfinite"})
        else:
            partial_rows.append({**record_info, "can_use_later": "true"})

    # Combined queue drop list: every queue row carrying a flatline lead,
    # including records whose flatline decision was preserved from a human,
    # plus every nonfinite record found here.
    flatline_drop = {
        (row.get("record_uid") or "").strip()
        for row in queue_rows
        if (row.get("flatline_lead_indices") or "").strip()
        and (row.get("record_uid") or "").strip()
    }
    all_drop = sorted(flatline_drop | record_uids)

    summary = {
        "candidates_checked": checked,
        "records_with_nonfinite": len(record_uids),
        "complete_drop_records": len(complete_rows),
        "partial_records": len(partial_rows),
        "nonfinite_leads": len(auto_rows),
        "preserved_human_decisions": preserved,
        "decisions_written": written,
        "combined_queue_drop_records": len(all_drop),
        "decisions_path": str(decisions_path),
    }

    if not args.dry_run:
        data["schema_version"] = 1
        data["updated_at"] = now
        _write_json(decisions_path, data)
        out_dir.mkdir(parents=True, exist_ok=True)

        with (out_dir / "nonfinite_auto_screened.csv").open(
            "w", newline="", encoding="utf-8"
        ) as handle:
            fields = [
                "db", "record", "record_uid", "dataset", "lead",
                "lead_index", "nan_samples", "class",
            ]
            writer = csv.DictWriter(handle, fieldnames=fields)
            writer.writeheader()
            writer.writerows(auto_rows)

        def _write_records(name: str, rows: list[dict[str, str]], tail: str) -> None:
            fields = [
                "db", "record", "record_uid", "dataset", "source", "split",
                "n_leads", "nonfinite_leads", "valid_lead_count", "other_flags",
                "review_segment", "window_start_s", "raw_duration_s",
                "audit_window", tail,
            ]
            with (out_dir / name).open("w", newline="", encoding="utf-8") as handle:
                writer = csv.DictWriter(handle, fieldnames=fields)
                writer.writeheader()
                writer.writerows(rows)

        _write_records("nonfinite_partial_records.csv", partial_rows, "can_use_later")
        _write_records("nonfinite_complete_drop_records.csv", complete_rows, "reason")

        with (out_dir / "auto_screen_drop_records.csv").open(
            "w", newline="", encoding="utf-8"
        ) as handle:
            writer = csv.writer(handle)
            writer.writerow(["record_uid"])
            for uid in all_drop:
                writer.writerow([uid])

        (out_dir / "nonfinite_auto_screen_summary.json").write_text(
            json.dumps(summary, indent=2) + "\n"
        )
    else:
        summary["dry_run"] = True

    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
