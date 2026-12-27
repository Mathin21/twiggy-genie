import os
import httpx

from mcp_server.auth import get_user_token
from backend.data_safety import (
    safe_restaurant_search,
    safe_menu_response,
)

COMMERCE_API_URL = os.getenv(
    "COMMERCE_API_URL",
    "http://127.0.0.1:8000",
).rstrip("/")

async def commerce_request(
    method: str,
    path: str,
    json_data: dict | None = None,
    params: dict | None = None,
) -> dict:
    token = get_user_token()

    headers = {
        "Authorization": f"Bearer {token}",
    }

    async with httpx.AsyncClient(timeout=30.0) as client:
        try:
            response = await client.request(
                method=method,
                url=f"{COMMERCE_API_URL}{path}",
                headers=headers,
                json=json_data,
                params=params,
            )

            response.raise_for_status()

            return response.json()

        except httpx.HTTPStatusError as exc:
            try:
                detail = exc.response.json()
            except ValueError:
                detail = {"detail": exc.response.text}

            return {
                "success": False,
                "status_code": exc.response.status_code,
                "error": detail,
            }

        except httpx.RequestError:
            return {
                "success": False,
                "error": "Commerce API is unavailable",
            }


async def search_restaurants(
    city: str | None = None,
    cuisine: str | None = None,
    min_rating: float | None = None,
    open_only: bool = True,
    veg_only: bool = False,
    max_price: int | None = None,
    max_eta_minutes: int | None = None,
    customer_lat: float | None = None,
    customer_lng: float | None = None,
) -> dict:
    """
    Search restaurants with cuisine, rating, diet,
    price and delivery ETA filters.

    ETA is calculated by the Commerce API.
    """

    params = {
        "city": city,
        "cuisine": cuisine,
        "min_rating": min_rating,
        "open_only": open_only,
        "veg_only": veg_only,
        "max_price": max_price,
        "max_eta_minutes": max_eta_minutes,
        "customer_lat": customer_lat,
        "customer_lng": customer_lng,
    }

    params = {
        key: value
        for key, value in params.items()
        if value is not None
    }

    result = await commerce_request(
        "GET",
        "/restaurants",
        params=params,
    )

    if result.get("success") is False:
        return result

    return safe_restaurant_search(result)

async def get_menu(
    restaurant_id: str,
) -> dict:
    """
    Retrieve structured menu information.
    """

    result = await commerce_request(
        "GET",
        f"/restaurants/{restaurant_id}/menu",
    )

    if result.get("success") is False:
        return result

    return safe_menu_response(result)


async def add_to_cart(
    dish_id: str,
    quantity: int = 1,
) -> dict:
    """Add a dish to the authenticated user's cart."""

    return await commerce_request(
        "POST",
        "/api/cart/items",
        json_data={
            "dish_id": dish_id,
            "quantity": quantity,
        },
    )


async def view_cart() -> dict:
    """View the authenticated user's shopping cart."""

    return await commerce_request(
        "GET",
        "/api/cart",
    )


async def preview_order() -> dict:
    """Preview the cart and generate a checkout confirmation ID."""

    return await commerce_request(
        "POST",
        "/api/orders/preview",
    )


async def place_order(
    confirmation_id: str,
    confirm: bool = False,
    extra_confirm: bool = False,
    budget_confirm: bool = False,
) -> dict:
    """
    Place an order after explicit user confirmation.

    The backend validates:
    - Confirmation ID
    - User ownership
    - Expiration
    - Cart snapshot
    - Budget approval
    - Additional approval above Rs 2000
    """

    if not confirm:
        return {
            "success": False,
            "error": "Explicit order confirmation is required",
        }

    return await commerce_request(
        "POST",
        "/api/orders/place",
        json_data={
            "confirmation_id": confirmation_id,
            "confirm": confirm,
            "extra_confirm": extra_confirm,
            "budget_confirm": budget_confirm,
        },
    )

async def track_order(
    order_id: int,
) -> dict:
    """Track an order belonging to the authenticated user."""

    return await commerce_request(
        "GET",
        f"/api/orders/{order_id}",
    )


async def cancel_order(
    order_id: int,
) -> dict:
    """Cancel an eligible order belonging to the authenticated user."""

    return await commerce_request(
        "POST",
        f"/api/orders/{order_id}/cancel",
    )

async def update_cart_item(
    dish_id: str,
    quantity: int,
) -> dict:
    """Set the quantity of a dish already in the user's cart.

    Use this for requests such as 'make it two' or
    'change the quantity to three'.

    Quantity must be between 1 and 20.
    """

    if not 1 <= quantity <= 20:
        return {
            "success": False,
            "error": "Quantity must be between 1 and 20",
        }

    return await commerce_request(
        "PATCH",
        f"/api/cart/items/{dish_id}",
        json_data={"quantity": quantity},
    )


async def remove_cart_item(
    dish_id: str,
) -> dict:
    """Remove a dish from the authenticated user's cart.

    Use this for requests such as 'remove that dish'
    or 'take the dosa out of my cart'.
    """

    return await commerce_request(
        "DELETE",
        f"/api/cart/items/{dish_id}",
    )

async def recommend_safe_dishes(
    max_price: int | None = None,
    max_spice: int | None = None,
    restaurant_id: str | None = None,
    exclude_dish_id: str | None = None,
    limit: int = 10,
) -> dict:
    """
    Recommend safe dishes based on the authenticated
    user's dietary preferences and allergens.

    The Commerce API enforces all restrictions.
    """

    params = {
        "max_price": max_price,
        "max_spice": max_spice,
        "restaurant_id": restaurant_id,
        "exclude_dish_id": exclude_dish_id,
        "limit": limit,
    }

    params = {
        key: value
        for key, value in params.items()
        if value is not None
    }

    return await commerce_request(
        "GET",
        "/api/recommendations/safe",
        params=params,
    )