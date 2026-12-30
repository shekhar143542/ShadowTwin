"""
ShadowTwin gateway — Phase 1 (recording only).

This is the actual project. It sits IN FRONT of the mock shop: the shop's real
address is private, and every request from the outside is sent to the gateway
first. In Phase 1 the gateway does three things:

  1. Receives each incoming request.
  2. Extracts a small set of flow features (the numbers the radar will later
     score). These describe the SHAPE of the traffic, not its contents.
  3. Forwards the request to the real shop and returns the reply unchanged, so
     the shop behaves normally while we watch.

Every request is written to an in-memory event log that the dashboard reads over
a live stream. Later phases add: the manifold-drift radar (Phase 2), the
ephemeral twin (Phase 3), and the mutation tester + rubber-band policy engine
with a hash-chained audit log (Phase 4). Those hook into `triage()` below, which
for now always returns ALLOW.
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

SHOP_URL = "http://127.0.0.1:8001"  # the real shop's private address

app = FastAPI(title="shadowtwin-gateway")

# The three demo websites run on localhost:3000-3002 and call the gateway from
# the browser, so allow those origins. This is a local lab only.
app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"http://(localhost|127\.0\.0\.1):30\d\d",
    allow_methods=["*"],
    allow_headers=["*"],
)

# Recent events kept in memory for the live dashboard. A deque bounds memory use
# so a long demo can't grow without limit.
EVENTS: deque[dict] = deque(maxlen=2000)
# Per-source rolling history, so features like request-rate make sense.
_LAST_SEEN: dict[str, float] = {}
_subscribers: list[asyncio.Queue] = []


@dataclass
class Flow:
    """A compact, content-free description of one request's shape."""
    ts: float
    source_ip: str
    label: str              # what the simulator tagged the sender as (demo only)
    method: str
    path: str
    path_depth: int
    body_size: int
    inter_arrival: float    # seconds since this source's previous request
    status: int = 0
    decision: str = "allow"
    reasons: list[str] = field(default_factory=list)


def extract_flow(request: Request, body: bytes) -> Flow:
    now = time.time()
    # The simulator sends these headers so the demo can show distinct senders on
    # one laptop. They are clearly test-only metadata, never trusted for auth.
    source_ip = request.headers.get("x-demo-source-ip", request.client.host if request.client else "0.0.0.0")
    label = request.headers.get("x-demo-label", "unknown")
    last = _LAST_SEEN.get(source_ip)
    inter = (now - last) if last is not None else 0.0
    _LAST_SEEN[source_ip] = now
    path = request.url.path
    return Flow(
        ts=round(now, 3),
        source_ip=source_ip,
        label=label,
        method=request.method,
        path=path,
        path_depth=len([p for p in path.split("/") if p]),
        body_size=len(body),
        inter_arrival=round(inter, 4),
    )


def triage(flow: Flow) -> tuple[str, list[str]]:
    """Decide what to do with a flow. Phase 1: always allow.

    Phases 2-4 replace this with: radar drift score -> quarantine -> twin replay
    -> mutation-survival ratio -> rubber-band allow/throttle/isolate.
    """
    return "allow", []


async def _publish(event: dict) -> None:
    EVENTS.append(event)
    for q in list(_subscribers):
        try:
            q.put_nowait(event)
        except asyncio.QueueFull:
            pass


@app.get("/__gw/events")
async def events_stream():
    """Server-sent events: the dashboard subscribes here and receives each flow
    as it happens."""
    q: asyncio.Queue = asyncio.Queue(maxsize=1000)
    _subscribers.append(q)

    async def gen():
        # Replay recent history first so a freshly opened dashboard is not blank.
        for e in list(EVENTS)[-50:]:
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


# Catch-all proxy: anything that is not a gateway control endpoint is treated as
# shop traffic, triaged, and (in Phase 1) forwarded to the shop.
@app.api_route("/{full_path:path}", methods=["GET", "POST", "PUT", "DELETE", "PATCH"])
async def proxy(request: Request, full_path: str):
    body = await request.body()
    flow = extract_flow(request, body)
    decision, reasons = triage(flow)
    flow.decision, flow.reasons = decision, reasons

    # Forward to the real shop (Phase 1 forwards everything).
    status = 0
    content = b""
    media_type = "application/json"
    try:
        async with httpx.AsyncClient(base_url=SHOP_URL, timeout=10.0) as client:
            upstream = await client.request(
                request.method,
                "/" + full_path,
                content=body,
                params=request.query_params,
                headers={"content-type": request.headers.get("content-type", "application/json")},
            )
        status = upstream.status_code
        content = upstream.content
        media_type = upstream.headers.get("content-type", media_type)
    except httpx.ConnectError:
        status = 502
        content = b'{"error":"shop upstream unavailable"}'

    flow.status = status
    await _publish(asdict(flow))
    return Response(content=content, status_code=status, media_type=media_type)
