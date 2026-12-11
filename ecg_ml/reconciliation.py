"""Training-label harmonisation and Challenge evaluator adapters.

This module is deliberately separate from the original Challenge annotations.
It defines a *canonical training label space* that merges only the two
synonym pairs requested by the reconciliation plan (PVC/VPB and PAC/SVPB).
CRBBB and RBBB remain separate training targets.

Original codes are never discarded by this module: ``map_original_codes``
returns the original codes, the canonical codes, and an explicit mapping trail
for every input code.  Unscored codes are reported as ``unscored_preserved``.
"""

from __future__ import annotations

import csv
from collections.abc import Iterable, Sequence
from pathlib import Path

import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parent.parent
EVAL_DIR = PROJECT_ROOT / "third_party/evaluation-2020"
MAPPING_VERSION = "challenge2020-reconciliation-v1"

# Official Challenge equivalence groups, in the scorer's order.
EQUIVALENT_CLASSES: tuple[tuple[str, ...], ...] = (
    ("713427006", "59118001"),  # CRBBB / RBBB
    ("284470004", "63593006"),  # PAC / SVPB
    ("427172004", "17338001"),  # PVC / VPB
)

# Canonical training merges.  CRBBB/RBBB are intentionally NOT merged.
CANONICAL_MERGES: dict[str, str] = {
    "17338001": "427172004",  # VPB -> PVC
    "63593006": "284470004",  # SVPB -> PAC
}

CANONICAL_LABELS: dict[str, str] = {
    "427172004": "PVC",
    "284470004": "PAC",
}


def _clean_code(value: object) -> str:
    return str(value).strip()


def load_label_mapping(
    path: Path | None = None,
) -> dict[str, dict[str, str]]:
    """Load the official scored/unscored SNOMED mapping.

    Returns a dict keyed by SNOMED code with description, abbreviation and
    scored status.
    """

    if path is None:
        paths = [
            EVAL_DIR / "dx_mapping_scored.csv",
            EVAL_DIR / "dx_mapping_unscored.csv",
        ]
    else:
        paths = [path]

    mapping: dict[str, dict[str, str]] = {}
    for source in paths:
        scored = "scored" if "scored" in source.name and "unscored" not in source.name else "unscored"
        with source.open(encoding="utf-8-sig", newline="") as handle:
            for row in csv.DictReader(handle):
                code = _clean_code(row["SNOMED CT Code"])
                mapping[code] = {
                    "code": code,
                    "description": row.get("Dx", ""),
                    "abbreviation": row.get("Abbreviation", ""),
                    "scored": scored,
                    "notes": row.get("Notes", ""),
                }
    return mapping


def load_scored_codes() -> list[str]:
    """Return the 27 scored SNOMED codes in the official weights order."""

    codes: list[str] = []
    path = EVAL_DIR / "dx_mapping_scored.csv"
    with path.open(encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            code = _clean_code(row["SNOMED CT Code"])
            if code:
                codes.append(code)
    return codes


def canonical_training_codes(scored_codes: Sequence[str] | None = None) -> list[str]:
    """Return the canonical training label space (25 codes).

    VPB and SVPB are removed after mapping to PVC and PAC.  CRBBB and RBBB
    remain separate, so the space has 27 - 2 = 25 codes.
    """

    codes = list(scored_codes) if scored_codes is not None else load_scored_codes()
    return [code for code in codes if code not in CANONICAL_MERGES]


def canonical_name(code: str, mapping: dict[str, dict[str, str]] | None = None) -> str:
    if code in CANONICAL_LABELS:
        return CANONICAL_LABELS[code]
    if mapping is None:
        mapping = load_label_mapping()
    return mapping.get(code, {}).get("abbreviation", code)


def map_original_codes(
    codes: Iterable[str],
    *,
    scored_codes: Sequence[str] | None = None,
) -> dict[str, list]:
    """Map original SNOMED codes to the canonical training space.

    Returns a dict with:

    - ``original``: de-duplicated original codes, order preserved
    - ``canonical``: canonical codes, order preserved
    - ``mapping``: one record per original code
    - ``unscored_preserved``: original codes outside the 27 scored classes
    - ``unknown``: codes not present in the official mapping at all
    """

    scored = set(scored_codes) if scored_codes is not None else set(load_scored_codes())
    official = load_label_mapping()

    original: list[str] = []
    canonical: list[str] = []
    trail: list[dict[str, str]] = []
    unscored: list[str] = []
    unknown: list[str] = []

    for raw in codes:
        code = _clean_code(raw)
        if not code or code in original:
            continue
        original.append(code)

        if code in CANONICAL_MERGES:
            target = CANONICAL_MERGES[code]
            rule = "merge_synonym"
        elif code in scored:
            target = code
            rule = "identity_scored"
        elif code in official:
            target = code
            rule = "unscored_preserved"
            unscored.append(code)
        else:
            target = code
            rule = "unknown_preserved"
            unknown.append(code)

        if target not in canonical:
            canonical.append(target)
        trail.append(
            {
                "original_code": code,
                "original_abbreviation": official.get(code, {}).get("abbreviation", code),
                "canonical_code": target,
                "canonical_abbreviation": canonical_name(target, official),
                "rule": rule,
            }
        )

    return {
        "original": original,
        "canonical": canonical,
        "mapping": trail,
        "unscored_preserved": unscored,
        "unknown": unknown,
    }


def canonical_multihot(codes: Iterable[str], canonical_codes: Sequence[str]) -> np.ndarray:
    index = {code: i for i, code in enumerate(canonical_codes)}
    vector = np.zeros(len(canonical_codes), dtype=np.float32)
    for code in map_original_codes(codes)["canonical"]:
        if code in index:
            vector[index[code]] = 1.0
    return vector


def evaluator_representative(code: str) -> str:
    for group in EQUIVALENT_CLASSES:
        if code in group:
            return group[0]
    return code


def load_evaluator_classes(weights_path: Path | None = None) -> list[str]:
    """Return the evaluator class order after official equivalence merging.

    This mirrors ``load_weights`` in the official scorer: equivalent codes are
    replaced by the first member of their group, then duplicates are removed
    while preserving first-occurrence order.
    """

    path = weights_path or EVAL_DIR / "weights.csv"
    with path.open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.reader(handle))
    if not rows:
        raise ValueError(f"empty weights file: {path}")

    labels = [row[0].strip() for row in rows[1:] if row and row[0].strip()]
    replaced = [evaluator_representative(label) for label in labels]
    classes: list[str] = []
    for label in replaced:
        if label not in classes:
            classes.append(label)
    return classes


def canonical_to_evaluator(
    values: np.ndarray,
    canonical_codes: Sequence[str],
    evaluator_codes: Sequence[str] | None = None,
    *,
    combine: str = "max",
) -> np.ndarray:
    """Map canonical training outputs to the evaluator class space.

    ``values`` may be one-dimensional ``(n_canonical,)`` or batched
    ``(..., n_canonical)``.  Equivalent canonical codes (currently CRBBB and
    RBBB) are combined into the evaluator representative.

    The official scorer uses ``any`` for binary outputs and the mean for scalar
    outputs when duplicate equivalent columns are present.  Use ``combine="max"``
    for binary decisions and ``combine="mean"`` for probabilities if exact
    scorer-emulation is required.
    """

    if combine not in {"max", "mean"}:
        raise ValueError("combine must be 'max' or 'mean'")

    canonical_codes = list(canonical_codes)
    evaluator_codes = list(evaluator_codes or load_evaluator_classes())
    values = np.asarray(values)
    if values.shape[-1] != len(canonical_codes):
        raise ValueError(
            f"expected last dimension {len(canonical_codes)}, got {values.shape[-1]}"
        )

    output = np.zeros(values.shape[:-1] + (len(evaluator_codes),), dtype=values.dtype)
    for j, evaluator_code in enumerate(evaluator_codes):
        indices = [
            i
            for i, code in enumerate(canonical_codes)
            if evaluator_representative(code) == evaluator_code
        ]
        if not indices:
            continue
        selected = values[..., indices]
        output[..., j] = selected.max(axis=-1) if combine == "max" else selected.mean(axis=-1)
    return output
