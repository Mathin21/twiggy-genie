import re
from fastapi import HTTPException


ALLOWED_DIET_TYPES = {
    "veg",
    "jain",
    "eggetarian",
    "nonveg",
}


ALLERGEN_NAME_PATTERNS = {
    "shellfish": [
        r"\bprawn(s)?\b",
        r"\bshrimp(s)?\b",
        r"\bcrab(s)?\b",
        r"\blobster(s)?\b",
    ],
    "egg": [
        r"\begg(s)?\b",
        r"\bomelette\b",
        r"\bomelet\b",
    ],
    "peanut": [
        r"\bpeanut(s)?\b",
        r"\bgroundnut(s)?\b",
    ],
    "dairy": [
        r"\bpaneer\b",
        r"\bcheese\b",
        r"\bmilk\b",
        r"\bbutter\b",
        r"\bcream\b",
    ],
    "soy": [
        r"\bsoy\b",
        r"\bsoya\b",
        r"\btofu\b",
    ],
    "gluten": [
        r"\bwheat\b",
        r"\bmaida\b",
        r"\batta\b",
        r"\bbarley\b",
        r"\brye\b",
        r"\bsemolina\b",
        r"\bsooji\b",
        r"\bsuji\b",
        r"\brava\b",
    ],

    "tree_nut": [
        r"\balmond(s)?\b",
        r"\bcashew(s)?\b",
        r"\bwalnut(s)?\b",
        r"\bpistachio(s)?\b",
        r"\bpecan(s)?\b",
        r"\bhazelnut(s)?\b",
        r"\bmacadamia(s)?\b",
    ],
}

known_allergens = {
    "shellfish",
    "egg",
    "peanut",
    "dairy",
    "soy",
    "gluten",
    "tree_nut",
}


def check_dish_name_allergens(
    dish: dict,
    user_allergens: list[str],
) -> bool:
    """
    Reject dishes whose names explicitly indicate
    an ingredient conflicting with the user's allergy.
    """

    name = dish.get("name", "").lower()

    for allergen in user_allergens:

        normalized = normalize_allergen(allergen)

        patterns = ALLERGEN_NAME_PATTERNS.get(
            normalized,
            [],
        )

        for pattern in patterns:
            if re.search(pattern, name):
                return False

    return True

def normalize_allergen(value: str) -> str:
    normalized = (
        value.strip().lower().replace("-", "_").replace(" ", "_")
    )

    aliases = {
        "diary": "dairy",
        "tree_nuts": "tree_nut",
    }

    return aliases.get(normalized, normalized)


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


def check_allergens(
    dish: dict,
    user_allergens: list[str],
) -> bool:
    """Validate declared allergens and dish-name indicators."""

    raw_dish_allergens = dish.get("allergens", [])

    if not isinstance(raw_dish_allergens, list):
        return False

    if not isinstance(user_allergens, list):
        return False

    dish_allergens = {
        normalize_allergen(allergen)
        for allergen in raw_dish_allergens
        if isinstance(allergen, str)
    }

    restricted_allergens = {
        normalize_allergen(allergen)
        for allergen in user_allergens
        if isinstance(allergen, str)
    }

    if len(dish_allergens) != len(raw_dish_allergens):
        return False

    if len(restricted_allergens) != len(user_allergens):
        return False

    if not restricted_allergens.issubset(known_allergens):
        return False

    if dish_allergens & restricted_allergens:
        return False

    if not check_dish_name_allergens(dish, user_allergens):
        return False

    return True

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