"""
Traffic simulator for the ShadowTwin demo.

Sends three kinds of traffic to the ShadowTwin gateway (http://127.0.0.1:8000),
each tagged with its own fake source IP and a label, so the dashboard can show
different "senders" even though everything runs on one laptop.

  - shopper : a normal customer. Browses products, logs in, places an order,
              with human-like pauses. This is the benign baseline.
  - update  : a software-update burst. Many fast, repetitive, harmless requests
              to one path. It LOOKS unusual but is benign — the case that naive
              "block everything unfamiliar" systems wrongly block.
  - probe   : attack-SHAPED traffic. A fast, fan-out pattern that walks through
              many different paths, including admin/internal ones, in a way no
              normal shopper does. No real exploit payload — it is the pattern,
              not the contents, that ShadowTwin triages.

This targets only the local gateway. It is a load/pattern generator for our own
lab, in the spirit of replaying flow records, not a tool aimed at anyone else.
"""
from __future__ import annotations

import argparse
import random
import time
import httpx

GATEWAY = "http://127.0.0.1:8000"


def _send(client: httpx.Client, method: str, path: str, ip: str, label: str, body=None):
    headers = {"x-demo-source-ip": ip, "x-demo-label": label}
    try:
        r = client.request(method, path, json=body, headers=headers, timeout=10.0)
        return r.status_code
    except httpx.HTTPError:
        return 0


def shopper(client: httpx.Client, ip: str) -> None:
    label = "shopper"
    _send(client, "GET", "/api/products", ip, label)
    time.sleep(random.uniform(0.4, 1.0))
    pid = random.randint(1, 5)
    _send(client, "GET", f"/api/products/{pid}", ip, label)
    time.sleep(random.uniform(0.5, 1.2))
    _send(client, "POST", "/api/login", ip, label, {"email": "asha@example.com", "password": "demo"})
    time.sleep(random.uniform(0.3, 0.8))
    _send(client, "POST", "/api/orders", ip, label, {"product_id": pid, "qty": random.randint(1, 3)})


def update_burst(client: httpx.Client, ip: str, n: int = 25) -> None:
    # Harmless but unusual: many fast identical polls, like a client checking for
    # an update. High rate, zero path variety.
    label = "update"
    for _ in range(n):
        _send(client, "GET", "/api/products", ip, label)
        time.sleep(0.02)


def probe(client: httpx.Client, ip: str) -> None:
    # Attack-shaped: fast fan-out across many distinct paths, including internal
    # ones a real shopper never visits. This is the trajectory ShadowTwin should
    # quarantine. The requests themselves carry no weaponised payload.
    label = "probe"
    paths = [
        "/api/products", "/api/products/1", "/api/products/99",
        "/api/admin/customers", "/api/internal/config",
        "/api/products/2", "/api/admin/customers", "/api/internal/config",
    ]
    for p in paths:
        _send(client, "GET", p, ip, label)
        time.sleep(0.01)


SCENARIOS = {"shopper": shopper, "update": update_burst, "probe": probe}


def main() -> None:
    ap = argparse.ArgumentParser(description="ShadowTwin traffic simulator")
    ap.add_argument("scenario", choices=list(SCENARIOS), help="which traffic to send")
    ap.add_argument("--ip", default=None, help="source IP to present (default: per-scenario)")
    ap.add_argument("--count", type=int, default=1, help="how many times to run it")
    args = ap.parse_args()

    default_ip = {"shopper": "10.0.0.11", "update": "10.0.0.50", "probe": "10.0.0.66"}[args.scenario]
    ip = args.ip or default_ip
    fn = SCENARIOS[args.scenario]

    with httpx.Client(base_url=GATEWAY) as client:
        for i in range(args.count):
            if args.scenario == "update":
                fn(client, ip)
            else:
                fn(client, ip)
            print(f"[{args.scenario}] run {i + 1}/{args.count} from {ip}")
            time.sleep(0.2)


if __name__ == "__main__":
    main()
