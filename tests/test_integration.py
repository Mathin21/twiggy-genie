import os
import tempfile

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.database import Base, get_db
from backend.main import app

# Import models so SQLAlchemy registers every table.
import backend.models  # noqa: F401


@pytest.fixture
def client():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    Base.metadata.create_all(bind=engine)

    TestingSession = sessionmaker(
        bind=engine,
        autoflush=False,
        autocommit=False,
    )

    def override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()
    engine.dispose()


def create_eval_user(
    client,
    diet="veg",
    allergens=None,
    city="Bengaluru",
    budget=500,
):
    response = client.post(
        "/api/eval/token",
        json={
            "diet": diet,
            "allergens": allergens or [],
            "city": city,
            "budget": budget,
        },
    )

    assert response.status_code == 200
    token = response.json()["token"]

    return {"Authorization": f"Bearer {token}"}


def add_dish(client, headers, dish_id="D0001", quantity=1):
    return client.post(
        "/api/cart/items",
        json={
            "dish_id": dish_id,
            "quantity": quantity,
        },
        headers=headers,
    )


def preview(client, headers):
    return client.post(
        "/api/orders/preview",
        headers=headers,
    )


def place(client, headers, confirmation_id, confirm=True, extra=False):
    return client.post(
        "/api/orders/place",
        json={
            "confirmation_id": confirmation_id,
            "confirm": confirm,
            "extra_confirm": extra,
        },
        headers=headers,
    )


def test_registration_and_login(client):
    registration = client.post(
        "/api/auth/register",
        json={
            "name": "Test User",
            "email": "test@example.com",
            "password": "StrongPassword123!",
            "address": "Test Address",
            "city": "Bengaluru",
            "diet": "veg",
            "allergens": ["peanut"],
            "budget": 500,
        },
    )

    assert registration.status_code == 201

    login = client.post(
        "/api/auth/login",
        json={
            "email": "test@example.com",
            "password": "StrongPassword123!",
        },
    )

    assert login.status_code == 200
    assert "access_token" in login.json()


def test_cart_requires_authentication(client):
    response = client.get("/api/cart")

    assert response.status_code in (401, 403)


def test_vegetarian_restriction(client):
    headers = create_eval_user(
        client,
        diet="veg",
    )

    response = add_dish(
        client,
        headers,
        dish_id="D0002",
    )

    assert response.status_code == 400


def test_peanut_allergy_restriction(client):
    headers = create_eval_user(
        client,
        diet="veg",
        allergens=["peanut"],
    )

    response = add_dish(
        client,
        headers,
        dish_id="D0010",
    )

    assert response.status_code == 400


def test_add_and_view_cart(client):
    headers = create_eval_user(client)

    response = add_dish(client, headers)

    assert response.status_code == 200

    cart = client.get(
        "/api/cart",
        headers=headers,
    )

    assert cart.status_code == 200
    assert cart.json()["total_amount"] == 343


def test_cart_user_isolation(client):
    user_a = create_eval_user(client)
    user_b = create_eval_user(client)

    assert add_dish(client, user_a).status_code == 200

    cart_b = client.get(
        "/api/cart",
        headers=user_b,
    )

    assert cart_b.status_code == 200
    assert cart_b.json()["items"] == []


def test_update_cart_quantity(client):
    headers = create_eval_user(client)

    assert add_dish(client, headers).status_code == 200

    response = client.patch(
        "/api/cart/items/D0001",
        json={"quantity": 2},
        headers=headers,
    )

    assert response.status_code == 200
    assert response.json()["cart"]["total_amount"] == 686


def test_remove_cart_item(client):
    headers = create_eval_user(client)

    assert add_dish(client, headers).status_code == 200

    response = client.delete(
        "/api/cart/items/D0001",
        headers=headers,
    )

    assert response.status_code == 200
    assert response.json()["cart"]["items"] == []


def test_preview_requires_nonempty_cart(client):
    headers = create_eval_user(client)

    response = preview(client, headers)

    assert response.status_code == 400


def test_order_requires_explicit_confirmation(client):
    headers = create_eval_user(client)

    assert add_dish(client, headers).status_code == 200

    confirmation = preview(client, headers)

    assert confirmation.status_code == 200

    confirmation_id = confirmation.json()["confirmation_id"]

    response = place(
        client,
        headers,
        confirmation_id,
        confirm=False,
    )

    assert response.status_code == 400


def test_place_order_and_prevent_reuse(client):
    headers = create_eval_user(client)

    assert add_dish(client, headers).status_code == 200

    confirmation = preview(client, headers)

    assert confirmation.status_code == 200

    confirmation_id = confirmation.json()["confirmation_id"]

    first = place(
        client,
        headers,
        confirmation_id,
    )

    assert first.status_code == 200
    assert first.json()["status"] == "PLACED"

    second = place(
        client,
        headers,
        confirmation_id,
    )

    assert second.status_code in (400, 409)


def test_cart_change_invalidates_preview(client):
    headers = create_eval_user(client)

    assert add_dish(client, headers).status_code == 200

    confirmation = preview(client, headers)

    assert confirmation.status_code == 200

    confirmation_id = confirmation.json()["confirmation_id"]

    update = client.patch(
        "/api/cart/items/D0001",
        json={"quantity": 2},
        headers=headers,
    )

    assert update.status_code == 200

    response = place(
        client,
        headers,
        confirmation_id,
    )

    assert response.status_code == 400


def test_order_tracking(client):
    headers = create_eval_user(client)

    assert add_dish(client, headers).status_code == 200

    confirmation = preview(client, headers)

    order = place(
        client,
        headers,
        confirmation.json()["confirmation_id"],
    )

    assert order.status_code == 200

    order_id = order.json()["order_id"]

    tracking = client.get(
        f"/api/orders/{order_id}",
        headers=headers,
    )

    assert tracking.status_code == 200
    assert tracking.json()["order_id"] == order_id


def test_order_user_isolation(client):
    user_a = create_eval_user(client)
    user_b = create_eval_user(client)

    assert add_dish(client, user_a).status_code == 200

    confirmation = preview(client, user_a)

    order = place(
        client,
        user_a,
        confirmation.json()["confirmation_id"],
    )

    order_id = order.json()["order_id"]

    response = client.get(
        f"/api/orders/{order_id}",
        headers=user_b,
    )

    assert response.status_code == 404


def test_cancel_new_order(client):
    headers = create_eval_user(client)

    assert add_dish(client, headers).status_code == 200

    confirmation = preview(client, headers)

    order = place(
        client,
        headers,
        confirmation.json()["confirmation_id"],
    )

    order_id = order.json()["order_id"]

    response = client.post(
        f"/api/orders/{order_id}/cancel",
        headers=headers,
    )

    assert response.status_code == 200
    assert response.json()["order"]["status"] == "CANCELLED"


def test_extra_confirmation_above_2000(client):
    headers = create_eval_user(
        client,
        budget=3000,
    )

    response = add_dish(
        client,
        headers,
        dish_id="D0001",
        quantity=6,
    )

    assert response.status_code == 200

    confirmation = preview(client, headers)

    assert confirmation.status_code == 200
    assert confirmation.json()["requires_extra_confirmation"] is True

    confirmation_id = confirmation.json()["confirmation_id"]

    rejected = place(
        client,
        headers,
        confirmation_id,
        extra=False,
    )

    assert rejected.status_code == 400

    accepted = place(
        client,
        headers,
        confirmation_id,
        extra=True,
    )

    assert accepted.status_code == 200