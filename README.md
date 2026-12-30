# ShadowTwin

A teaching demo for the ShadowTwin intrusion-triage project. It has four parts
that run together on one computer:

1. **Shop** — a small online store (fake data only) that is the "victim".
2. **ShadowTwin gateway** — the security guard that every request passes through. **This is the project.**
3. **Attacker / traffic console** — buttons that send normal, update and attack traffic.
4. **Dashboard** — a live view of everything the gateway sees.

Nothing is deployed to the internet. It all runs locally.

## Do we use Docker?

**No.** The project document allowed either "Docker **or** mock service twins", and we
use the **mock twin** approach: the fake copy of the shop is just a second copy of the
same Python app, started with a flag. This means:

- No Docker to install, so teammates can run it on a normal laptop.
- It is lighter on disk and memory.
- It is simpler to explain in the viva.

Docker could be added later if we ever want the twin to be a fully isolated container,
but it is not needed for the demo.

## What you need to install first

| Tool | Version | Check with |
|------|---------|-----------|
| Python | 3.11 | `python3.11 --version` |
| Node.js | 18 or newer | `node --version` |
| Git | any | `git --version` |

- **macOS:** `brew install python@3.11 node git`
- **Windows:** install Python 3.11 from python.org (tick "Add to PATH"), Node.js LTS
  from nodejs.org, and Git from git-scm.com.
- **Linux:** use your package manager, e.g. `sudo apt install python3.11 python3.11-venv nodejs npm git`.

## Get the code

```bash
git clone https://github.com/<your-username>/shadowtwin.git
cd shadowtwin
```

## One-time setup

Do this once after cloning. It installs the Python and website packages.

**macOS / Linux:**
```bash
python3.11 -m venv .venv
.venv/bin/pip install -r requirements.txt
npm install
```

**Windows (PowerShell):**
```powershell
py -3.11 -m venv .venv
.venv\Scripts\pip install -r requirements.txt
npm install
```

> The `.venv`, `node_modules` and `.next` folders are NOT in git, so everyone builds
> them locally with the steps above. That keeps the repo small.

## Run it

**macOS / Linux — one command starts everything:**
```bash
./scripts/start.sh
```

**Windows** — `start.sh` is a Mac/Linux script. Either run it inside **Git Bash** or
**WSL**, or start the five services in five separate terminals:

```powershell
# terminal 1 — real shop (private)
.venv\Scripts\python -m uvicorn services.shop_api.main:app --host 127.0.0.1 --port 8001

# terminal 2 — ShadowTwin gateway
set PYTHONPATH=.
.venv\Scripts\python -m uvicorn services.shadowtwin.gateway:app --host 127.0.0.1 --port 8000

# terminal 3, 4, 5 — the three websites
cd apps\shop       && npm run dev
cd apps\attacker   && npm run dev
cd apps\dashboard  && npm run dev
```

Then open in a browser:

| Website | Address |
|---------|---------|
| Shop | http://localhost:3000 |
| Attacker / traffic console | http://localhost:3001 |
| Dashboard | http://localhost:3002 |

Put the **dashboard** and the **attacker** side by side. Click a button on the
attacker; watch the flows appear on the dashboard.

To stop everything, press **Ctrl+C** in the terminal running `start.sh` (or close the
five terminals on Windows).

On the dashboard, use the **Defence mode** switch to compare the three modes live:
**Monitor** (no protection), **Block-all** (naive — also blocks the benign update burst),
and **ShadowTwin** (isolates only the confirmed attacker).

## Run the tests

```bash
PYTHONPATH=. .venv/bin/python -m pytest -q        # macOS / Linux
```

## Train the radar (only if the model is missing)

```bash
PYTHONPATH=. .venv/bin/python services/shadowtwin/train_radar.py
```
The trained model is committed (41 KB), so a fresh clone can skip this.

## Run the evaluation (Phase 5)

```bash
PYTHONPATH=. .venv/bin/python experiments/evaluate.py
```
Writes metrics and charts to `experiments/results/`. It uses a synthetic dataset;
the real corpora (CICIDS2017, UNSW-NB15, Edge-IIoTset) drop in via the adapter stub in
`experiments/synth.py`.

## The pipeline (what ShadowTwin does)

1. **Radar** (`services/shadowtwin/radar.py`) — self-supervised 1D-CNN scores each
   source's trajectory; drift over threshold ⇒ quarantine.
2. **Twin** (`twin.py`) — replays quarantined flows in a disposable shop copy (port 8002)
   and records what they reach for.
3. **Mutation** (`mutation.py`) — replays mutated variants; survival ratio confirms a
   robust threat.
4. **Policy** (`policy.py`) — reversible allow/throttle/isolate.
5. **Audit** (`audit.py`) — tamper-evident hash-chained log of every decision.

Docs: `docs/PLAN.md` (plan), `docs/DEMO.md` (5-min demo script), `docs/VIVA.md`
(Q&A), `docs/PAPER.md` (IEEE draft).

## Troubleshooting

- **"gateway offline" on the dashboard / attacker:** the Python servers aren't running.
  Start them (ports 8000 and 8001) before the websites.
- **"port already in use":** another copy is still running. Stop it, or find it with
  `lsof -i :8000` (macOS/Linux).
- **`python3.11: command not found`:** Python 3.11 isn't installed or not on PATH. The
  app needs 3.11 specifically because of PyTorch in later phases.
- **Website won't start:** run `npm install` again in the project root.

## How the folders map to the four parts

```
apps/shop         + services/shop_api      -> 1. the shop (and its twin)
services/shadowtwin                        -> 2. ShadowTwin gateway  (the project)
apps/attacker     + services/simulator     -> 3. attacker / traffic
apps/dashboard                             -> 4. live dashboard
docs/PLAN.md                               -> full plan + demo guide
```
