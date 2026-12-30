# ShadowTwin: Speculative Shadow-Twins and Mutation-Invariant Triage for Countering Zero-Day Exploitation

IEEE-style working draft. Results below are from the synthetic evaluation set
(`experiments/`); the real-corpora runs are the final-review step. Fill in author
block and finalise references for submission.

---

## Abstract
Signature-based and supervised intrusion detectors fail on zero-day exploits because
no labelled examples exist at training time, while hard-blocking every unfamiliar flow
causes outages and analyst fatigue. We present **ShadowTwin**, a reproducible
intrusion-**triage** framework that (i) quarantines unfamiliar flows in representation
space with a self-supervised 1D-CNN manifold-drift radar, (ii) replays quarantined
flows in an ephemeral behaviour **twin** to observe second-order state transitions,
(iii) tests persistence with a counterfactual **mutation-survival** score, and (iv)
applies a reversible **rubber-band** allow/throttle/isolate policy with a tamper-evident
hash-chained audit log. On leave-one-attack-family-out splits of a synthetic corpus, the
radar attains 0.75 containment recall on *unseen* families versus 0.49 for a supervised
baseline, and the twin+mutation stages reduce benign-shift false positives from 100% to
0%. We contribute an experimentally exercised triage prototype — not a claim of
guaranteed zero-day prevention.

## 1. Introduction
Zero-day exploits have no training labels, so detectors that learn attack signatures
miss them. The naive alternative — block anything unfamiliar — disrupts legitimate
traffic such as software-update bursts. We reframe the problem as **triage**: decide,
per flow, among allow / throttle / isolate, using evidence gathered *safely* before
committing to containment. ShadowTwin combines drift detection, sandboxed replay,
counterfactual mutation testing, and reversible graduated containment under one
reproducible harness.

## 2. Related work
- Edge-IIoTset (Ferrag et al., 2022) and CICIoT2023 (Pinto Neto et al., 2023) provide
  realistic IoT/IIoT flow diversity but no unseen-family quarantine or mutation-survival
  evaluation.
- Domain-generalization surveys (Zhou et al., 2022) establish shift-handling principles
  without pairing drift detection with ephemeral twins and containment.
- OOD baselines (Hendrycks & Gimpel, 2017) expose over-confident softmax errors;
  ShadowTwin adds second-order twin traces and mutation checks on top of drift scoring.
- UNSW-NB15 (Moustafa & Slay, 2015) enables leave-one-family-out splits but evaluates
  static detection, not graduated containment trade-offs.

**Gap.** Prior work rarely pairs representation-space quarantine with counterfactual
mutation-survival scoring and *reversible* containment in one reproducible system.

## 3. System design
A gateway sits in front of the protected service; the service's address is private, so
all traffic is triaged first. Pipeline:

1. **Featurisation.** Each request → an 8-feature vector describing its *shape*
   (method, path depth, body size, inter-arrival speed, sensitivity, etc.), never its
   contents. A source's last W=8 requests form a window.
2. **Manifold-drift radar.** A 1D-CNN auto-encoder trained self-supervised on normal
   windows. Rebuild error above a normal-derived threshold ⇒ **quarantine** tag.
3. **Ephemeral twin.** Quarantined flows are replayed into a disposable copy of the
   service that records second-order transitions (e.g. reaching customer data).
4. **Mutation tester.** Mutated variants (reorder, drop, path-case, slash) are replayed;
   the **survival ratio** measures how robustly the behaviour remains malicious.
5. **Rubber-band policy.** Deterministic state machine: allow→throttle→isolate and back.
   Isolation is reversible; every transition is appended to a SHA-256 hash-chained log.

## 4. Research questions
- **RQ1.** Does self-supervised drift quarantine beat a supervised baseline on an unseen
  attack family?
- **RQ2.** Do the twin + mutation stages reduce false escalations on benign shifts?
- **RQ3.** What are the containment/precision trade-offs of the ablations?
- **RQ4.** Which benign-like bursts evade triage, and how might telemetry mitigate them?

## 5. Evaluation
**Protocol.** Leave-one-attack-family-out on a synthetic corpus with benign families
(shopper, update-burst, and a never-trained flash-sale *shift*) and four attack families
(recon, exfiltration, brute-force, lateral-movement). The radar is trained on benign
traffic only. Methods: `supervised` (trained on the other families), `ood_softmax`
(confidence threshold), `always_quarantine`, `shadowtwin_radar` (quarantine only), and
`shadowtwin_full` (radar + twin + mutation hard-isolation). See `experiments/`.

**Results (mean over held-out families).**

| Method | Unseen-family recall | Benign FPR | Benign-shift FPR |
|---|---|---|---|
| supervised | 0.49 | 0.00 | 0.00 |
| ood_softmax | 0.75 | 0.36 | 1.00 |
| always_quarantine | 1.00 | 1.00 | 1.00 |
| **shadowtwin_radar** (quarantine) | **0.75** | 0.33 | 1.00 |
| **shadowtwin_full** (isolate) | 0.43 | **0.00** | **0.00** |

Per-family (radar quarantine): exfiltration, brute-force and lateral-movement are each
detected at 1.00; **recon scanning is missed (0.00)**. The 0.33 benign FPR is caused
entirely by the never-seen flash-sale shift; shopper and update traffic have 0 FPR.

**Findings.**
- **RQ1.** The self-supervised radar reaches 0.75 recall on unseen families vs 0.49 for
  the supervised baseline — detecting families it was never trained on.
- **RQ2.** Adding the twin + mutation stages removes benign-shift escalations entirely
  (benign-shift FPR 100%→0%), meeting the <10% goal; `always_quarantine` and
  `ood_softmax` disrupt all benign shifts.
- **RQ3.** Hard isolation deliberately focuses on confirmed, data-touching attacks
  (exfiltration 1.00, lateral 0.72); non-confirming attacks are throttled, not blocked —
  the reversible rubber-band trade-off.
- **RQ4.** Fast product-scanning (recon) resembles a benign update burst in shape and
  evades the radar, motivating targeted telemetry (e.g. 404-rate, endpoint-entropy
  features) as future work.

Figures: `experiments/results/recall_vs_fpr.png`, `per_family_recall.png`.

## 6. Limitations & threats to validity
Results are on a synthetic corpus; the real corpora (CICIDS2017, UNSW-NB15,
Edge-IIoTset) are pending and are the primary final-review deliverable. Their CSV flow
rows are not replayable requests, so the twin/mutation stages are exercised on generated
traffic while the radar is evaluated on both. The recon-evasion result shows the feature
set needs scan-sensitive telemetry.

## 7. Conclusion
ShadowTwin shows that *triage* — quarantine, safe confirmation, then reversible
graduated containment — can catch unseen attack families without the outages of
blanket blocking, and can do so accountably via a tamper-evident log. Future work:
real-corpora validation, scan-sensitive features, and measured latency at scale.

## References
[1] M. A. Ferrag et al., "Edge-IIoTset," *IEEE Access*, vol. 10, 2022.
[2] E. C. Pinto Neto et al., "CICIoT2023," *Sensors*, vol. 23, no. 13, 2023.
[3] K. Zhou et al., "Domain Generalization: A Survey," *IEEE TPAMI*, vol. 45, no. 4, 2022.
[4] D. Hendrycks and K. Gimpel, "A Baseline for Detecting Misclassified and
    Out-of-Distribution Examples in Neural Networks," *ICLR*, 2017.
[5] N. Moustafa and J. Slay, "UNSW-NB15," *MilCIS*, 2015.
