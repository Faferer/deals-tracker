import os
import sys
import tempfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "api"))
os.environ["DEALS_DB"] = str(Path(tempfile.mkdtemp()) / "test-deals.db")
os.environ["DEALS_API_KEY"] = "test-key"
os.environ.pop("NTFY_URL", None)

from fastapi.testclient import TestClient  # noqa: E402
import app as deals_app  # noqa: E402

H = {"X-API-Key": "test-key"}


@pytest.fixture(scope="module")
def client():
    with TestClient(deals_app.app) as test_client:
        yield test_client


def add_product(client, url, **extra):
    response = client.post("/api/products", headers=H, json={"url": url, **extra})
    assert response.status_code == 200, response.text
    return response.json()


def test_health_and_empty_list(client):
    health = client.get("/healthz").json()
    assert health["ok"] is True
    assert isinstance(client.get("/api/products").json(), list)


def test_auth_is_required_for_writes(client):
    response = client.post("/api/products", json={"url": "https://ozon.ru/product/1"})
    assert response.status_code == 401
    response = client.post("/api/check-request")
    assert response.status_code == 401


def test_product_lifecycle(client):
    url = "https://www.wildberries.ru/catalog/101/detail.aspx"
    created = add_product(
        client,
        url,
        name="Test item",
        target_price=5000,
        check_interval_minutes=240,
    )
    assert created["created"] is True
    product = created["product"]
    pid = product["id"]

    patched = client.patch(
        f"/api/products/{pid}",
        headers=H,
        json={"name": "Renamed", "check_interval_minutes": 60, "target_price": None},
    )
    assert patched.status_code == 200
    product = patched.json()["product"]
    assert product["name"] == "Renamed"
    assert product["check_interval_minutes"] == 60
    assert product["target_price"] is None

    assert client.patch(f"/api/products/{pid}", headers=H, json={"url": "ftp://bad"}).status_code == 422
    assert client.get(f"/api/products/{pid}").json()["id"] == pid

    check = client.post(f"/api/products/{pid}/check-now", headers=H)
    assert check.json()["requested"] is True
    status = client.get("/api/status").json()
    assert status["agent"]["check_requested_at"]

    assert client.delete(f"/api/products/{pid}", headers=H).json()["deleted"] is True
    assert all(item["id"] != pid for item in client.get("/api/products").json())
    hidden = client.get("/api/products?include_inactive=1").json()
    assert any(item["id"] == pid and item["active"] == 0 for item in hidden)

    restored = client.patch(f"/api/products/{pid}", headers=H, json={"active": True})
    assert restored.json()["product"]["active"] == 1

    readded = add_product(client, url)["product"]
    assert readded["name"] == "Renamed"
    assert readded["check_interval_minutes"] == 60

    other = add_product(client, "https://www.ozon.ru/product/202", name="Second")["product"]
    duplicate = client.patch(f"/api/products/{other['id']}", headers=H, json={"url": url})
    assert duplicate.status_code == 409


def test_price_alert_and_history(client):
    product = add_product(
        client,
        "https://www.ozon.ru/product/303",
        name="Alert item",
        target_price=5000,
    )["product"]
    pid = product["id"]

    first = client.post(
        "/api/prices",
        headers=H,
        json={"product_id": pid, "price": 4500, "currency": "RUB", "seller": "Seller"},
    )
    assert first.status_code == 200
    assert first.json()["alert"] is True

    second = client.post(
        "/api/prices",
        headers=H,
        json={"product_id": pid, "price": 4400, "currency": "RUB"},
    )
    assert second.json()["alert"] is False

    history = client.get(f"/api/history/{pid}?days=30").json()
    assert [point["price"] for point in history] == [4500, 4400]


def test_agent_status_error_is_visible(client):
    response = client.post(
        "/api/agent/status",
        headers=H,
        json={
            "state": "error",
            "message": "CHROME_CLOSED: браузер Chrome закрыт во время проверки.",
        },
    )
    assert response.status_code == 200
    status = client.get("/api/status").json()
    assert status["agent"]["state"] == "error"
    assert "CHROME_CLOSED" in status["agent"]["message"]


def test_check_request_flow(client):
    assert client.post("/api/check-request", headers=H).json()["ok"] is True
    assert client.get("/api/status").json()["agent"]["check_requested_at"]
    assert client.post("/api/check-request/ack", headers=H).json()["ok"] is True
    assert client.get("/api/status").json()["agent"]["check_requested_at"] is None


def test_pages_render(client):
    dashboard = client.get("/dashboard")
    assert dashboard.status_code == 200
    for marker in ("addForm", "editModal", "keyModal", "productsBody", "toasts"):
        assert marker in dashboard.text

    products = client.get("/api/products").json()
    assert products
    product_page = client.get(f"/product/{products[0]['id']}")
    assert product_page.status_code == 200
    assert "Интервал" in product_page.text
