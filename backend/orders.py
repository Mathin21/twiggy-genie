import json
import secrets
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from backend.auth import get_current_user
from backend.database import get_db
from backend.guardrails import validate_dish, check_budget
from backend.models import (
    User,
    Cart,
    CartItem,
    Order,
    OrderItem,
    OrderConfirmation,
)

router = APIRouter(prefix="/api/orders", tags=["Orders"])

DATA_DIR = Path(__file__).resolve().parent.parent / "data"

with open(DATA_DIR / "dishes.json", encoding="utf-8-sig") as file:
    DISHES = {dish["id"]: dish for dish in json.load(file)}

with open(DATA_DIR / "restaurants.json", encoding="utf-8-sig") as file:
    RESTAURANTS = {
        restaurant["id"]: restaurant
        for restaurant in json.load(file)
    }


def utc_now():
    # SQLite stores naive datetime values by default.
    return datetime.now(timezone.utc).replace(tzinfo=None)


class PlaceOrderRequest(BaseModel):
    confirmation_id: str
    confirm: bool = False
    extra_confirm: bool = False
    budget_confirm: bool = False


def get_validated_cart(db: Session, user: User):
    cart = db.scalar(
        select(Cart).where(Cart.user_id == user.id)
    )

    if cart is None:
        raise HTTPException(400, "Cart is empty")

    items = db.scalars(
        select(CartItem).where(CartItem.cart_id == cart.id)
    ).all()

    if not items:
        raise HTTPException(400, "Cart is empty")

    snapshot = []
    total = 0
    restaurant_ids = set()

    for item in items:
        dish = DISHES.get(item.dish_id)

        if dish is None:
            raise HTTPException(400, "Dish no longer exists")

        restaurant = RESTAURANTS.get(dish["restaurant_id"])

        if restaurant is None:
            raise HTTPException(400, "Restaurant no longer exists")

        if restaurant["city"].lower() != user.city.lower():
            raise HTTPException(400, "Restaurant is outside your city")

        validate_dish(
            dish,
            restaurant,
            user.diet,
            user.allergens,
        )

        if item.quantity < 1 or item.quantity > 20:
            raise HTTPException(400, "Invalid item quantity")

        restaurant_ids.add(dish["restaurant_id"])

        subtotal = dish["price"] * item.quantity
        total += subtotal

        snapshot.append({
            "dish_id": dish["id"],
            "dish_name": dish["name"],
            "restaurant_id": dish["restaurant_id"],
            "quantity": item.quantity,
            "unit_price": dish["price"],
            "subtotal": subtotal,
        })

    if len(restaurant_ids) != 1:
        raise HTTPException(
            400,
            "Only one restaurant is allowed per order",
        )

    snapshot.sort(key=lambda item: item["dish_id"])

    return cart, snapshot, total, next(iter(restaurant_ids))


@router.post("/preview")
def preview_order(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    cart, snapshot, total, restaurant_id = get_validated_cart(
        db, current_user
    )

    budget = check_budget(total, current_user.budget)

    confirmation_id = secrets.token_urlsafe(32)
    expires_at = utc_now() + timedelta(minutes=5)

    confirmation = OrderConfirmation(
        user_id=current_user.id,
        confirmation_id=confirmation_id,
        cart_snapshot=snapshot,
        cart_version=cart.version,
        total_amount=total,
        expires_at=expires_at,
        used=False,
        requires_extra_confirmation=total > 2000,
        extra_confirmed=False,
    )

    db.add(confirmation)
    db.commit()

    return {
        "message": "Review your cart before placing the order",
        "confirmation_id": confirmation_id,
        "expires_at": expires_at.isoformat() + "Z",
        "restaurant_id": restaurant_id,
        "items": snapshot,
        "total_amount": total,
        "budget": budget,
        "requires_confirmation": True,
        "requires_extra_confirmation": total > 2000,
    }


@router.post("/place")
def place_order(
    data: PlaceOrderRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not data.confirm:
        raise HTTPException(
            400,
            "Explicit order confirmation is required",
        )

    confirmation = db.scalar(
        select(OrderConfirmation).where(
            OrderConfirmation.confirmation_id == data.confirmation_id,
            OrderConfirmation.user_id == current_user.id,
        )
    )

    if confirmation is None:
        raise HTTPException(400, "Invalid confirmation ID")

    if confirmation.used:
        raise HTTPException(400, "Confirmation ID already used")

    if confirmation.expires_at <= utc_now():
        raise HTTPException(400, "Confirmation ID has expired")

    if confirmation.requires_extra_confirmation and not data.extra_confirm:
        raise HTTPException(
            400,
            "Additional confirmation required for orders above Rs 2000",
        )

    if (
            confirmation.total_amount > current_user.budget
            and not data.budget_confirm
        ):
            raise HTTPException(
                status_code=400,
                detail=(
                    "Order exceeds your default budget. "
                    "Explicit budget approval is required."
                ),
            )

    cart, snapshot, total, restaurant_id = get_validated_cart(
        db, current_user
    )

    if total > current_user.budget and not data.budget_confirm:
        raise HTTPException(
            status_code=400,
            detail="Explicit budget approval is required",
        )

    if cart.version != confirmation.cart_version:
        raise HTTPException(400, "Cart changed. Preview again")

    if snapshot != confirmation.cart_snapshot:
        raise HTTPException(400, "Cart changed. Preview again")

    if total != confirmation.total_amount:
        raise HTTPException(400, "Order total changed. Preview again")

    if total > 2000 and not data.extra_confirm:
        raise HTTPException(
            400,
            "Additional confirmation required",
        )

    # Atomically claim the confirmation ID.
    claim = db.execute(
        update(OrderConfirmation)
        .where(
            OrderConfirmation.id == confirmation.id,
            OrderConfirmation.used.is_(False),
            OrderConfirmation.expires_at > utc_now(),
        )
        .values(used=True)
    )

    if claim.rowcount != 1:
        db.rollback()
        raise HTTPException(
            409,
            "Confirmation already used or expired",
        )

    order = Order(
        user_id=current_user.id,
        restaurant_id=restaurant_id,
        total_amount=total,
        status="PLACED",
        confirmation_id=confirmation.confirmation_id,
    )

    db.add(order)
    db.flush()

    for item in snapshot:
        db.add(
            OrderItem(
                order_id=order.id,
                dish_id=item["dish_id"],
                dish_name=item["dish_name"],
                quantity=item["quantity"],
                unit_price=item["unit_price"],
            )
        )

    cart_items = db.scalars(
        select(CartItem).where(CartItem.cart_id == cart.id)
    ).all()

    for item in cart_items:
        db.delete(item)

    cart.version += 1

    db.commit()
    db.refresh(order)

    return {
        "message": "Order placed successfully",
        "order_id": order.id,
        "status": order.status,
        "total_amount": order.total_amount,
        "restaurant_id": order.restaurant_id,
    }

# ORDER TRACKING AND CANCELLATION
ORDER_STAGES = [
    "PLACED",
    "ACCEPTED",
    "PREPARING",
    "OUT_FOR_DELIVERY",
    "DELIVERED",
]

# Time elapsed since placement, in seconds.
# Short intervals make the simulator easy to demonstrate.
ORDER_STAGE_SECONDS = [0, 20, 40, 80, 120]


def get_order_for_user(
    db: Session,
    order_id: int,
    user_id: int,
) -> Order:
    order = db.scalar(
        select(Order).where(
            Order.id == order_id,
            Order.user_id == user_id,
        )
    )

    if order is None:
        raise HTTPException(
            status_code=404,
            detail="Order not found",
        )

    return order


def calculate_order_status(order: Order) -> str:
    """Determine simulated status based on elapsed time."""

    if order.status in {"CANCELLED", "DELIVERED"}:
        return order.status

    created_at = order.created_at

    if created_at.tzinfo is not None:
        created_at = created_at.replace(tzinfo=None)

    elapsed = max(
        0,
        (utc_now() - created_at).total_seconds(),
    )

    status = "PLACED"

    for stage, seconds in zip(
        ORDER_STAGES,
        ORDER_STAGE_SECONDS,
    ):
        if elapsed >= seconds:
            status = stage

    return status


def refresh_order_status(
    db: Session,
    order: Order,
) -> Order:
    new_status = calculate_order_status(order)

    if order.status != new_status:
        order.status = new_status
        db.commit()
        db.refresh(order)

    return order


def serialize_order(order: Order) -> dict:
    return {
        "order_id": order.id,
        "restaurant_id": order.restaurant_id,
        "status": order.status,
        "total_amount": order.total_amount,
        "created_at": order.created_at.isoformat(),
        "updated_at": order.updated_at.isoformat(),
        "items": [
            {
                "dish_id": item.dish_id,
                "dish_name": item.dish_name,
                "quantity": item.quantity,
                "unit_price": item.unit_price,
                "subtotal": item.unit_price * item.quantity,
            }
            for item in order.items
        ],
    }


@router.get("")
def list_my_orders(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    orders = db.scalars(
        select(Order)
        .where(Order.user_id == current_user.id)
        .order_by(Order.created_at.desc())
    ).all()

    results = []

    for order in orders:
        refresh_order_status(db, order)
        results.append(serialize_order(order))

    return {
        "total": len(results),
        "orders": results,
    }


@router.get("/{order_id}")
def track_order(
    order_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    order = get_order_for_user(
        db,
        order_id,
        current_user.id,
    )

    refresh_order_status(db, order)

    return serialize_order(order)


@router.post("/{order_id}/cancel")
def cancel_order(
    order_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    order = get_order_for_user(
        db,
        order_id,
        current_user.id,
    )

    refresh_order_status(db, order)

    if order.status not in {"PLACED", "ACCEPTED"}:
        raise HTTPException(
            status_code=400,
            detail=(
                "Order cannot be cancelled after preparation "
                "has started"
            ),
        )

    order.status = "CANCELLED"

    db.commit()
    db.refresh(order)

    return {
        "message": "Order cancelled successfully",
        "order": serialize_order(order),
    }