import json
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query

app = FastAPI(
    title="Twiggy Genie Commerce API",
    description="AI-powered food ordering backend",
    version="1.0.0",
)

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