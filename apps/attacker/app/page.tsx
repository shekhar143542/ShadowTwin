"use client";

import { useState } from "react";

type Result = { scenario: string; sent: number; source_ip: string; data_reached: number };

const CARDS = [
  {
    key: "shopper",
    title: "Normal shopper",
    desc: "A real customer browsing and buying. Slow, ordinary paths. This is the benign baseline.",
    cls: "btn-benign",
    ip: "10.0.0.11",
  },
  {
    key: "update",
    title: "Software-update burst",
    desc: "Many fast, repeated harmless polls. Looks unusual, but is benign — the case a naive blocker gets wrong.",
    cls: "btn-update",
    ip: "10.0.0.50",
  },
  {
    key: "probe",
    title: "Attack-shaped traffic",
    desc: "Fast fan-out across many paths, including admin/internal ones a shopper never visits. The trajectory ShadowTwin should quarantine.",
    cls: "btn-attack",
    ip: "10.0.0.66",
  },
] as const;

export default function Home() {
  const [busy, setBusy] = useState<string | null>(null);
  const [lines, setLines] = useState<string[]>([]);

  async function run(scenario: string) {
    setBusy(scenario);
    try {
      const r = await fetch("/api/send", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ scenario }),
      });
      const d: Result = await r.json();
      const reached =
        d.data_reached > 0
          ? `  ⚠ reached sensitive data on ${d.data_reached} request(s)`
          : "  ✓ no sensitive data returned";
      setLines((l) => [
        `[${new Date().toLocaleTimeString()}] ${scenario} from ${d.source_ip} — ${d.sent} requests sent.${reached}`,
        ...l,
      ]);
    } catch {
      setLines((l) => [`[error] could not reach gateway — start the servers first.`, ...l]);
    } finally {
      setBusy(null);
    }
  }

  return (
    <div className="wrap">
      <h1>Traffic Console</h1>
      <p className="sub">Send traffic at the shop (through the ShadowTwin gateway) and watch the dashboard react.</p>

      {CARDS.map((c) => (
        <div className="card" key={c.key}>
          <h2>{c.title}</h2>
          <p>{c.desc}</p>
          <div className="row" style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
            <button className={c.cls} onClick={() => run(c.key)} disabled={busy !== null}>
              {busy === c.key ? "Sending…" : "Send"}
            </button>
            <span className="tag">source {c.ip}</span>
          </div>
        </div>
      ))}

      <div className="card">
        <h2>Activity</h2>
        <div className="log">
          {lines.length === 0 ? "No traffic sent yet." : lines.map((l, i) => <div key={i}>{l}</div>)}
        </div>
      </div>

      <p className="hint">
        All traffic targets your own local gateway. Source IPs are simulated so one laptop can show many senders.
        In Phase 1 the gateway only records — attack-shaped traffic still gets through, which is the point: it shows the
        problem before ShadowTwin is switched on in later phases.
      </p>
    </div>
  );
}
