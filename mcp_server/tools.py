import httpx

from mcp_server.auth import get_user_token


COMMERCE_API_URL = "http://127.0.0.1:8000"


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
) -> dict:
    """Search restaurants using city, cuisine, rating and availability."""

    params = {
        "city": city,
        "cuisine": cuisine,
        "min_rating": min_rating,
        "open_only": open_only,
    }

    params = {
        key: value
        for key, value in params.items()
        if value is not None
    }

    return await commerce_request(
        "GET",
        "/restaurants",
        params=params,
    )


async def get_menu(
    restaurant_id: str,
) -> dict:
    """Retrieve the menu for a restaurant."""

    return await commerce_request(
        "GET",
        f"/restaurants/{restaurant_id}/menu",
    )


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
) -> dict:
    """Place an order using a valid confirmation ID and explicit approval."""

    if not confirm:
        return {
            "success": False,
            "error": "Explicit confirmation is required",
        }

    return await commerce_request(
        "POST",
        "/api/orders/place",
        json_data={
            "confirmation_id": confirmation_id,
            "confirm": confirm,
            "extra_confirm": extra_confirm,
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