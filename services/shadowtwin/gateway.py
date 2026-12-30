"""
ShadowTwin gateway — the full triage pipeline.

This is the actual project. It sits IN FRONT of the mock shop: the shop's real
address is private, and every outside request goes through the gateway first.

The pipeline for each request:

  1. Featurise it (shape, not contents) and add it to the source's window.
  2. RADAR (Phase 2): the 1D-CNN scores the window; high drift -> QUARANTINE tag.
  3. On a NEW quarantine, in the background:
       TWIN (Phase 3): replay the source's recent requests in a throwaway copy
                       of the shop and see what they reach for.
       MUTATION (Phase 4a): replay mutated variants; measure survival ratio.
       POLICY (Phase 4b): rubber-band allow/throttle/isolate, written to the
                          tamper-evident audit log.
  4. Enforce the decision according to the current MODE.

Three modes let the viva show the trade-off directly:
  - monitor    : forward everything, tag only (no protection — the baseline).
  - blockall   : naive defence — block any source sending fast (stops the attack
                 BUT also blocks the benign update burst = outage).
  - shadowtwin : the full pipeline — isolate only the confirmed attacker; benign
                 update bursts pass untouched.
"""
from __future__ import annotations

import asyncio
import json
import time
from collections import deque
from dataclasses import dataclass, field, asdict

import httpx
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response, StreamingResponse

from services.shadowtwin.features import featurize
from services.shadowtwin.radar import RADAR, WINDOW
from services.shadowtwin import twin, mutation, audit
from services.shadowtwin.policy import ENGINE

SHOP_URL = "http://127.0.0.1:8001"   # the real shop's private address

# Current operating mode. shadowtwin = the full pipeline.
MODE = "shadowtwin"
VALID_MODES = {"monitor", "blockall", "shadowtwin"}

# Naive "block-all" rate rule: more than this many requests from one source
# within the window below is treated as unfamiliar and blocked.
BLOCKALL_RATE = 6
BLOCKALL_WINDOW_S = 1.5

app = FastAPI(title="shadowtwin-gateway")
app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"http://(localhost|127\.0\.0\.1):30\d\d",
    allow_methods=["*"],
    allow_headers=["*"],
)

EVENTS: deque[dict] = deque(maxlen=2000)
_LAST_SEEN: dict[str, float] = {}
_WINDOWS: dict[str, deque] = {}          # per-source feature windows (for the radar)
_RAW: dict[str, deque] = {}              # per-source recent {method,path} (for replay)
_RATE: dict[str, deque] = {}             # per-source recent timestamps (for block-all)
_ANALYZED: set[str] = set()              # sources whose twin+mutation already ran
_subscribers: list[asyncio.Queue] = []

# Fresh audit log each time the gateway starts, so a demo begins clean.
audit.reset()


@dataclass
class Flow:
    ts: float
    source_ip: str
    label: str
    method: str
    path: str
    path_depth: int
    body_size: int
    inter_arrival: float
    status: int = 0
    decision: str = "allow"          # allow | quarantine | throttle | isolate
    reasons: list[str] = field(default_factory=list)
    kind: str = "flow"
    # radar
    drift: float = 0.0
    drift_norm: float = 0.0
    quarantine: bool = False
    radar_ready: bool = False
    blocked: bool = False            # True if the gateway stopped it reaching the shop


def extract_flow(request: Request, body: bytes) -> Flow:
    now = time.time()
    source_ip = request.headers.get("x-demo-source-ip", request.client.host if request.client else "0.0.0.0")
    label = request.headers.get("x-demo-label", "unknown")
    last = _LAST_SEEN.get(source_ip)
    inter = (now - last) if last is not None else 0.0
    _LAST_SEEN[source_ip] = now
    path = request.url.path
    # keep raw requests for twin replay
    _RAW.setdefault(source_ip, deque(maxlen=WINDOW)).append({"method": request.method, "path": path})
    # keep timestamps for the block-all rate rule
    rate = _RATE.setdefault(source_ip, deque(maxlen=64))
    rate.append(now)
    return Flow(
        ts=round(now, 3), source_ip=source_ip, label=label, method=request.method,
        path=path, path_depth=len([p for p in path.split("/") if p]),
        body_size=len(body), inter_arrival=round(inter, 4),
    )


def triage(flow: Flow) -> tuple[str, list[str]]:
    """Radar stage: score the source's window and tag quarantine on drift."""
    feats = featurize(flow.method, flow.path, flow.body_size, flow.inter_arrival)
    win = _WINDOWS.setdefault(flow.source_ip, deque(maxlen=WINDOW))
    win.append(feats)
    result = RADAR.score(list(win))
    flow.drift = result["drift"]
    flow.drift_norm = result["normalized"]
    flow.quarantine = result["quarantine"]
    flow.radar_ready = result["ready"]
    if not result["ready"]:
        return "allow", ["radar not trained"]
    if result["quarantine"]:
        return "quarantine", [f"drift {result['normalized']:.1f}x over normal"]
    return "allow", []


def _recent_rate(ip: str) -> int:
    now = time.time()
    rate = _RATE.get(ip, deque())
    return sum(1 for t in rate if now - t <= BLOCKALL_WINDOW_S)


async def _analyze_source(ip: str) -> None:
    """Background: twin replay -> mutation survival -> policy decision."""
    if ip in _ANALYZED:
        return
    _ANALYZED.add(ip)
    reqs = list(_RAW.get(ip, []))
    twin_result = await twin.replay(reqs)
    mut = await mutation.survival(reqs)
    state = ENGINE.decide(
        ip,
        reached_sensitive=twin_result["reached_sensitive"],
        survival=mut["ratio"],
        twin_summary=twin_result["summary"],
    )
    # tell the dashboard what the twin and mutation test found
    await _publish({
        "kind": "policy", "ts": round(time.time(), 3), "source_ip": ip,
        "state": state.state, "reached_sensitive": state.reached_sensitive,
        "mutation_survival": state.mutation_survival, "twin_summary": state.twin_summary,
        "reason": state.reason,
    })


async def _publish(event: dict) -> None:
    EVENTS.append(event)
    for q in list(_subscribers):
        try:
            q.put_nowait(event)
        except asyncio.QueueFull:
            pass


# ---- gateway control endpoints ----------------------------------------------

@app.get("/__gw/events")
async def events_stream():
    q: asyncio.Queue = asyncio.Queue(maxsize=1000)
    _subscribers.append(q)

    async def gen():
        for e in list(EVENTS)[-60:]:
            yield f"data: {json.dumps(e)}\n\n"
        try:
            while True:
                e = await q.get()
                yield f"data: {json.dumps(e)}\n\n"
        finally:
            if q in _subscribers:
                _subscribers.remove(q)

    return StreamingResponse(gen(), media_type="text/event-stream")


@app.get("/__gw/recent")
def recent():
    return {"events": list(EVENTS)[-200:]}


@app.get("/__gw/mode")
def get_mode():
    return {"mode": MODE}


@app.post("/__gw/mode")
async def set_mode(request: Request):
    global MODE
    body = await request.json()
    m = body.get("mode")
    if m in VALID_MODES:
        MODE = m
    return {"mode": MODE}


@app.get("/__gw/sources")
def sources():
    return {"sources": ENGINE.snapshot(), "mode": MODE}


@app.post("/__gw/release")
async def release(request: Request):
    """Reversible containment: drop a source back to ALLOW (rubber band springs back)."""
    body = await request.json()
    ip = body.get("ip", "")
    state = ENGINE.release(ip)
    _ANALYZED.discard(ip)
    await _publish({
        "kind": "policy", "ts": round(time.time(), 3), "source_ip": ip,
        "state": state.state, "reached_sensitive": False, "mutation_survival": 0.0,
        "twin_summary": [], "reason": state.reason,
    })
    return {"ip": ip, "state": state.state}


@app.get("/__gw/audit")
def get_audit():
    return {"entries": audit.read_all()[-50:], "verify": audit.verify()}


@app.post("/__gw/reset")
async def reset_demo():
    """Clear all state for a fresh demo run."""
    _LAST_SEEN.clear(); _WINDOWS.clear(); _RAW.clear(); _RATE.clear()
    _ANALYZED.clear(); EVENTS.clear(); ENGINE.sources.clear()
    audit.reset()
    return {"ok": True}


# ---- the proxy: triage + enforce by mode ------------------------------------

@app.api_route("/{full_path:path}", methods=["GET", "POST", "PUT", "DELETE", "PATCH"])
async def proxy(request: Request, full_path: str):
    body = await request.body()
    flow = extract_flow(request, body)
    decision, reasons = triage(flow)
    flow.decision, flow.reasons = decision, reasons

    # Decide whether to block BEFORE forwarding, based on the mode.
    block = False
    if MODE == "monitor":
        block = False  # no protection — tag only
    elif MODE == "blockall":
        if _recent_rate(flow.source_ip) > BLOCKALL_RATE:
            block = True
            flow.decision = "isolate"
            flow.reasons = ["block-all: source rate too high"]
    elif MODE == "shadowtwin":
        # On a new quarantine, run twin+mutation+policy in the background.
        if flow.quarantine and flow.source_ip not in _ANALYZED:
            asyncio.create_task(_analyze_source(flow.source_ip))
        if ENGINE.is_blocked(flow.source_ip):
            block = True
            flow.decision = "isolate"
            flow.reasons = [ENGINE.get(flow.source_ip).reason or "isolated"]
        elif ENGINE.is_throttled(flow.source_ip):
            flow.decision = "throttle"
            await asyncio.sleep(0.3)  # rubber-band throttle: slow it down

    if block:
        flow.blocked = True
        flow.status = 423  # Locked
        await _publish(asdict(flow))
        return Response(content=b'{"error":"contained by ShadowTwin"}', status_code=423,
                        media_type="application/json")

    # Forward to the real shop.
    status, content, media_type = 0, b"", "application/json"
    try:
        async with httpx.AsyncClient(base_url=SHOP_URL, timeout=10.0) as client:
            upstream = await client.request(
                request.method, "/" + full_path, content=body,
                params=request.query_params,
                headers={"content-type": request.headers.get("content-type", "application/json")},
            )
        status, content = upstream.status_code, upstream.content
        media_type = upstream.headers.get("content-type", media_type)
    except httpx.ConnectError:
        status, content = 502, b'{"error":"shop upstream unavailable"}'

    flow.status = status
    await _publish(asdict(flow))
    return Response(content=content, status_code=status, media_type=media_type)
