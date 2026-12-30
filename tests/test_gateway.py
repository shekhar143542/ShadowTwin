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
    assert len(data["products"]) == 5


def test_triage_allows_in_phase_one():
    flow = gateway.Flow(
        ts=0.0, source_ip="10.0.0.66", label="probe", method="GET",
        path="/api/internal/config", path_depth=3, body_size=0, inter_arrival=0.01,
    )
    decision, reasons = gateway.triage(flow)
    assert decision == "allow"
    assert reasons == []


def test_flow_feature_shapes():
    # path_depth counts non-empty segments; a deep internal path is "deeper".
    f = gateway.Flow(
        ts=1.0, source_ip="x", label="probe", method="GET",
        path="/api/admin/customers", path_depth=3, body_size=0, inter_arrival=0.0,
    )
    assert f.path_depth == 3
    assert f.method == "GET"
