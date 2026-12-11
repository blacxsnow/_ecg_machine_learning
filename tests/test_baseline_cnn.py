import torch

from ecg_ml.models import BaselineCNN1D


def test_baseline_cnn_shape_and_parameter_count():
    model = BaselineCNN1D()
    features = torch.randn(2, 12, 5000)
    logits = model(features)
    assert logits.shape == (2, 27)
    assert model.flatten_dim == 160_000
    assert model.parameter_count() == 4_378_683
    loss = logits.mean()
    loss.backward()
    assert all(
        torch.isfinite(parameter.grad).all()
        for parameter in model.parameters()
        if parameter.grad is not None
    )


def test_baseline_cnn_rejects_wrong_length():
    model = BaselineCNN1D()
    try:
        model(torch.randn(2, 12, 4000))
    except ValueError:
        return
    raise AssertionError("expected ValueError for wrong input length")
