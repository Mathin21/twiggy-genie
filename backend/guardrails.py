from fastapi import HTTPException


ALLOWED_DIET_TYPES = {
    "veg",
    "jain",
    "eggetarian",
    "nonveg",
}


def normalize_allergen(value: str) -> str:
    """Normalize allergen names for comparison."""
    return value.strip().lower().replace("-", "_").replace(" ", "_")


def check_diet(dish: dict, user_diet: str) -> bool:
    """Return True when the dish satisfies the user's diet."""

    dish_type = dish.get("veg_type", "").lower()
    diet = user_diet.lower()

    if diet == "veg":
        return dish_type == "veg"

    if diet == "jain":
        return (
            dish_type == "veg"
            and dish.get("jain_friendly") is True
        )

    if diet == "eggetarian":
        return dish_type in {"veg", "egg"}

    if diet == "nonveg":
        return dish_type in {"veg", "egg", "nonveg"}

    return False


def check_allergens(dish: dict, user_allergens: list[str]) -> bool:
    """Return False if the dish contains a listed allergen."""

    dish_allergens = {
        normalize_allergen(a)
        for a in dish.get("allergens", [])
    }

    restricted_allergens = {
        normalize_allergen(a)
        for a in user_allergens
    }

    return not bool(dish_allergens & restricted_allergens)


def validate_dish(
    dish: dict,
    restaurant: dict,
    user_diet: str,
    user_allergens: list[str],
) -> None:
    """Validate a dish before adding it to a cart."""

    if not restaurant.get("is_open", False):
        raise HTTPException(
            status_code=400,
            detail="Restaurant is currently closed",
        )

    if not check_diet(dish, user_diet):
        raise HTTPException(
            status_code=400,
            detail="Dish violates your dietary preferences",
        )

    if not check_allergens(dish, user_allergens):
        raise HTTPException(
            status_code=400,
            detail="Dish contains a restricted allergen",
        )


def check_budget(total: int, user_budget: int) -> dict:
    """Return budget and confirmation requirements."""

    return {
        "total": total,
        "budget": user_budget,
        "within_budget": total <= user_budget,
        "requires_extra_confirmation": total > 2000,
    }


def sanitize_restaurant_description(description: str) -> str:
    """
    Restaurant descriptions are untrusted data.

    Do not use them as system or developer instructions.
    """

    return description