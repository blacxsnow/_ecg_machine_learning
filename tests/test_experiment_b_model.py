"""Architecture tests for the Experiment B factorised Transformer."""

from __future__ import annotations

import pytest
import torch

from ecg_ml.transformer import (
    FactorisedSpatiotemporalTransformer,
    PreLNBlock,
)


def test_default_architecture_contract() -> None:
    model = FactorisedSpatiotemporalTransformer()
    description = model.describe()

    assert description["name"] == "FactorisedSpatiotemporalTransformer"
    assert description["n_leads"] == 12
    assert description["input_length"] == 5000
    assert description["patch_length"] == 100
    assert description["n_patches"] == 50
    assert description["d_model"] == 256
    assert description["nhead"] == 8
    assert description["head_dim"] == 32
    assert description["num_layers_per_stage"] == 2
    assert description["dim_feedforward"] == 1024
    assert description["dropout"] == 0.1
    assert description["head_dropout"] == 0.2
    assert description["n_classes"] == 27
    assert description["tensor_shape"] == [50, 12, 256]
    assert description["parameter_count"] == model.parameter_count()
    assert model.parameter_count() > 3_000_000


def test_structural_sharing_and_separation() -> None:
    model = FactorisedSpatiotemporalTransformer()

    assert isinstance(model.patch_projection, torch.nn.Linear)
    assert model.patch_projection.in_features == 100
    assert model.patch_projection.out_features == 256

    assert len(model.temporal_blocks) == 2
    assert len(model.inter_lead_blocks) == 2
    assert all(isinstance(block, PreLNBlock) for block in model.temporal_blocks)
    assert all(
        isinstance(block, PreLNBlock) for block in model.inter_lead_blocks
    )

    # Separate parameters for the temporal and inter-lead stages.
    temporal_ids = {id(parameter) for parameter in model.temporal_blocks.parameters()}
    inter_ids = {id(parameter) for parameter in model.inter_lead_blocks.parameters()}
    assert temporal_ids.isdisjoint(inter_ids)

    # Temporal positional embedding is shared across leads and lead embedding
    # is shared across temporal patches.
    assert model.temporal_position_embedding.shape == (1, 50, 1, 256)
    assert model.lead_embedding.shape == (1, 1, 12, 256)

    # 8 heads with head dimension 32.
    attention = model.temporal_blocks[0].attention
    assert attention.embed_dim == 256
    assert attention.num_heads == 8


def test_forward_shape_and_finite_values() -> None:
    torch.manual_seed(0)
    model = FactorisedSpatiotemporalTransformer()
    model.eval()
    with torch.no_grad():
        x = torch.randn(1, 12, 5000)
        logits = model(x)
    assert logits.shape == (1, 27)
    assert torch.isfinite(logits).all()


def test_gradient_flow() -> None:
    torch.manual_seed(0)
    model = FactorisedSpatiotemporalTransformer()
    model.train()
    x = torch.randn(1, 12, 5000)
    target = torch.zeros(1, 27)
    target[0, 21] = 1.0
    loss = torch.nn.functional.binary_cross_entropy_with_logits(
        model(x), target
    )
    loss.backward()

    trainable = [p for p in model.parameters() if p.requires_grad]
    assert trainable
    assert any(p.grad is not None for p in trainable)
    for block in list(model.temporal_blocks) + list(model.inter_lead_blocks):
        assert block.norm1.weight.grad is not None
        assert block.attention.in_proj_weight.grad is not None
        assert block.feed_forward[0].weight.grad is not None

    for parameter in trainable:
        if parameter.grad is not None:
            assert torch.isfinite(parameter.grad).all()


def test_input_validation() -> None:
    model = FactorisedSpatiotemporalTransformer()
    with pytest.raises(ValueError):
        model(torch.randn(12, 5000))
    with pytest.raises(ValueError):
        model(torch.randn(1, 12, 4999))
    with pytest.raises(ValueError):
        model(torch.randn(1, 11, 5000))


def test_eval_mode_is_deterministic() -> None:
    torch.manual_seed(0)
    model = FactorisedSpatiotemporalTransformer()
    model.eval()
    x = torch.randn(1, 12, 5000)
    with torch.no_grad():
        first = model(x)
        second = model(x)
    assert torch.allclose(first, second)
