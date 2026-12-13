#!/usr/bin/env python3
"""Build training/evaluation manifests from Workbench lead decisions.

The Workbench exports one row per lead decision.  This script joins those
decisions to the frozen cohort manifest and writes:

* a complete cohort-level decision manifest;
* the records that remain eligible for training;
* the records dropped from training but still available for evaluation;
* the augmented limb leads that should be reconstructed from I and II;
* a short Markdown report.

The frozen cohort and cached signals are never modified.
"""

from __future__ import annotations

import argparse
import csv
import json
import urllib.error
import urllib.request
from collections import defaultdict
from pathlib import Path

import polars as pl

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MANIFEST = PROJECT_ROOT / "results/tables/experiment_a/cohort_manifest.parquet"
DEFAULT_OUT = PROJECT_ROOT / "results/tables/lead_decisions"
DEFAULT_REPORT = PROJECT_ROOT / "results/reports/lead_decisions.md"
DEFAULT_QUEUE = PROJECT_ROOT / "results/tables/full_signal_audit/workbench_review_queue.csv"


def _truthy(value: str | None) -> bool:
    return (value or "").strip().lower() in {"1", "true", "yes", "y"}


def fetch_decisions(api_base: str, destination: Path) -> None:
    """Download the Workbench decision export to *destination*."""
    url = api_base.rstrip("/") + "/api/review/leads/export"
    destination.parent.mkdir(parents=True, exist_ok=True)
    try:
        with urllib.request.urlopen(url, timeout=60) as response:
            destination.write_bytes(response.read())
    except (urllib.error.URLError, OSError) as exc:
        raise SystemExit(f"could not fetch {url}: {exc}") from exc


def validate_decisions(path: Path, manifest_uids: set[str],
                       queue_uids: set[str] | None = None) -> list[str]:
    """Fail-closed validation of the Workbench decision export.

    Returns a list of human-readable errors.  An empty list means the file is
    internally consistent and every decision refers to a frozen cohort record.
    """
    if not path.exists():
        return []
    errors: list[str] = []
    seen: dict[tuple[str, str], str] = {}
    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        required = {"record_uid", "lead", "decision"}
        missing = required - set(reader.fieldnames or [])
        if missing:
            return [f"decision file missing columns: {', '.join(sorted(missing))}"]
        for line_number, row in enumerate(reader, start=2):
            uid = (row.get("record_uid") or "").strip()
            lead = (row.get("lead") or "").strip()
            decision = (row.get("decision") or "").strip().lower()
            if not uid or not lead:
                errors.append(f"line {line_number}: empty record_uid or lead")
                continue
            if decision not in {"include", "exclude"}:
                errors.append(f"line {line_number}: unsupported decision {decision!r}")
                continue
            if uid not in manifest_uids:
                errors.append(f"line {line_number}: {uid} is not in the frozen cohort")
            key = (uid, lead)
            if key in seen:
                errors.append(f"line {line_number}: duplicate decision for {uid}/{lead} "
                              f"({seen[key]} vs {decision})")
            else:
                seen[key] = decision
    for uid in sorted((queue_uids or set()) - manifest_uids):
        errors.append(f"review queue UID not in frozen cohort: {uid}")
    return errors


def load_decisions(path: Path) -> dict[str, dict[str, list[str]]]:
    """Return confirmed and proposed lead decisions grouped by record_uid."""
    grouped: dict[str, dict[str, list[str]]] = defaultdict(
        lambda: {
            "confirmed_excluded": [],
            "augmented": [],
            "proposed": [],
            "included": [],
        }
    )
    if not path.exists():
        return grouped

    with path.open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            record_uid = (row.get("record_uid") or "").strip()
            lead = (row.get("lead") or "").strip()
            decision = (row.get("decision") or "").strip()
            if not record_uid or not lead:
                continue
            entry = grouped[record_uid]
            if decision == "include":
                entry["included"].append(lead)
            elif decision == "exclude":
                if not _truthy(row.get("confirmed")):
                    entry["proposed"].append(lead)
                elif _truthy(row.get("augmented")):
                    entry["augmented"].append(lead)
                else:
                    entry["confirmed_excluded"].append(lead)
    return grouped


def load_queue_uids(path: Path) -> set[str]:
    """Record UIDs that appear in the Workbench review queue."""
    if not path.exists():
        return set()
    with path.open(newline="", encoding="utf-8") as handle:
        return {
            (row.get("record_uid") or "").strip()
            for row in csv.DictReader(handle)
            if (row.get("record_uid") or "").strip()
        }


def load_auto_screen(
    out_dir: Path,
) -> tuple[dict[str, dict[str, str]], dict[str, dict[str, str]]]:
    """Load complete-drop and partial-record manifests, if present."""
    def _load(name: str) -> dict[str, dict[str, str]]:
        path = out_dir / name
        if not path.exists():
            return {}
        with path.open(newline="", encoding="utf-8") as handle:
            return {
                (row.get("record_uid") or "").strip(): row
                for row in csv.DictReader(handle)
                if (row.get("record_uid") or "").strip()
            }

    def _normalise(row: dict[str, str]) -> dict[str, str]:
        row = dict(row)
        row["flatline_leads"] = (
            row.get("flatline_leads")
            or row.get("nonfinite_leads")
            or row.get("affected_leads")
            or ""
        )
        return row

    complete: dict[str, dict[str, str]] = {}
    for name in (
        "complete_drop_records.csv",
        "nonfinite_complete_drop_records.csv",
    ):
        for uid, row in _load(name).items():
            complete.setdefault(uid, _normalise(row))

    partial: dict[str, dict[str, str]] = {}
    for name in ("partial_records.csv", "nonfinite_partial_records.csv"):
        for uid, row in _load(name).items():
            if uid not in complete:
                partial.setdefault(uid, _normalise(row))

    return complete, partial


def build_manifests(
    manifest: pl.DataFrame,
    decisions: dict[str, dict[str, list[str]]],
    complete_drop: dict[str, dict[str, str]] | None = None,
    partial: dict[str, dict[str, str]] | None = None,
    queue_uids: set[str] | None = None,
) -> pl.DataFrame:
    complete_drop = complete_drop or {}
    partial = partial or {}
    queue_uids = queue_uids or set()
    rows = []
    for row in manifest.iter_rows(named=True):
        record_uid = str(row["record_uid"])
        entry = decisions.get(record_uid, {})
        excluded = sorted(set(entry.get("confirmed_excluded", [])))
        augmented = sorted(set(entry.get("augmented", [])))
        proposed = sorted(set(entry.get("proposed", [])))
        included = sorted(set(entry.get("included", [])))
        in_queue = record_uid in queue_uids

        # Opt-in policy: a record that was raised in the review queue enters
        # training only after an explicit INCLUDE.  Records outside the queue
        # are unaffected.
        if in_queue:
            training_eligible = bool(included) and not excluded
        else:
            training_eligible = len(excluded) == 0
        evaluation_eligible = True
        training_eligible_later = training_eligible
        auto_class = ""

        if record_uid in complete_drop:
            auto_class = "complete_drop"
            decision_state = "complete_drop"
            training_eligible = False
            evaluation_eligible = False
            training_eligible_later = False
            reason = "complete flatline/no-signal: " + (
                complete_drop[record_uid].get("flatline_leads") or ""
            )
        elif record_uid in partial:
            auto_class = "partial_auto"
            decision_state = "partial_auto"
            training_eligible = False
            training_eligible_later = True
            reason = "partial no-signal (flatline/nonfinite), retained for later training: " + (
                partial[record_uid].get("flatline_leads") or ""
            )
        elif excluded:
            decision_state = "training_excluded"
            reason = "confirmed excluded lead: " + ", ".join(excluded)
        elif augmented:
            decision_state = "training_augmented"
            reason = "augmented from I/II: " + ", ".join(augmented)
        elif included:
            decision_state = "included"
            reason = "explicitly included"
        elif in_queue:
            decision_state = "awaiting_review"
            training_eligible = False
            training_eligible_later = True
            reason = "in review queue; no explicit INCLUDE yet"
        else:
            decision_state = "undecided"
            reason = ""

        rows.append({
            "record_uid": record_uid,
            "source": str(row.get("source") or ""),
            "split": str(row.get("split") or ""),
            "decision_state": decision_state,
            "auto_screen_class": auto_class,
            "in_review_queue": in_queue,
            "excluded_leads": "|".join(excluded),
            "augmented_leads": "|".join(augmented),
            "proposed_exclusions": "|".join(proposed),
            "included_leads": "|".join(included),
            "training_eligible": training_eligible,
            "training_eligible_later": training_eligible_later,
            "evaluation_eligible": evaluation_eligible,
            "requires_reconstruction": bool(augmented),
            "requires_missing_lead_handling": bool(excluded) or bool(auto_class),
            "reason": reason,
        })
    return pl.DataFrame(rows, infer_schema_length=None)


def later_records(frame: pl.DataFrame) -> pl.DataFrame:
    """Records that may train later but are not training-eligible now."""
    return frame.filter(pl.col("training_eligible_later") & ~pl.col("training_eligible"))


def write_outputs(frame: pl.DataFrame, out_dir: Path) -> dict[str, int]:
    out_dir.mkdir(parents=True, exist_ok=True)
    frame.write_csv(out_dir / "cohort_lead_manifest.csv")

    training = frame.filter(pl.col("training_eligible"))
    later = later_records(frame)
    complete = frame.filter(pl.col("auto_screen_class") == "complete_drop")
    partial = frame.filter(pl.col("auto_screen_class") == "partial_auto")
    dropped = frame.filter(
        (~pl.col("training_eligible")) & (pl.col("auto_screen_class") == "")
    )
    augmented = frame.filter(pl.col("requires_reconstruction"))
    proposed = frame.filter(pl.col("proposed_exclusions") != "")

    training.select("record_uid", "source", "split").write_csv(
        out_dir / "training_eligible_records.csv"
    )
    later.select("record_uid", "source", "split").write_csv(
        out_dir / "training_eligible_later_records.csv"
    )
    dropped.select(
        "record_uid", "source", "split", "excluded_leads", "reason"
    ).write_csv(out_dir / "training_excluded_records.csv")
    dropped.select(
        "record_uid", "source", "split", "excluded_leads", "reason"
    ).write_csv(out_dir / "evaluation_only_records.csv")
    complete.select(
        "record_uid", "source", "split", "excluded_leads", "reason"
    ).write_csv(out_dir / "complete_drop_cohort_records.csv")
    partial.select(
        "record_uid", "source", "split", "excluded_leads", "reason"
    ).write_csv(out_dir / "partial_cohort_records.csv")
    augmented.select(
        "record_uid", "source", "split", "augmented_leads"
    ).write_csv(out_dir / "augmented_leads.csv")
    proposed.select(
        "record_uid", "source", "split", "proposed_exclusions"
    ).write_csv(out_dir / "proposed_exclusions.csv")

    def _item_count(column: str) -> int:
        return sum(
            len([item for item in (value or "").split("|") if item])
            for value in frame[column].to_list()
        )

    summary = {
        "records": frame.height,
        "training_eligible": training.height,
        "training_eligible_later": later.height,
        "training_excluded": dropped.height,
        "complete_drop_records": complete.height,
        "partial_records": partial.height,
        "evaluation_eligible": frame.filter(pl.col("evaluation_eligible")).height,
        "records_with_augmented_leads": augmented.height,
        "records_with_proposed_exclusions": proposed.height,
        "confirmed_excluded_leads": _item_count("excluded_leads"),
        "augmented_leads": _item_count("augmented_leads"),
        "queue_records": frame.filter(pl.col("in_review_queue")).height,
        "queue_training_included": frame.filter(
            pl.col("in_review_queue") & pl.col("training_eligible")
        ).height,
        "queue_awaiting_review": frame.filter(
            pl.col("decision_state") == "awaiting_review"
        ).height,
        "queue_training_excluded": frame.filter(
            pl.col("in_review_queue") & (pl.col("decision_state") == "training_excluded")
        ).height,
    }
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    return summary


def write_report(summary: dict[str, int], report: Path) -> None:
    report.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        "# Lead decision manifests",
        "",
        "Generated from Workbench lead decisions and the frozen cohort manifest.",
        "The frozen cohort, cache and source signals are not modified.",
        "",
        "## Policy",
        "",
        "- `INCLUDE`: keep the native lead.",
        "- `EXCLUDE` + not augmented: drop the record from training; it remains",
        "  eligible for validation/testing but needs explicit missing-lead handling.",
        "- `EXCLUDE` + augmented: reconstruct the lead from I and II and keep the",
        "  record in training.",
        "- **Opt-in rule:** a record that appears in the Workbench review queue",
        "  enters training only after an explicit `INCLUDE`. Queue records with no",
        "  decision stay `awaiting_review`: they are excluded from training but",
        "  remain evaluation-eligible until flagged.",
        "- Complete flatline/no-signal records are dropped from both training and",
        "  evaluation.",
        "- Partial flatline records are retained as `partial_auto` records; they",
        "  are not in the current training list but are available for later",
        "  training with missing-lead handling.",
        "- Unconfirmed/proposed exclusions are not applied. They are listed",
        "  separately so erroneously flagged records are not lost.",
        "- The existing Experiment A/B scripts are not modified; this manifest",
        "  is the explicit drop list for the next training run.",
        "",
        "## Counts",
        "",
        f"- Records: **{summary['records']:,}**",
        f"- Training-eligible records: **{summary['training_eligible']:,}**",
        f"- Training-eligible later (partial flatline): **{summary['training_eligible_later']:,}**",
        f"- Records dropped from training: **{summary['training_excluded']:,}**",
        f"- Complete no-signal drops: **{summary['complete_drop_records']:,}**",
        f"- Partial records: **{summary['partial_records']:,}**",
        f"- Records with augmented leads: **{summary['records_with_augmented_leads']:,}**",
        f"- Records with proposed exclusions: **{summary['records_with_proposed_exclusions']:,}**",
        f"- Confirmed excluded leads: **{summary['confirmed_excluded_leads']:,}**",
        f"- Augmented leads: **{summary['augmented_leads']:,}**",
        f"- Queue records in the cohort: **{summary['queue_records']:,}**",
        f"- Queue records explicitly included for training: **{summary['queue_training_included']:,}**",
        f"- Queue records still awaiting review (training-excluded): **{summary['queue_awaiting_review']:,}**",
        f"- Queue records excluded after review: **{summary['queue_training_excluded']:,}**",
        "",
        "## Outputs",
        "",
        "```text",
        "cohort_lead_manifest.csv",
        "training_eligible_records.csv",
        "training_eligible_later_records.csv",
        "training_excluded_records.csv",
        "evaluation_only_records.csv",
        "complete_drop_cohort_records.csv",
        "partial_cohort_records.csv",
        "augmented_leads.csv",
        "proposed_exclusions.csv",
        "summary.json",
        "```",
        "",
    ]
    report.write_text("\n".join(lines))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--decisions",
        default=str(DEFAULT_OUT / "workbench_lead_decisions.csv"),
        help="CSV exported from /api/review/leads/export.",
    )
    parser.add_argument(
        "--api",
        default="",
        help="Fetch the decision CSV from a running Workbench, e.g. http://127.0.0.1:5001.",
    )
    parser.add_argument(
        "--manifest",
        default=str(DEFAULT_MANIFEST),
        help="Frozen cohort manifest Parquet.",
    )
    parser.add_argument(
        "--review-queue",
        default=str(DEFAULT_QUEUE),
        help="Workbench review queue CSV; records in it require an explicit INCLUDE to train.",
    )
    parser.add_argument(
        "--out",
        default=str(DEFAULT_OUT),
        help="Output directory.",
    )
    parser.add_argument(
        "--report",
        default=str(DEFAULT_REPORT),
        help="Markdown report path.",
    )
    args = parser.parse_args()

    decisions_path = Path(args.decisions)
    manifest_path = Path(args.manifest)
    out_dir = Path(args.out)
    if not manifest_path.exists():
        raise SystemExit(f"manifest not found: {manifest_path}")

    if args.api:
        fetch_decisions(args.api, decisions_path)
        print(f"fetched decisions to {decisions_path}")

    manifest = pl.read_parquet(manifest_path)
    manifest_uids = {str(value) for value in manifest["record_uid"].to_list()}
    queue_uids = load_queue_uids(Path(args.review_queue))
    errors = validate_decisions(decisions_path, manifest_uids, queue_uids)
    if errors:
        raise SystemExit("decision validation failed:\n- " + "\n- ".join(errors))
    decisions = load_decisions(decisions_path)
    complete_drop, partial = load_auto_screen(out_dir)
    frame = build_manifests(manifest, decisions, complete_drop, partial, queue_uids)
    summary = write_outputs(frame, out_dir)
    write_report(summary, Path(args.report))

    print(json.dumps(summary, indent=2))
    if not decisions_path.exists():
        print(f"note: decision file not found: {decisions_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
