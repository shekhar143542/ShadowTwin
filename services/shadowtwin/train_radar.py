"""
Train the manifold-drift radar on NORMAL traffic only (self-supervised).

Run:  PYTHONPATH=. .venv/bin/python services/shadowtwin/train_radar.py

What it does:
  1. Generates many realistic NORMAL request windows — ordinary shoppers and
     harmless software-update bursts — with randomness so the model generalises.
     No attack traffic is used; the radar must learn "normal" without ever seeing
     an attack. (This is the self-supervised, leave-attacks-out idea.)
  2. Trains the 1D-CNN auto-encoder to rebuild those windows.
  3. Measures the rebuild error on held-out normal windows and sets the
     QUARANTINE threshold a little above the worst normal case (99th percentile),
     so normal traffic almost never trips it.
  4. Saves the weights and threshold to services/shadowtwin/model/.

It also prints how the trained radar scores a normal window vs an attack-shaped
window, so you can see it works.
"""
from __future__ import annotations

import json
import random

import numpy as np
import torch
import torch.nn as nn

from services.shadowtwin.features import featurize, N_FEATURES
from services.shadowtwin.radar import FlowAutoEncoder, WINDOW, MODEL_DIR, WEIGHTS, META

random.seed(7)
torch.manual_seed(7)
np.random.seed(7)


def shopper_window() -> list[list[float]]:
    """A normal shopper: slow, ordinary paths, no sensitive access."""
    seq = []
    paths = ["/api/products", f"/api/products/{random.randint(1,5)}", "/api/login", "/api/orders"]
    for i, p in enumerate(paths):
        method = "POST" if p in ("/api/login", "/api/orders") else "GET"
        body = random.randint(20, 60) if method == "POST" else 0
        inter = 0.0 if i == 0 else random.uniform(0.3, 1.2)  # human pauses
        seq.append(featurize(method, p, body, inter))
    # Real shoppers keep browsing, so fill the window with more product views.
    # A consistent window length means the model isn't distracted by padding.
    while len(seq) < WINDOW:
        seq.append(featurize("GET", f"/api/products/{random.randint(1,5)}", 0, random.uniform(0.3, 1.0)))
    random.shuffle(seq)  # browsing order varies
    return seq[-WINDOW:]


def update_window() -> list[list[float]]:
    """A harmless update burst: fast, repetitive, one path. Unusual but benign."""
    seq = []
    for i in range(WINDOW):
        inter = 0.0 if i == 0 else random.uniform(0.01, 0.05)
        seq.append(featurize("GET", "/api/products", 0, inter))
    return seq


def attack_window() -> list[list[float]]:
    """Attack-shaped (ONLY for the demo print, never used in training): fast
    fan-out that reaches admin/internal paths."""
    paths = [
        "/api/products", "/api/admin/customers", "/api/internal/config",
        "/api/admin/customers", "/api/internal/config", "/api/products/99",
        "/api/admin/customers", "/api/internal/config",
    ]
    seq = []
    for i, p in enumerate(paths):
        inter = 0.0 if i == 0 else random.uniform(0.005, 0.02)
        seq.append(featurize("GET", p, 0, inter))
    return seq


def to_tensor(windows: list[list[list[float]]]) -> torch.Tensor:
    arr = []
    for w in windows:
        pad = WINDOW - len(w)
        rows = ([[0.0] * N_FEATURES] * pad) + w[-WINDOW:]
        arr.append(np.array(rows, dtype=np.float32).T)  # (features, window)
    return torch.tensor(np.stack(arr))


def prefixes(window: list[list[float]]) -> list[list[list[float]]]:
    """Every growing prefix of a session (1 request, 2 requests, …).

    A source starts with an empty history and fills up one request at a time, so
    the radar must treat a just-started NORMAL session (a short, zero-padded
    window) as normal too — otherwise it would wrongly flag everyone's first few
    requests."""
    return [window[:k] for k in range(1, len(window) + 1)]


def main() -> None:
    # 1. generate normal data — full sessions AND their growing prefixes.
    normal: list[list[list[float]]] = []
    for _ in range(500):
        normal += prefixes(shopper_window())
    for _ in range(300):
        normal += prefixes(update_window())
    random.shuffle(normal)
    split = int(len(normal) * 0.85)
    train_x = to_tensor(normal[:split])
    val_x = to_tensor(normal[split:])

    # 2. train the auto-encoder
    model = FlowAutoEncoder()
    opt = torch.optim.Adam(model.parameters(), lr=1e-3)
    loss_fn = nn.MSELoss()
    model.train()
    for epoch in range(400):
        opt.zero_grad()
        out = model(train_x)
        loss = loss_fn(out, train_x)
        loss.backward()
        opt.step()
        if (epoch + 1) % 80 == 0:
            print(f"epoch {epoch+1:3d}  train MSE {loss.item():.5f}")

    # 3. threshold from held-out normal errors. We want benign traffic to pass
    # almost always, so put the threshold a clear margin above the WORST normal
    # window we saw, not merely at a percentile.
    model.eval()
    with torch.no_grad():
        err = torch.mean((model(val_x) - val_x) ** 2, dim=(1, 2)).numpy()
    worst_normal = float(err.max())
    threshold = worst_normal * 1.25
    mean, std = float(err.mean()), float(err.std())
    print(f"normal val error: mean={mean:.5f} worst={worst_normal:.5f} threshold={threshold:.5f}")

    # 4. save
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    torch.save(model.state_dict(), WEIGHTS)
    META.write_text(json.dumps({"threshold": threshold, "normal_mean": mean, "normal_std": std}))
    print(f"saved -> {WEIGHTS.name}, {META.name}")

    # 5. sanity demo: normal vs attack
    with torch.no_grad():
        s_in = to_tensor([shopper_window()]); n = float(torch.mean((model(s_in) - s_in) ** 2))
        u_in = to_tensor([update_window()]); u = float(torch.mean((model(u_in) - u_in) ** 2))
        a_in = to_tensor([attack_window()]); a = float(torch.mean((model(a_in) - a_in) ** 2))
    print("\nDrift check (threshold = %.5f):" % threshold)
    print(f"  shopper window : {n:.5f}  -> {'QUARANTINE' if n>=threshold else 'allow'}")
    print(f"  update  window : {u:.5f}  -> {'QUARANTINE' if u>=threshold else 'allow'}")
    print(f"  ATTACK  window : {a:.5f}  -> {'QUARANTINE' if a>=threshold else 'allow'}")


if __name__ == "__main__":
    main()
