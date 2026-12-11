from __future__ import annotations

import pytest

from ecg_ml.config import find_mitbih_database, find_ptbxl_database
from ecg_ml.io import (
    EXPECTED_LEADS,
    load_mitbih_record,
    load_ptbxl_metadata,
    load_ptbxl_record,
    split_by_fold,
)


def test_ptbxl_metadata_and_record_when_available() -> None:
    try:
        database = find_ptbxl_database()
    except FileNotFoundError:
        pytest.skip("PTB-XL dataset is not available")

    metadata = load_ptbxl_metadata(database)
    assert metadata.height > 20_000
    assert "ecg_id" in metadata.columns

    folds = split_by_fold(metadata)
    assert folds["train"].height + folds["validation"].height + folds["test"].height == metadata.height

    record = load_ptbxl_record(1, fs=100, database=database, metadata=metadata)
    assert record.n_sig == EXPECTED_LEADS
    assert record.p_signal.shape[1] == EXPECTED_LEADS


def test_mitbih_record_when_available() -> None:
    try:
        database = find_mitbih_database()
    except FileNotFoundError:
        pytest.skip("MIT-BIH dataset is not available")

    record = load_mitbih_record(100, database=database)
    assert record.fs == 360
    assert record.p_signal is not None
