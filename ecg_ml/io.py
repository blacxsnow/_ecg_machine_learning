"""Dataset loading and validation.

This module replaces the original ``tools/ptbxl_record_loader`` package.  It
uses Polars for tabular metadata, WFDB for signal files, and explicit path
resolution so it works independently of the current working directory.
"""

from __future__ import annotations

from pathlib import Path
from typing import Iterator, Optional

import numpy as np
import polars as pl
import wfdb

from ecg_ml.config import find_mitbih_database, find_ptbxl_database

LEADS = [
    "I",
    "II",
    "III",
    "aVR",
    "aVL",
    "aVF",
    "V1",
    "V2",
    "V3",
    "V4",
    "V5",
    "V6",
]

EXPECTED_LEADS = 12
PTBXL_REQUIRED_COLUMNS = {
    "ecg_id",
    "patient_id",
    "filename_lr",
    "filename_hr",
    "strat_fold",
}


def load_ptbxl_metadata(
    database: Optional[str | Path] = None,
) -> pl.DataFrame:
    """Load ``ptbxl_database.csv`` as a Polars frame."""

    db = find_ptbxl_database(database)
    metadata_path = db / "ptbxl_database.csv"

    metadata = pl.read_csv(metadata_path)
    missing = PTBXL_REQUIRED_COLUMNS - set(metadata.columns)

    if missing:
        raise ValueError(f"Missing PTB-XL metadata columns: {sorted(missing)}")

    if metadata["ecg_id"].n_unique() != metadata.height:
        raise ValueError("PTB-XL ecg_id values are not unique.")

    return metadata


def get_record_metadata(ecg_id: int, metadata: pl.DataFrame) -> dict:
    """Return one PTB-XL metadata row as a dictionary."""

    result = metadata.filter(pl.col("ecg_id") == ecg_id)

    if result.height == 0:
        raise ValueError(f"ECG ID {ecg_id} not found in metadata.")
    if result.height > 1:
        raise ValueError(f"ECG ID {ecg_id} is not unique.")

    return result.row(0, named=True)


def load_ptbxl_record(
    ecg_id: int,
    fs: int = 100,
    database: Optional[str | Path] = None,
    metadata: Optional[pl.DataFrame] = None,
    validate: bool = True,
) -> wfdb.Record:
    """Load one PTB-XL recording at 100 Hz or 500 Hz."""

    if fs not in (100, 500):
        raise ValueError("Sampling frequency must be 100 or 500 Hz.")

    db = find_ptbxl_database(database)
    if metadata is None:
        metadata = load_ptbxl_metadata(db)

    row = get_record_metadata(ecg_id, metadata)
    column = "filename_lr" if fs == 100 else "filename_hr"
    relative_path = row[column]

    if relative_path is None:
        raise ValueError(f"Missing {column} for ECG ID {ecg_id}.")

    record_path = db / relative_path
    header_path = record_path.with_suffix(".hea")
    if not header_path.is_file():
        raise FileNotFoundError(f"WFDB header not found: {header_path}")

    record = wfdb.rdrecord(str(record_path))

    if validate:
        if int(record.fs) != fs:
            raise ValueError(f"Expected {fs} Hz, received {record.fs} Hz.")
        if record.n_sig != EXPECTED_LEADS:
            raise ValueError(
                f"Expected {EXPECTED_LEADS} leads, received {record.n_sig}."
            )
        if record.p_signal is None:
            raise ValueError("WFDB record has no physical signal.")
        if not np.isfinite(record.p_signal).all():
            raise ValueError(f"Non-finite signal values in ECG ID {ecg_id}.")
        if len(record.sig_name) != EXPECTED_LEADS:
            raise ValueError("Unexpected number of lead names.")

    return record


# Backwards-compatible name used by the original loader.
def load_record(
    ecg_id: int,
    fs: int = 100,
    database: Optional[str | Path] = None,
    metadata: Optional[pl.DataFrame] = None,
    validate: bool = True,
) -> wfdb.Record:
    """Alias for :func:`load_ptbxl_record`."""

    return load_ptbxl_record(
        ecg_id=ecg_id,
        fs=fs,
        database=database,
        metadata=metadata,
        validate=validate,
    )


def load_mitbih_record(
    record_id: str | int,
    database: Optional[str | Path] = None,
    physical: bool = True,
    validate: bool = True,
) -> wfdb.Record:
    """Load a MIT-BIH Arrhythmia record by record number."""

    db = find_mitbih_database(database)
    record_path = db / str(record_id)

    if not record_path.with_suffix(".hea").is_file():
        raise FileNotFoundError(f"WFDB header not found: {record_path}.hea")

    record = wfdb.rdrecord(str(record_path), physical=physical)

    if validate:
        if record.p_signal is None and record.d_signal is None:
            raise ValueError("WFDB record contains no signal.")
        signal = record.p_signal if physical else record.d_signal
        if signal is not None and not np.isfinite(signal).all():
            raise ValueError(f"Non-finite signal values in record {record_id}.")

    return record


def split_by_fold(
    metadata: pl.DataFrame,
    train_folds: tuple[int, ...] = tuple(range(1, 9)),
    validation_folds: tuple[int, ...] = (9,),
    test_folds: tuple[int, ...] = (10,),
) -> dict[str, pl.DataFrame]:
    """Split PTB-XL metadata using the standard stratified folds."""

    return {
        "train": metadata.filter(pl.col("strat_fold").is_in(train_folds)),
        "validation": metadata.filter(pl.col("strat_fold").is_in(validation_folds)),
        "test": metadata.filter(pl.col("strat_fold").is_in(test_folds)),
    }


def iter_ptbxl_records(
    metadata: pl.DataFrame,
    fs: int = 100,
    database: Optional[str | Path] = None,
) -> Iterator[tuple[int, np.ndarray]]:
    """Yield ``(ecg_id, signal)`` pairs for a metadata frame."""

    if fs not in (100, 500):
        raise ValueError("Sampling frequency must be 100 or 500 Hz.")

    db = find_ptbxl_database(database)
    column = "filename_lr" if fs == 100 else "filename_hr"

    for row in metadata.select(["ecg_id", column]).iter_rows(named=True):
        relative_path = row[column]
        if relative_path is None:
            continue

        record = wfdb.rdrecord(str(db / relative_path))
        if record.p_signal is None:
            raise ValueError(f"No physical signal for ECG ID {row['ecg_id']}.")
        yield int(row["ecg_id"]), record.p_signal
