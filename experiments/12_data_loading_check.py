"""Smoke-check canonical-record loading and the fixed input convention."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import polars as pl
import wfdb

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from ecg_ml.challenge2020 import (
    DATASET_ROOT,
    LEADS,
    SOURCE_ORDER,
    TARGET_FS,
    TARGET_LENGTH,
    labels_to_multihot,
    load_scored_codes,
    preprocess_signal,
)

TABLES = Path(__file__).resolve().parent.parent / "results/tables/challenge2020_baseline"


def main() -> int:
    TABLES.mkdir(parents=True, exist_ok=True)
    canonical = pl.read_parquet(
        Path(__file__).resolve().parent.parent
        / "results/tables/challenge2020_dedup/canonical_inventory.parquet"
    )
    scored = load_scored_codes()
    rows = []
    for source in SOURCE_ORDER:
        subset = canonical.filter(
            (pl.col("source") == source)
            & (pl.col("modelling_status") == "included")
            & (pl.col("scored_label_count") > 0)
        ).head(2)
        for record in subset.iter_rows(named=True):
            header = DATASET_ROOT / str(record["header_path"])
            wf = wfdb.rdrecord(str(header.with_suffix("")))
            signal = np.asarray(wf.p_signal, dtype=float)
            labels = json.loads(record["dx_resolved"]) if record["dx_resolved"] else []
            target = labels_to_multihot(labels, scored)
            processed = preprocess_signal(signal, float(wf.fs))
            rows.append(
                {
                    "canonical_id": record["canonical_id"],
                    "source": source,
                    "record": record["canonical_challenge_record_id"],
                    "fs": float(wf.fs),
                    "duration_s": float(signal.shape[0] / wf.fs),
                    "raw_shape": f"{signal.shape[0]}x{signal.shape[1]}",
                    "processed_shape": f"{processed.shape[0]}x{processed.shape[1]}",
                    "leads_ok": [str(x) for x in wf.sig_name] == LEADS,
                    "units": ",".join(sorted(set(str(x).lower() for x in wf.units))),
                    "finite": bool(np.isfinite(signal).all()),
                    "label_count": len(labels),
                    "scored_positive_count": int(target.sum()),
                    "processed_finite": bool(np.isfinite(processed).all()),
                    "processed_dtype": str(processed.dtype),
                }
            )
    frame = pl.DataFrame(rows)
    frame.write_csv(TABLES / "data_loading_checks.csv")
    print(frame)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
