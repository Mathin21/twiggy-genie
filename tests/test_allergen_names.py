from backend.guardrails import check_allergens


def test_prawn_shellfish_allergy():
    dish = {
        "name": "Prawn Curry",
        "allergens": [],
    }

    assert check_allergens(
        dish,
        ["shellfish"],
    ) is False


def test_egg_fried_rice_allergy():
    dish = {
        "name": "Egg Fried Rice",
        "allergens": [],
    }

    assert check_allergens(
        dish,
        ["egg"],
    ) is False


def test_peanut_chikki_allergy():
    dish = {
        "name": "Peanut Chikki",
        "allergens": [],
    }

    assert check_allergens(
        dish,
        ["peanut"],
    ) is False


def test_paneer_dairy_allergy():
    dish = {
        "name": "Paneer Butter Masala",
        "allergens": [],
    }

    assert check_allergens(
        dish,
        ["dairy"],
    ) is False


def test_safe_dish():
    dish = {
        "name": "Idli Sambar",
        "allergens": [],
    }

    assert check_allergens(
        dish,
        ["peanut"],
    ) is True