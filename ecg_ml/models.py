"""Baseline 1D CNN for multi-label 12-lead ECG classification.

This is a deliberately small, fixed-length baseline.  It uses a flattening
classification head (no global average pooling), as specified for the initial
pipeline verification.
"""

from __future__ import annotations

import torch
from torch import nn


class BaselineCNN1D(nn.Module):
    """Conv1D baseline: (B, 12, L) -> (B, 27) logits."""

    def __init__(
        self,
        n_leads: int = 12,
        n_classes: int = 27,
        input_length: int = 5000,
    ) -> None:
        super().__init__()
        self.n_leads = n_leads
        self.n_classes = n_classes
        self.input_length = input_length

        self.features = nn.Sequential(
            nn.Conv1d(n_leads, 32, kernel_size=7, padding=3),
            nn.BatchNorm1d(32),
            nn.ReLU(inplace=True),
            nn.MaxPool1d(2),
            nn.Conv1d(32, 64, kernel_size=7, padding=3),
            nn.BatchNorm1d(64),
            nn.ReLU(inplace=True),
            nn.MaxPool1d(2),
            nn.Conv1d(64, 128, kernel_size=5, padding=2),
            nn.BatchNorm1d(128),
            nn.ReLU(inplace=True),
        )
        self.flatten_dim = 128 * (input_length // 4)
        self.classifier = nn.Linear(self.flatten_dim, n_classes)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        if x.ndim != 3:
            raise ValueError("expected (batch, leads, length)")
        if x.shape[1] != self.n_leads:
            raise ValueError(f"expected {self.n_leads} leads, got {x.shape[1]}")
        if x.shape[2] != self.input_length:
            raise ValueError(
                f"expected length {self.input_length}, got {x.shape[2]}"
            )
        features = self.features(x)
        flattened = torch.flatten(features, start_dim=1)
        return self.classifier(flattened)

    def parameter_count(self) -> int:
        return sum(p.numel() for p in self.parameters() if p.requires_grad)

    def describe(self) -> dict[str, object]:
        return {
            "name": "BaselineCNN1D",
            "n_leads": self.n_leads,
            "n_classes": self.n_classes,
            "input_length": self.input_length,
            "conv_channels": [32, 64, 128],
            "kernels": [7, 7, 5],
            "padding": [3, 3, 2],
            "pooling": ["max2", "max2", None],
            "flatten_dim": self.flatten_dim,
            "parameter_count": self.parameter_count(),
            "output": "logits (no sigmoid in model)",
        }
