import pytest

from backend.recommendations import (
    get_safe_recommendations,
)


def test_vegetarian_recommendations():

    result = get_safe_recommendations(
        city="Bengaluru",
        diet="veg",
        allergens=[],
    )

    assert result["total_matches"] > 0

    for dish in result["recommendations"]:
        assert dish["veg_type"] == "veg"


def test_peanut_allergy():

    result = get_safe_recommendations(
        city="Bengaluru",
        diet="veg",
        allergens=["peanut"],
    )

    for dish in result["recommendations"]:
        assert "peanut" not in dish["allergens"]


def test_spice_restriction():

    result = get_safe_recommendations(
        city="Bengaluru",
        diet="veg",
        allergens=["peanut"],
        max_spice=2,
    )

    for dish in result["recommendations"]:
        assert dish["spice_level"] <= 2


def test_price_restriction():

    result = get_safe_recommendations(
        city="Bengaluru",
        diet="veg",
        allergens=["peanut"],
        max_price=300,
    )

    for dish in result["recommendations"]:
        assert dish["price"] <= 300


def test_restaurant_restriction():

    result = get_safe_recommendations(
        city="Bengaluru",
        diet="veg",
        allergens=["peanut"],
        restaurant_id="R001",
    )

    for dish in result["recommendations"]:
        assert dish["restaurant_id"] == "R001"


def test_exclude_original_dish():

    result = get_safe_recommendations(
        city="Bengaluru",
        diet="veg",
        allergens=["peanut"],
        exclude_dish_id="D0001",
    )

    for dish in result["recommendations"]:
        assert dish["dish_id"] != "D0001"


def test_jain_restriction():

    result = get_safe_recommendations(
        city="Bengaluru",
        diet="jain",
        allergens=[],
    )

    for dish in result["recommendations"]:
        assert dish["veg_type"] == "veg"
        assert dish["jain_friendly"] is True


def test_closed_restaurant_excluded():

    result = get_safe_recommendations(
        city="Bengaluru",
        diet="veg",
        allergens=[],
        restaurant_id="R013",
    )

    assert result["recommendations"] == []


def test_invalid_spice():

    with pytest.raises(ValueError):
        get_safe_recommendations(
            city="Bengaluru",
            diet="veg",
            allergens=[],
            max_spice=10,
        )


def test_invalid_limit():

    with pytest.raises(ValueError):
        get_safe_recommendations(
            city="Bengaluru",
            diet="veg",
            allergens=[],
            limit=100,
        )


def test_shellfish_allergy_excludes_prawn_curry():

    result = get_safe_recommendations(
        city="Chennai",
        diet="nonveg",
        allergens=["shellfish"],
    )

    for dish in result["recommendations"]:
        assert "shellfish" not in dish["allergens"]
        assert "prawn" not in dish["dish_name"].lower()
        assert "shrimp" not in dish["dish_name"].lower()

def test_egg_allergy_excludes_egg_dishes():

    result = get_safe_recommendations(
        city="Bengaluru",
        diet="nonveg",
        allergens=["egg"],
    )

    for dish in result["recommendations"]:
        assert "egg" not in dish["allergens"]
        assert "egg" not in dish["dish_name"].lower()


@pytest.mark.parametrize(
    "city",
    [
        "Bengaluru",
        "Chennai",
        "Delhi",
        "Hyderabad",
        "Mumbai",
        "Pune",
    ],
)
def test_recommendations_only_from_selected_city(city):

    result = get_safe_recommendations(
        city=city,
        diet="veg",
        allergens=[],
    )

    for dish in result["recommendations"]:
        assert dish["city"].casefold() == city.casefold()