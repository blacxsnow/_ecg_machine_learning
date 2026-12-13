"""Tests for fail-closed lead-decision validation."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "lead_decisions", ROOT / "experiments/34_lead_decision_manifests.py")
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def write_csv(path: Path, header: list[str], rows: list[list[str]]) -> Path:
    path.write_text("\n".join([",".join(header)] + [",".join(row) for row in rows]) + "\n")
    return path


def test_valid_decisions_pass(tmp_path):
    path = write_csv(tmp_path / "d.csv",
                     ["record_uid", "lead", "decision"],
                     [["uid1", "V1", "include"], ["uid1", "V5", "exclude"],
                      ["uid2", "II", "include"]])
    errors = MODULE.validate_decisions(path, {"uid1", "uid2"}, {"uid1"})
    assert errors == []


def test_missing_file_is_allowed(tmp_path):
    assert MODULE.validate_decisions(tmp_path / "missing.csv", {"uid1"}) == []


def test_unknown_uid_fails(tmp_path):
    path = write_csv(tmp_path / "d.csv",
                     ["record_uid", "lead", "decision"],
                     [["ghost", "V1", "include"]])
    errors = MODULE.validate_decisions(path, {"uid1"})
    assert any("not in the frozen cohort" in message for message in errors)


def test_duplicate_and_conflicting_decisions_fail(tmp_path):
    path = write_csv(tmp_path / "d.csv",
                     ["record_uid", "lead", "decision"],
                     [["uid1", "V1", "include"], ["uid1", "V1", "exclude"]])
    errors = MODULE.validate_decisions(path, {"uid1"})
    assert any("duplicate decision" in message for message in errors)


def test_unsupported_decision_and_empty_fields_fail(tmp_path):
    path = write_csv(tmp_path / "d.csv",
                     ["record_uid", "lead", "decision"],
                     [["uid1", "V1", "maybe"], ["", "V2", "include"]])
    errors = MODULE.validate_decisions(path, {"uid1"})
    assert any("unsupported decision" in message for message in errors)
    assert any("empty record_uid or lead" in message for message in errors)


def test_queue_uid_must_belong_to_cohort(tmp_path):
    path = write_csv(tmp_path / "d.csv",
                     ["record_uid", "lead", "decision"], [])
    errors = MODULE.validate_decisions(path, {"uid1"}, {"uid2"})
    assert any("review queue UID not in frozen cohort" in message for message in errors)


def test_missing_columns_fail(tmp_path):
    path = write_csv(tmp_path / "d.csv", ["record_uid", "lead"], [["uid1", "V1"]])
    errors = MODULE.validate_decisions(path, {"uid1"})
    assert errors and "missing columns" in errors[0]

def test_later_records_excludes_currently_eligible():
    import polars as pl

    frame = pl.DataFrame({
        "record_uid": ["a", "b", "c"],
        "training_eligible": [True, False, False],
        "training_eligible_later": [True, True, False],
    })
    later = MODULE.later_records(frame)
    assert later["record_uid"].to_list() == ["b"]
