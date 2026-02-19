"""
Hospital Recommendation Service — HealthBridge
Haversine distance calculation + severity-aware facility matching
"""

import math
import csv
import os
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, text

from models import Hospital, FacilityType


# ── Haversine Formula ─────────────────────────────────────────────────────────
def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Return distance in km between two GPS coordinates."""
    R = 6371.0  # Earth radius km
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlam = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlam / 2) ** 2
    return R * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


# ── Recommendation Engine ─────────────────────────────────────────────────────
async def find_nearest_hospitals(
    db: AsyncSession,
    user_lat: float,
    user_lon: float,
    severity: str = "MODERATE",
    is_pregnant: bool = False,
    max_results: int = 3,
    max_radius_km: float = 150.0,
) -> list[dict]:
    """
    Find and rank hospitals by distance + suitability.

    Scoring system:
    - Closer hospital = higher base score
    - Emergency services bonus for URGENT cases
    - Maternity bonus for pregnant users
    - Facility type preference per severity level
    """
    result = await db.execute(select(Hospital).where(Hospital.is_active == True))
    all_hospitals = result.scalars().all()

    scored = []
    for h in all_hospitals:
        dist = haversine_km(user_lat, user_lon, h.latitude, h.longitude)
        if dist > max_radius_km:
            continue

        score = 0.0
        score -= dist * 2.5              # Distance penalty (closer = better)

        sev = severity.upper()

        # Emergency services
        if sev == "URGENT" and h.has_emergency:
            score += 60
        elif sev == "URGENT" and not h.has_emergency:
            score -= 30                  # Penalise non-emergency for urgent

        # Maternity bonus
        if is_pregnant and h.has_maternity:
            score += 45

        # Facility type preference
        type_bonus = {
            "URGENT": {
                FacilityType.GENERAL_HOSPITAL: 25,
                FacilityType.SPECIALIST: 30,
                FacilityType.PHC: 5,
                FacilityType.CLINIC: 5,
            },
            "MODERATE": {
                FacilityType.GENERAL_HOSPITAL: 20,
                FacilityType.SPECIALIST: 20,
                FacilityType.PHC: 15,
                FacilityType.CLINIC: 12,
            },
            "MILD": {
                FacilityType.PHC: 20,
                FacilityType.CLINIC: 18,
                FacilityType.GENERAL_HOSPITAL: 12,
                FacilityType.SPECIALIST: 10,
            },
        }.get(sev, {})
        score += type_bonus.get(h.facility_type, 0)

        scored.append({
            "id": h.id,
            "name": h.name,
            "facility_type": h.facility_type.value if h.facility_type else "general_hospital",
            "address": h.address or "",
            "lga": h.lga or "",
            "state": h.state or "",
            "phone_number": h.phone_number or "",
            "latitude": h.latitude,
            "longitude": h.longitude,
            "has_emergency": h.has_emergency,
            "has_maternity": h.has_maternity,
            "operating_hours": h.operating_hours or "24/7",
            "distance_km": round(dist, 1),
            "_score": score,
        })

    scored.sort(key=lambda x: x["_score"], reverse=True)

    results = []
    for i, h in enumerate(scored[:max_results], start=1):
        h.pop("_score")
        h["rank"] = i
        results.append(h)

    return results


# ── CSV Seed ───────────────────────────────────────────────────────────────────
async def seed_hospitals_from_csv(db: AsyncSession | None = None):
    """
    Seed hospital table from data/sample_hospitals.csv.
    Runs on startup; skips if table already has rows.
    """
    from database import AsyncSessionLocal

    csv_path = os.path.join(
        os.path.dirname(__file__), "..", "..", "data", "sample_hospitals.csv"
    )
    csv_path = os.path.normpath(csv_path)

    if not os.path.exists(csv_path):
        print(f"[Hospital Seed] CSV not found at {csv_path} — skipping seed.")
        return

    async with AsyncSessionLocal() as session:
        # Check if already seeded
        result = await session.execute(text("SELECT COUNT(*) FROM hospitals"))
        count = result.scalar()
        if count and count > 0:
            print(f"[Hospital Seed] {count} hospitals already in DB — skipping.")
            return

        with open(csv_path, newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            inserted = 0
            for row in reader:
                try:
                    h = Hospital(
                        name=row["name"],
                        facility_type=FacilityType(row.get("facility_type", "general_hospital")),
                        address=row.get("address", ""),
                        lga=row.get("lga", ""),
                        state=row.get("state", ""),
                        phone_number=row.get("phone_number", ""),
                        latitude=float(row["latitude"]),
                        longitude=float(row["longitude"]),
                        services=row.get("services", ""),
                        has_emergency=row.get("has_emergency", "false").lower() == "true",
                        has_maternity=row.get("has_maternity", "false").lower() == "true",
                        operating_hours=row.get("operating_hours", "24/7"),
                    )
                    session.add(h)
                    inserted += 1
                except Exception as e:
                    print(f"[Hospital Seed] Skipped row: {e}")

        await session.commit()
        print(f"[Hospital Seed] Inserted {inserted} hospitals from CSV.")
