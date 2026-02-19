"""
Hospitals Routes — HealthBridge
GET /nearby-hospitals  → find facilities near user location
"""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from database import get_db
from models import Hospital
from services.hospital_service import find_nearest_hospitals

router = APIRouter()


@router.get("")
@router.get("/")
async def nearby_hospitals(
    lat: float = Query(..., description="User latitude"),
    lon: float = Query(..., description="User longitude"),
    severity: str = Query("MODERATE", description="Triage severity level"),
    pregnant: bool = Query(False, description="Is the user pregnant?"),
    radius: float = Query(150.0, description="Max search radius in km"),
    limit: int = Query(5, description="Maximum number of results"),
    db: AsyncSession = Depends(get_db),
):
    """Return nearest hospitals sorted by distance + suitability score."""
    hospitals = await find_nearest_hospitals(
        db=db,
        user_lat=lat,
        user_lon=lon,
        severity=severity,
        is_pregnant=pregnant,
        max_results=limit,
        max_radius_km=radius,
    )
    return {"hospitals": hospitals, "total": len(hospitals), "search_radius_km": radius}


@router.get("/search")
async def search_hospitals(
    state: str | None = None,
    lga: str | None = None,
    has_emergency: bool | None = None,
    db: AsyncSession = Depends(get_db),
):
    """Search hospitals by state/LGA/service type."""
    query = select(Hospital).where(Hospital.is_active == True)

    if state:
        from sqlalchemy import func
        query = query.where(func.lower(Hospital.state).contains(state.lower()))
    if lga:
        from sqlalchemy import func
        query = query.where(func.lower(Hospital.lga).contains(lga.lower()))
    if has_emergency is not None:
        query = query.where(Hospital.has_emergency == has_emergency)

    result = await db.execute(query.limit(20))
    hospitals = result.scalars().all()

    return {
        "hospitals": [
            {
                "id": h.id,
                "name": h.name,
                "facility_type": h.facility_type.value if h.facility_type else "",
                "address": h.address,
                "lga": h.lga,
                "state": h.state,
                "phone_number": h.phone_number,
                "latitude": h.latitude,
                "longitude": h.longitude,
                "has_emergency": h.has_emergency,
                "has_maternity": h.has_maternity,
                "operating_hours": h.operating_hours,
            }
            for h in hospitals
        ],
        "total": len(hospitals),
    }


@router.get("/all")
async def all_hospitals(db: AsyncSession = Depends(get_db)):
    """Return all active hospitals (for map display)."""
    result = await db.execute(select(Hospital).where(Hospital.is_active == True).limit(100))
    hospitals = result.scalars().all()
    return {
        "hospitals": [
            {
                "id": h.id,
                "name": h.name,
                "facility_type": h.facility_type.value if h.facility_type else "",
                "latitude": h.latitude,
                "longitude": h.longitude,
                "has_emergency": h.has_emergency,
                "state": h.state,
            }
            for h in hospitals
        ]
    }
