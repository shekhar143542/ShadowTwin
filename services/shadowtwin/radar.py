"""
Manifold-drift radar — the Phase 2 core.

Idea in one line: learn what NORMAL traffic looks like, then flag any traffic
that drifts away from it — without ever being shown an attack.

How it works:
  1. We look at each source's last WINDOW requests as a short sequence (a 1D
     signal with 8 feature channels — see features.py).
  2. A small 1D-CNN AUTO-ENCODER squeezes that sequence into a compact code
     (the "manifold") and tries to rebuild it. It is trained ONLY on normal
     traffic (self-supervised: no attack labels), so it rebuilds normal windows
     well and unfamiliar ones badly.
  3. The drift score is the rebuild error. Low = familiar, high = unfamiliar.
     If the score crosses a threshold learned from normal traffic, the source is
     tagged QUARANTINE.

This is the "self-supervised 1D-CNN manifold drift radar" from the proposal. It
assigns quarantine tags; the twin, mutation test and policy engine (Phases 3-4)
act on whatever it quarantines.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

try:
    import torch
    import torch.nn as nn
    _TORCH = True
except Exception:  # torch not installed yet
    _TORCH = False

from services.shadowtwin.features import N_FEATURES

WINDOW = 8          # how many recent requests from a source we look at
LATENT = 16         # size of the compact "manifold" code
MODEL_DIR = Path(__file__).parent / "model"
WEIGHTS = MODEL_DIR / "radar.pt"
META = MODEL_DIR / "radar_meta.json"


if _TORCH:

    class FlowAutoEncoder(nn.Module):
        """1D-CNN auto-encoder over a window of request-feature vectors.

        Input shape: (batch, N_FEATURES channels, WINDOW timesteps).
        """

        def __init__(self) -> None:
            super().__init__()
            self.encoder = nn.Sequential(
                nn.Conv1d(N_FEATURES, 16, kernel_size=3, padding=1),
                nn.ReLU(),
                nn.Conv1d(16, 24, kernel_size=3, padding=1),
                nn.ReLU(),
                nn.Flatten(),
                nn.Linear(24 * WINDOW, LATENT),
            )
            self.decoder = nn.Sequential(
                nn.Linear(LATENT, 24 * WINDOW),
                nn.ReLU(),
                nn.Unflatten(1, (24, WINDOW)),
                nn.Conv1d(24, 16, kernel_size=3, padding=1),
                nn.ReLU(),
                nn.Conv1d(16, N_FEATURES, kernel_size=3, padding=1),
            )

        def forward(self, x):
            return self.decoder(self.encoder(x))

        def embed(self, x):
            return self.encoder(x)


class Radar:
    """Loads the trained model and scores windows. Safe to construct even if the
    model has not been trained yet — it then reports untrained and scores 0."""

    def __init__(self) -> None:
        self.ready = False
        self.threshold = 1.0
        self.mean = 0.0
        self.std = 1.0
        self.model = None
        if _TORCH and WEIGHTS.exists() and META.exists():
            try:
                self._load()
            except Exception as e:
                # An old or mismatched model should not crash anything that
                # imports the radar (e.g. the trainer). Stay "not ready".
                print(f"[radar] could not load saved model ({e}); radar not ready")

    def _load(self) -> None:
        meta = json.loads(META.read_text())
        self.threshold = float(meta["threshold"])
        self.mean = float(meta["normal_mean"])
        self.std = float(meta["normal_std"]) or 1.0
        self.model = FlowAutoEncoder()
        self.model.load_state_dict(torch.load(WEIGHTS, map_location="cpu"))
        self.model.eval()
        self.ready = True

    def _to_tensor(self, window: list[list[float]]):
        # window is a list of up to WINDOW feature vectors (oldest first).
        pad = WINDOW - len(window)
        rows = ([[0.0] * N_FEATURES] * pad) + window[-WINDOW:]
        # shape (1, N_FEATURES, WINDOW)
        t = torch.tensor(rows, dtype=torch.float32).t().unsqueeze(0)
        return t

    def score(self, window: list[list[float]]) -> dict:
        """Return a drift score for a source's recent window.

        drift:        raw rebuild error
        normalized:   drift expressed in 'how many thresholds' (1.0 == threshold)
        quarantine:   True if drift crosses the normal threshold
        """
        if not self.ready or not window:
            return {"drift": 0.0, "normalized": 0.0, "quarantine": False, "ready": False}
        with torch.no_grad():
            x = self._to_tensor(window)
            recon = self.model(x)
            err = float(torch.mean((recon - x) ** 2))
        normalized = err / self.threshold if self.threshold else 0.0
        return {
            "drift": round(err, 5),
            "normalized": round(normalized, 3),
            "quarantine": err >= self.threshold,
            "ready": True,
        }


# A single shared radar instance the gateway imports.
RADAR = Radar()
