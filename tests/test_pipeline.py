"""
Phase 3-4 tests: audit hash-chain, tamper detection, and the policy ladder.

These are pure-logic tests (no network). The twin and mutation modules make HTTP
calls to the twin shop, so they are exercised by the live end-to-end run rather
than here.

Run:  PYTHONPATH=. .venv/bin/python -m pytest -q
"""
from __future__ import annotations

import json

from services.shadowtwin import audit
from services.shadowtwin.policy import PolicyEngine


def test_audit_chain_intact(tmp_path, monkeypatch):
    monkeypatch.setattr(audit, "LOG_FILE", tmp_path / "audit.jsonl")
    audit.reset()
    audit.append("a", {"x": 1})
    audit.append("b", {"y": 2})
    v = audit.verify()
    assert v["intact"] is True
    assert v["total"] == 2


def test_audit_detects_tampering(tmp_path, monkeypatch):
    monkeypatch.setattr(audit, "LOG_FILE", tmp_path / "audit.jsonl")
    audit.reset()
    audit.append("a", {"x": 1})
    audit.append("b", {"y": 2})
    # tamper with the first entry on disk
    lines = audit.LOG_FILE.read_text().splitlines()
    rec = json.loads(lines[0]); rec["data"]["x"] = 999
    lines[0] = json.dumps(rec)
    audit.LOG_FILE.write_text("\n".join(lines) + "\n")
    v = audit.verify()
    assert v["intact"] is False
    assert v["broken_at"] == 0


def test_policy_isolates_robust_threat(tmp_path, monkeypatch):
    monkeypatch.setattr(audit, "LOG_FILE", tmp_path / "audit.jsonl")
    audit.reset()
    eng = PolicyEngine()
    s = eng.decide("1.2.3.4", reached_sensitive=True, survival=0.9, twin_summary=["read customer records"])
    assert s.state == "isolate"
    assert eng.is_blocked("1.2.3.4")


def test_policy_throttles_weak_evidence(tmp_path, monkeypatch):
    monkeypatch.setattr(audit, "LOG_FILE", tmp_path / "audit.jsonl")
    audit.reset()
    eng = PolicyEngine()
    s = eng.decide("5.6.7.8", reached_sensitive=False, survival=0.0, twin_summary=["no sensitive activity"])
    assert s.state == "throttle"
    assert not eng.is_blocked("5.6.7.8")


def test_policy_release_is_reversible(tmp_path, monkeypatch):
    monkeypatch.setattr(audit, "LOG_FILE", tmp_path / "audit.jsonl")
    audit.reset()
    eng = PolicyEngine()
    eng.decide("1.2.3.4", reached_sensitive=True, survival=0.9, twin_summary=[])
    assert eng.is_blocked("1.2.3.4")
    s = eng.release("1.2.3.4")
    assert s.state == "allow"
    assert not eng.is_blocked("1.2.3.4")
