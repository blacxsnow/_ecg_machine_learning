"""Factorised spatiotemporal Transformer for 12-lead ECG classification.

The model uses a shared patch projection, learned temporal and lead embeddings,
two pre-LN temporal Transformer blocks (shared across leads), two pre-LN
inter-lead Transformer blocks (shared across temporal patches), global average
pooling, and a small classification head.

No grouped convolution, recurrence or attention-mask variants are used.
"""

from __future__ import annotations

import torch
from torch import nn


class PreLNBlock(nn.Module):
    """Pre-LN Transformer block with residual dropout."""

    def __init__(
        self,
        d_model: int = 256,
        nhead: int = 8,
        dim_feedforward: int = 1024,
        dropout: float = 0.1,
    ) -> None:
        super().__init__()
        if d_model % nhead != 0:
            raise ValueError("d_model must be divisible by nhead")
        self.norm1 = nn.LayerNorm(d_model)
        self.attention = nn.MultiheadAttention(
            embed_dim=d_model,
            num_heads=nhead,
            dropout=dropout,
            batch_first=True,
        )
        self.norm2 = nn.LayerNorm(d_model)
        self.feed_forward = nn.Sequential(
            nn.Linear(d_model, dim_feedforward),
            nn.GELU(),
            nn.Dropout(dropout),
            nn.Linear(dim_feedforward, d_model),
        )
        self.dropout = nn.Dropout(dropout)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        residual = x
        x = self.norm1(x)
        attended, _ = self.attention(x, x, x, need_weights=False)
        x = residual + self.dropout(attended)

        residual = x
        x = self.norm2(x)
        x = residual + self.dropout(self.feed_forward(x))
        return x


class FactorisedSpatiotemporalTransformer(nn.Module):
    """Factorised temporal + inter-lead Transformer baseline.

    Input:  (B, 12, 5000)
    Output: (B, 27) raw logits
    """

    def __init__(
        self,
        *,
        n_leads: int = 12,
        input_length: int = 5000,
        patch_length: int = 100,
        d_model: int = 256,
        nhead: int = 8,
        num_layers: int = 2,
        dim_feedforward: int = 1024,
        dropout: float = 0.1,
        n_classes: int = 27,
        head_hidden: int = 512,
        head_dropout: float = 0.2,
    ) -> None:
        super().__init__()
        if input_length % patch_length != 0:
            raise ValueError("input_length must be divisible by patch_length")
        self.n_leads = n_leads
        self.input_length = input_length
        self.patch_length = patch_length
        self.n_patches = input_length // patch_length
        self.d_model = d_model
        self.nhead = nhead
        self.num_layers = num_layers
        self.dim_feedforward = dim_feedforward
        self.dropout = dropout
        self.n_classes = n_classes
        self.head_hidden = head_hidden
        self.head_dropout = head_dropout

        # Shared across all patches and all leads.
        self.patch_projection = nn.Linear(patch_length, d_model)

        # Learned embeddings.  The temporal embedding is shared across leads;
        # the lead embedding is shared across temporal patches.
        self.temporal_position_embedding = nn.Parameter(
            torch.randn(1, self.n_patches, 1, d_model) * 0.02
        )
        self.lead_embedding = nn.Parameter(
            torch.randn(1, 1, n_leads, d_model) * 0.02
        )

        # Temporal attention: independent over the 50 patches of each lead,
        # shared parameters across leads.
        self.temporal_blocks = nn.ModuleList(
            [
                PreLNBlock(d_model, nhead, dim_feedforward, dropout)
                for _ in range(num_layers)
            ]
        )

        # Inter-lead attention: independent over the 12 leads at each temporal
        # patch, shared parameters across temporal patches.
        self.inter_lead_blocks = nn.ModuleList(
            [
                PreLNBlock(d_model, nhead, dim_feedforward, dropout)
                for _ in range(num_layers)
            ]
        )

        self.classifier = nn.Sequential(
            nn.Linear(d_model, head_hidden),
            nn.GELU(),
            nn.Dropout(head_dropout),
            nn.Linear(head_hidden, n_classes),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        if x.ndim != 3:
            raise ValueError("expected (batch, leads, length)")
        batch, leads, length = x.shape
        if leads != self.n_leads:
            raise ValueError(f"expected {self.n_leads} leads, got {leads}")
        if length != self.input_length:
            raise ValueError(
                f"expected length {self.input_length}, got {length}"
            )

        # (B, 12, 5000) -> (B, 12, 50, 100) -> (B, 12, 50, 256)
        x = x.reshape(batch, leads, self.n_patches, self.patch_length)
        x = self.patch_projection(x)

        # (B, 50, 12, 256)
        x = x.permute(0, 2, 1, 3)
        x = x + self.temporal_position_embedding + self.lead_embedding

        # Temporal stage: (B * 12, 50, 256)
        x = x.permute(0, 2, 1, 3).reshape(
            batch * leads, self.n_patches, self.d_model
        )
        for block in self.temporal_blocks:
            x = block(x)
        x = x.reshape(batch, leads, self.n_patches, self.d_model).permute(
            0, 2, 1, 3
        )

        # Inter-lead stage: (B * 50, 12, 256)
        x = x.reshape(batch * self.n_patches, leads, self.d_model)
        for block in self.inter_lead_blocks:
            x = block(x)
        x = x.reshape(batch, self.n_patches, leads, self.d_model)

        # Global average pooling over temporal and lead axes.
        x = x.mean(dim=(1, 2))
        return self.classifier(x)

    def parameter_count(self) -> int:
        return sum(p.numel() for p in self.parameters() if p.requires_grad)

    def describe(self) -> dict[str, object]:
        return {
            "name": "FactorisedSpatiotemporalTransformer",
            "n_leads": self.n_leads,
            "input_length": self.input_length,
            "patch_length": self.patch_length,
            "n_patches": self.n_patches,
            "d_model": self.d_model,
            "nhead": self.nhead,
            "head_dim": self.d_model // self.nhead,
            "num_layers_per_stage": self.num_layers,
            "dim_feedforward": self.dim_feedforward,
            "dropout": self.dropout,
            "head_dropout": self.head_dropout,
            "head_hidden": self.head_hidden,
            "n_classes": self.n_classes,
            "tensor_shape": [
                self.n_patches,
                self.n_leads,
                self.d_model,
            ],
            "parameter_count": self.parameter_count(),
            "output": "logits (no sigmoid in model)",
        }
