"""
Tamper-evident audit log — Phase 4b.

Every containment decision is written to an append-only log where each entry
carries a hash of the ENTIRE previous entry. That makes the log a "hash chain":
if anyone edits or deletes a past entry, every hash after it stops matching, and
verify() reports exactly where the chain broke.

This is the "hash-chained audit log / tamper-evident JSONL" from the proposal. It
is what lets an analyst trust the record of what ShadowTwin did — a key point for
the SDG-16 "accountability" claim.

Format: one JSON object per line in logs/audit.jsonl:
  {"seq", "ts", "event", "data", "prev_hash", "hash"}
where hash = sha256(prev_hash + canonical_json(seq, ts, event, data)).
"""
from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path

LOG_DIR = Path(__file__).resolve().parents[2] / "logs"
LOG_FILE = LOG_DIR / "audit.jsonl"
GENESIS = "0" * 64


def _entry_hash(prev_hash: str, seq: int, ts: float, event: str, data: dict) -> str:
    body = json.dumps(
        {"seq": seq, "ts": ts, "event": event, "data": data},
        sort_keys=True, separators=(",", ":"),
    )
    return hashlib.sha256((prev_hash + body).encode()).hexdigest()


def _last() -> tuple[int, str]:
    """Return (last_seq, last_hash) from the existing log, or (-1, GENESIS)."""
    if not LOG_FILE.exists():
        return -1, GENESIS
    last_seq, last_hash = -1, GENESIS
    for line in LOG_FILE.read_text().splitlines():
        if not line.strip():
            continue
        rec = json.loads(line)
        last_seq, last_hash = rec["seq"], rec["hash"]
    return last_seq, last_hash


def append(event: str, data: dict) -> dict:
    """Append one tamper-evident entry and return it."""
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    last_seq, prev_hash = _last()
    seq = last_seq + 1
    ts = round(time.time(), 3)
    h = _entry_hash(prev_hash, seq, ts, event, data)
    rec = {"seq": seq, "ts": ts, "event": event, "data": data, "prev_hash": prev_hash, "hash": h}
    with LOG_FILE.open("a") as f:
        f.write(json.dumps(rec) + "\n")
    return rec


def read_all() -> list[dict]:
    if not LOG_FILE.exists():
        return []
    return [json.loads(l) for l in LOG_FILE.read_text().splitlines() if l.strip()]


def verify() -> dict:
    """Recompute the chain and report whether it is intact."""
    prev_hash = GENESIS
    for i, rec in enumerate(read_all()):
        want = _entry_hash(prev_hash, rec["seq"], rec["ts"], rec["event"], rec["data"])
        if rec.get("prev_hash") != prev_hash or rec.get("hash") != want:
            return {"intact": False, "broken_at": rec.get("seq", i), "total": i}
        prev_hash = rec["hash"]
    return {"intact": True, "broken_at": None, "total": len(read_all())}


def reset() -> None:
    """Start a fresh log (used when a demo run begins)."""
    if LOG_FILE.exists():
        LOG_FILE.unlink()
