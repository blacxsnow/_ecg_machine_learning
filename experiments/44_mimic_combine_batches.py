#!/usr/bin/env python3
"""Combine the two MIMIC subject-hash batches into one full-cohort report.

Read-only over the Batch 1 and Batch 2 checkpoints.  Writes aggregate
full-cohort tables, a combined manifest and a report.  Row-level outputs are
local-only.
"""

from __future__ import annotations

import argparse
import csv
import json
import sqlite3
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parents[1]
BASE = PROJECT_ROOT / "results/tables/mimic_full_localisation"
DEFAULT_DBS = [BASE / "batch1/checkpoint.sqlite", BASE / "batch2/checkpoint.sqlite"]
OUT = BASE / "full"
REPORT = PROJECT_ROOT / "results/reports/mimic_full_localisation_full.md"
FIG = PROJECT_ROOT / "results/figures/mimic_full_localisation"
STRATEGIES = ("xqrs", "neurokit2", "openecg_rpeak", "openecg_est", "yolo_est", "semiseg_est", "consensus2")


def hr_metrics(pairs: list[tuple[float, float]]) -> dict:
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


def write_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("")
        return
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def load_batch(db: Path) -> tuple[list[dict], dict]:
    conn = sqlite3.connect(db)
    meta = dict(conn.execute("SELECT key, value FROM meta").fetchall())
    rows = [
        {
            "study_id": row[0], "status": row[1], "error": row[2],
            "ref_hr": row[3], "consensus_hr": row[4], "consensus_events": row[5],
            "flags": row[6] or "", "p2p": row[7], "model_hr": row[8],
            "consensus_rr": row[9], "model_counts": row[10],
        }
        for row in conn.execute(
            "SELECT study_id, status, error, ref_hr, consensus_hr, consensus_events, "
            "flags, p2p, model_hr, consensus_rr, model_counts FROM records"
        )
    ]
    conn.close()
    return rows, meta


def runtime_from_log(path: Path) -> float | None:
    if not path.exists():
        return None
    lines = path.read_text().splitlines()
    if not lines:
        return None
    try:
        first = lines[0].split()[0]
        last = lines[-1].split()[0]
        from datetime import datetime

        a = datetime.strptime(first, "%Y-%m-%dT%H:%M:%SZ")
        b = datetime.strptime(last, "%Y-%m-%dT%H:%M:%SZ")
        return (b - a).total_seconds()
    except Exception:
        return None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--batch1", default=str(DEFAULT_DBS[0]))
    parser.add_argument("--batch2", default=str(DEFAULT_DBS[1]))
    parser.add_argument("--out", default=str(OUT))
    parser.add_argument("--report", default=str(REPORT))
    args = parser.parse_args()
    out = Path(args.out)
    report = Path(args.report)
    out.mkdir(parents=True, exist_ok=True)

    batches = []
    for label, db in (("batch1", Path(args.batch1)), ("batch2", Path(args.batch2))):
        rows, meta = load_batch(db)
        runtime = runtime_from_log(db.parent / "run.log")
        batches.append({"label": label, "rows": rows, "meta": meta, "runtime_s": runtime})
    rows = batches[0]["rows"] + batches[1]["rows"]

    total = len(rows)
    done = sum(1 for row in rows if row["status"] == "done")
    failed = sum(1 for row in rows if row["status"] == "failed")
    skipped = sum(1 for row in rows if row["status"] == "skipped")
    valid_ref = sum(1 for row in rows if row["ref_hr"] is not None)
    consensus_events = sum(1 for row in rows if (row["consensus_events"] or 0) > 0)
    consensus_hr = sum(1 for row in rows if row["consensus_hr"] is not None)

    consensus_pairs = []
    model_pairs = defaultdict(list)
    model_events = Counter()
    model_hr_count = Counter()
    flags = Counter()
    over50 = under50 = no_flag20 = no_flag50 = 0
    xqrs_missing = 0
    for row in rows:
        ref = row["ref_hr"]
        if ref is not None and row["consensus_hr"] is not None:
            consensus_pairs.append((float(row["consensus_hr"]), float(ref)))
            error = float(row["consensus_hr"]) - float(ref)
            if error > 50:
                over50 += 1
            elif error < -50:
                under50 += 1
            if not row["flags"] and abs(error) > 20:
                no_flag20 += 1
            if not row["flags"] and abs(error) > 50:
                no_flag50 += 1
        for flag in row["flags"].split("|"):
            if flag:
                flags[flag] += 1
        if row["model_hr"]:
            try:
                payload = json.loads(row["model_hr"])
                counts = json.loads(row["model_counts"] or "{}")
            except Exception:
                continue
            for strategy, value in payload.items():
                key = {"openecg_rpeak": "openecg", "openecg_est": "openecg",
                       "yolo_est": "yolo1d", "semiseg_est": "semiseg",
                       "xqrs": "wfdb_xqrs"}.get(strategy, strategy)
                if counts.get(key, 0) > 0:
                    model_events[strategy] += 1
                if value is None:
                    continue
                model_hr_count[strategy] += 1
                if ref is not None:
                    model_pairs[strategy].append((float(value), float(ref)))
            if not payload.get("xqrs"):
                xqrs_missing += 1

    metrics = [{"strategy": "consensus2", **hr_metrics(consensus_pairs)}]
    for strategy, values in sorted(model_pairs.items()):
        metrics.append({"strategy": strategy, **hr_metrics(values)})
    coverage = []
    for strategy in STRATEGIES:
        if strategy == "consensus2":
            coverage.append({"strategy": strategy, "records_with_events": consensus_events,
                             "records_with_hr": consensus_hr, "records_total": total})
        else:
            coverage.append({"strategy": strategy, "records_with_events": model_events.get(strategy, 0),
                             "records_with_hr": model_hr_count.get(strategy, 0), "records_total": total})
    write_csv(out / "hr_metrics.csv", metrics)
    write_csv(out / "coverage.csv", coverage)

    bins = [(0.0, 60.0, "<60"), (60.0, 100.0, "60-100"),
            (100.0, 140.0, "100-140"), (140.0, 1000.0, ">=140")]
    strata = []
    for strategy, values in [("consensus2", consensus_pairs)] + sorted(model_pairs.items()):
        for low, high, label in bins:
            stats = hr_metrics([(p, r) for p, r in values if low <= r < high])
            if stats.get("n"):
                strata.append({"strategy": strategy, "reference_hr_bpm": label, **stats})
    write_csv(out / "hr_strata.csv", strata)

    batch_rows = []
    for batch in batches:
        b_pairs = [(float(row["consensus_hr"]), float(row["ref_hr"])) for row in batch["rows"]
                   if row["ref_hr"] is not None and row["consensus_hr"] is not None]
        stats = hr_metrics(b_pairs)
        batch_rows.append({
            "batch": batch["label"],
            "records": len(batch["rows"]),
            "valid_reference_hr": sum(1 for row in batch["rows"] if row["ref_hr"] is not None),
            "consensus_hr": stats.get("n", 0),
            "mae_bpm": stats.get("mae_bpm"),
            "rmse_bpm": stats.get("rmse_bpm"),
            "bias_bpm": stats.get("bias_bpm"),
            "runtime_h": round(batch["runtime_s"] / 3600.0, 2) if batch["runtime_s"] else None,
        })
    write_csv(out / "batch_summary.csv", batch_rows)

    summary = {
        "records": total, "done": done, "failed": failed, "skipped": skipped,
        "valid_reference_hr": valid_ref, "consensus_with_events": consensus_events,
        "consensus_with_hr": consensus_hr, "agreement_records": len(consensus_pairs),
        "over_50_bpm": over50, "under_50_bpm": under50,
        "no_flag_over_20_bpm": no_flag20, "no_flag_over_50_bpm": no_flag50,
        "xqrs_missing": xqrs_missing, "flags": dict(flags),
    }
    (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")

    # Combined manifest.
    try:
        import polars as pl

        frames = []
        for db in (Path(args.batch1), Path(args.batch2)):
            conn = sqlite3.connect(db)
            frames.append(pl.read_database(
                "SELECT study_id, subject_id, path, status, error, ref_hr, consensus_hr, "
                "consensus_events, event_times, strategy_times, nan_count, p2p, max_abs, "
                "model_hr, flags, processing_ms FROM records", conn))
            conn.close()
        pl.concat(frames).write_parquet(out / "manifest.parquet")
    except Exception as exc:
        print("manifest export failed:", exc)

    # Combined Bland-Altman.
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        FIG.mkdir(parents=True, exist_ok=True)
        fig, axes = plt.subplots(1, 2, figsize=(12, 4.5), dpi=140, sharey=True)
        for ax, (name, values) in zip(axes, (("consensus2", consensus_pairs),
                                             ("xqrs", model_pairs.get("xqrs", [])))):
            if not values:
                ax.set_visible(False)
                continue
            predicted = np.asarray([p for p, _ in values])
            reference = np.asarray([r for _, r in values])
            mean = 0.5 * (predicted + reference)
            diff = predicted - reference
            bias = float(diff.mean())
            sd = float(diff.std(ddof=1))
            ax.hexbin(mean, diff, gridsize=80, cmap="Blues", mincnt=1, bins="log")
            ax.axhline(bias, color="#c62828", linewidth=1.1)
            ax.axhline(bias + 1.96 * sd, color="#555", linestyle="--", linewidth=0.8)
            ax.axhline(bias - 1.96 * sd, color="#555", linestyle="--", linewidth=0.8)
            ax.set_title(f"{name} (n={len(values):,})", fontsize=9)
            ax.set_xlabel("mean HR (bpm)")
            ax.grid(alpha=0.2)
        axes[0].set_ylabel("predicted - reference (bpm)")
        fig.suptitle("Full MIMIC cohort: HR agreement with machine rr_interval", fontsize=11)
        fig.tight_layout()
        fig.savefig(FIG / "hr_bland_altman_full.png")
        plt.close(fig)
    except Exception as exc:
        print("figure failed:", exc)

    total_runtime = sum(batch["runtime_s"] or 0 for batch in batches) / 3600.0
    max_temp = None
    for batch in batches:
        path = Path(args.batch1 if batch["label"] == "batch1" else args.batch2).parent / "resource_summary.csv"
        if path.exists():
            with path.open(newline="") as handle:
                row = next(csv.DictReader(handle), None)
            if row and row.get("max_temp_c"):
                value = float(row["max_temp_c"])
                max_temp = value if max_temp is None else max(max_temp, value)

    lines = [
        "# Full-cohort MIMIC-IV-ECG ventricular localisation and HR evaluation",
        "",
        "Two subject-hash batches, production consensus, lead II. No training or",
        "repeated inference on benchmark datasets.",
        "",
        "## Coverage",
        "",
        "| Stage | Records |",
        "|---|---:|",
        f"| Accessible cohort | {total:,} |",
        f"| Successfully processed | {done:,} |",
        f"| Failed | {failed:,} |",
        f"| Skipped | {skipped:,} |",
        f"| Valid machine reference HR | {valid_ref:,} |",
        f"| Consensus events present | {consensus_events:,} |",
        f"| Usable consensus HR | {consensus_hr:,} |",
        f"| Agreement records | {len(consensus_pairs):,} |",
        "",
        "## HR agreement",
        "",
        "| Strategy | n | MAE | RMSE | Bias | 95% LoA | r |",
        "|---|---:|---:|---:|---:|---|---:|",
    ]
    for row in metrics:
        if not row.get("n"):
            continue
        lines.append(
            f"| {row['strategy']} | {row['n']:,} | {row['mae_bpm']:.2f} | "
            f"{row['rmse_bpm']:.2f} | {row['bias_bpm']:+.2f} | "
            f"{row['loa_low']:+.1f} to {row['loa_high']:+.1f} | "
            f"{'n/a' if row.get('pearson_r') is None else f'{row[chr(112)+chr(101)+chr(97)+chr(114)+chr(115)+chr(111)+chr(110)+chr(95)+chr(114)]:.3f}'} |"
        )
    lines += [
        "",
        "MIMIC `rr_interval` is a machine measurement, not human-consensus truth.",
        "",
        "## HR stratification",
        "",
        "| Strategy | Reference HR | n | MAE | Bias |",
        "|---|---|---:|---:|---:|",
    ]
    for row in strata:
        if row["strategy"] != "consensus2":
            continue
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
        "## Failure highlights",
        "",
        f"- Over-estimated by more than 50 bpm: **{over50:,}**",
        f"- Under-estimated by more than 50 bpm: **{under50:,}**",
        f"- |error| > 20 bpm with no QC flag: **{no_flag20:,}**",
        f"- |error| > 50 bpm with no QC flag: **{no_flag50:,}**",
        f"- XQRS missing usable HR: **{xqrs_missing:,}**",
        "",
        "| Flag | Records |",
        "|---|---:|",
    ]
    for flag, count in flags.most_common():
        lines.append(f"| `{flag}` | {count:,} |")
    lines += [
        "",
        "## Batches and resources",
        "",
        "| Batch | Records | Consensus HR | MAE | RMSE | Bias | Runtime (h) |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for row in batch_rows:
        lines.append(
            f"| {row['batch']} | {row['records']:,} | {row['consensus_hr']:,} | "
            f"{row['mae_bpm']:.2f} | {row['rmse_bpm']:.2f} | {row['bias_bpm']:+.2f} | {row['runtime_h']} |"
        )
    lines += [
        "",
        f"- Combined runtime: **{total_runtime:.2f} h**",
        f"- Maximum recorded temperature: **{max_temp} °C** (target < 90)",
        "- Row-level outputs and the combined manifest are local-only.",
        "",
        "## Top failure modes",
        "",
        "1. **Silent HR errors**: large residuals can occur without a QC flag,",
        "   especially low-amplitude records with P/T oversensing.",
        "2. **Over-detection**: duplicate events drive rates far above the machine",
        "   reference; `short_rr` catches only part of them.",
        "3. **Under-detection**: missed beats produce very low event counts and",
        "   large negative errors.",
        "4. **XQRS amplitude sensitivity**: coverage falls sharply below ~0.76 mV p2p.",
        "5. **Tachycardia stratum** is the weakest (MAE roughly 5 bpm, wide LoA).",
        "",
        "The detailed failure analysis is in",
        "`results/reports/mimic_full_localisation_batch1_analysis.md` and",
        "`results/reports/mimic_full_localisation_failure_analysis.md`.",
        "",
    ]
    report.write_text("\n".join(lines) + "\n")
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
