#!/usr/bin/env python3
"""Create backed-up, zero-filled WFDB copies for explicit split/cut actions.

Reads ``results/tables/manual_review/decisions.csv``.  The source datasets are
never modified.  Each action writes a new WFDB record under
``datasets/ecg-workbench-processed/<db>/<record>`` and a backup of the original
files under ``results/tables/manual_review/backups/``.
"""

from __future__ import annotations

import csv
import os
import shutil
from pathlib import Path

import numpy as np
import wfdb

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DECISIONS = PROJECT_ROOT / "results/tables/manual_review/decisions.csv"
LINKS = PROJECT_ROOT / "datasets/ecg-workbench-links"
OUT_ROOT = PROJECT_ROOT / "datasets/ecg-workbench-processed"
BACKUP_ROOT = PROJECT_ROOT / "results/tables/manual_review/backups"
REPORT = PROJECT_ROOT / "results/tables/manual_review/processed.csv"


def _source_root(db: str) -> Path | None:
    link = LINKS / db
    if not link.is_dir():
        return None
    return Path(os.path.realpath(link))


def _copy_backup(db: str, record: str, root: Path) -> str:
    target = BACKUP_ROOT / db / record
    target.parent.mkdir(parents=True, exist_ok=True)
    base = root / record
    copied = []
    for suffix in (".hea", ".dat", ".atr", ".man"):
        source = Path(str(base) + suffix)
        if source.exists():
            shutil.copy2(source, target.parent / f"{target.name}{suffix}")
            copied.append(str(source))
    return str(target.parent)


def _apply(signal: np.ndarray, fs: float, action: str, split_s: float) -> np.ndarray:
    values = np.asarray(signal, dtype=float).copy()
    split = int(round(split_s * fs))
    if action == "split_start_zero":
        values[:split] = 0.0
    elif action == "split_end_zero":
        values[split:] = 0.0
    elif action == "remove_start_zero_baseline":
        values[:split] = 0.0
        remainder = values[split:]
        if remainder.size:
            values[split:] = remainder - np.median(remainder, axis=0, keepdims=True)
    return values


def main() -> int:
    with DECISIONS.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))

    processed_rows = []
    for row in rows:
        action = (row.get("action") or "").strip()
        if not action or action == "none":
            continue
        db = (row.get("dataset") or "").strip()
        record = (row.get("record") or "").strip()
        split_raw = (row.get("split_s") or "").strip()
        if not split_raw:
            continue
        split_s = float(split_raw)
        root = _source_root(db)
        if root is None:
            print(f"skip {db} {record}: no source link")
            continue
        base = root / record
        try:
            rec = wfdb.rdrecord(str(base), physical=True)
            signal = np.asarray(rec.p_signal, dtype=float)
        except Exception as exc:
            print(f"skip {db} {record}: {exc}")
            continue

        backup = _copy_backup(db, record, root) if str(row.get("backup", "")).lower() in {"true", "1", "yes"} else ""
        values = _apply(signal, float(rec.fs), action, split_s)

        record_name = Path(record).name
        relative = Path(record).parent
        out_dir = OUT_ROOT / db / relative
        out_dir.mkdir(parents=True, exist_ok=True)
        wfdb.wrsamp(
            record_name=record_name,
            fs=float(rec.fs),
            units=list(rec.units),
            sig_name=list(rec.sig_name),
            p_signal=values,
            fmt=list(rec.fmt),
            write_dir=str(out_dir),
        )
        for suffix in (".atr", ".man"):
            source = Path(str(base) + suffix)
            if source.exists():
                shutil.copy2(source, out_dir / f"{record_name}{suffix}")

        processed_rows.append({
            "db": db,
            "record": record,
            "processed": str(out_dir / record_name),
            "action": action,
            "split_s": split_s,
            "backup": backup,
            "decision": row.get("decision") or "",
            "flag": row.get("flag") or "",
            "notes": row.get("notes") or "",
        })
        print(f"{db:22s} {record:72s} {action:28s} split={split_s}")

    REPORT.parent.mkdir(parents=True, exist_ok=True)
    with REPORT.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(processed_rows[0]) if processed_rows else [
            "db", "record", "processed", "action", "split_s", "backup",
            "decision", "flag", "notes",
        ])
        writer.writeheader()
        writer.writerows(processed_rows)
    print(f"wrote {REPORT} ({len(processed_rows)} processed records)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
