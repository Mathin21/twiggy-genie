import json
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.auth import get_current_user
from backend.database import get_db
from backend.guardrails import validate_dish, check_budget
from backend.models import Cart, CartItem, User

router = APIRouter(prefix="/api/cart", tags=["Shopping Cart"])

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"


def load_json(filename: str):
    with open(DATA_DIR / filename, "r", encoding="utf-8-sig") as file:
        return json.load(file)


restaurants = {
    r["id"]: r
    for r in load_json("restaurants.json")
}

dishes = {
    d["id"]: d
    for d in load_json("dishes.json")
}


class AddCartItem(BaseModel):
    dish_id: str
    quantity: int = Field(default=1, ge=1, le=20)


class UpdateCartItem(BaseModel):
    quantity: int = Field(ge=1, le=20)


def get_or_create_cart(db: Session, user_id: int):
    cart = db.scalar(
        select(Cart).where(Cart.user_id == user_id)
    )

    if cart is None:
        cart = Cart(user_id=user_id)
        db.add(cart)
        db.flush()

    return cart


def validate_cart_dish(dish_id: str, user: User):
    dish = dishes.get(dish_id)

    if dish is None:
        raise HTTPException(
            status_code=404,
            detail="Dish not found",
        )

    restaurant = restaurants.get(dish["restaurant_id"])

    if restaurant is None:
        raise HTTPException(
            status_code=404,
            detail="Restaurant not found",
        )

    if restaurant["city"].lower() != user.city.lower():
        raise HTTPException(
            status_code=400,
            detail="Restaurant is outside your selected city",
        )

    validate_dish(
        dish=dish,
        restaurant=restaurant,
        user_diet=user.diet,
        user_allergens=user.allergens,
    )

    return dish, restaurant


def serialize_cart(cart: Cart, user: User):
    items = []
    total = 0

    for item in cart.items:
        dish = dishes.get(item.dish_id)

        if dish is None:
            continue

        subtotal = item.unit_price * item.quantity
        total += subtotal

        items.append({
            "dish_id": item.dish_id,
            "dish_name": dish["name"],
            "restaurant_id": item.restaurant_id,
            "quantity": item.quantity,
            "unit_price": item.unit_price,
            "subtotal": subtotal,
        })

    budget = check_budget(total, user.budget)

    return {
        "cart_id": cart.id,
        "user_id": user.id,
        "items": items,
        "total_items": sum(i["quantity"] for i in items),
        "total_amount": total,
        "budget": budget,
    }


@router.get("")
def view_cart(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    cart = get_or_create_cart(db, current_user.id)
    db.commit()
    db.refresh(cart)

    return serialize_cart(cart, current_user)


@router.post("/items")
def add_to_cart(
    data: AddCartItem,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    dish, restaurant = validate_cart_dish(
        data.dish_id,
        current_user,
    )

    cart = get_or_create_cart(db, current_user.id)

    existing_items = db.scalars(
        select(CartItem).where(CartItem.cart_id == cart.id)
    ).all()

    if existing_items:
        existing_restaurant = existing_items[0].restaurant_id

        if existing_restaurant != restaurant["id"]:
            raise HTTPException(
                status_code=400,
                detail="Cart can contain dishes from only one restaurant",
            )

    item = db.scalar(
        select(CartItem).where(
            CartItem.cart_id == cart.id,
            CartItem.dish_id == data.dish_id,
        )
    )

    if item:
        if item.quantity + data.quantity > 20:
            raise HTTPException(
                status_code=400,
                detail="Maximum quantity is 20 per dish",
            )

        item.quantity += data.quantity
    else:
        item = CartItem(
            cart_id=cart.id,
            dish_id=dish["id"],
            restaurant_id=restaurant["id"],
            quantity=data.quantity,
            unit_price=dish["price"],
        )
        db.add(item)

    cart.version += 1

    db.commit()
    db.refresh(cart)

    return {
        "message": "Dish added to cart",
        "cart": serialize_cart(cart, current_user),
    }


@router.patch("/items/{dish_id}")
def update_cart_item(
    dish_id: str,
    data: UpdateCartItem,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    cart = db.scalar(
        select(Cart).where(Cart.user_id == current_user.id)
    )

    if cart is None:
        raise HTTPException(404, "Cart not found")

    item = db.scalar(
        select(CartItem).where(
            CartItem.cart_id == cart.id,
            CartItem.dish_id == dish_id,
        )
    )

    if item is None:
        raise HTTPException(404, "Dish not found in cart")

    validate_cart_dish(dish_id, current_user)

    item.quantity = data.quantity
    cart.version += 1
    db.commit()
    db.refresh(cart)

    return {
        "message": "Cart quantity updated",
        "cart": serialize_cart(cart, current_user),
    }


@router.delete("/items/{dish_id}")
def remove_cart_item(
    dish_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    cart = db.scalar(
        select(Cart).where(Cart.user_id == current_user.id)
    )

    if cart is None:
        raise HTTPException(404, "Cart not found")

    item = db.scalar(
        select(CartItem).where(
            CartItem.cart_id == cart.id,
            CartItem.dish_id == dish_id,
        )
    )

    if item is None:
        raise HTTPException(404, "Dish not found in cart")

    db.delete(item)
    cart.version += 1
    db.commit()
    db.refresh(cart)

    return {
        "message": "Dish removed from cart",
        "cart": serialize_cart(cart, current_user),
    }