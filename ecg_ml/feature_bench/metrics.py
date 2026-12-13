"""Matching, metrics and physiological QC for the ECG feature benchmark."""

from __future__ import annotations

import math
from collections import Counter

import numpy as np
from scipy.optimize import linear_sum_assignment


def _finite(values) -> np.ndarray:
    array = np.asarray(values, dtype=float).ravel()
    return np.sort(array[np.isfinite(array)])


def match_pairs(predicted_ms, reference_ms, tolerance_ms: float):
    """Return optimal one-to-one index pairs and signed errors.

    Pairs are ``(reference_index, predicted_index, predicted-reference)`` in
    reference-time order.  The assignment maximises the number of pairs, then
    minimises the total absolute timing error.
    """
    predicted = _finite(predicted_ms)
    reference = _finite(reference_ms)
    n, m = reference.size, predicted.size
    if n == 0 or m == 0:
        return []
    distances = np.abs(reference[:, None] - predicted[None, :])
    big = 1.0e9
    cost = np.where(distances <= tolerance_ms, distances, big)
    size = max(n, m)
    padded = np.full((size, size), big, dtype=float)
    padded[:n, :m] = cost
    rows, cols = linear_sum_assignment(padded)
    pairs = [(int(r), int(c)) for r, c in zip(rows, cols)
             if r < n and c < m and distances[r, c] <= tolerance_ms]
    pairs.sort(key=lambda pair: pair[0])
    return [(r, c, float(predicted[c] - reference[r])) for r, c in pairs]


def match_times(predicted_ms, reference_ms, tolerance_ms: float):
    """Optimal one-to-one matching of predicted to reference event times.

    Maximises the number of matched pairs first, then minimises the total
    absolute timing error among maximum-cardinality assignments.  The returned
    ``matches`` are ordered by reference time.
    """

    predicted = _finite(predicted_ms)
    reference = _finite(reference_ms)
    n, m = reference.size, predicted.size
    pairs = match_pairs(predicted, reference, tolerance_ms)
    matches = [
        (float(reference[r]), float(predicted[c]), float(error))
        for r, c, error in pairs
    ]
    tp = len(matches)
    return {
        "tp": int(tp),
        "fp": int(m - tp),
        "fn": int(n - tp),
        "predicted": int(m),
        "reference": int(n),
        "matches": matches,
    }


def _rate_metrics(counts: dict, tolerance_ms: float) -> dict:
    tp = counts["tp"]
    fp = counts["fp"]
    fn = counts["fn"]
    sensitivity = tp / (tp + fn) if tp + fn else None
    ppv = tp / (tp + fp) if tp + fp else None
    f1 = 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else None
    matched = counts.get("matches", [])
    errors = [abs(item[2]) for item in matched]
    signed = [item[2] for item in matched]
    return {
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "predicted": counts["predicted"],
        "reference": counts["reference"],
        "sensitivity": sensitivity,
        "ppv": ppv,
        "f1": f1,
        "mae_ms": float(np.mean(errors)) if errors else None,
        "median_abs_ms": float(np.median(errors)) if errors else None,
        "mean_signed_ms": float(np.mean(signed)) if signed else None,
        "tolerance_ms": tolerance_ms,
        "matches": matched,
    }


def accumulate(results: list[dict]) -> dict:
    output = {"tp": 0, "fp": 0, "fn": 0, "predicted": 0, "reference": 0, "matches": []}
    for result in results:
        for key in ("tp", "fp", "fn", "predicted", "reference"):
            output[key] += int(result.get(key, 0))
        output["matches"].extend(result.get("matches", []))
    return output


def boundary_metrics(
    predicted_by_feature: dict[str, list[float]],
    reference_by_feature: dict[str, list[float]],
    tolerance_by_feature: dict[str, float],
) -> dict[str, dict]:
    output = {}
    for feature, reference in reference_by_feature.items():
        if not reference:
            output[feature] = None
            continue
        tolerance = float(tolerance_by_feature.get(feature, 150.0))
        counts = match_times(predicted_by_feature.get(feature, []), reference, tolerance)
        output[feature] = _rate_metrics(counts, tolerance)
    return output


def rpeak_metrics(
    predicted_ms, reference_ms, tolerance_ms: float = 100.0
) -> dict:
    counts = match_times(predicted_ms, reference_ms, tolerance_ms)
    return _rate_metrics(counts, tolerance_ms)


def rr_qc(peaks_ms, *, min_rr_s: float = 0.25, max_rr_s: float = 2.0,
          min_hr: float = 30.0, max_hr: float = 240.0,
          abrupt_abs_s: float = 0.20, abrupt_fraction: float = 0.20) -> dict:
    peaks = _finite(peaks_ms)
    flags: list[str] = []
    if peaks.size < 2:
        flags.append("insufficient_peaks")
    differences = np.diff(peaks)
    duplicates = int((differences < 20.0).sum())
    if duplicates:
        flags.append("duplicate_or_near_duplicate")
    if np.any(differences <= 0):
        flags.append("non_monotonic")

    interior = peaks[1:-1]
    rr = np.diff(interior) / 1000.0 if interior.size >= 2 else np.array([])
    hr = 60.0 / rr if rr.size else np.array([])
    rr_low = int((rr < min_rr_s).sum()) if rr.size else 0
    rr_high = int((rr > max_rr_s).sum()) if rr.size else 0
    hr_low = int((hr < min_hr).sum()) if hr.size else 0
    hr_high = int((hr > max_hr).sum()) if hr.size else 0
    if rr_low or rr_high:
        flags.append("rr_outside_physiological_limits")
    if hr_low or hr_high:
        flags.append("hr_outside_physiological_limits")
    abrupt = 0
    if rr.size >= 2:
        changes = np.abs(np.diff(rr))
        abrupt = int(
            (changes > abrupt_abs_s).sum()
        )
        relative = changes / np.maximum(rr[:-1], 1e-9)
        abrupt += int((relative > abrupt_fraction).sum())
    if abrupt:
        flags.append("abrupt_rr_change")
    duration_s = (peaks[-1] - peaks[0]) / 1000.0 if peaks.size >= 2 else 0.0
    rate_per_10s = (peaks.size / duration_s * 10.0) if duration_s > 0 else None
    if rate_per_10s is not None and (rate_per_10s < 3 or rate_per_10s > 40):
        flags.append("implausible_detection_count")
    return {
        "n_peaks": int(peaks.size),
        "duration_s": duration_s,
        "peaks_per_10s": rate_per_10s,
        "rr_count": int(rr.size),
        "rr_median_s": float(np.median(rr)) if rr.size else None,
        "rr_min_s": float(rr.min()) if rr.size else None,
        "rr_max_s": float(rr.max()) if rr.size else None,
        "rr_cv": float(np.std(rr) / np.mean(rr)) if rr.size and np.mean(rr) > 0 else None,
        "hr_median": float(np.median(hr)) if hr.size else None,
        "hr_min": float(hr.min()) if hr.size else None,
        "hr_max": float(hr.max()) if hr.size else None,
        "rr_low_count": rr_low,
        "rr_high_count": rr_high,
        "hr_low_count": hr_low,
        "hr_high_count": hr_high,
        "abrupt_rr_count": abrupt,
        "duplicate_count": duplicates,
        "flags": flags,
    }


def delineation_qc(features: dict[str, list[float]], duration_ms: float) -> dict:
    def values(name):
        return _finite(features.get(name, []))

    qrs_on = values("QRS_onset")
    qrs_off = values("QRS_offset")
    p_on = values("P_onset")
    p_off = values("P_offset")
    t_on = values("T_onset")
    t_off = values("T_offset")
    qrs_durations = []
    for on, off in zip(qrs_on, qrs_off):
        if off > on:
            qrs_durations.append(off - on)
    p_durations = [off - on for on, off in zip(p_on, p_off) if off > on]
    t_durations = [off - on for on, off in zip(t_on, t_off) if off > on]
    flags: list[str] = []
    if p_on.size != p_off.size:
        flags.append("unpaired_p")
    if qrs_on.size != qrs_off.size:
        flags.append("unpaired_qrs")
    if t_on.size != t_off.size:
        flags.append("unpaired_t")
    if any(duration < 20 or duration > 250 for duration in qrs_durations):
        flags.append("qrs_duration_outside_limits")
    if any(duration < 20 or duration > 200 for duration in p_durations):
        flags.append("p_duration_outside_limits")
    if any(duration < 50 or duration > 400 for duration in t_durations):
        flags.append("t_duration_outside_limits")
    if duration_ms > 0:
        expected = duration_ms / 1000.0 * 1.0
        if qrs_on.size < 1:
            flags.append("no_qrs_detected")
        if qrs_on.size > max(3, expected * 40):
            flags.append("implausible_qrs_count")
    return {
        "n_p": int(min(p_on.size, p_off.size)),
        "n_qrs": int(min(qrs_on.size, qrs_off.size)),
        "n_t": int(min(t_on.size, t_off.size)),
        "qrs_duration_median_ms": float(np.median(qrs_durations)) if qrs_durations else None,
        "p_duration_median_ms": float(np.median(p_durations)) if p_durations else None,
        "t_duration_median_ms": float(np.median(t_durations)) if t_durations else None,
        "flags": flags,
    }


def pairwise_rpeak_agreement(pred_a, pred_b, tolerance_ms: float = 100.0) -> dict:
    first = match_times(pred_a, pred_b, tolerance_ms)
    second = match_times(pred_b, pred_a, tolerance_ms)
    tp = first["tp"]
    fp = first["predicted"] - tp
    fn = first["reference"] - tp
    f1 = 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else None
    return {
        "a": len(_finite(pred_a)),
        "b": len(_finite(pred_b)),
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "f1": f1,
        "tolerance_ms": tolerance_ms,
    }


def pairwise_boundary_agreement(pred_a, pred_b, tolerance_ms: float = 50.0) -> dict:
    return _rate_metrics(match_times(pred_a, pred_b, tolerance_ms), tolerance_ms)
