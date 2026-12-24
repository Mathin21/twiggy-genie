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
