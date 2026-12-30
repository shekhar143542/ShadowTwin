"use client";

import { useEffect, useState } from "react";

// The shop talks to its backend THROUGH the ShadowTwin gateway, exactly as a
// real browser would. The gateway address is the only one the website knows.
const API = process.env.NEXT_PUBLIC_API ?? "http://localhost:8000";

type Product = { id: number; name: string; price: number; stock: number };

const EMOJI: Record<number, string> = { 1: "👕", 2: "👟", 3: "🍶", 4: "🎒", 5: "🎧" };

export default function Home() {
  const [products, setProducts] = useState<Product[]>([]);
  const [toast, setToast] = useState<string | null>(null);
  const [busy, setBusy] = useState<number | null>(null);

  useEffect(() => {
    fetch(`${API}/api/products`)
      .then((r) => r.json())
      .then((d) => setProducts(d.products ?? []))
      .catch(() => setToast("Shop backend is offline. Start the servers first."));
  }, []);

  function flash(msg: string) {
    setToast(msg);
    setTimeout(() => setToast(null), 2600);
  }

  async function buy(p: Product) {
    setBusy(p.id);
    try {
      const r = await fetch(`${API}/api/orders`, {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ product_id: p.id, qty: 1 }),
      });
      const d = await r.json();
      flash(`Order #${d.order_id} placed — ₹${d.total}`);
    } catch {
      flash("Could not place order.");
    } finally {
      setBusy(null);
    }
  }

  return (
    <>
      <header className="top">
        <div className="wrap">
          <div className="brand">Trellis<span>.</span>Store</div>
          <div className="tagline">demo shop · fake data only</div>
        </div>
      </header>

      <main className="wrap">
        <section className="hero">
          <h1>Everyday essentials</h1>
          <p>Browse the catalogue and place an order. Every request here passes through the ShadowTwin gateway.</p>
        </section>

        <section className="grid">
          {products.map((p) => (
            <article className="product" key={p.id}>
              <div className="thumb">{EMOJI[p.id] ?? "📦"}</div>
              <div className="name">{p.name}</div>
              <div className="price">₹{p.price}</div>
              <div className="stock">{p.stock} in stock</div>
              <div className="row">
                <button onClick={() => buy(p)} disabled={busy === p.id}>
                  {busy === p.id ? "Placing…" : "Buy now"}
                </button>
              </div>
            </article>
          ))}
          {products.length === 0 && <p className="note">Loading products…</p>}
        </section>

        <div className="footer">
          This is a teaching demo. Products, prices and customers are invented. The store is never deployed publicly.
        </div>
      </main>

      {toast && <div className="toast">{toast}</div>}
    </>
  );
}
