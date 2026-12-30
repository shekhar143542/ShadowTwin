"""
Synthetic flow-window dataset for the ShadowTwin evaluation harness.

The real study will use public corpora (CICIDS2017, UNSW-NB15, Edge-IIoTset).
Those are multi-gigabyte downloads that need registration, so this module builds
a SMALL, LABELLED, reproducible stand-in with the same structure: benign traffic
plus several distinct ATTACK FAMILIES. It lets us run the full evaluation —
leave-one-attack-family-out, baselines, ablations — today, and a thin adapter
(see load_real_csv) drops the real datasets in later.

Each sample is a window of request-feature vectors (see services/.../features.py).
Benign families: shopper, update-burst, and a benign SHIFT (flash-sale) that the
radar never trained on — used to measure false positives under benign change.
Attack families: recon, exfiltration, brute-force, lateral-movement.
"""
from __future__ import annotations

import random

from services.shadowtwin.features import featurize
from services.shadowtwin.radar import WINDOW

random.seed(21)


def _win(reqs: list[tuple[str, str, float]]) -> list[list[float]]:
    w = [featurize(m, p, 40 if m != "GET" else 0, inter) for (m, p, inter) in reqs]
    return w[-WINDOW:]


# ---- benign families --------------------------------------------------------
def g_shopper():
    paths = ["/api/products", f"/api/products/{random.randint(1,6)}", "/api/login", "/api/orders"]
    reqs = [("GET", paths[0], 0.0)]
    for p in paths[1:]:
        m = "POST" if p in ("/api/login", "/api/orders") else "GET"
        reqs.append((m, p, random.uniform(0.3, 1.1)))
    while len(reqs) < WINDOW:
        reqs.append(("GET", f"/api/products/{random.randint(1,6)}", random.uniform(0.3, 1.0)))
    random.shuffle(reqs)
    return _win(reqs)

def g_update():
    return _win([("GET", "/api/products", 0.0 if i == 0 else random.uniform(0.01, 0.05)) for i in range(WINDOW)])

def g_flashsale():   # benign SHIFT: many quick orders during a sale (not in training)
    reqs = [("GET", "/api/products", 0.0)]
    for _ in range(WINDOW - 1):
        reqs.append(("POST", "/api/orders", random.uniform(0.05, 0.2)))
    return _win(reqs)


# ---- attack families --------------------------------------------------------
def a_recon():       # fast scan across many product ids + unknown paths
    reqs = [("GET", f"/api/products/{random.randint(1,120)}", 0.01) for _ in range(WINDOW)]
    return _win(reqs)

def a_exfil():       # reach admin/internal repeatedly
    paths = ["/api/admin/customers", "/api/internal/config"]
    return _win([("GET", random.choice(paths), 0.01) for _ in range(WINDOW)])

def a_bruteforce():  # hammer login fast
    return _win([("POST", "/api/login", 0.0 if i == 0 else 0.01) for i in range(WINDOW)])

def a_lateral():     # mix of sensitive + varied paths, fast
    paths = ["/api/admin/customers", "/api/internal/config", "/api/products/9", "/api/orders", "/api/products"]
    return _win([(random.choice(["GET", "POST"]), random.choice(paths), 0.01) for _ in range(WINDOW)])


BENIGN = {"shopper": g_shopper, "update": g_update, "flashsale_shift": g_flashsale}
ATTACKS = {"recon": a_recon, "exfil": a_exfil, "bruteforce": a_bruteforce, "lateral": a_lateral}


def make_dataset(n_benign: int = 150, n_attack: int = 80) -> dict:
    """Return {'benign': {fam: [windows]}, 'attack': {fam: [windows]}}."""
    benign = {name: [fn() for _ in range(n_benign)] for name, fn in BENIGN.items()}
    attack = {name: [fn() for _ in range(n_attack)] for name, fn in ATTACKS.items()}
    return {"benign": benign, "attack": attack}


def load_real_csv(path: str):
    """Adapter stub for real corpora (CICIDS2017 / UNSW-NB15 / Edge-IIoTset).

    The real datasets ship per-flow feature rows. To use them here, map each row
    to the 8 features in services/shadowtwin/features.py (or retrain the radar on
    the dataset's own feature columns) and group by source into windows. Left as
    a documented entry point for the final-review dataset runs.
    """
    raise NotImplementedError(
        "Real-dataset adapter: map CSV rows to flow-feature windows. "
        "See docs/PAPER.md for the planned mapping."
    )
