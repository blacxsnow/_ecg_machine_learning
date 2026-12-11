"""Tests for training-label harmonisation and evaluator adapter."""

from __future__ import annotations

import importlib.util
import tempfile
from pathlib import Path

import numpy as np

from ecg_ml.reconciliation import (
    EQUIVALENT_CLASSES,
    canonical_to_evaluator,
    canonical_training_codes,
    load_evaluator_classes,
    load_scored_codes,
    map_original_codes,
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SCORER = PROJECT_ROOT / "third_party/evaluation-2020/evaluate_12ECG_score.py"
WEIGHTS = PROJECT_ROOT / "third_party/evaluation-2020/weights.csv"


def test_canonical_space_counts():
    scored = load_scored_codes()
    canonical = canonical_training_codes(scored)
    evaluator = load_evaluator_classes()
    assert len(scored) == 27
    assert len(canonical) == 25
    assert len(evaluator) == 24
    assert "17338001" not in canonical  # VPB merged
    assert "63593006" not in canonical  # SVPB merged
    assert "713427006" in canonical  # CRBBB kept
    assert "59118001" in canonical  # RBBB kept


def test_mapping_traceability_and_no_silent_loss():
    mapped = map_original_codes(
        [
            "17338001",
            "427172004",
            "63593006",
            "284470004",
            "713427006",
            "59118001",
            "428750005",
        ]
    )
    assert mapped["original"] == [
        "17338001",
        "427172004",
        "63593006",
        "284470004",
        "713427006",
        "59118001",
        "428750005",
    ]
    assert mapped["canonical"] == [
        "427172004",
        "284470004",
        "713427006",
        "59118001",
        "428750005",
    ]
    assert mapped["unscored_preserved"] == ["428750005"]
    rules = {row["original_code"]: row["rule"] for row in mapped["mapping"]}
    assert rules["17338001"] == "merge_synonym"
    assert rules["63593006"] == "merge_synonym"
    assert rules["713427006"] == "identity_scored"
    assert rules["59118001"] == "identity_scored"


def test_adapter_combines_crbbb_and_rbbb():
    canonical = canonical_training_codes()
    evaluator = load_evaluator_classes()
    probs = np.zeros(len(canonical), dtype=float)
    probs[canonical.index("713427006")] = 0.8
    probs[canonical.index("59118001")] = 0.3
    probs[canonical.index("427172004")] = 0.9

    scalar = canonical_to_evaluator(probs, canonical, evaluator, combine="mean")
    binary = canonical_to_evaluator(
        (probs >= 0.5).astype(float), canonical, evaluator, combine="max"
    )
    idx = evaluator.index("713427006")
    assert np.isclose(scalar[idx], 0.55)
    assert binary[idx] == 1.0
    assert scalar[evaluator.index("427172004")] == 0.9


def _load_scorer():
    spec = importlib.util.spec_from_file_location("evaluate_12ECG_score", SCORER)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_adapter_matches_official_scorer_equivalence_semantics():
    scorer = _load_scorer()
    equivalent = [list(group) for group in EQUIVALENT_CLASSES]
    classes, _ = scorer.load_weights(str(WEIGHTS), equivalent)

    canonical = canonical_training_codes()
    assert classes == load_evaluator_classes()

    probs = np.zeros(len(canonical), dtype=float)
    probs[canonical.index("713427006")] = 0.8
    probs[canonical.index("59118001")] = 0.3
    probs[canonical.index("284470004")] = 0.7
    probs[canonical.index("427172004")] = 0.9
    binary = (probs >= 0.5).astype(int)

    with tempfile.TemporaryDirectory() as tmp:
        output = Path(tmp) / "record.csv"
        with output.open("w", encoding="utf-8", newline="") as handle:
            handle.write(",".join(canonical) + "\n")
            handle.write(",".join(str(int(x)) for x in binary) + "\n")
            handle.write(",".join(f"{x:.6f}" for x in probs) + "\n")

        scorer_binary, scorer_scalar = scorer.load_outputs(
            [str(output)], classes, equivalent
        )

    adapter_binary = canonical_to_evaluator(
        binary, canonical, classes, combine="max"
    )[None, :]
    adapter_scalar = canonical_to_evaluator(
        probs, canonical, classes, combine="mean"
    )[None, :]

    assert np.array_equal(scorer_binary, adapter_binary)
    assert np.allclose(scorer_scalar, adapter_scalar)
