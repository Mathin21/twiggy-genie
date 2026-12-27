import json
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from backend.recommendation_routes import router as recommendation_router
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

from backend.delivery import (
    calculate_delivery_eta,
    get_customer_coordinates,
)

from backend.orders import router as orders_router

app = FastAPI(
    title="Twiggy Genie Commerce API",
    description="AI-powered food ordering backend",
    version="1.0.0",
)
app.include_router(cart_router)
app.include_router(orders_router)
app.include_router(recommendation_router)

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
    veg_only: bool = False,
    max_price: int | None = Query(None, ge=0),
    max_eta_minutes: int | None = Query(None, ge=1),
    customer_lat: float | None = Query(None, ge=-90, le=90),
    customer_lng: float | None = Query(None, ge=-180, le=180),
):
    """
    Search restaurants with optional dish-level filters.

    ETA = dish preparation time + distance-based travel time.
    """

    if (customer_lat is None) != (customer_lng is None):
        raise HTTPException(
            status_code=422,
            detail="Provide both customer_lat and customer_lng",
        )

    results = []

    for restaurant in restaurants:

        if city and restaurant["city"].casefold() != city.casefold():
            continue

        if cuisine and cuisine.casefold() not in restaurant["cuisine"].casefold():
            continue

        if min_rating is not None and restaurant["rating"] < min_rating:
            continue

        if open_only and not restaurant["is_open"]:
            continue

        restaurant_dishes = [
            dish
            for dish in dishes
            if dish["restaurant_id"] == restaurant["id"]
        ]

        if veg_only:
            restaurant_dishes = [
                dish for dish in restaurant_dishes
                if dish["veg_type"] == "veg"
            ]

        if max_price is not None:
            restaurant_dishes = [
                dish for dish in restaurant_dishes
                if dish["price"] <= max_price
            ]

        if not restaurant_dishes:
            continue

        try:
            lat, lng, approximate = get_customer_coordinates(
                restaurant["city"],
                customer_lat,
                customer_lng,
            )
        except ValueError as error:
            raise HTTPException(
                status_code=422,
                detail=str(error),
            )

        eligible_dishes = []

        for dish in restaurant_dishes:

            eta = calculate_delivery_eta(
                restaurant_lat=restaurant["lat"],
                restaurant_lng=restaurant["lng"],
                customer_lat=lat,
                customer_lng=lng,
                prep_minutes=dish["prep_minutes"],
            )

            if (
                max_eta_minutes is not None
                and eta["delivery_eta_minutes"] > max_eta_minutes
            ):
                continue

            eligible_dishes.append({
                "dish_id": dish["id"],
                "dish_name": dish["name"],
                "price": dish["price"],
                "veg_type": dish["veg_type"],
                "prep_minutes": dish["prep_minutes"],
                "delivery_eta_minutes": eta["delivery_eta_minutes"],
            })

        if not eligible_dishes:
            continue

        eligible_dishes.sort(
            key=lambda item: (
                item["delivery_eta_minutes"],
                item["price"],
            )
        )

        restaurant_result = dict(restaurant)

        restaurant_result["matching_dishes"] = eligible_dishes
        restaurant_result["matching_dish_count"] = len(eligible_dishes)
        restaurant_result["min_delivery_eta_minutes"] = min(
            dish["delivery_eta_minutes"]
            for dish in eligible_dishes
        )
        restaurant_result["eta_is_approximate"] = approximate

        results.append(restaurant_result)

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