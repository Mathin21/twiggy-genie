from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.database import Base, get_db
from backend.main import app
from backend.models import OrderConfirmation
from backend.orders import utc_now

# Ensure all SQLAlchemy models are registered.
import backend.models  # noqa: F401


# Test fixture to create an isolated in-memory SQLite database for testing.
@pytest.fixture
def test_environment():
    """
    Create an isolated in-memory SQLite database.

    Returns:
        client: FastAPI TestClient
        session_factory: SQLAlchemy session factory
    """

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

    try:
        with TestClient(app) as client:
            yield client, TestingSession
    finally:
        app.dependency_overrides.clear()
        engine.dispose()



# Helper functions for test cases.
def create_eval_user(client):
    response = client.post(
        "/api/eval/token",
        json={
            "diet": "veg",
            "allergens": ["peanut"],
            "city": "Bengaluru",
            "budget": 500,
        },
    )

    assert response.status_code == 200

    token = response.json()["token"]

    return {
        "Authorization": f"Bearer {token}",
    }


def add_dish(client, headers):
    return client.post(
        "/api/cart/items",
        json={
            "dish_id": "D0001",
            "quantity": 1,
        },
        headers=headers,
    )


def preview(client, headers):
    return client.post(
        "/api/orders/preview",
        headers=headers,
    )


def place(client, headers, confirmation_id):
    return client.post(
        "/api/orders/place",
        json={
            "confirmation_id": confirmation_id,
            "confirm": True,
            "extra_confirm": False,
            "budget_confirm": False,
        },
        headers=headers,
    )



# Test cases for order confirmation integrity.
def test_confirmation_expiration(test_environment):

    client, TestingSession = test_environment

    # Create authenticated evaluation user.
    headers = create_eval_user(client)

    # Add a valid vegetarian dish.
    response = add_dish(client, headers)

    assert response.status_code == 200

    # Generate a confirmation ID.
    response = preview(client, headers)

    assert response.status_code == 200

    confirmation_id = response.json()["confirmation_id"]

    # Manually expire the confirmation.
    with TestingSession() as db:

        confirmation = db.scalar(
            select(OrderConfirmation).where(
                OrderConfirmation.confirmation_id
                == confirmation_id
            )
        )

        assert confirmation is not None

        confirmation.expires_at = (
            utc_now() - timedelta(minutes=1)
        )

        db.commit()

    # Attempt to place order using expired confirmation.
    result = place(
        client,
        headers,
        confirmation_id,
    )

    # Backend must reject expired confirmation.
    assert result.status_code == 400

    assert "expired" in result.json()["detail"].lower()