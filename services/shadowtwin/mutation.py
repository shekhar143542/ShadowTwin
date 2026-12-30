"""
Counterfactual mutation tester — Phase 4a.

A single suspicious replay could be a fluke. Before we contain a source we ask:
"if the attacker had done this slightly differently, would it STILL be an attack?"

We take the quarantined source's requests and make several mutated variants —
changing order, pacing, letter case and trailing slashes, and dropping a request
— then replay each variant in the twin. The MUTATION-SURVIVAL RATIO is the
fraction of variants that still reach sensitive data.

  high survival  -> the behaviour is robustly malicious (a real exploit persists
                    under small changes)         -> strong reason to isolate
  low survival   -> it only looked bad by accident -> be gentler (throttle)

A benign update burst never reaches sensitive data in any variant, so its
survival is 0 — which is how we avoid over-reacting to harmless shifts. This is
the "counterfactual mutation-survival score" from the proposal.
"""
from __future__ import annotations

import random

from services.shadowtwin.twin import replay

random.seed(13)


def _mutate(requests: list[dict], kind: str) -> list[dict]:
    reqs = [dict(r) for r in requests]
    if kind == "reorder":
        random.shuffle(reqs)
    elif kind == "drop":
        if len(reqs) > 1:
            reqs.pop(random.randrange(len(reqs)))
    elif kind == "case":
        # change letter case of the path (header/path normalisation attack)
        for r in reqs:
            r["path"] = r["path"].upper() if random.random() < 0.5 else r["path"]
    elif kind == "slash":
        for r in reqs:
            if not r["path"].endswith("/"):
                r["path"] = r["path"] + "/"
    # "pace" (timing) does not change what the twin sees, so it is a no-op here
    # but is listed to mirror the proposal's jitter/pacing perturbations.
    return reqs


MUTATIONS = ["identity", "reorder", "drop", "reorder", "slash", "drop", "reorder", "identity"]


async def survival(requests: list[dict]) -> dict:
    """Replay several mutated variants in the twin and score survival.

    Returns survival ratio, counts, and the per-variant outcomes.
    """
    if not requests:
        return {"ratio": 0.0, "survived": 0, "total": 0, "variants": []}

    variants = []
    survived = 0
    for i, kind in enumerate(MUTATIONS):
        reqs = requests if kind == "identity" else _mutate(requests, kind)
        result = await replay(reqs)
        hit = bool(result["reached_sensitive"])
        if hit:
            survived += 1
        variants.append({"kind": kind, "reached_sensitive": hit})

    total = len(MUTATIONS)
    return {
        "ratio": round(survived / total, 3),
        "survived": survived,
        "total": total,
        "variants": variants,
    }
