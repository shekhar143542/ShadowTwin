"use client";

import { useEffect, useRef, useState } from "react";

const GATEWAY = process.env.NEXT_PUBLIC_API ?? "http://localhost:8000";

type Flow = {
  ts: number;
  source_ip: string;
  label: string;
  method: string;
  path: string;
  path_depth: number;
  body_size: number;
  inter_arrival: number;
  status: number;
  decision: string;
  reasons: string[];
};

export default function Dashboard() {
  const [flows, setFlows] = useState<Flow[]>([]);
  const [live, setLive] = useState(false);
  const seen = useRef(0);

  useEffect(() => {
    const es = new EventSource(`${GATEWAY}/__gw/events`);
    es.onopen = () => setLive(true);
    es.onerror = () => setLive(false);
    es.onmessage = (ev) => {
      try {
        const flow: Flow = JSON.parse(ev.data);
        setFlows((f) => [flow, ...f].slice(0, 200));
      } catch {
        /* ignore malformed frame */
      }
    };
    return () => es.close();
  }, []);

  const count = (label: string) => flows.filter((f) => f.label === label).length;
  seen.current = flows.length;

  return (
    <>
      <header className="top">
        <h1>ShadowTwin — Live Triage Console</h1>
        <div className="live">
          <span className={live ? "dot" : "dot off"} />
          {live ? "connected to gateway" : "gateway offline"}
        </div>
      </header>

      <section className="stats">
        <div className="stat">
          <div className="n">{flows.length}</div>
          <div className="l">flows seen</div>
        </div>
        <div className="stat shopper">
          <div className="n">{count("shopper")}</div>
          <div className="l">shopper</div>
        </div>
        <div className="stat update">
          <div className="n">{count("update")}</div>
          <div className="l">update burst</div>
        </div>
        <div className="stat probe">
          <div className="n">{count("probe")}</div>
          <div className="l">attack-shaped</div>
        </div>
      </section>

      <div className="phase">
        Phase 1 — recording only. Every request is shown as it passes through. The radar, twin, mutation test and
        allow/throttle/isolate decisions arrive in later phases.
      </div>

      <section className="feed">
        {flows.length === 0 ? (
          <div className="empty">Waiting for traffic… open the Traffic Console and send some.</div>
        ) : (
          <table>
            <thead>
              <tr>
                <th>time</th>
                <th>sender</th>
                <th className="mono">source ip</th>
                <th className="mono">method</th>
                <th className="mono">path</th>
                <th>gap (s)</th>
                <th>status</th>
              </tr>
            </thead>
            <tbody>
              {flows.map((f, i) => (
                <tr key={`${f.ts}-${i}`} className={i === 0 ? "new" : ""}>
                  <td className="mono">{new Date(f.ts * 1000).toLocaleTimeString()}</td>
                  <td>
                    <span className={`pill ${f.label}`}>{f.label}</span>
                  </td>
                  <td className="mono">{f.source_ip}</td>
                  <td className="mono">{f.method}</td>
                  <td className="mono">{f.path}</td>
                  <td className="mono">{f.inter_arrival.toFixed(2)}</td>
                  <td className={`mono code-${f.status}`}>{f.status}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </section>
    </>
  );
}
