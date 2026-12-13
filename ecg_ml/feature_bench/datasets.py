"""Dataset adapters and reference annotations for the ECG feature benchmark."""

from __future__ import annotations

import ast
import functools
import math
import random
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import polars as pl
import wfdb
from scipy.signal import resample_poly

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATASETS = PROJECT_ROOT / "datasets"
LUDB_ROOT = DATASETS / "lobachevsky-university-electrocardiography-database-1.0.1"
ISP_ROOT = (
    DATASETS
    / "isp-ecg-delineation/current-14679837/isp_delineation_dataset"
)
MIT_ROOT = DATASETS / "mit-bih-arrhythmia-database-1.0.0"
INCART_ROOT = DATASETS / "incartdb-1.0.0"
MIMIC_ROOT = (
    DATASETS
    / "mimic-iv-ecg-1.0"
    / "mimic-iv-ecg-diagnostic-electrocardiogram-matched-subset-1.0"
)

LUDB_LEADS = ["i", "ii", "iii", "avr", "avl", "avf", "v1", "v2", "v3", "v4", "v5", "v6"]
LUDB_WAVE = {"p": "P", "N": "QRS", "t": "T"}
ISP_CLASS = {0: "P", 1: "QRS", 2: "T"}
BEAT_SYMBOLS = {
    "N", "L", "R", "B", "A", "a", "J", "S", "V", "r", "F", "e", "j", "n",
    "E", "/", "f", "Q",
}
DELINEATION_FEATURES = [
    "P_onset", "P_offset", "QRS_onset", "QRS_offset", "T_onset", "T_offset",
]
PEAK_FEATURES = ["P_peak", "QRS_peak", "T_peak"]


@dataclass
class Reference:
    dataset: str
    record_id: str
    lead: str
    fs: float
    zone_ms: tuple[float, float]
    waves: dict[str, list[float]] = field(default_factory=dict)
    rpeaks_ms: list[float] = field(default_factory=list)
    metadata: dict = field(default_factory=dict)


def resample_signal(signal: np.ndarray, fs: float, target_fs: float) -> np.ndarray:
    values = np.asarray(signal, dtype=np.float64).ravel()
    if abs(float(fs) - float(target_fs)) < 1e-9:
        return values
    up = int(round(target_fs))
    down = int(round(fs))
    gcd = math.gcd(up, down)
    return resample_poly(values, up // gcd, down // gcd)


def fixed_length(signal: np.ndarray, length: int) -> np.ndarray:
    values = np.asarray(signal, dtype=np.float64).ravel()
    if values.size == length:
        return values
    if values.size > length:
        start = (values.size - length) // 2
        return values[start : start + length]
    return np.pad(values, (0, length - values.size), mode="constant")


def _ludb_record(record_id: str) -> wfdb.Record:
    return wfdb.rdrecord(str(LUDB_ROOT / "data" / str(record_id)))


def ludb_signal(record_id: str, lead: str) -> tuple[np.ndarray, float, str]:
    record = _ludb_record(record_id)
    names = [str(name).strip().lower() for name in record.sig_name]
    key = lead.lower()
    if key not in names:
        raise ValueError(f"LUDB lead {lead!r} not in {names}")
    index = names.index(key)
    return np.asarray(record.p_signal[:, index], dtype=np.float64), float(record.fs), key


def ludb_reference(record_id: str, lead: str) -> Reference:
    signal, fs, key = ludb_signal(record_id, lead)
    annotation = wfdb.rdann(str(LUDB_ROOT / "data" / str(record_id)), key)
    waves: list[tuple[str, int, int, int]] = []
    onset = None
    label = None
    peak = None
    for sample, symbol in zip(annotation.sample, annotation.symbol):
        if symbol == "(":
            onset = int(sample)
            label = None
            peak = None
        elif symbol in LUDB_WAVE and onset is not None:
            label = LUDB_WAVE[symbol]
            peak = int(sample)
        elif symbol == ")" and onset is not None and label is not None:
            waves.append((label, onset, int(peak), int(sample)))
            onset = None
            label = None
            peak = None

    refs: dict[str, list[float]] = {key: [] for key in DELINEATION_FEATURES + PEAK_FEATURES}
    for wave, start, apex, end in waves:
        refs[f"{wave}_onset"].append(start * 1000.0 / fs)
        refs[f"{wave}_offset"].append(end * 1000.0 / fs)
        refs[f"{wave}_peak"].append(apex * 1000.0 / fs)

    complete = [(wave, start, apex, end) for wave, start, apex, end in waves]
    if complete:
        zone = (
            min(start for _, start, _, _ in complete) * 1000.0 / fs,
            max(end for _, _, _, end in complete) * 1000.0 / fs,
        )
    else:
        zone = (0.0, signal.size * 1000.0 / fs)

    rpeaks = sorted(refs["QRS_peak"])
    return Reference(
        dataset="ludb",
        record_id=str(record_id),
        lead=key,
        fs=fs,
        zone_ms=zone,
        waves=refs,
        rpeaks_ms=rpeaks,
        metadata={"duration_ms": signal.size * 1000.0 / fs, "n_waves": len(waves)},
    )


def ludb_test_examples(split_path: Path) -> list[tuple[str, str]]:
    examples = []
    for line in Path(split_path).read_text().splitlines():
        line = line.strip()
        if not line:
            continue
        record, lead = line.rsplit("_", 1)
        examples.append((record, lead))
    return examples


@functools.lru_cache(maxsize=1)
def isp_rows() -> list[dict]:
    rows = []
    for split, pattern in [("train", "*train*.csv"), ("test", "*test*.csv")]:
        paths = sorted(ISP_ROOT.glob(pattern))
        if not paths:
            continue
        frame = pl.read_csv(paths[0], infer_schema_length=10000)
        for row in frame.iter_rows(named=True):
            try:
                target = ast.literal_eval(row["target"])
            except (ValueError, SyntaxError):
                target = []
            rows.append(
                {
                    "split": split,
                    "file_name": str(row["file_name"]),
                    "age": row.get("age"),
                    "sex": row.get("sex"),
                    "target": [
                        (int(cls), int(start), int(end))
                        for cls, start, end in target
                    ],
                }
            )
    return rows


def isp_lead_scale(header_units, index: int, units: str = "mV") -> float:
    """Return the scale factor for one ISP lead.

    ISP headers label microvolts as the non-standard ``mkv``.  The scale must
    come from the selected lead, not from the first lead in the record.
    """
    if units == "native":
        return 1.0
    values = [str(unit).strip().lower() for unit in (header_units or [])]
    if not values:
        raise ValueError("ISP header has no units; cannot convert amplitudes")
    if index < 0 or index >= len(values):
        raise ValueError(f"ISP unit index {index} outside header units {len(values)}")
    unit = values[index]
    if unit in {"mv", "millivolt", "millivolts"}:
        return 1.0
    if unit == "mkv":
        return 0.001
    raise ValueError(f"unsupported ISP lead unit {unit!r}")


def isp_signal(
    row: dict,
    lead: str = "ii",
    *,
    units: str = "mV",
) -> tuple[np.ndarray, float, str]:
    """Return one ISP lead.

    ``units="mV"`` (default) converts the header's ``mkv`` values, which are
    microvolts, to millivolts. ``units="native"`` keeps the raw header scale so
    the published benchmark tables (produced before the unit was resolved) stay
    reproducible.
    """
    path = ISP_ROOT / ("train_data" if row["split"] == "train" else "test_data") / row["file_name"]
    record = wfdb.rdrecord(str(path))
    names = [str(name).strip().lower() for name in record.sig_name]
    key = lead.lower()
    if key not in names:
        raise ValueError(f"ISP lead {lead!r} not in {names}")
    index = names.index(key)
    signal = np.asarray(record.p_signal[:, index], dtype=np.float64)
    header_units = list(getattr(record, "units", []) or [])
    signal = signal * isp_lead_scale(header_units, index, units)
    return signal, float(record.fs), key


def isp_reference(row: dict, lead: str = "ii") -> Reference:
    signal, fs, key = isp_signal(row, lead)
    refs: dict[str, list[float]] = {name: [] for name in DELINEATION_FEATURES}
    for cls, start, end in row["target"]:
        wave = ISP_CLASS.get(cls)
        if wave is None:
            continue
        refs[f"{wave}_onset"].append(start * 1000.0 / fs)
        refs[f"{wave}_offset"].append(end * 1000.0 / fs)
    return Reference(
        dataset="isp",
        record_id=f"{row['split']}:{row['file_name']}",
        lead=key,
        fs=fs,
        zone_ms=(0.0, signal.size * 1000.0 / fs),
        waves=refs,
        rpeaks_ms=[],
        metadata={
            "split": row["split"],
            "duration_ms": signal.size * 1000.0 / fs,
            "age": row.get("age"),
            "sex": row.get("sex"),
        },
    )


def _record_ids(root: Path, pattern: str) -> list[str]:
    records = []
    for path in sorted(root.rglob(pattern)):
        if ".old-headers" in path.parts:
            continue
        records.append(path.stem)
    return records


def mit_records() -> list[str]:
    records_file = MIT_ROOT / "RECORDS"
    if records_file.exists():
        ids = [line.strip() for line in records_file.read_text().splitlines() if line.strip()]
    else:
        ids = _record_ids(MIT_ROOT, "*.hea")
    return [rid for rid in ids if (MIT_ROOT / f"{rid}.hea").exists()]


def incart_records() -> list[str]:
    return sorted(
        path.stem
        for path in (INCART_ROOT / "files").glob("I*.hea")
    )


def _beat_reference(record_path: Path, fs: float, lead_index: int):
    record = wfdb.rdrecord(str(record_path))
    signal = np.asarray(record.p_signal[:, lead_index], dtype=np.float64)
    annotation = wfdb.rdann(str(record_path), "atr")
    peaks = [
        int(sample)
        for sample, symbol in zip(annotation.sample, annotation.symbol)
        if symbol in BEAT_SYMBOLS
    ]
    peaks = sorted(set(peaks))
    return signal, float(fs), [peak * 1000.0 / fs for peak in peaks]


def mit_signal_reference(record_id: str) -> tuple[np.ndarray, float, str, Reference]:
    path = MIT_ROOT / record_id
    record = wfdb.rdrecord(str(path))
    lead_name = str(record.sig_name[0])
    signal, fs, rpeaks = _beat_reference(path, float(record.fs), 0)
    zone = (min(rpeaks), max(rpeaks)) if rpeaks else (0.0, signal.size * 1000.0 / fs)
    ref = Reference(
        dataset="mitdb",
        record_id=record_id,
        lead=lead_name,
        fs=fs,
        zone_ms=zone,
        rpeaks_ms=rpeaks,
        metadata={"duration_ms": signal.size * 1000.0 / fs, "lead_names": list(record.sig_name)},
    )
    return signal, fs, lead_name, ref


def incart_signal_reference(record_id: str) -> tuple[np.ndarray, float, str, Reference]:
    path = INCART_ROOT / "files" / record_id
    record = wfdb.rdrecord(str(path))
    names = [str(name).strip().upper() for name in record.sig_name]
    index = names.index("II") if "II" in names else 0
    lead_name = str(record.sig_name[index])
    signal, fs, rpeaks = _beat_reference(path, float(record.fs), index)
    zone = (min(rpeaks), max(rpeaks)) if rpeaks else (0.0, signal.size * 1000.0 / fs)
    ref = Reference(
        dataset="incart",
        record_id=record_id,
        lead=lead_name,
        fs=fs,
        zone_ms=zone,
        rpeaks_ms=rpeaks,
        metadata={"duration_ms": signal.size * 1000.0 / fs, "lead_names": list(record.sig_name)},
    )
    return signal, fs, lead_name, ref


def build_mimic_cohort(n: int = 200, seed: int = 20261210) -> list[dict]:
    """Sample n distinct patients, one native WFDB record each."""

    frame = pl.read_csv(
        MIMIC_ROOT / "record_list.csv",
        columns=["subject_id", "study_id", "file_name", "ecg_time", "path"],
        infer_schema_length=10000,
    )
    rng = random.Random(seed)
    subjects = sorted(set(frame["subject_id"].to_list()))
    rng.shuffle(subjects)
    by_subject: dict[int, list[dict]] = {}
    for row in frame.iter_rows(named=True):
        by_subject.setdefault(row["subject_id"], []).append(row)

    cohort: list[dict] = []
    failures: list[dict] = []
    for subject in subjects:
        if len(cohort) >= n:
            break
        row = rng.choice(by_subject[subject])
        path = MIMIC_ROOT / row["path"]
        try:
            header = wfdb.rdheader(str(path))
            if header.n_sig < 2 or header.sig_len < 100:
                raise ValueError(f"bad header n_sig={header.n_sig} sig_len={header.sig_len}")
            cohort.append(
                {
                    "cohort_id": f"mimic_{len(cohort) + 1:04d}",
                    "subject_id": row["subject_id"],
                    "study_id": row["study_id"],
                    "file_name": row["file_name"],
                    "ecg_time": row["ecg_time"],
                    "path": row["path"],
                    "fs": float(header.fs),
                    "sig_len": int(header.sig_len),
                    "n_sig": int(header.n_sig),
                    "units": json_dumps(header.units),
                    "lead_names": json_dumps(header.sig_name),
                }
            )
        except Exception as exc:  # pragma: no cover - defensive
            failures.append({"subject_id": subject, "path": row["path"], "error": str(exc)})
    if failures:
        (PROJECT_ROOT / "results/tables/ecg_feature_benchmark").mkdir(parents=True, exist_ok=True)
        failure_dir = PROJECT_ROOT / "results/tables/ecg_feature_benchmark/local_only"
        failure_dir.mkdir(parents=True, exist_ok=True)
        pl.DataFrame(failures).write_csv(failure_dir / "mimic_cohort_failures.csv")
    return cohort


def mimic_signal(row: dict, lead: str = "ii") -> tuple[np.ndarray, float, str]:
    path = MIMIC_ROOT / row["path"]
    record = wfdb.rdrecord(str(path))
    names = [str(name).strip().lower() for name in record.sig_name]
    key = lead.lower()
    if key not in names:
        raise ValueError(f"MIMIC lead {lead!r} not in {names}")
    index = names.index(key)
    return np.asarray(record.p_signal[:, index], dtype=np.float64), float(record.fs), key


def json_dumps(value) -> str:
    import json

    return json.dumps(value)
