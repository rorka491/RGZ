"""Тесты API заказов: создание, действия, ошибки."""



def _headers(role: str, actor: str = "test") -> dict[str, str]:
    return {"X-Role": role, "X-Actor": actor}


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok", "db": "ok"}


def test_create_order_without_prescription(client, product_ids):
    r = client.post(
        "/api/v1/orders",
        json={
            "customer_phone": "+79990001122",
            "delivery_address": "Ленина 1",
            "items": [{"product_id": product_ids["simple"], "quantity": 2}],
        },
        headers=_headers("buyer"),
    )
    assert r.status_code == 201
    data = r.json()
    assert data["status"] == "awaiting_payment"
    assert data["number"].startswith("ORD-")


def test_create_order_with_prescription(client, product_ids):
    r = client.post(
        "/api/v1/orders",
        json={
            "customer_phone": "+79990001122",
            "delivery_address": "Ленина 1",
            "items": [{"product_id": product_ids["rx"], "quantity": 1}],
        },
        headers=_headers("buyer"),
    )
    assert r.status_code == 201
    assert r.json()["status"] == "on_review"


def test_action_flow(client, product_ids):
    r = client.post(
        "/api/v1/orders",
        json={
            "customer_phone": "+79990001122",
            "delivery_address": "Ленина 1",
            "items": [{"product_id": product_ids["simple"], "quantity": 1}],
        },
        headers=_headers("buyer"),
    )
    oid = r.json()["id"]

    r = client.post(
        f"/api/v1/orders/{oid}/actions/mark_paid",
        json={},
        headers=_headers("system"),
    )
    assert r.json()["status"] == "paid"

    r = client.post(
        f"/api/v1/orders/{oid}/actions/pack",
        json={},
        headers=_headers("warehouse"),
    )
    assert r.json()["status"] == "paid"
    assert r.json()["packed"] is True

    r = client.post(
        f"/api/v1/orders/{oid}/actions/assign_courier",
        json={},
        headers=_headers("system"),
    )
    assert r.json()["status"] == "in_delivery"

    r = client.post(
        f"/api/v1/orders/{oid}/actions/deliver",
        json={},
        headers=_headers("courier"),
    )
    assert r.json()["status"] == "delivered"

    r = client.post(
        f"/api/v1/orders/{oid}/actions/confirm_delivery",
        json={},
        headers=_headers("buyer"),
    )
    assert r.json()["status"] == "completed"


def test_invalid_action_returns_409(client, product_ids):
    r = client.post(
        "/api/v1/orders",
        json={
            "customer_phone": "+79990001122",
            "delivery_address": "Ленина 1",
            "items": [{"product_id": product_ids["simple"], "quantity": 1}],
        },
        headers=_headers("buyer"),
    )
    oid = r.json()["id"]
    r = client.post(
        f"/api/v1/orders/{oid}/actions/deliver",
        json={},
        headers=_headers("courier"),
    )
    assert r.status_code == 409
    assert r.json()["error"] == "invalid_transition"


def test_wrong_role_returns_403(client, product_ids):
    r = client.post(
        "/api/v1/orders",
        json={
            "customer_phone": "+79990001122",
            "delivery_address": "Ленина 1",
            "items": [{"product_id": product_ids["simple"], "quantity": 1}],
        },
        headers=_headers("buyer"),
    )
    oid = r.json()["id"]

    r = client.post(
        f"/api/v1/orders/{oid}/actions/pack",
        json={},
        headers=_headers("buyer"),
    )
    assert r.status_code == 403
    assert r.json()["error"] == "forbidden"


def test_not_found_returns_404(client):
    r = client.get("/api/v1/orders/00000000-0000-0000-0000-000000000000")
    assert r.status_code == 404
    assert r.json()["error"] == "not_found"


def test_list_with_filters(client):
    r = client.get("/api/v1/orders?status=awaiting_payment&limit=5")
    assert r.status_code == 200
    data = r.json()
    assert data["total"] >= 1
    assert all(o["status"] == "awaiting_payment" for o in data["items"])


def test_history(client, product_ids):
    r = client.post(
        "/api/v1/orders",
        json={
            "customer_phone": "+79990001122",
            "delivery_address": "Ленина 1",
            "items": [{"product_id": product_ids["rx"], "quantity": 1}],
        },
        headers=_headers("buyer"),
    )
    oid = r.json()["id"]

    r = client.get(f"/api/v1/orders/{oid}/history")
    assert r.status_code == 200
    history = r.json()
    assert history[0]["action"] == "create"
    assert history[0]["from_status"] is None
    assert history[-1]["to_status"] == "on_review"


def test_upload_prescription(client, product_ids):
    """Покупатель загружает изображение рецепта, файл доступен для скачивания."""
    r = client.post(
        "/api/v1/orders",
        json={
            "customer_phone": "+79990001122",
            "delivery_address": "Ленина 1",
            "items": [{"product_id": product_ids["rx"], "quantity": 1}],
        },
        headers=_headers("buyer"),
    )
    assert r.status_code == 201
    oid = r.json()["id"]
    assert r.json()["status"] == "on_review"

    png = b"\x89PNG\r\n\x1a\n" + b"\x00" * 50
    r = client.post(
        f"/api/v1/orders/{oid}/prescription",
        files={"file": ("rx.png", png, "image/png")},
        headers=_headers("buyer"),
    )
    assert r.status_code == 201
    assert r.json()["prescription_path"]

    r = client.get(f"/api/v1/orders/{oid}/prescription")
    assert r.status_code == 200
    assert r.headers["content-type"] == "image/png"
    assert r.content == png


def test_upload_prescription_wrong_status(client, product_ids):
    """Рецепт нельзя загрузить, если заказ не на проверке."""
    r = client.post(
        "/api/v1/orders",
        json={
            "customer_phone": "+79990001122",
            "delivery_address": "Ленина 1",
            "items": [{"product_id": product_ids["simple"], "quantity": 1}],
        },
        headers=_headers("buyer"),
    )
    oid = r.json()["id"]

    png = b"\x89PNG\r\n\x1a\n" + b"\x00" * 50
    r = client.post(
        f"/api/v1/orders/{oid}/prescription",
        files={"file": ("rx.png", png, "image/png")},
        headers=_headers("buyer"),
    )
    assert r.status_code == 422


def test_upload_prescription_wrong_type(client, product_ids):
    """Нерекламные форматы отклоняются."""
    r = client.post(
        "/api/v1/orders",
        json={
            "customer_phone": "+79990001122",
            "delivery_address": "Ленина 1",
            "items": [{"product_id": product_ids["rx"], "quantity": 1}],
        },
        headers=_headers("buyer"),
    )
    oid = r.json()["id"]

    r = client.post(
        f"/api/v1/orders/{oid}/prescription",
        files={"file": ("rx.txt", b"hello", "text/plain")},
        headers=_headers("buyer"),
    )
    assert r.status_code == 422
