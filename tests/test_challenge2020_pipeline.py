import numpy as np

from ecg_ml.challenge2020 import (
    TARGET_LENGTH,
    labels_to_multihot,
    load_scored_codes,
    preprocess_signal,
)


def test_preprocess_fixed_shape_and_dtype():
    signal = np.zeros((1000, 12), dtype=float)
    processed = preprocess_signal(signal, 100.0)
    assert processed.shape == (12, TARGET_LENGTH)
    assert processed.dtype == np.float32
    assert np.isfinite(processed).all()


def test_labels_to_multihot():
    codes = load_scored_codes()
    assert len(codes) == 27
    vector = labels_to_multihot([codes[0], codes[-1]], codes)
    assert vector.shape == (27,)
    assert vector.sum() == 2
