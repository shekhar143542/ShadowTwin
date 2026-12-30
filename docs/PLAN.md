# ShadowTwin — Project Plan & Demo Guide

ShadowTwin: Speculative Shadow-Twins and Mutation-Invariant Triage for Countering
Zero-Day Exploitation. This is the build plan and the live-demo guide for the
Review 0 project. It matches the Review 0 submission.

## The idea in one line
A normal security system either **misses** a new attack or **blocks everyone**.
ShadowTwin sends suspicious traffic to a **fake copy** of the website, watches
what it does there, then decides — allow, throttle, or isolate.

## The four pieces

| # | Piece | Job | Folder |
|---|-------|-----|--------|
| 1 | Shopping website | The victim app, fake data only | `apps/shop` + `services/shop_api` |
| 2 | **ShadowTwin** | The protector — **this is the project** | `services/shadowtwin` |
| 3 | Dashboard | Live view of what ShadowTwin sees/decides | `apps/dashboard` |
| 4 | Attack / traffic console | Buttons to send shopper, update and attack traffic | `apps/attacker` + `services/simulator` |

One repository, separate apps. The shop contains no ShadowTwin code; ShadowTwin
only sees traffic passing through it, so detection is genuine.

## How it runs (all local, never deployed)

```
shopper ─┐                              ┌─ allow ───► real shop (private :8001)
update  ─┼─► gateway :8000 ─► triage() ─┤
attack  ─┘      (ShadowTwin)            └─ (later) ─► twin ─► mutation ─► isolate
                     │
            dashboard :3002  ◄── live stream of every flow
```

URLs: shop `:3000`, attacker `:3001`, dashboard `:3002`, gateway `:8000`,
private shop `:8001`.

## Run it

```bash
cd ~/Documents/ShadowTwin
./scripts/start.sh
```

Open the dashboard (`:3002`) and the attacker (`:3001`) side by side. Click a
button on the left; watch flows appear on the right.

## Review milestones

- **Review 0** — proposal (done).
- **Review 1 — 50% implementation target: Phases 1–4 complete.** The entire live
  pipeline works: radar → twin → mutation test → reversible containment, with the
  headline three-mode demo (no protection / block-all / ShadowTwin). This is the
  "working system" half.
- **Final — remaining 50%: Phases 5–6.** Dataset evaluation (CICIDS2017,
  UNSW-NB15, Edge-IIoTset), leave-one-family-out, ablations, measured FPR /
  latency, and the IEEE paper. This is the "experimental validation" half.

Design standard for all screens: premium, professional, clean, information-rich.

## Phases

| Phase | Build | Status |
|-------|-------|--------|
| 1 | Shop, recording gateway, traffic/attack console, live dashboard | **done** |
| 2 | 1D-CNN manifold-drift radar → quarantine unfamiliar flows | **done** |
| 3 | Ephemeral behaviour twin: replay quarantined flow, record what it touches | **done** |
| 4 | Mutation tester + rubber-band policy engine + hash-chained audit log + 3 modes | **done** |
| 5 | Evaluation harness, leave-one-family-out, baselines, ablations, charts (synthetic set; real corpora pending) | **done** |
| 6 | Premium UI, demo script, viva Q&A, IEEE paper draft | **done** |

Remaining for the final review: run the harness on the real public corpora
(CICIDS2017, UNSW-NB15, Edge-IIoTset) via the adapter in `experiments/synth.py`,
add scan-sensitive radar features (the recon-evasion finding), and finalise the paper.

The `triage()` function in `services/shadowtwin/gateway.py` is where phases 2–4
plug in. Today it always returns `allow`, so Phase 1 shows the **problem**: the
attack gets through. Later phases make the same attack get caught.

## The headline demo (three modes, same traffic)

| Mode | New attack | Harmless update |
|------|-----------|-----------------|
| No protection | data reached ❌ | works ✅ |
| Block everything unfamiliar | stopped ✅ | **also blocked — outage** ❌ |
| **ShadowTwin** | isolated ✅ | works ✅ |

## Points to be ready for in the viva
- **Two trained models**: dataset flows look different from our shop's flows, so
  the same CNN design is trained once on datasets, once on shop traffic.
- **Dataset limit**: CSV flow records can't be truly replayed in a twin, so they
  test the radar; our simulator tests the twin + mutation stages.
- **Why not deployed**: the shop is vulnerable on purpose, so it stays in an
  isolated local lab. In production ShadowTwin would sit in front of a real site
  the same way, after learning that site's normal traffic.
- The "attacks" are **traffic patterns**, not weaponised exploits — ShadowTwin
  triages the *shape* of a flow, not its contents.

## Team (from Review 0)
- 23PA1A4578 Kubbireddy Soma Chinna Shekhar — ingestion, splits, 1D-CNN radar
- 23PA1A45B2 Sheik Arsha Sumaiyya — twin sandbox/replay, baselines/OOD
- 23PA1A4572 Koppissetti Jahnavi — mutation tester, evasion suite, ablations
- 23PA1A4579 Kusume Louis Samuel Raju — policy engine, audit log, console, paper
