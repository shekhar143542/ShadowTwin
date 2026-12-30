"use client";

import { useState } from "react";

type Result = { scenario: string; sent: number; source_ip: string; data_reached: number; blocked: number; reached: number };

const CARDS = [
  { key: "shopper", title: "Normal shopper", dot: "dm-green", btn: "b-green",
    desc: "A real customer browsing and buying. Slow, ordinary paths. The benign baseline — should always get through.", ip: "10.0.0.11" },
  { key: "update", title: "Software-update burst", dot: "dm-amber", btn: "b-amber",
    desc: "Many fast, repeated harmless polls. Looks unusual but is benign — the case a naive blocker wrongly blocks (an outage).", ip: "10.0.0.50" },
  { key: "probe", title: "Attack-shaped traffic", dot: "dm-red", btn: "b-red",
    desc: "Fast fan-out across many paths, including admin/internal ones a shopper never visits. The trajectory ShadowTwin should quarantine and isolate.", ip: "10.0.0.66" },
] as const;

export default function Home() {
  const [busy, setBusy] = useState<string | null>(null);
  const [last, setLast] = useState<Result | null>(null);
  const [lines, setLines] = useState<string[]>([]);

  async function run(scenario: string) {
    setBusy(scenario);
    try {
      const r = await fetch("/api/send", {
        method: "POST", headers: { "content-type": "application/json" },
        body: JSON.stringify({ scenario }),
      });
      const d: Result = await r.json();
      setLast(d);
      const verdict =
        d.blocked > 0
          ? `⛔ ${d.blocked}/${d.sent} contained by ShadowTwin`
          : `→ all ${d.sent} reached the shop`;
      setLines((l) => [`[${new Date().toLocaleTimeString()}] ${scenario} from ${d.source_ip} · ${verdict}`, ...l].slice(0, 40));
    } catch {
      setLines((l) => ["[error] could not reach gateway — start the servers first.", ...l]);
    } finally {
      setBusy(null);
    }
  }

  return (
    <div className="wrap">
      <div className="head">
        <div className="title">
          <span className="mark">⚡</span>
          <div><h1>Traffic Console</h1></div>
        </div>
        <a className="link" href="http://localhost:3002" target="_blank" rel="noreferrer">Open dashboard →</a>
      </div>
      <p className="sub">Send traffic at the shop through the ShadowTwin gateway, then watch the dashboard react. Set the defence mode on the dashboard.</p>

      {CARDS.map((c) => (
        <div className="card" key={c.key}>
          <div className="top">
            <div>
              <h2><span className={`dotmark ${c.dot}`} />{c.title}</h2>
              <p>{c.desc}</p>
            </div>
            <span className="tag">source {c.ip}</span>
          </div>
          <button className={`send ${c.btn}`} onClick={() => run(c.key)} disabled={busy !== null}>
            {busy === c.key ? "Sending…" : "Send traffic"}
          </button>
          {last?.scenario === c.key && (
            <div className="result">
              <div className="stat"><div className="n">{last.sent}</div><div className="l">sent</div></div>
              <div className="stat reached"><div className="n">{last.reached}</div><div className="l">reached shop</div></div>
              <div className="stat blocked"><div className="n">{last.blocked}</div><div className="l">contained</div></div>
            </div>
          )}
        </div>
      ))}

      <div className="card log-card">
        <h2>Activity log</h2>
        <div className="log">
          {lines.length === 0 ? "No traffic sent yet." : lines.map((l, i) => (
            <div key={i} className={`line ${l.includes("contained") ? "contained" : l.includes("reached the shop") ? "through" : ""}`}>{l}</div>
          ))}
        </div>
      </div>

      <p className="hint">
        All traffic targets your own local gateway; source IPs are simulated so one laptop shows many senders.
        Try the same three buttons under each defence mode on the dashboard: in <b>monitor</b> nothing is contained,
        in <b>block-all</b> the update burst is wrongly blocked too, and in <b>shadowtwin</b> only the attacker is isolated.
      </p>
    </div>
  );
}
