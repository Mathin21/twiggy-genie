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


def test_gluten_allergy_rejects_wheat_dish():
    dish = {
        "name": "Wheat Roti",
        "allergens": [],
    }

    assert check_allergens(dish, ["gluten"]) is False


def test_tree_nut_allergy_rejects_cashew_dish():
    dish = {
        "name": "Cashew Curry",
        "allergens": [],
    }

    assert check_allergens(dish, ["tree_nut"]) is False


def test_tree_nut_normalization():
    dish = {
        "name": "Mixed Nuts",
        "allergens": ["tree_nut"],
    }

    assert check_allergens(dish, ["Tree Nuts"]) is False


def test_dairy_typo_normalization():
    dish = {
        "name": "Paneer Curry",
        "allergens": [],
    }

    assert check_allergens(dish, ["diary"]) is False


def test_unknown_allergen_rejected():
    dish = {
        "name": "Idli",
        "allergens": [],
    }

    assert check_allergens(dish, ["unknown_allergen"]) is False