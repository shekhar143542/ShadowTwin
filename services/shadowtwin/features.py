"""
Flow featuriser for the ShadowTwin radar.

Turns one request into a small vector of numbers that describe its SHAPE, not its
contents. The radar never reads request bodies or steals data — it only looks at
these numbers, which is why it can flag attacks it has never seen before.

Each request becomes 8 numbers, all scaled to roughly 0..1 so the neural network
trains well:

  0  is_get            1 if the method is GET
  1  is_write          1 if it writes (POST/PUT/DELETE/PATCH)
  2  path_depth        how deep the URL path is (…/a/b/c), scaled
  3  body_size         request body size, scaled and capped
  4  speed             how fast after this source's previous request (fast -> 1)
  5  is_sensitive      1 if it touches an admin/internal path
  6  is_product        1 if it is a normal product/catalogue path
  7  is_account        1 if it is login or order (ordinary shopper actions)

A normal shopper lights up columns 0/2/6/7 slowly. An attack lights up column 5
(sensitive) and column 4 (fast) across many requests — a shape the radar learns
to recognise as "not normal".
"""
from __future__ import annotations

FEATURE_NAMES = [
    "is_get", "is_write", "path_depth", "body_size",
    "speed", "is_sensitive", "is_product", "is_account",
]
N_FEATURES = len(FEATURE_NAMES)


def featurize(method: str, path: str, body_size: int, inter_arrival: float) -> list[float]:
    method = (method or "GET").upper()
    path = path or "/"
    depth = len([p for p in path.split("/") if p])

    is_get = 1.0 if method == "GET" else 0.0
    is_write = 1.0 if method in {"POST", "PUT", "DELETE", "PATCH"} else 0.0
    path_depth = min(depth, 5) / 5.0
    body = min(max(body_size, 0), 500) / 500.0
    # inter_arrival small => fast => closer to 1 (suspicious). 2s+ => 0 (relaxed).
    speed = 1.0 - min(max(inter_arrival, 0.0), 2.0) / 2.0

    is_sensitive = 1.0 if ("/admin/" in path or "/internal/" in path) else 0.0
    is_product = 1.0 if path.startswith("/api/products") else 0.0
    is_account = 1.0 if path in {"/api/login", "/api/orders"} else 0.0

    return [is_get, is_write, path_depth, body, speed, is_sensitive, is_product, is_account]
