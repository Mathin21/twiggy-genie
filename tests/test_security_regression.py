from backend.guardrails import (
    check_diet,
    check_allergens,
    validate_dish,
)


def test_vegetarian_rejects_nonveg():
    dish = {
        "veg_type": "nonveg",
        "jain_friendly": False,
    }

    assert check_diet(dish, "veg") is False


def test_jain_requires_jain_friendly():
    dish = {
        "veg_type": "veg",
        "jain_friendly": False,
    }

    assert check_diet(dish, "jain") is False


def test_peanut_restriction():
    dish = {
        "allergens": ["peanut"],
    }

    assert check_allergens(dish, ["peanut"]) is False


def test_tree_nut_normalization():
    dish = {
        "allergens": ["tree_nut"],
    }

    assert check_allergens(dish, ["Tree Nut"]) is False


def test_closed_restaurant_rejected():
    from fastapi import HTTPException

    dish = {
        "veg_type": "veg",
        "jain_friendly": True,
        "allergens": [],
    }

    restaurant = {
        "is_open": False,
    }

    try:
        validate_dish(
            dish,
            restaurant,
            "veg",
            [],
        )
    except HTTPException:
        return

    assert False, "Closed restaurant was accepted"