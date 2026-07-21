from fastapi.testclient import TestClient

from server.app import SCREENS, app

client = TestClient(app)


def test_all_example_screens_loaded_and_valid():
    assert {"home", "product_detail", "order_summary", "settings"} <= set(SCREENS)


def test_get_screen_with_etag_and_304():
    first = client.get("/screens/order_summary")
    assert first.status_code == 200
    etag = first.headers["etag"]
    assert etag == 'W/"order_summary-v3"'
    second = client.get("/screens/order_summary", headers={"If-None-Match": etag})
    assert second.status_code == 304


def test_unknown_screen_404():
    assert client.get("/screens/nope").status_code == 404


def test_tokens_served():
    tokens = client.get("/tokens").json()
    assert tokens["space"]["md"] == 16
    assert "primary" in tokens["button"]


def test_data_endpoints():
    assert client.get("/api/products/MUG-CLASSIC").json()["product"]["price_cents"] == 400
    assert client.get("/api/orders/ORD-1001").json()["order"]["total_cents"] == 1000
    assert client.get("/api/orders/NOPE").status_code == 404


def test_action_logged():
    r = client.post(
        "/actions",
        json={"screen": "order_summary", "action": "cancel_order", "payload": {"order_id": "ORD-1001"}},
    )
    assert r.status_code == 200 and r.json()["status"] == "ok"
    log = client.get("/actions/log").json()
    assert log[-1]["action"] == "cancel_order"


def test_validate_endpoint_rejects_raw_values():
    bad = {
        "screen": "bad",
        "version": 1,
        "root": {"type": "text", "value": "x", "style": "#FF0000"},
    }
    result = client.post("/screens/bad/validate", json=bad).json()
    assert result["valid"] is False

    good = {
        "screen": "good",
        "version": 1,
        "root": {"type": "text", "value": "x", "style": "$type.body"},
    }
    assert client.post("/screens/good/validate", json=good).json()["valid"] is True
