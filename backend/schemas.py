from typing import Literal

from pydantic import BaseModel, EmailStr, Field


DietType = Literal["veg", "jain", "eggetarian", "nonveg"]


class UserRegister(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    address: str = ""
    city: str
    diet: DietType = "veg"
    allergens: list[str] = Field(default_factory=list)
    budget: int = Field(default=500, ge=1)


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class UserProfile(BaseModel):
    id: int
    name: str
    email: str | None
    address: str
    city: str
    diet: str
    allergens: list[str]
    budget: int

    model_config = {"from_attributes": True}


class UserProfileUpdate(BaseModel):
    address: str | None = None
    city: str | None = None
    diet: DietType | None = None
    allergens: list[str] | None = None
    budget: int | None = Field(default=None, ge=1)


class EvalProfile(BaseModel):
    diet: DietType
    allergens: list[str] = Field(default_factory=list)
    city: str
    budget: int = Field(default=500, ge=1)


class TokenResponse(BaseModel):
    token: str