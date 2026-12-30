"""
Ephemeral behaviour twin — Phase 3.

When the radar quarantines a source, we don't trust it to the real shop and we
don't just block it blindly either. Instead we replay what it did into a
THROWAWAY COPY of the shop (the "twin") and watch what it reaches for.

The twin is the same shop code started with TWIN=1, so it behaves identically but
holds only disposable fake data and RECORDS every sensitive touch. If the replay
reaches admin/customer data or the fake secret, we now have evidence that this
source is behaving like an exploit — not just that it looked unusual.

This is the "ephemeral behaviour twin capturing second-order state transitions"
from the proposal. Its findings feed the mutation tester (Phase 4a) and the
policy engine (Phase 4b).
"""
from __future__ import annotations

import httpx

TWIN_URL = "http://127.0.0.1:8002"   # the twin shop (shop_api started with TWIN=1)

# Which recorded twin events count as "reached something sensitive".
SENSITIVE_EVENTS = {"read_customer_data", "read_secret_file"}


async def replay(requests: list[dict]) -> dict:
    """Replay a list of {method, path} requests into the twin and return a trace.

    Returns:
      reached_sensitive : True if the replay touched customer data / the secret
      events            : the twin's recorded state transitions
      summary           : short human-readable list of what it did
    """
    trace: list[dict] = []
    try:
        async with httpx.AsyncClient(base_url=TWIN_URL, timeout=5.0) as client:
            # Isolate this replay from any previous one.
            await client.post("/__twin/reset")
            for r in requests:
                try:
                    await client.request(r.get("method", "GET"), r.get("path", "/"))
                except httpx.HTTPError:
                    pass
            resp = await client.get("/__twin/trace")
            trace = resp.json().get("trace", [])
    except httpx.HTTPError:
        return {"reached_sensitive": False, "events": [], "summary": ["twin unavailable"], "ok": False}

    reached = any(e.get("event") in SENSITIVE_EVENTS for e in trace)
    summary = _summarise(trace)
    return {"reached_sensitive": reached, "events": trace, "summary": summary, "ok": True}


def _summarise(trace: list[dict]) -> list[str]:
    label = {
        "login_attempt": "tried to log in",
        "read_customer_data": "read customer records",
        "read_secret_file": "accessed the admin secret",
    }
    out: list[str] = []
    for e in trace:
        text = label.get(e.get("event", ""), e.get("event", ""))
        if text and text not in out:
            out.append(text)
    return out or ["no sensitive activity"]
