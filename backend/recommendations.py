import json
from pathlib import Path

from backend.guardrails import check_diet, check_allergens


# ============================================================
# DATASET CONFIGURATION
# ============================================================

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"


def load_json(filename: str):
    file_path = DATA_DIR / filename

    with open(file_path, "r", encoding="utf-8-sig") as file:
        return json.load(file)


RESTAURANTS = {
    restaurant["id"]: restaurant
    for restaurant in load_json("restaurants.json")
}

DISHES = load_json("dishes.json")


# ============================================================
# SAFE DISH RECOMMENDATIONS
# ============================================================

def get_safe_recommendations(
    city: str,
    diet: str,
    allergens: list[str],
    max_price: int | None = None,
    max_spice: int | None = None,
    restaurant_id: str | None = None,
    exclude_dish_id: str | None = None,
    limit: int = 10,
) -> dict:

    """
    Recommend dishes while enforcing:

    - User dietary restrictions
    - User allergen restrictions
    - Restaurant availability
    - User city
    - Maximum price
    - Maximum spice level
    """

    if max_price is not None and max_price < 0:
        raise ValueError(
            "Maximum price cannot be negative"
        )

    if max_spice is not None:
        if not 0 <= max_spice <= 5:
            raise ValueError(
                "Spice level must be between 0 and 5"
            )

    if not 1 <= limit <= 50:
        raise ValueError(
            "Limit must be between 1 and 50"
        )

    recommendations = []

    for dish in DISHES:

        restaurant = RESTAURANTS.get(
            dish["restaurant_id"]
        )

        if restaurant is None:
            continue

        # Restaurant availability
        if not restaurant.get("is_open", False):
            continue

        # City restriction
        if (
            restaurant["city"].casefold()
            != city.casefold()
        ):
            continue

        # Restaurant restriction
        if restaurant_id is not None:
            if restaurant["id"] != restaurant_id:
                continue

        # Exclude existing dish
        if dish["id"] == exclude_dish_id:
            continue

        # Dietary restriction
        if not check_diet(dish, diet):
            continue

        # Allergen restriction
        if not check_allergens(dish, allergens):
            continue

        # Price restriction
        if max_price is not None:
            if dish["price"] > max_price:
                continue

        # Spice restriction
        if max_spice is not None:
            if dish["spice_level"] > max_spice:
                continue

        recommendations.append({
            "dish_id": dish["id"],
            "dish_name": dish["name"],
            "restaurant_id": restaurant["id"],
            "restaurant_name": restaurant["name"],
            "city": restaurant["city"],
            "veg_type": dish["veg_type"],
            "jain_friendly": dish["jain_friendly"],
            "spice_level": dish["spice_level"],
            "allergens": dish["allergens"],
            "price": dish["price"],
            "rating": dish["rating"],
            "prep_minutes": dish["prep_minutes"],
        })

    # Prefer highly rated dishes
    recommendations.sort(
        key=lambda item: (
            -item["rating"],
            item["price"],
            item["dish_id"],
        )
    )

    return {
        "total_matches": len(recommendations),
        "recommendations": recommendations[:limit],
    }
