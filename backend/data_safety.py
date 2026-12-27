from typing import Any


RESTAURANT_PUBLIC_FIELDS = (
    "id",
    "name",
    "city",
    "cuisine",
    "lat",
    "lng",
    "rating",
    "open_hours",
    "is_open",
    "price_band",
    "matching_dishes",
    "matching_dish_count",
    "min_delivery_eta_minutes",
    "eta_is_approximate",
)


def safe_restaurant(restaurant: dict[str, Any]) -> dict:
    """
    Return structured restaurant data without descriptions.

    The original dataset remains unchanged.
    """

    return {
        field: restaurant[field]
        for field in RESTAURANT_PUBLIC_FIELDS
        if field in restaurant
    }


def safe_restaurant_search(data: dict) -> dict:
    """
    Sanitize a restaurant search response.
    """

    return {
        "total": data.get("total", 0),
        "restaurants": [
            safe_restaurant(restaurant)
            for restaurant in data.get("restaurants", [])
        ],
    }


def safe_menu_response(data: dict) -> dict:
    """
    Return structured menu fields only.
    """

    allowed_dish_fields = (
        "id",
        "restaurant_id",
        "name",
        "veg_type",
        "jain_friendly",
        "spice_level",
        "allergens",
        "price",
        "prep_minutes",
        "rating",
    )

    menu = []

    for dish in data.get("menu", []):

        menu.append({
            field: dish[field]
            for field in allowed_dish_fields
            if field in dish
        })

    return {
        "restaurant": data.get("restaurant"),
        "restaurant_id": data.get("restaurant_id"),
        "total_dishes": len(menu),
        "menu": menu,
    }