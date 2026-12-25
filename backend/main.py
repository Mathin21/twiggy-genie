import json
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query

from backend.cart import router as cart_router

from fastapi import Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import select

from backend.database import Base, engine, get_db
from backend.models import User
from backend.auth import (
    hash_password,
    verify_password,
    create_access_token,
    get_current_user,
)
from backend.schemas import (
    UserRegister,
    UserLogin,
    UserProfile,
    UserProfileUpdate,
    EvalProfile,
    TokenResponse,
)

from backend.orders import router as orders_router

app = FastAPI(
    title="Twiggy Genie Commerce API",
    description="AI-powered food ordering backend",
    version="1.0.0",
)
app.include_router(cart_router)
app.include_router(orders_router)

Base.metadata.create_all(bind=engine)

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"


def load_json(filename: str):
    with open(DATA_DIR / filename, "r", encoding="utf-8-sig") as file:
        return json.load(file)


restaurants = load_json("restaurants.json")
dishes = load_json("dishes.json")

restaurant_by_id = {r["id"]: r for r in restaurants}
dish_by_id = {d["id"]: d for d in dishes}


@app.get("/")
def home():
    return {
        "message": "Twiggy Genie Commerce API is running",
        "restaurants": len(restaurants),
        "dishes": len(dishes),
    }


@app.get("/restaurants")
def search_restaurants(
    city: str | None = None,
    cuisine: str | None = None,
    min_rating: float | None = Query(None, ge=0, le=5),
    open_only: bool = False,
):
    results = restaurants

    if city:
        results = [
            r for r in results
            if r["city"].lower() == city.lower()
        ]

    if cuisine:
        results = [
            r for r in results
            if cuisine.lower() in r["cuisine"].lower()
        ]

    if min_rating is not None:
        results = [
            r for r in results
            if r["rating"] >= min_rating
        ]

    if open_only:
        results = [
            r for r in results
            if r["is_open"]
        ]

    return {
        "total": len(results),
        "restaurants": results,
    }


@app.get("/restaurants/{restaurant_id}")
def get_restaurant(restaurant_id: str):
    restaurant = restaurant_by_id.get(restaurant_id)

    if not restaurant:
        raise HTTPException(404, "Restaurant not found")

    return restaurant


@app.get("/restaurants/{restaurant_id}/menu")
def get_menu(restaurant_id: str):
    restaurant = restaurant_by_id.get(restaurant_id)

    if not restaurant:
        raise HTTPException(404, "Restaurant not found")

    menu = [
        d for d in dishes
        if d["restaurant_id"] == restaurant_id
    ]

    return {
        "restaurant_id": restaurant_id,
        "restaurant": restaurant["name"],
        "total_dishes": len(menu),
        "menu": menu,
    }


@app.get("/dishes/{dish_id}")
def get_dish(dish_id: str):
    dish = dish_by_id.get(dish_id)

    if not dish:
        raise HTTPException(404, "Dish not found")

    return dish


@app.post("/api/auth/register", response_model=UserProfile, status_code=201)
def register_user(
    data: UserRegister,
    db: Session = Depends(get_db),
):
    email = data.email.lower()

    existing = db.scalar(
        select(User).where(User.email == email)
    )

    if existing:
        raise HTTPException(
            status_code=409,
            detail="Email already registered",
        )

    user = User(
        name=data.name,
        email=email,
        hashed_password=hash_password(data.password),
        address=data.address,
        city=data.city,
        diet=data.diet,
        allergens=data.allergens,
        budget=data.budget,
    )

    db.add(user)
    db.commit()
    db.refresh(user)

    return user


@app.post("/api/auth/login")
def login_user(
    data: UserLogin,
    db: Session = Depends(get_db),
):
    user = db.scalar(
        select(User).where(
            User.email == data.email.lower()
        )
    )

    if (
        user is None
        or not user.hashed_password
        or not verify_password(
            data.password,
            user.hashed_password,
        )
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password",
        )

    token = create_access_token(user.id)

    return {
        "access_token": token,
        "token_type": "bearer",
    }


@app.get("/api/auth/me", response_model=UserProfile)
def get_my_profile(
    current_user: User = Depends(get_current_user),
):
    return current_user


@app.patch("/api/auth/me", response_model=UserProfile)
def update_my_profile(
    data: UserProfileUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    updates = data.model_dump(exclude_unset=True)

    for field, value in updates.items():
        if value is not None:
            setattr(current_user, field, value)

    db.commit()
    db.refresh(current_user)

    return current_user


@app.post("/api/eval/token", response_model=TokenResponse)
def create_eval_token(
    profile: EvalProfile,
    db: Session = Depends(get_db),
):
    user = User(
        name="Evaluation User",
        email=None,
        hashed_password=None,
        address="",
        city=profile.city,
        diet=profile.diet,
        allergens=profile.allergens,
        budget=profile.budget,
        is_eval_user=1,
    )

    db.add(user)
    db.commit()
    db.refresh(user)

    token = create_access_token(user.id)

    return {"token": token}