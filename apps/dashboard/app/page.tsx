"use client";

import { useEffect, useMemo, useState } from "react";

const GATEWAY = process.env.NEXT_PUBLIC_API ?? "http://localhost:8000";
const DRIFT_FULL = 10;
const driftWidth = (n: number) => Math.max(4, Math.min(100, (n / DRIFT_FULL) * 100));

type Flow = {
  ts: number; source_ip: string; label: string; method: string; path: string;
  status: number; decision: string; drift_norm: number; quarantine: boolean;
  radar_ready: boolean; blocked: boolean; kind?: string;
};
type Policy = {
  state: string; reached_sensitive: boolean; mutation_survival: number;
  twin_summary: string[]; reason: string;
};
type AuditEntry = { seq: number; event: string; data: Record<string, unknown>; hash: string };

const MODES = [
  { key: "monitor", label: "Monitor", desc: "No protection — every request is tagged but forwarded. The attack is not contained." },
  { key: "blockall", label: "Block-all", desc: "Naive defence — blocks any fast source. Stops the attack but also blocks the benign update burst (an outage)." },
  { key: "shadowtwin", label: "ShadowTwin", desc: "Full pipeline — radar → twin → mutation → isolate. Only the confirmed attacker is contained; benign traffic passes." },
] as const;

export default function Dashboard() {
  const [flows, setFlows] = useState<Flow[]>([]);
  const [policy, setPolicy] = useState<Record<string, Policy>>({});
  const [mode, setMode] = useState<string>("shadowtwin");
  const [audit, setAudit] = useState<{ entries: AuditEntry[]; verify: { intact: boolean; broken_at: number | null } }>({ entries: [], verify: { intact: true, broken_at: null } });
  const [live, setLive] = useState(false);

  useEffect(() => {
    const es = new EventSource(`${GATEWAY}/__gw/events`);
    es.onopen = () => setLive(true);
    es.onerror = () => setLive(false);
    es.onmessage = (ev) => {
      try {
        const m = JSON.parse(ev.data);
        if (m.kind === "policy") {
          setPolicy((p) => ({ ...p, [m.source_ip]: {
            state: m.state, reached_sensitive: m.reached_sensitive,
            mutation_survival: m.mutation_survival, twin_summary: m.twin_summary ?? [], reason: m.reason,
          } }));
        } else {
          setFlows((f) => [m, ...f].slice(0, 300));
        }
      } catch { /* ignore */ }
    };
    return () => es.close();
  }, []);

  // poll mode + audit
  useEffect(() => {
    const tick = async () => {
      try {
        const [mm, aa] = await Promise.all([
          fetch(`${GATEWAY}/__gw/mode`).then((r) => r.json()),
          fetch(`${GATEWAY}/__gw/audit`).then((r) => r.json()),
        ]);
        setMode(mm.mode);
        setAudit({ entries: aa.entries ?? [], verify: aa.verify });
      } catch { /* offline */ }
    };
    tick();
    const id = setInterval(tick, 2000);
    return () => clearInterval(id);
  }, []);

  async function setGatewayMode(m: string) {
    setMode(m);
    await fetch(`${GATEWAY}/__gw/mode`, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ mode: m }) });
  }
  async function release(ip: string) {
    await fetch(`${GATEWAY}/__gw/release`, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ ip }) });
  }
  async function resetDemo() {
    await fetch(`${GATEWAY}/__gw/reset`, { method: "POST" });
    setFlows([]); setPolicy({});
  }

  const quarantined = flows.filter((f) => f.quarantine).length;
  const isolated = Object.values(policy).filter((p) => p.state === "isolate").length;
  const radarReady = flows.length ? flows[0].radar_ready : true;

  const sources = useMemo(() => {
    const map = new Map<string, { ip: string; label: string; count: number; peak: number; q: boolean; last: number }>();
    for (const f of flows) {
      const s = map.get(f.source_ip) ?? { ip: f.source_ip, label: f.label, count: 0, peak: 0, q: false, last: 0 };
      s.count++; s.peak = Math.max(s.peak, f.drift_norm); s.q = s.q || f.quarantine;
      s.last = Math.max(s.last, f.ts); s.label = f.label;
      map.set(f.source_ip, s);
    }
    return [...map.values()].sort((a, b) => b.last - a.last);
  }, [flows]);

  const modeDesc = MODES.find((m) => m.key === mode)?.desc ?? "";

  return (
    <>
      <div className="topbar">
        <div className="brand">
          <div className="mark">S</div>
          <div><h1>ShadowTwin</h1><div className="sub">Live Triage Console</div></div>
        </div>
        <div className="right">
          <div className="radarchip"><span>radar</span><b>1D-CNN</b><span>·</span><span>{radarReady ? "armed" : "not trained"}</span></div>
          <div className="status"><span className={live ? "dot on" : "dot off"} />{live ? "connected" : "gateway offline"}</div>
        </div>
      </div>

      {/* mode switch */}
      <div className="modebar">
        <span className="lbl">Defence mode</span>
        <div className="seg">
          {MODES.map((m) => (
            <button key={m.key} className={`${mode === m.key ? `active ${m.key}` : ""}`} onClick={() => setGatewayMode(m.key)}>
              {m.label}
            </button>
          ))}
        </div>
        <button className="reset" onClick={resetDemo}>Reset demo</button>
      </div>
      <div className="mode-desc">{modeDesc}</div>

      <div className="stats">
        <div className="card"><div className="k">Flows seen</div><div className="v">{flows.length}</div><div className="cap">requests through the gateway</div></div>
        <div className={`card ${quarantined ? "alert" : ""}`}><div className="k">Quarantined</div><div className="v">{quarantined}</div><div className="cap">radar drift over threshold</div></div>
        <div className={`card ${isolated ? "alert" : ""}`}><div className="k">Isolated sources</div><div className="v">{isolated}</div><div className="cap">contained by the policy engine</div></div>
        <div className="card"><div className="k">Sources tracked</div><div className="v">{sources.length}</div><div className="cap">distinct senders</div></div>
      </div>

      <div className="main3">
        {/* live feed */}
        <div>
          <div className="section-h"><span className="t">Live flow feed</span><span className="n">{flows.length} events</span></div>
          <div className="panel feed-wrap">
            {flows.length === 0 ? (
              <div className="empty">Waiting for traffic… open the Traffic Console and send some.</div>
            ) : (
              <table>
                <thead><tr><th>Time</th><th>Sender</th><th>Source</th><th>Request</th><th>Drift</th><th>Status</th><th>Decision</th></tr></thead>
                <tbody>
                  {flows.map((f, i) => (
                    <tr key={`${f.ts}-${i}`} className={`${i === 0 ? "new" : ""} ${f.quarantine || f.blocked ? "q" : ""}`}>
                      <td className="mono dim">{new Date(f.ts * 1000).toLocaleTimeString()}</td>
                      <td><span className={`pill ${f.label}`}>{f.label}</span></td>
                      <td className="mono">{f.source_ip}</td>
                      <td className="mono"><span className="dim">{f.method}</span> {f.path}</td>
                      <td>
                        <div className="drift">
                          <div className="bar"><div className={`fill ${f.quarantine ? "hot" : "ok"}`} style={{ width: `${driftWidth(f.drift_norm)}%` }} /></div>
                          <span className={`num ${f.quarantine ? "hot" : ""}`}>{f.drift_norm.toFixed(1)}×</span>
                        </div>
                      </td>
                      <td className={`mono code-${f.status}`}>{f.status}</td>
                      <td><span className={`badge ${f.decision === "isolate" || f.blocked ? "quarantine" : f.decision === "throttle" ? "throttle" : f.quarantine ? "quarantine" : "allow"}`}>
                        {f.blocked ? "ISOLATED" : f.decision === "quarantine" ? "QUARANTINE" : f.decision.toUpperCase()}
                      </span></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>
        </div>

        {/* right rail: sources + audit */}
        <div className="rail">
          <div>
            <div className="section-h"><span className="t">Sources</span><span className="n">{sources.length}</span></div>
            <div className="panel sources">
              {sources.length === 0 ? <div className="empty" style={{ padding: "24px 10px" }}>No sources yet.</div> : sources.map((s) => {
                const p = policy[s.ip];
                const st = p?.state ?? (s.q ? "quarantine" : "allow");
                const badgeClass = st === "isolate" ? "quarantine" : st === "throttle" ? "throttle" : s.q ? "quarantine" : "allow";
                const badgeText = st === "isolate" ? "ISOLATED" : st === "throttle" ? "THROTTLED" : s.q ? "QUARANTINE" : "clear";
                return (
                  <div className={`src ${s.q ? "q" : ""}`} key={s.ip}>
                    <div className="ip">{s.ip}</div>
                    <div className="state"><span className={`badge ${badgeClass}`}>{badgeText}</span></div>
                    <div className="meta"><span className={`pill ${s.label}`} style={{ marginRight: 6 }}>{s.label}</span>{s.count} req · peak {s.peak.toFixed(1)}×</div>
                    <div className="peak"><span style={{ width: `${driftWidth(s.peak)}%`, background: s.q ? "linear-gradient(90deg,var(--amber),var(--red))" : "var(--green)" }} /></div>
                    {p && (p.reached_sensitive || p.mutation_survival > 0 || p.twin_summary.length > 0) && (
                      <div className="findings">
                        {p.twin_summary.length > 0 && <div className="twin">twin: {p.reached_sensitive ? <b>{p.twin_summary.join(", ")}</b> : p.twin_summary.join(", ")}</div>}
                        <div className="mut">mutation survival <div className="bar"><span style={{ width: `${Math.round(p.mutation_survival * 100)}%` }} /></div> {Math.round(p.mutation_survival * 100)}%</div>
                      </div>
                    )}
                    {st === "isolate" && <button className="release" onClick={() => release(s.ip)}>Release (reversible)</button>}
                  </div>
                );
              })}
            </div>
          </div>

          <div>
            <div className="section-h"><span className="t">Audit log</span><span className="n">hash-chained</span></div>
            <div className="panel audit">
              <div className={`vstate ${audit.verify.intact ? "ok" : "bad"}`}>
                {audit.verify.intact ? "✓ chain intact — tamper-evident" : `✗ chain broken at #${audit.verify.broken_at}`}
              </div>
              {audit.entries.length === 0 ? <div className="empty" style={{ padding: "16px 8px" }}>No decisions logged yet.</div> :
                [...audit.entries].reverse().map((e) => (
                  <div className="entry" key={e.seq}>
                    <div className="e-top"><span className="e-ev">#{e.seq} {e.event}</span><span>{String(e.data.ip ?? "")}</span></div>
                    <div className="dim">{String(e.data.from ?? "")} → {String(e.data.to ?? "")}</div>
                    <div className="hash">sha256 {e.hash.slice(0, 24)}…</div>
                  </div>
                ))}
            </div>
          </div>
        </div>
      </div>
    </>
  );
}
