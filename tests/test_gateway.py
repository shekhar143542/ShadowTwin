"""
Phase 1 tests: the gateway records flows and forwards to the shop, and the real
shop never returns sensitive data.

Run:  .venv/bin/python -m pytest -q
"""
from __future__ import annotations

# We test the shop app directly and the gateway's feature extraction in isolation,
# so no network or running server is needed.

from services.shop_api import main as shop_main
from services.shadowtwin import gateway


def test_shop_hides_sensitive_data_in_real_mode():
    # In the real shop (not the twin), admin/internal endpoints are forbidden.
    assert shop_main.IS_TWIN is False
    resp = shop_main.admin_customers()
    assert getattr(resp, "status_code", 200) == 403
    resp2 = shop_main.internal_config()
    assert getattr(resp2, "status_code", 200) == 403


def test_products_are_available():
    data = shop_main.list_products()
    assert len(data["products"]) == 6


def _run_sequence(ip, steps):
    """Feed a sequence of (method, path, inter_arrival) through triage for one
    source and return the resulting flows."""
    gateway._WINDOWS.pop(ip, None)  # fresh window for this source
    flows = []
    for method, path, inter in steps:
        f = gateway.Flow(
            ts=0.0, source_ip=ip, label="t", method=method, path=path,
            path_depth=len([p for p in path.split("/") if p]),
            body_size=0, inter_arrival=inter,
        )
        f.decision, f.reasons = gateway.triage(f)
        flows.append(f)
    return flows


def test_radar_is_trained():
    # These tests assume the model has been trained (train_radar.py).
    assert gateway.RADAR.ready, "radar model not trained — run train_radar.py"


def test_normal_shopper_is_not_quarantined():
    flows = _run_sequence("1.1.1.1", [
        ("GET", "/api/products", 0.0),
        ("GET", "/api/products/3", 0.6),
        ("POST", "/api/login", 0.5),
        ("POST", "/api/orders", 0.4),
    ])
    assert not any(f.quarantine for f in flows)
    assert all(f.decision == "allow" for f in flows)


def test_attack_trajectory_gets_quarantined():
    flows = _run_sequence("2.2.2.2", [
        ("GET", "/api/products", 0.0),
        ("GET", "/api/products/1", 0.01),
        ("GET", "/api/admin/customers", 0.01),
        ("GET", "/api/internal/config", 0.01),
        ("GET", "/api/admin/customers", 0.01),
    ])
    assert any(f.quarantine for f in flows), "attack trajectory should quarantine"
    assert any(f.decision == "quarantine" for f in flows)


def test_flow_feature_shapes():
    # path_depth counts non-empty segments; a deep internal path is "deeper".
    f = gateway.Flow(
        ts=1.0, source_ip="x", label="probe", method="GET",
        path="/api/admin/customers", path_depth=3, body_size=0, inter_arrival=0.0,
    )
    assert f.path_depth == 3
    assert f.method == "GET"
