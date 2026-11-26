"""PyTorch GRU-based gesture classifier."""
from __future__ import annotations

import os
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F


class GestureGRU(nn.Module):
    """
    Two-layer GRU classifier for temporal gesture sequences.
    Input: (batch, seq_len, input_dim)
    Output: (batch, num_classes) logits
    """

    def __init__(
        self,
        input_dim: int,
        num_classes: int,
        hidden_dim: int = 128,
        num_layers: int = 2,
        dropout: float = 0.2,
    ):
        super().__init__()
        self.input_dim = input_dim
        self.num_classes = num_classes
        self.hidden_dim = hidden_dim
        self.num_layers = num_layers

        # Feature projection
        self.projection = nn.Sequential(
            nn.Linear(input_dim, hidden_dim),
            nn.LayerNorm(hidden_dim),
            nn.ReLU(),
            nn.Dropout(dropout),
        )

        # Recurrent layers
        self.gru = nn.GRU(
            input_size=hidden_dim,
            hidden_size=hidden_dim,
            num_layers=num_layers,
            batch_first=True,
            dropout=dropout if num_layers > 1 else 0.0,
            bidirectional=False,
        )

        # Classification head
        self.classifier = nn.Sequential(
            nn.Linear(hidden_dim, hidden_dim // 2),
            nn.ReLU(),
            nn.Dropout(dropout),
            nn.Linear(hidden_dim // 2, num_classes),
        )

    def forward(
        self,
        x: torch.Tensor,
        mask: Optional[torch.Tensor] = None,
    ) -> torch.Tensor:
        """
        Args:
            x: (batch, seq_len, input_dim)
            mask: (batch, seq_len) bool — True for valid frames
        Returns:
            logits: (batch, num_classes)
        """
        # Project features
        projected = self.projection(x)  # (batch, seq_len, hidden_dim)

        # GRU
        gru_out, hidden = self.gru(projected)  # (batch, seq_len, hidden)

        # Temporal pooling — use last valid hidden state
        if mask is not None:
            # Find last valid frame per batch item
            seq_len = gru_out.size(1)
            # Count valid frames
            valid_counts = mask.sum(dim=1).long().clamp(min=1)  # (batch,)
            last_valid_idx = (valid_counts - 1).clamp(0, seq_len - 1)
            # Gather last valid output
            idx_expanded = last_valid_idx.view(-1, 1, 1).expand(-1, 1, gru_out.size(2))
            pooled = gru_out.gather(1, idx_expanded).squeeze(1)
        else:
            pooled = gru_out[:, -1, :]  # (batch, hidden)

        # Classify
        logits = self.classifier(pooled)  # (batch, num_classes)
        return logits

    def predict_proba(self, x: torch.Tensor, mask: Optional[torch.Tensor] = None) -> np.ndarray:
        self.eval()
        with torch.no_grad():
            logits = self.forward(x, mask)
            probs = F.softmax(logits, dim=-1)
        return probs.cpu().numpy()


def save_model(
    model: GestureGRU,
    path: str | Path,
    class_mapping: Dict[int, str],
    preprocessing_config: dict,
    evaluation_metrics: dict,
) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    torch.save({
        "model_state_dict": model.state_dict(),
        "model_config": {
            "input_dim": model.input_dim,
            "num_classes": model.num_classes,
            "hidden_dim": model.hidden_dim,
            "num_layers": model.num_layers,
        },
        "class_mapping": class_mapping,
        "preprocessing_config": preprocessing_config,
        "evaluation_metrics": evaluation_metrics,
    }, str(path))


def load_model(path: str | Path) -> Tuple[GestureGRU, Dict, Dict]:
    """Load model from checkpoint. Returns (model, class_mapping, preprocessing_config)."""
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"Model checkpoint not found: {path}")

    checkpoint = torch.load(str(path), map_location="cpu", weights_only=False)
    config = checkpoint["model_config"]
    model = GestureGRU(**config)
    model.load_state_dict(checkpoint["model_state_dict"])
    model.eval()
    return model, checkpoint["class_mapping"], checkpoint.get("preprocessing_config", {})
