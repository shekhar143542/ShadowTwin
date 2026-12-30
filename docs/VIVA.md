# ShadowTwin — viva questions & answers

Honest, specific answers for the review panel. Know these cold.

### 1. In one sentence, what is ShadowTwin?
A triage gateway that quarantines *unfamiliar* network flows using a self-supervised
drift model, confirms them by replaying them in a disposable twin and testing them
under mutations, and then applies reversible containment — instead of either missing
zero-days or blocking everyone.

### 2. Why not just use a supervised classifier / signatures?
Signatures and supervised models only recognise attack families they were trained on.
A zero-day has no label at training time. Our radar is **self-supervised** — it learns
only what *normal* looks like, so anything unfamiliar stands out, including attacks it
has never seen. In our leave-one-attack-family-out test it reached 0.75 containment
recall on unseen families vs 0.49 for a supervised baseline.

### 3. Why not just block everything unfamiliar?
That causes outages. Our live demo shows it: in **block-all** mode the benign
software-update burst gets blocked too. ShadowTwin instead *confirms* a threat (twin +
mutation) before hard-isolating, so benign shifts pass. Benign-shift false positives
fall from 100% (radar alone) to **0%** with the full pipeline.

### 4. How does the radar actually work?
Each source's last 8 requests become a sequence of 8-feature vectors (method, path
depth, body size, speed, whether it touches sensitive paths, etc. — shape, not
contents). A 1D-CNN **auto-encoder** trained only on normal traffic tries to rebuild
the window. Normal rebuilds well (low error); unfamiliar rebuilds badly (high error).
Error over a threshold learned from normal traffic = quarantine. It's in
`services/shadowtwin/radar.py`.

### 5. What is the "twin" and why ephemeral?
A throwaway copy of the shop (same code, `TWIN=1`, disposable fake data) on a private
port. We replay the quarantined source's requests into it and record what they reach
for — e.g. "read customer records". Ephemeral = it holds nothing real, so observing an
attack there is safe and leaves no lasting state.

### 6. What does the mutation test add?
It replays *mutated* variants of the attack (reorder, drop, path-case, trailing slash)
in the twin and measures the **survival ratio** — how many variants still reach
sensitive data. High survival ⇒ robustly malicious, not a one-off fluke. This is what
separates a real exploit from an accidental odd request.

### 7. What is "rubber-band" containment?
Graduated and reversible: allow → throttle → isolate, and back. A quarantined-but-
unconfirmed source is throttled (slowed), not blocked. A confirmed one is isolated
(blocked). An analyst can **release** it in one click; the state springs back to allow.
Everything is logged.

### 8. How is the audit log tamper-evident?
Each entry stores a SHA-256 hash of the previous entry plus its own content (a hash
chain). Editing any past entry changes its hash, so every later hash stops matching and
`verify()` reports exactly where it broke. We can demo this live.

### 9. What are the honest limitations? (be upfront)
- **Recon scanning evades the radar.** Fast scanning of many product pages looks like a
  benign update burst in our features, so the radar misses it (recall 0 for that family).
  This is the RQ4 finding; the fix is targeted telemetry such as 404-rate features.
- **Results so far are on a synthetic dataset.** The real corpora (CICIDS2017,
  UNSW-NB15, Edge-IIoTset) are the final-review step; the harness and a loader stub are
  ready for them.
- **Datasets can't drive the twin** — their CSV rows aren't replayable requests, so the
  twin/mutation stages are evaluated on our own generated traffic, the radar on both.

### 10. Why two models / two thresholds?
Dataset flows and our shop's flows have different feature distributions, so the same
1D-CNN architecture is trained once per domain. The architecture and method are
identical; only the training data differs.

### 11. Is any of this a real attack / is it safe?
No. The "attacks" are *traffic patterns* (shapes), not weaponised exploits. The shop
holds only invented data, runs on localhost, and is never deployed. ShadowTwin triages
the shape of a flow, not its contents.

### 12. What's done vs remaining?
Done (this review): the full working pipeline — radar, twin, mutation, rubber-band
policy, tamper-evident audit — with the live three-mode demo and an evaluation harness.
Remaining (final): the real public-dataset runs, more ablations, measured latency at
scale, and the IEEE paper's final results.

### 13. Who built what?
- Shekhar — dataset ingestion, splits, 1D-CNN radar.
- Arsha — ephemeral twin replay + baseline/OOD comparison.
- Jahnavi — mutation tester, evasion suite, ablations.
- Louis — policy engine, audit log, console, paper/packaging.
