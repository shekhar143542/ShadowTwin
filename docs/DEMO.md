# ShadowTwin — 5-minute live demo script

For the review/viva. Rehearse once; it runs in about 5 minutes.

## Before you start
```bash
cd ~/Documents/ShadowTwin && ./scripts/start.sh
```
Open two windows side by side:
- **Attacker** — http://localhost:3001
- **Dashboard** — http://localhost:3002

On the dashboard, click **Reset demo** so you begin clean.

---

## Beat 1 — "Here is the shop and the guard" (30s)
Open the **Shop** (http://localhost:3000) briefly. Say:
> "A normal online store. It never talks to its database directly — every request
> goes through ShadowTwin, our triage gateway. The dashboard shows what the gateway sees."

## Beat 2 — Mode: **Monitor** → the problem (60s)
On the dashboard, set mode to **Monitor**. On the attacker, click all three:
**Normal shopper**, **Software-update burst**, **Attack-shaped**.
Point at the dashboard:
> "With no protection, everything is just recorded. The attack (red) reaches the
> shop freely — nothing is contained. This is a signature-less zero-day: we have
> no label for it."

## Beat 3 — Mode: **Block-all** → the naive fix fails (60s)
Switch mode to **Block-all**. Click **Software-update burst**, then **Attack-shaped**.
> "The obvious fix is to block anything unusual. It does stop the attack — but look:
> it also blocks the harmless software-update burst. That is an outage for
> legitimate traffic. This is why hard-blocking is unacceptable in production."

Show the attacker's result tiles: the update burst shows many **contained** — the outage.

## Beat 4 — Mode: **ShadowTwin** → the real answer (120s)
Switch mode to **ShadowTwin**. Click **Normal shopper**, **Software-update burst**,
then **Attack-shaped**. Narrate the dashboard as it reacts:

1. **Radar** — "Each source's trajectory is scored by a 1D-CNN. Watch the attack's
   drift bar climb past the threshold and turn red — it's *quarantined*. The update
   burst stays at 0×; it passes."
2. **Twin** — "The quarantined source is replayed in a throwaway copy of the shop.
   See the finding: *read customer records* — second-order evidence."
3. **Mutation** — "We replay mutated variants; survival is ~87%, so it's a robust
   attack, not a fluke."
4. **Isolate** — "The policy engine isolates just that source. Its next requests get
   blocked (423). The shopper and the update burst are untouched."

Then click **Attack-shaped** again:
> "Follow-up requests from the attacker are now contained, while everyone else shops normally."

## Beat 5 — Accountability + reversibility (40s)
Point at the **Audit log** panel:
> "Every decision is in a hash-chained, tamper-evident log — if anyone edits a past
> entry, the chain breaks. That's the accountability our SDG-16 claim rests on."

Click **Release (reversible)** on the isolated source:
> "Containment is reversible — the rubber band springs back. An analyst can release
> a source in one click, and that release is logged too."

## Beat 6 — The numbers (30s)
Show `experiments/results/recall_vs_fpr.png`:
> "On leave-one-attack-family-out tests, the radar catches unseen attack families
> at 0.75 recall versus 0.49 for a supervised baseline, and the twin+mutation stages
> drive benign-shift false positives to 0%. Real public-dataset runs are our next step."

---

## If something goes wrong
- Dashboard says "gateway offline" → the Python servers aren't up; restart `./scripts/start.sh`.
- "address already in use" → `for p in 3000 3001 3002 8000 8001 8002; do kill $(lsof -nP -tiTCP:$p -sTCP:LISTEN) 2>/dev/null; done` then start again.
- Nothing quarantines → make sure the model is trained: `PYTHONPATH=. .venv/bin/python services/shadowtwin/train_radar.py`.
