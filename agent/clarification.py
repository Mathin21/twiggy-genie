import re


DISH_ID_PATTERN = re.compile(
    r"\bD\d{4}\b",
    re.IGNORECASE,
)


def extract_dish_id(text: str) -> str | None:
    match = DISH_ID_PATTERN.search(text)

    if match:
        return match.group(0).upper()

    return None


def is_quantity_followup(text: str) -> bool:
    text = text.strip().lower()

    patterns = [
        r"^make it \w+",
        r"^change it to \w+",
        r"^make that \w+",
        r"^increase it to \w+",
        r"^decrease it to \w+",
    ]

    return any(
        re.search(pattern, text)
        for pattern in patterns
    )


def is_remove_followup(text: str) -> bool:
    text = text.strip().lower()

    patterns = [
        r"^remove that",
        r"^remove it",
        r"^delete that",
        r"^take that out",
    ]

    return any(
        re.search(pattern, text)
        for pattern in patterns
    )


def needs_clarification(
    message: str,
    cart_items: list[dict],
) -> str | None:
    """
    Return a clarification question when a request
    cannot safely identify the intended cart item.
    """

    text = message.strip().lower()

    if extract_dish_id(message):
        return None

    if is_quantity_followup(text):

        if len(cart_items) == 0:
            return (
                "Which dish would you like to change? "
                "Your cart is currently empty."
            )

        if len(cart_items) > 1:
            return (
                "Which dish would you like to update? "
                "Please tell me the dish name."
            )

    if is_remove_followup(text):

        if len(cart_items) == 0:
            return (
                "Your cart is empty. "
                "Which dish would you like to order?"
            )

        if len(cart_items) > 1:
            return (
                "Which dish would you like to remove?"
            )

    ambiguous_add_patterns = [
        r"^add (a|some) dosa$",
        r"^add (a|some) biryani$",
        r"^add (a|some) pizza$",
        r"^add (a|some) burger$",
    ]

    if any(
        re.match(pattern, text)
        for pattern in ambiguous_add_patterns
    ):
        return (
            "Which specific dish would you like? "
            "Please provide its name or dish ID."
        )

    return None