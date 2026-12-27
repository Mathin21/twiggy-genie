from fastapi import APIRouter, Depends, Query

from backend.auth import get_current_user
from backend.models import User
from backend.recommendations import get_safe_recommendations


router = APIRouter(
    prefix="/api/recommendations",
    tags=["Recommendations"],
)


@router.get("/safe")
def recommend_safe_dishes(
    max_price: int | None = Query(
        default=None,
        ge=0,
    ),
    max_spice: int | None = Query(
        default=None,
        ge=0,
        le=5,
    ),
    restaurant_id: str | None = None,
    exclude_dish_id: str | None = None,
    limit: int = Query(
        default=10,
        ge=1,
        le=50,
    ),
    current_user: User = Depends(get_current_user),
):

    return get_safe_recommendations(
        city=current_user.city,
        diet=current_user.diet,
        allergens=current_user.allergens,
        max_price=max_price,
        max_spice=max_spice,
        restaurant_id=restaurant_id,
        exclude_dish_id=exclude_dish_id,
        limit=limit,
    )