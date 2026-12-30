"""
Rubber-band policy engine — Phase 4b.

"Rubber-band" = containment that stretches with the evidence and springs back
when it is safe. Every source has a state, and the state moves up or down a
graduated ladder instead of a hard allow/block switch:

    ALLOW  ->  THROTTLE  ->  ISOLATE   (and back again)

How a decision is made for a quarantined source, using the evidence from the
radar, the twin (Phase 3) and the mutation tester (Phase 4a):

  reached sensitive data AND high mutation-survival   -> ISOLATE  (robust exploit)
  quarantined but weak/other evidence                 -> THROTTLE (slow it down)
  not quarantined                                      -> ALLOW

ISOLATE is reversible: an analyst can release a source, which drops it back to
ALLOW. Every transition is written to the tamper-evident audit log.

This is the "deterministic reversible rubber-band state machine with graduated
allow/throttle/isolate actions" from the proposal.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from services.shadowtwin import audit

SURVIVAL_ISOLATE = 0.5   # mutation-survival at/above this => robust threat


@dataclass
class SourceState:
    ip: str
    state: str = "allow"           # allow | throttle | isolate
    quarantined: bool = False
    reached_sensitive: bool = False
    mutation_survival: float = 0.0
    reason: str = ""
    twin_summary: list[str] = field(default_factory=list)


class PolicyEngine:
    def __init__(self) -> None:
        self.sources: dict[str, SourceState] = {}

    def get(self, ip: str) -> SourceState:
        return self.sources.setdefault(ip, SourceState(ip=ip))

    def decide(self, ip: str, reached_sensitive: bool, survival: float, twin_summary: list[str]) -> SourceState:
        """Apply the ladder for a quarantined source and record the transition."""
        s = self.get(ip)
        s.quarantined = True
        s.reached_sensitive = reached_sensitive
        s.mutation_survival = survival
        s.twin_summary = twin_summary

        old = s.state
        if reached_sensitive and survival >= SURVIVAL_ISOLATE:
            s.state = "isolate"
            s.reason = f"twin reached sensitive data; survived {int(survival*100)}% of mutations"
        else:
            s.state = "throttle"
            s.reason = "quarantined by radar; evidence not conclusive"

        if s.state != old:
            audit.append("policy_transition", {
                "ip": ip, "from": old, "to": s.state,
                "reached_sensitive": reached_sensitive, "mutation_survival": survival,
                "reason": s.reason,
            })
        return s

    def release(self, ip: str) -> SourceState:
        """Reversible: drop a source back to ALLOW (the rubber band springs back)."""
        s = self.get(ip)
        old = s.state
        s.state = "allow"
        s.quarantined = False
        s.reason = "released by analyst"
        if old != "allow":
            audit.append("policy_release", {"ip": ip, "from": old, "to": "allow"})
        return s

    def is_blocked(self, ip: str) -> bool:
        return self.get(ip).state == "isolate"

    def is_throttled(self, ip: str) -> bool:
        return self.get(ip).state == "throttle"

    def snapshot(self) -> list[dict]:
        return [vars(s) for s in self.sources.values()]


ENGINE = PolicyEngine()
