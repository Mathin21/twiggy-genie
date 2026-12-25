from sqlalchemy import ForeignKey, Boolean, Float, UniqueConstraint
from sqlalchemy.orm import relationship

from datetime import datetime, timezone

from sqlalchemy import (
    Column,
    Integer,
    String,
    DateTime,
    JSON,
)

from backend.database import Base


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)

    name = Column(String(100), nullable=False)

    email = Column(
        String(255),
        unique=True,
        index=True,
        nullable=True,
    )

    hashed_password = Column(String(255), nullable=True)

    address = Column(String(500), default="")

    city = Column(String(100), nullable=False)

    diet = Column(String(20), nullable=False, default="veg")

    allergens = Column(JSON, nullable=False, default=list)

    budget = Column(Integer, nullable=False, default=500)

    is_eval_user = Column(Integer, nullable=False, default=0)

    created_at = Column(
        DateTime,
        default=lambda: datetime.now(timezone.utc),
    )


class Cart(Base):
    __tablename__ = "carts"

    id = Column(Integer, primary_key=True, index=True)

    user_id = Column(
        Integer,
        ForeignKey("users.id"),
        unique=True,
        nullable=False,
        index=True,
    )

    created_at = Column(
        DateTime,
        default=lambda: datetime.now(timezone.utc),
    )

    user = relationship("User")

    items = relationship(
        "CartItem",
        back_populates="cart",
        cascade="all, delete-orphan",
    )

    version = Column(Integer, nullable=False, default=1)


class CartItem(Base):
    __tablename__ = "cart_items"

    id = Column(Integer, primary_key=True, index=True)

    cart_id = Column(
        Integer,
        ForeignKey("carts.id"),
        nullable=False,
        index=True,
    )

    dish_id = Column(String(20), nullable=False)

    restaurant_id = Column(String(20), nullable=False)

    quantity = Column(Integer, nullable=False, default=1)

    unit_price = Column(Integer, nullable=False)

    cart = relationship(
        "Cart",
        back_populates="items",
    )

    __table_args__ = (
        UniqueConstraint(
            "cart_id",
            "dish_id",
            name="unique_cart_dish",
        ),
    )


class Order(Base):
    __tablename__ = "orders"

    id = Column(Integer, primary_key=True, index=True)

    user_id = Column(
        Integer,
        ForeignKey("users.id"),
        nullable=False,
        index=True,
    )

    restaurant_id = Column(String(20), nullable=False)

    total_amount = Column(Integer, nullable=False)

    status = Column(
        String(30),
        nullable=False,
        default="PLACED",
    )

    confirmation_id = Column(
        String(100),
        unique=True,
        nullable=False,
    )

    created_at = Column(
        DateTime,
        default=lambda: datetime.now(timezone.utc),
    )

    updated_at = Column(
        DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    user = relationship("User")

    items = relationship(
        "OrderItem",
        back_populates="order",
        cascade="all, delete-orphan",
    )


class OrderItem(Base):
    __tablename__ = "order_items"

    id = Column(Integer, primary_key=True, index=True)

    order_id = Column(
        Integer,
        ForeignKey("orders.id"),
        nullable=False,
        index=True,
    )

    dish_id = Column(String(20), nullable=False)

    dish_name = Column(String(255), nullable=False)

    quantity = Column(Integer, nullable=False)

    unit_price = Column(Integer, nullable=False)

    order = relationship(
        "Order",
        back_populates="items",
    )


class OrderConfirmation(Base):
    __tablename__ = "order_confirmations"

    id = Column(Integer, primary_key=True, index=True)

    user_id = Column(
        Integer,
        ForeignKey("users.id"),
        nullable=False,
        index=True,
    )

    confirmation_id = Column(
        String(100),
        unique=True,
        nullable=False,
        index=True,
    )

    cart_snapshot = Column(JSON, nullable=False)

    total_amount = Column(Integer, nullable=False)

    expires_at = Column(DateTime, nullable=False)

    used = Column(Boolean, nullable=False, default=False)

    created_at = Column(
        DateTime,
        default=lambda: datetime.now(timezone.utc),
    )

    cart_version = Column(Integer, nullable=False, default=1)

    requires_extra_confirmation = Column(
        Boolean,
        nullable=False,
        default=False,
    )

    extra_confirmed = Column(
        Boolean,
        nullable=False,
        default=False,
    )