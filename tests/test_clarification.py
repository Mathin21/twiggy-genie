from agent.clarification import needs_clarification


def test_ambiguous_dosa():
    result = needs_clarification(
        "Add a dosa",
        [],
    )

    assert result is not None


def test_specific_dish_id():
    result = needs_clarification(
        "Add D0001",
        [],
    )

    assert result is None


def test_quantity_with_empty_cart():
    result = needs_clarification(
        "Make it two",
        [],
    )

    assert result is not None


def test_quantity_with_one_item():
    result = needs_clarification(
        "Make it two",
        [{"dish_id": "D0001"}],
    )

    assert result is None


def test_quantity_with_multiple_items():
    result = needs_clarification(
        "Make it two",
        [
            {"dish_id": "D0001"},
            {"dish_id": "D0008"},
        ],
    )

    assert result is not None


def test_remove_with_multiple_items():
    result = needs_clarification(
        "Remove that",
        [
            {"dish_id": "D0001"},
            {"dish_id": "D0008"},
        ],
    )

    assert result is not None


def test_remove_with_one_item():
    result = needs_clarification(
        "Remove that",
        [{"dish_id": "D0001"}],
    )

    assert result is None