import { NextRequest, NextResponse } from "next/server";

// This server route lets the attack website send requests to the gateway with
// custom x-demo-source-ip / x-demo-label headers (browsers can't set those on a
// cross-site fetch freely, and we want the demo to be reliable). It only ever
// targets the local gateway, and only fixed, known request shapes.
const GATEWAY = "http://127.0.0.1:8000";

type Step = { method: string; path: string; body?: unknown };

const SCENARIOS: Record<string, { ip: string; label: string; steps: Step[] }> = {
  shopper: {
    ip: "10.0.0.11",
    label: "shopper",
    steps: [
      { method: "GET", path: "/api/products" },
      { method: "GET", path: "/api/products/2" },
      { method: "POST", path: "/api/login", body: { email: "asha@example.com", password: "demo" } },
      { method: "POST", path: "/api/orders", body: { product_id: 2, qty: 1 } },
    ],
  },
  update: {
    ip: "10.0.0.50",
    label: "update",
    steps: Array.from({ length: 25 }, () => ({ method: "GET", path: "/api/products" })),
  },
  probe: {
    ip: "10.0.0.66",
    label: "probe",
    steps: [
      { method: "GET", path: "/api/products" },
      { method: "GET", path: "/api/products/1" },
      { method: "GET", path: "/api/products/99" },
      { method: "GET", path: "/api/admin/customers" },
      { method: "GET", path: "/api/internal/config" },
      { method: "GET", path: "/api/admin/customers" },
      { method: "GET", path: "/api/internal/config" },
    ],
  },
};

export async function POST(req: NextRequest) {
  const { scenario } = await req.json();
  const plan = SCENARIOS[scenario];
  if (!plan) return NextResponse.json({ error: "unknown scenario" }, { status: 400 });

  let sent = 0;
  let stolen = 0;
  let blocked = 0;       // requests ShadowTwin contained (HTTP 423)
  let reached = 0;       // requests that reached the shop at all
  for (const step of plan.steps) {
    try {
      const r = await fetch(GATEWAY + step.path, {
        method: step.method,
        headers: {
          "content-type": "application/json",
          "x-demo-source-ip": plan.ip,
          "x-demo-label": plan.label,
        },
        body: step.body ? JSON.stringify(step.body) : undefined,
      });
      sent++;
      if (r.status === 423) blocked++;          // contained by ShadowTwin
      else reached++;                           // reached the shop
      // On the real shop, admin/internal return 403, so nothing is taken.
      if (step.path.includes("/admin/") || step.path.includes("/internal/")) {
        if (r.status === 200) stolen++;
      }
    } catch {
      // gateway offline; ignore for the demo
    }
  }
  return NextResponse.json({
    scenario, sent, source_ip: plan.ip,
    data_reached: stolen, blocked, reached,
  });
}
