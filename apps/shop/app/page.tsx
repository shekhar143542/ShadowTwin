"use client";

import { useEffect, useMemo, useState } from "react";

// The shop talks to its backend THROUGH the ShadowTwin gateway, like a real
// browser. The gateway address is the only one the website knows.
const API = process.env.NEXT_PUBLIC_API ?? "http://localhost:8000";

type Product = {
  id: number; name: string; price: number; stock: number;
  category: string; rating: number; blurb: string;
};

const EMOJI: Record<number, string> = { 1: "👕", 2: "👟", 3: "🍶", 4: "🎒", 5: "🎧", 6: "⌨️" };

export default function Home() {
  const [products, setProducts] = useState<Product[]>([]);
  const [cart, setCart] = useState<Record<number, number>>({});
  const [open, setOpen] = useState(false);
  const [toast, setToast] = useState<string | null>(null);
  const [placing, setPlacing] = useState(false);

  useEffect(() => {
    fetch(`${API}/api/products`)
      .then((r) => r.json())
      .then((d) => setProducts(d.products ?? []))
      .catch(() => flash("Shop backend is offline — start the servers first."));
  }, []);

  function flash(m: string) { setToast(m); setTimeout(() => setToast(null), 2600); }
  function add(p: Product) { setCart((c) => ({ ...c, [p.id]: (c[p.id] ?? 0) + 1 })); flash(`Added ${p.name}`); }

  const items = useMemo(
    () => Object.entries(cart).map(([id, qty]) => ({ product: products.find((p) => p.id === +id)!, qty })).filter((x) => x.product),
    [cart, products]
  );
  const count = items.reduce((n, x) => n + x.qty, 0);
  const total = items.reduce((n, x) => n + x.product.price * x.qty, 0);

  async function checkout() {
    setPlacing(true);
    try {
      let last = 0;
      for (const { product, qty } of items) {
        const r = await fetch(`${API}/api/orders`, {
          method: "POST", headers: { "content-type": "application/json" },
          body: JSON.stringify({ product_id: product.id, qty }),
        });
        last = (await r.json()).order_id;
      }
      setCart({}); setOpen(false);
      flash(`Order #${last} placed — ₹${total}`);
    } catch { flash("Could not place order."); }
    finally { setPlacing(false); }
  }

  return (
    <>
      <header className="top">
        <div className="wrap bar">
          <div className="brand"><span className="logo">T</span> Trellis</div>
          <nav className="nav">
            <a href="#shop">Shop</a><a href="#why">Why Trellis</a><a href="#shop">New in</a>
            <button className="cart-btn" onClick={() => setOpen(true)}>
              Cart {count > 0 && <span className="count">{count}</span>}
            </button>
          </nav>
        </div>
      </header>

      <main className="wrap">
        <section className="hero">
          <div>
            <span className="eyebrow">● Protected by ShadowTwin</span>
            <h1>Everyday essentials, thoughtfully made.</h1>
            <p>A small demo store with real checkout flow. Every request you make here passes through the ShadowTwin triage gateway — so you can shop while the system watches for threats.</p>
            <a href="#shop"><button className="cta">Browse the collection →</button></a>
          </div>
          <div className="hero-card">
            <div className="k">This storefront</div>
            <div className="big">Trellis Store</div>
            <div style={{ color: "#8fb6a4", fontSize: 13 }}>demo shop · fake data only</div>
            <div className="row">
              <div className="chip"><div className="n">{products.length}</div><div className="l">products</div></div>
              <div className="chip"><div className="n">4.7★</div><div className="l">avg rating</div></div>
              <div className="chip"><div className="n">24h</div><div className="l">dispatch</div></div>
            </div>
          </div>
        </section>

        <div id="shop" className="sec-head">
          <h2>The collection</h2>
          <span className="muted">{products.length} items · free returns</span>
        </div>

        <section className="grid">
          {products.map((p) => (
            <article className="product" key={p.id}>
              <div className="thumb"><span className="cat">{p.category}</span>{EMOJI[p.id] ?? "📦"}</div>
              <div className="body">
                <div className="name">{p.name}</div>
                <div className="rating"><span className="star">★</span> {p.rating.toFixed(1)} <span style={{ color: "var(--muted)" }}>· {p.stock} in stock</span></div>
                <div className="blurb">{p.blurb}</div>
                <div className="foot">
                  <div className="price">₹{p.price}</div>
                  <button className="add" onClick={() => add(p)}>Add to cart</button>
                </div>
              </div>
            </article>
          ))}
          {products.length === 0 && <p className="muted">Loading products…</p>}
        </section>

        <div id="why" className="sec-head"><h2>Why shop with us</h2></div>
        <section className="trust">
          <div className="item"><div className="i">🚚</div><div className="t">Fast dispatch</div><div className="d">Orders leave the warehouse within 24 hours, tracked end to end.</div></div>
          <div className="item"><div className="i">↩️</div><div className="t">Free 30-day returns</div><div className="d">Changed your mind? Send it back, no questions asked.</div></div>
          <div className="item"><div className="i">🛡️</div><div className="t">Protected checkout</div><div className="d">Traffic is screened by ShadowTwin triage before it reaches our systems.</div></div>
        </section>

        <div className="footer">
          <span>Trellis Store — a teaching demo. Products, prices and customers are invented; never deployed publicly.</span>
          <span>© ShadowTwin project</span>
        </div>
      </main>

      {open && (
        <>
          <div className="overlay" onClick={() => setOpen(false)} />
          <aside className="drawer">
            <header><h3>Your cart</h3><button className="x" onClick={() => setOpen(false)}>×</button></header>
            <div className="items">
              {items.length === 0 ? (
                <div className="empty">Your cart is empty.</div>
              ) : items.map(({ product, qty }) => (
                <div className="line" key={product.id}>
                  <span className="emoji">{EMOJI[product.id] ?? "📦"}</span>
                  <div className="info"><div className="n">{product.name}</div><div className="p">₹{product.price}</div></div>
                  <div className="qty">×{qty}</div>
                </div>
              ))}
            </div>
            <footer>
              <div className="total"><span>Total</span><span>₹{total}</span></div>
              <button className="checkout" disabled={items.length === 0 || placing} onClick={checkout}>
                {placing ? "Placing order…" : "Checkout"}
              </button>
            </footer>
          </aside>
        </>
      )}

      {toast && <div className="toast">{toast}</div>}
    </>
  );
}
