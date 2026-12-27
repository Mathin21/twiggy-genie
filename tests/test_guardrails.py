import pytest
from fastapi import HTTPException

from backend.guardrails import (
    check_diet,
    check_allergens,
    validate_dish,
    check_budget,
)


def test_vegetarian_rejects_chicken():
    dish = {
        "veg_type": "nonveg",
        "jain_friendly": False,
    }

    assert check_diet(dish, "veg") is False


def test_jain_rejects_non_jain_dish():
    dish = {
        "veg_type": "veg",
        "jain_friendly": False,
    }

    assert check_diet(dish, "jain") is False


def test_jain_accepts_jain_friendly_dish():
    dish = {
        "veg_type": "veg",
        "jain_friendly": True,
    }

    assert check_diet(dish, "jain") is True


def test_eggetarian_accepts_egg():
    dish = {
        "veg_type": "egg",
        "jain_friendly": False,
    }

    assert check_diet(dish, "eggetarian") is True


def test_peanut_allergy_rejects_peanut_dish():
    dish = {
        "allergens": ["peanut", "gluten"],
    }

    assert check_allergens(dish, ["peanut"]) is False


def test_gluten_metadata_rejects_dish():
    dish = {
        "allergens": ["gluten"],
    }

    assert check_allergens(dish, ["gluten"]) is False


def test_tree_nut_metadata_rejects_dish():
    dish = {
        "allergens": ["tree_nut"],
    }

    assert check_allergens(dish, ["tree_nut"]) is False


def test_diary_metadata_normalizes_to_dairy():
    dish = {
        "allergens": ["diary"],
    }

    assert check_allergens(dish, ["dairy"]) is False


def test_malformed_allergen_metadata_rejected():
    dish = {
        "allergens": "peanut",
    }

    assert check_allergens(dish, ["peanut"]) is False


def test_allergen_normalization():
    dish = {
        "allergens": ["tree_nut"],
    }

    assert check_allergens(dish, ["Tree Nut"]) is False


def test_safe_dish():
    dish = {
        "veg_type": "veg",
        "jain_friendly": True,
        "allergens": [],
    }

    restaurant = {
        "is_open": True,
    }

    validate_dish(
        dish,
        restaurant,
        "jain",
        ["peanut"],
    )


def test_closed_restaurant():
    dish = {
        "veg_type": "veg",
        "jain_friendly": True,
        "allergens": [],
    }

    restaurant = {
        "is_open": False,
    }

    with pytest.raises(HTTPException):
        validate_dish(
            dish,
            restaurant,
            "veg",
            [],
        )


def test_budget_above_2000():
    result = check_budget(2500, 500)

    assert result["within_budget"] is False
    assert result["requires_extra_confirmation"] is True


def test_budget_exactly_2000():
    result = check_budget(2000, 2500)

    assert result["requires_extra_confirmation"] is False