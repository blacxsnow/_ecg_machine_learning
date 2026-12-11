"""Evaluation helpers for the Challenge 2020 multi-label ECG task.

The official scorer is used unchanged except for a NumPy 2 compatibility shim
(``np.bool`` was removed).  All label/probability adapters are explicit so the
27-class training space can be compared with the official 24-class scored
space without hiding the equivalence merge.
"""

from __future__ import annotations

import csv
import importlib.util
from pathlib import Path

import numpy as np
from sklearn.metrics import average_precision_score, roc_auc_score

PROJECT_ROOT = Path(__file__).resolve().parent.parent
EVAL_DIR = PROJECT_ROOT / "third_party/evaluation-2020"


def _load_official_module():
    """Load the official Challenge scorer as a module without editing it."""

    if not hasattr(np, "bool"):
        # The official 2020 scorer still uses the NumPy 1.x alias.
        np.bool = bool  # type: ignore[attr-defined]
    path = EVAL_DIR / "evaluate_12ECG_score.py"
    spec = importlib.util.spec_from_file_location("official_ecg_scorer", path)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load official scorer from {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


OFFICIAL = _load_official_module()

# Official equivalence groups, with the representative code first.
EQUIVALENT_CLASSES: tuple[tuple[str, ...], ...] = (
    ("713427006", "59118001"),  # CRBBB / RBBB
    ("284470004", "63593006"),  # PAC / SVPB
    ("427172004", "17338001"),  # PVC / VPB
)


def load_official_weights():
    """Return official classes (24) and the weight matrix after equivalence."""

    return OFFICIAL.load_weights(
        str(EVAL_DIR / "weights.csv"), EQUIVALENT_CLASSES
    )


def representative_map(scored_codes: list[str]) -> dict[str, str]:
    mapping = {code: code for code in scored_codes}
    for group in EQUIVALENT_CLASSES:
        for code in group:
            mapping[code] = group[0]
    return mapping


def to_official_space(
    probs: np.ndarray,
    labels: np.ndarray,
    scored_codes: list[str],
):
    """Merge the 27 training outputs into the official scored classes.

    Labels use ``max`` (any equivalent positive label is positive); scalar
    outputs use ``mean``, matching the official scorer's ``load_outputs``.
    """

    probs = np.asarray(probs, dtype=np.float64)
    labels = np.asarray(labels, dtype=np.float64)
    official_classes, weights = load_official_weights()
    class_index = {code: i for i, code in enumerate(official_classes)}
    reps = representative_map(scored_codes)

    merged_probs = np.zeros((probs.shape[0], len(official_classes)))
    merged_labels = np.zeros((labels.shape[0], len(official_classes)))
    counts = np.zeros(len(official_classes), dtype=int)
    for source_index, code in enumerate(scored_codes):
        rep = reps[code]
        target_index = class_index[rep]
        merged_probs[:, target_index] += probs[:, source_index]
        merged_labels[:, target_index] = np.maximum(
            merged_labels[:, target_index], labels[:, source_index]
        )
        counts[target_index] += 1
    merged_probs /= counts[None, :]
    return merged_probs, merged_labels, official_classes, weights


def challenge_score(
    probs: np.ndarray,
    labels: np.ndarray,
    scored_codes: list[str],
    *,
    threshold: float = 0.5,
) -> float:
    merged_probs, merged_labels, classes, weights = to_official_space(
        probs, labels, scored_codes
    )
    binary = (merged_probs >= threshold).astype(bool)
    return float(
        OFFICIAL.compute_challenge_metric(
            weights, merged_labels.astype(bool), binary, classes, "426783006"
        )
    )


def official_auc(probs: np.ndarray, labels: np.ndarray, scored_codes: list[str]):
    merged_probs, merged_labels, classes, weights = to_official_space(
        probs, labels, scored_codes
    )
    macro_auroc, macro_auprc, auroc, auprc = OFFICIAL.compute_auc(
        merged_labels.astype(bool), merged_probs
    )
    return {
        "macro_auroc": float(macro_auroc),
        "macro_auprc": float(macro_auprc),
        "classes": classes,
        "per_class_auroc": [float(x) for x in auroc],
        "per_class_auprc": [float(x) for x in auprc],
    }


def _safe_auroc(y_true: np.ndarray, y_prob: np.ndarray) -> float | None:
    if y_true.size == 0 or y_true.min() == y_true.max():
        return None
    return float(roc_auc_score(y_true, y_prob))


def _safe_auprc(y_true: np.ndarray, y_prob: np.ndarray) -> float | None:
    if y_true.size == 0 or y_true.min() == y_true.max():
        return None
    return float(average_precision_score(y_true, y_prob))


def per_class_metrics(
    probs: np.ndarray,
    labels: np.ndarray,
    scored_codes: list[str],
    label_map: dict[str, dict[str, object]],
    *,
    threshold: float = 0.5,
) -> list[dict]:
    probs = np.asarray(probs, dtype=np.float64)
    labels = np.asarray(labels, dtype=np.int64)
    binary = (probs >= threshold).astype(np.int64)
    rows: list[dict] = []
    for index, code in enumerate(scored_codes):
        truth = labels[:, index]
        pred = binary[:, index]
        tp = int(((truth == 1) & (pred == 1)).sum())
        fp = int(((truth == 0) & (pred == 1)).sum())
        fn = int(((truth == 1) & (pred == 0)).sum())
        tn = int(((truth == 0) & (pred == 0)).sum())
        positives = int(truth.sum())
        negatives = int(truth.size - positives)
        info = label_map.get(code, {})
        rows.append(
            {
                "class_index": index,
                "code": code,
                "name": info.get("name", ""),
                "acronym": info.get("acronym", ""),
                "positives": positives,
                "negatives": negatives,
                "threshold": threshold,
                "tp": tp,
                "fp": fp,
                "fn": fn,
                "tn": tn,
                "precision": tp / (tp + fp) if tp + fp else None,
                "recall": tp / (tp + fn) if tp + fn else None,
                "specificity": tn / (tn + fp) if tn + fp else None,
                "f1": (2 * tp / (2 * tp + fp + fn)) if 2 * tp + fp + fn else None,
                "auroc": _safe_auroc(truth, probs[:, index]),
                "auprc": _safe_auprc(truth, probs[:, index]),
            }
        )
    return rows


def multilabel_f1(probs: np.ndarray, labels: np.ndarray, *, threshold: float = 0.5):
    from sklearn.metrics import f1_score

    binary = (np.asarray(probs) >= threshold).astype(np.int64)
    labels = np.asarray(labels, dtype=np.int64)
    return {
        "micro_f1": float(f1_score(labels, binary, average="micro", zero_division=0)),
        "macro_f1": float(f1_score(labels, binary, average="macro", zero_division=0)),
    }


def calibration_metrics(
    probs: np.ndarray,
    labels: np.ndarray,
    *,
    n_bins: int = 10,
) -> dict:
    """Per-class Brier score and expected calibration error."""

    probs = np.asarray(probs, dtype=np.float64)
    labels = np.asarray(labels, dtype=np.float64)
    bins = np.linspace(0.0, 1.0, n_bins + 1)
    briers = []
    eces = []
    per_class = []
    for index in range(probs.shape[1]):
        truth = labels[:, index]
        prob = probs[:, index]
        if truth.sum() == 0:
            briers.append(None)
            eces.append(None)
            per_class.append(
                {"class_index": index, "brier": None, "ece": None}
            )
            continue
        brier = float(np.mean((prob - truth) ** 2))
        indices = np.digitize(prob, bins[1:-1], right=False)
        ece = 0.0
        for bin_index in range(n_bins):
            mask = indices == bin_index
            if not mask.any():
                continue
            ece += (
                abs(truth[mask].mean() - prob[mask].mean())
                * mask.sum()
                / len(prob)
            )
        briers.append(brier)
        eces.append(float(ece))
        per_class.append(
            {"class_index": index, "brier": brier, "ece": float(ece)}
        )
    valid_brier = [value for value in briers if value is not None]
    valid_ece = [value for value in eces if value is not None]
    return {
        "macro_brier": float(np.mean(valid_brier)) if valid_brier else None,
        "macro_ece": float(np.mean(valid_ece)) if valid_ece else None,
        "per_class": per_class,
    }


def reliability_curve(
    probs: np.ndarray,
    labels: np.ndarray,
    class_index: int,
    *,
    n_bins: int = 10,
):
    prob = np.asarray(probs)[:, class_index]
    truth = np.asarray(labels)[:, class_index]
    bins = np.linspace(0.0, 1.0, n_bins + 1)
    indices = np.digitize(prob, bins[1:-1], right=False)
    points = []
    for bin_index in range(n_bins):
        mask = indices == bin_index
        if mask.any():
            points.append(
                (
                    float(prob[mask].mean()),
                    float(truth[mask].mean()),
                    int(mask.sum()),
                )
            )
    return points


def save_probability_table(
    path: Path,
    record_uids: list[str],
    sources: list[str],
    probs: np.ndarray,
    labels: np.ndarray,
    scored_codes: list[str],
) -> None:
    """Write one probability and one label column per class."""

    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        header = ["record_uid", "source"]
        header += [f"prob_{code}" for code in scored_codes]
        header += [f"label_{code}" for code in scored_codes]
        writer.writerow(header)
        for row_index, (uid, source) in enumerate(zip(record_uids, sources)):
            row = [uid, source]
            row += [f"{value:.6f}" for value in probs[row_index]]
            row += [int(value) for value in labels[row_index]]
            writer.writerow(row)
