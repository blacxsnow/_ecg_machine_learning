"""Tests for the lead-decision manifest builder."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import polars as pl

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = PROJECT_ROOT / "experiments" / "34_lead_decision_manifests.py"

spec = importlib.util.spec_from_file_location("lead_decision_manifests", SCRIPT)
assert spec and spec.loader
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def test_build_manifests_separates_training_and_evaluation(tmp_path):
    manifest = pl.DataFrame(
        {
            "record_uid": ["a", "b", "c", "d"],
            "source": ["chapman", "cpsc", "chapman", "ptbxl"],
            "split": ["train", "test", "train", "val"],
        }
    )
    decisions = {
        "a": {
            "confirmed_excluded": ["V6"],
            "augmented": [],
            "proposed": [],
            "included": [],
        },
        "b": {
            "confirmed_excluded": [],
            "augmented": ["III"],
            "proposed": [],
            "included": [],
        },
        "c": {
            "confirmed_excluded": [],
            "augmented": [],
            "proposed": ["aVL"],
            "included": [],
        },
    }

    frame = module.build_manifests(manifest, decisions)
    by_uid = {row["record_uid"]: row for row in frame.iter_rows(named=True)}

    assert by_uid["a"]["training_eligible"] is False
    assert by_uid["a"]["evaluation_eligible"] is True
    assert by_uid["a"]["requires_missing_lead_handling"] is True

    assert by_uid["b"]["training_eligible"] is True
    assert by_uid["b"]["requires_reconstruction"] is True
    assert by_uid["b"]["augmented_leads"] == "III"

    assert by_uid["c"]["training_eligible"] is True
    assert by_uid["c"]["proposed_exclusions"] == "aVL"

    assert by_uid["d"]["training_eligible"] is True
    assert by_uid["d"]["decision_state"] == "undecided"

    summary = module.write_outputs(frame, tmp_path)
    assert summary["records"] == 4
    assert summary["training_eligible"] == 3
    assert summary["training_excluded"] == 1
    assert summary["records_with_augmented_leads"] == 1
    assert summary["confirmed_excluded_leads"] == 1

    assert (tmp_path / "training_excluded_records.csv").exists()
    assert (tmp_path / "evaluation_only_records.csv").exists()
    assert (tmp_path / "augmented_leads.csv").exists()


def test_queue_records_require_explicit_include():
    manifest = pl.DataFrame(
        {
            "record_uid": ["q_inc", "q_pend", "q_exc", "outside"],
            "source": ["chapman", "chapman", "chapman", "ptbxl"],
            "split": ["train", "train", "train", "train"],
        }
    )
    decisions = {
        "q_inc": {
            "confirmed_excluded": [],
            "augmented": [],
            "proposed": [],
            "included": ["II"],
        },
        "q_exc": {
            "confirmed_excluded": ["V6"],
            "augmented": [],
            "proposed": [],
            "included": [],
        },
    }
    frame = module.build_manifests(
        manifest, decisions, queue_uids={"q_inc", "q_pend", "q_exc"}
    )
    by_uid = {row["record_uid"]: row for row in frame.iter_rows(named=True)}

    assert by_uid["q_inc"]["in_review_queue"] is True
    assert by_uid["q_inc"]["training_eligible"] is True
    assert by_uid["q_inc"]["decision_state"] == "included"

    assert by_uid["q_pend"]["in_review_queue"] is True
    assert by_uid["q_pend"]["training_eligible"] is False
    assert by_uid["q_pend"]["training_eligible_later"] is True
    assert by_uid["q_pend"]["evaluation_eligible"] is True
    assert by_uid["q_pend"]["decision_state"] == "awaiting_review"

    assert by_uid["q_exc"]["training_eligible"] is False
    assert by_uid["q_exc"]["decision_state"] == "training_excluded"

    assert by_uid["outside"]["in_review_queue"] is False
    assert by_uid["outside"]["training_eligible"] is True
    assert by_uid["outside"]["decision_state"] == "undecided"


def test_complete_and_partial_auto_screen_classes():
    manifest = pl.DataFrame(
        {
            "record_uid": ["complete", "partial", "normal"],
            "source": ["mimic", "chapman", "ptbxl"],
            "split": ["test", "train", "train"],
        }
    )
    frame = module.build_manifests(
        manifest,
        {},
        complete_drop={"complete": {"flatline_leads": "I|II"}},
        partial={"partial": {"flatline_leads": "V6"}},
    )
    by_uid = {row["record_uid"]: row for row in frame.iter_rows(named=True)}

    assert by_uid["complete"]["decision_state"] == "complete_drop"
    assert by_uid["complete"]["training_eligible"] is False
    assert by_uid["complete"]["evaluation_eligible"] is False

    assert by_uid["partial"]["decision_state"] == "partial_auto"
    assert by_uid["partial"]["training_eligible"] is False
    assert by_uid["partial"]["training_eligible_later"] is True
    assert by_uid["partial"]["evaluation_eligible"] is True

    assert by_uid["normal"]["decision_state"] == "undecided"
    assert by_uid["normal"]["training_eligible"] is True


def test_load_decisions_ignores_unconfirmed_exclusions(tmp_path):
    path = tmp_path / "decisions.csv"
    path.write_text(
        "record_uid,lead,decision,confirmed,augmented\n"
        "a,V6,exclude,true,false\n"
        "a,III,exclude,true,true\n"
        "a,aVL,exclude,false,false\n"
        "a,V5,include,true,false\n"
        "b,V1,exclude,false,false\n",
        encoding="utf-8",
    )
    grouped = module.load_decisions(path)
    assert grouped["a"]["confirmed_excluded"] == ["V6"]
    assert grouped["a"]["augmented"] == ["III"]
    assert grouped["a"]["proposed"] == ["aVL"]
    assert grouped["a"]["included"] == ["V5"]
    assert grouped["b"]["confirmed_excluded"] == []
    assert grouped["b"]["proposed"] == ["V1"]
