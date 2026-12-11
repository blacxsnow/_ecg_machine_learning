"""Tests for the consensus ablation helper."""

from __future__ import annotations

import importlib.util
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = PROJECT_ROOT / "experiments" / "42_consensus_ablation.py"
spec = importlib.util.spec_from_file_location("consensus_ablation", SCRIPT)
assert spec and spec.loader
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def _event(dataset, record, base, kind, time_ms):
    return {
        "dataset": dataset,
        "record": record,
        "base_model": base,
        "kind": kind,
        "time_ms": float(time_ms),
        "n_leads": 1,
        "spread_ms": 0.0,
    }


def test_consensus_counts_openecg_once_and_excludes_neurokit2():
    rows = [
        _event("demo", "r1", "xqrs", "rpeak", 1000),
        _event("demo", "r1", "neurokit2", "rpeak", 1000),
        _event("demo", "r1", "openecg", "rpeak", 1000),
        _event("demo", "r1", "openecg", "qrs_estimate", 1010),
        _event("demo", "r1", "yolo1d", "qrs_estimate", 2000),
    ]
    with_nk_2 = module.build_consensus(rows, exclude_neurokit2=False, min_models=2)
    assert len(with_nk_2) == 1
    assert abs(with_nk_2[0] - 1000.0) < 1e-9

    with_nk_3 = module.build_consensus(rows, exclude_neurokit2=False, min_models=3)
    assert len(with_nk_3) == 1

    without_nk_2 = module.build_consensus(rows, exclude_neurokit2=True, min_models=2)
    assert len(without_nk_2) == 1

    # Only xqrs and openecg remain -> consensus >=3 is infeasible.
    without_nk_3 = module.build_consensus(rows, exclude_neurokit2=True, min_models=3)
    assert without_nk_3 == []


def test_empty_input_and_base_model_inventory():
    assert module.build_consensus([], exclude_neurokit2=False, min_models=2) == []
    rows = [
        _event("demo", "r1", "xqrs", "rpeak", 1000),
        _event("demo", "r1", "openecg", "rpeak", 1000),
        _event("demo", "r1", "openecg", "qrs_estimate", 1010),
        _event("demo", "r2", "yolo1d", "qrs_estimate", 1200),
    ]
    models = module.base_models_by_dataset(rows)
    assert models["demo"] == {"xqrs", "openecg", "yolo1d"}
