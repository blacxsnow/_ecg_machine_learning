"""Tests for the QRS-to-R-peak positional analysis helpers."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = PROJECT_ROOT / "experiments" / "39_qrs_rpeak_position.py"
spec = importlib.util.spec_from_file_location("qrs_rpeak_position", SCRIPT)
assert spec and spec.loader
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def test_parse_annotation_triples():
    symbols = ["(", "N", ")", "(", "t", ")", "(", "p", ")"]
    samples = [10, 20, 30, 40, 55, 70, 80, 85, 90]
    waves, malformed = module.parse_annotation(symbols, samples)
    assert malformed == 0
    assert waves == [("N", 10, 20, 30), ("t", 40, 55, 70), ("p", 80, 85, 90)]


def test_parse_annotation_counts_malformed():
    waves, malformed = module.parse_annotation(["(", "N", "(", "t", ")"], [1, 2, 3, 4, 5])
    assert len(waves) == 1
    assert malformed >= 1


def test_percentiles_and_icc():
    values = np.array([0.2, 0.4, 0.4, 0.6, 0.8])
    stats = module._percentiles(values)
    assert stats["n"] == 5
    assert abs(stats["median"] - 0.4) < 1e-9
    assert stats["p05"] <= stats["median"] <= stats["p95"]

    groups = np.array(["a", "a", "b", "b", "b"])
    icc = module.icc_one_way(np.array([0.1, 0.1, 0.9, 0.9, 0.9]), groups)
    assert icc is not None and 0.0 <= icc <= 1.0


def test_fit_and_predict_alpha():
    events = [
        {"alpha": 0.4, "qrs_duration_ms": 100.0, "lead": "ii", "apex_polarity": "positive", "record": "1"},
        {"alpha": 0.5, "qrs_duration_ms": 120.0, "lead": "ii", "apex_polarity": "positive", "record": "2"},
        {"alpha": 0.2, "qrs_duration_ms": 90.0, "lead": "v1", "apex_polarity": "negative", "record": "3"},
    ]
    fit = module.fit_alpha_model(events)
    assert abs(fit["pooled_median"] - 0.4) < 1e-9
    assert fit["lead_median"]["v1"] == 0.2
    assert module.predict_alpha("midpoint", events[0], fit) == 0.5
    assert module.predict_alpha("pooled", events[0], fit) == fit["pooled_median"]
    assert module.predict_alpha("lead", events[2], fit) == 0.2
    assert 0.0 <= module.predict_alpha("duration", events[0], fit) <= 1.0
