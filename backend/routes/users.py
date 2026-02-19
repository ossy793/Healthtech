"""
Users Routes — HealthBridge
POST /users/register  → create user profile
GET  /users/{phone}   → retrieve user profile
"""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from pydantic import BaseModel
from typing import Optional

from database import get_db
from models import User

router = APIRouter()


class UserCreate(BaseModel):
    phone_number: str
    name: Optional[str] = None
    age: Optional[int] = None
    gender: Optional[str] = None
    state: Optional[str] = None
    lga: Optional[str] = None
    language_preference: str = "english"
    is_pregnant: bool = False
    consent_given: bool = False


@router.post("/register")
async def register_user(data: UserCreate, db: AsyncSession = Depends(get_db)):
    """Register or update a user profile. Phone number is the unique ID."""
    if not data.consent_given:
        raise HTTPException(
            status_code=400,
            detail="You must consent to data collection to use this service."
        )

    # Check if user already exists
    result = await db.execute(select(User).where(User.phone_number == data.phone_number))
    existing = result.scalar_one_or_none()

    if existing:
        return {"message": "User already registered", "user_id": existing.id, "existing": True}

    user = User(**data.dict())
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return {"message": "User registered successfully", "user_id": user.id, "existing": False}


@router.get("/{phone_number}")
async def get_user(phone_number: str, db: AsyncSession = Depends(get_db)):
    """Get user profile by phone number."""
    result = await db.execute(select(User).where(User.phone_number == phone_number))
    user = result.scalar_one_or_none()

    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    return {
        "id": user.id,
        "name": user.name,
        "age": user.age,
        "gender": user.gender,
        "state": user.state,
        "lga": user.lga,
        "language_preference": user.language_preference,
        "is_pregnant": user.is_pregnant,
    }
