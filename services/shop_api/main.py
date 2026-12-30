"""
Mock shop backend for the ShadowTwin project.

This is a small, self-contained demo store that holds ONLY fake data. It runs
on localhost and is never deployed. Its purpose is to be the "victim" app that
sits behind the ShadowTwin triage gateway, so the gateway has realistic traffic
to classify. It contains no real vulnerability and no real user data.

The same app also powers the ephemeral "twin": a second copy started with a
TWIN=1 environment flag, pointed at throwaway fake data, that records what a
quarantined request tried to touch.
"""
from __future__ import annotations

import os
import time
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

IS_TWIN = os.environ.get("TWIN") == "1"
APP_NAME = "shop-twin" if IS_TWIN else "shop"

app = FastAPI(title=APP_NAME)

# ---- Fake catalogue (not real products, not real prices of anything) --------
PRODUCTS = [
    {"id": 1, "name": "Cotton T-Shirt", "price": 499, "stock": 40,
     "category": "Apparel", "rating": 4.6, "blurb": "Soft combed-cotton everyday tee."},
    {"id": 2, "name": "Running Shoes", "price": 2499, "stock": 18,
     "category": "Footwear", "rating": 4.8, "blurb": "Lightweight trainers with cushioned soles."},
    {"id": 3, "name": "Steel Water Bottle", "price": 699, "stock": 55,
     "category": "Lifestyle", "rating": 4.4, "blurb": "Insulated 750ml, keeps drinks cold 24h."},
    {"id": 4, "name": "Backpack", "price": 1799, "stock": 12,
     "category": "Bags", "rating": 4.7, "blurb": "22L water-resistant daypack with laptop sleeve."},
    {"id": 5, "name": "Wireless Earbuds", "price": 1999, "stock": 25,
     "category": "Audio", "rating": 4.5, "blurb": "Noise-isolating buds, 30h battery case."},
    {"id": 6, "name": "Mechanical Keyboard", "price": 3499, "stock": 9,
     "category": "Tech", "rating": 4.9, "blurb": "Hot-swappable switches, compact 75% layout."},
]

# Fake customers. These names and emails are invented for the demo only.
CUSTOMERS = [
    {"id": 1, "name": "Asha Rao", "email": "asha@example.com"},
    {"id": 2, "name": "Vikram Nair", "email": "vikram@example.com"},
    {"id": 3, "name": "Meera Das", "email": "meera@example.com"},
]

# A "secret" file the twin watches for. It holds obviously fake content so that
# when a quarantined request reaches for it in the twin, we can log the attempt
# without ever exposing anything real.
FAKE_SECRET = {"note": "DEMO-ONLY fake admin token", "value": "not-a-real-key-000"}

# In the twin, every sensitive touch is recorded here and read back by the
# gateway so the dashboard can show what the suspicious request attempted.
TWIN_TRACE: list[dict] = []


def trace(event: str, detail: str) -> None:
    if IS_TWIN:
        TWIN_TRACE.append({"t": round(time.time(), 3), "event": event, "detail": detail})


@app.get("/health")
def health():
    return {"ok": True, "app": APP_NAME}


@app.get("/api/products")
def list_products():
    return {"products": PRODUCTS}


@app.get("/api/products/{pid}")
def get_product(pid: int):
    for p in PRODUCTS:
        if p["id"] == pid:
            return p
    return JSONResponse({"error": "not found"}, status_code=404)


@app.post("/api/login")
async def login(request: Request):
    body = await request.json()
    email = str(body.get("email", ""))
    # Demo auth only: any non-empty email + password "demo" works. No real
    # accounts, no password storage, no sessions that matter.
    ok = bool(email) and body.get("password") == "demo"
    trace("login_attempt", f"email={email} ok={ok}")
    if ok:
        return {"token": "demo-session", "customer": email}
    return JSONResponse({"error": "invalid credentials"}, status_code=401)


@app.post("/api/orders")
async def place_order(request: Request):
    body = await request.json()
    pid = body.get("product_id")
    qty = int(body.get("qty", 1))
    product = next((p for p in PRODUCTS if p["id"] == pid), None)
    if not product:
        return JSONResponse({"error": "unknown product"}, status_code=400)
    return {"order_id": int(time.time() * 1000) % 100000, "total": product["price"] * qty}


# ---- Endpoints that only matter inside the twin ------------------------------
# On the REAL shop these just return a polite 404-ish message, so there is
# nothing real to take. In the TWIN they return fake data and record that the
# request reached for something sensitive, which is the behaviour the mutation
# tester and policy engine care about.

@app.get("/api/admin/customers")
def admin_customers():
    trace("read_customer_data", "listed fake customer records")
    if IS_TWIN:
        return {"customers": CUSTOMERS}
    return JSONResponse({"error": "forbidden"}, status_code=403)


@app.get("/api/internal/config")
def internal_config():
    trace("read_secret_file", "accessed fake admin token")
    if IS_TWIN:
        return FAKE_SECRET
    return JSONResponse({"error": "forbidden"}, status_code=403)


@app.get("/__twin/trace")
def twin_trace():
    """Only the twin exposes this, so the gateway can collect what happened."""
    return {"trace": TWIN_TRACE, "count": len(TWIN_TRACE)}


@app.post("/__twin/reset")
def twin_reset():
    """Clear the twin's trace so each replay is observed in isolation."""
    TWIN_TRACE.clear()
    return {"ok": True}
