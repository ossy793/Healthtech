"""
Database ORM Models — HealthBridge
Tables: users, triage_sessions, hospitals
"""

from sqlalchemy import (
    Column, Integer, String, Float, Boolean, Text,
    DateTime, Enum as SAEnum, ForeignKey,
)
from sqlalchemy.orm import relationship
from database import Base
from datetime import datetime
import enum


# ── Enums ───────────────────────────────────────────────────────────────────
class SeverityLevel(str, enum.Enum):
    MILD     = "mild"
    MODERATE = "moderate"
    URGENT   = "urgent"

class FacilityType(str, enum.Enum):
    PHC              = "primary_health_center"
    GENERAL_HOSPITAL = "general_hospital"
    SPECIALIST       = "specialist_hospital"
    CLINIC           = "private_clinic"


# ── User ────────────────────────────────────────────────────────────────────
class User(Base):
    __tablename__ = "users"

    id                  = Column(Integer, primary_key=True, index=True)
    phone_number        = Column(String(20), unique=True, index=True, nullable=False)
    name                = Column(String(120), nullable=True)
    age                 = Column(Integer, nullable=True)
    gender              = Column(String(15), nullable=True)          # male / female / other
    state               = Column(String(60), nullable=True)          # Nigerian state
    lga                 = Column(String(80), nullable=True)          # Local Govt Area
    language_preference = Column(String(20), default="english")      # english / yoruba / hausa / igbo
    is_pregnant         = Column(Boolean, default=False)
    consent_given       = Column(Boolean, default=False)
    created_at          = Column(DateTime, default=datetime.utcnow)

    sessions = relationship("TriageSession", back_populates="user")


# ── Triage Session ───────────────────────────────────────────────────────────
class TriageSession(Base):
    __tablename__ = "triage_sessions"

    id                   = Column(Integer, primary_key=True, index=True)
    session_token        = Column(String(64), unique=True, index=True, nullable=False)
    user_id              = Column(Integer, ForeignKey("users.id"), nullable=True)

    # Collected symptoms (JSON string)
    symptom_report       = Column(Text, nullable=False)              # raw Q&A JSON

    # AI analysis output
    severity             = Column(SAEnum(SeverityLevel), nullable=True)
    suspected_conditions = Column(Text, nullable=True)               # JSON array
    ai_guidance          = Column(Text, nullable=True)
    immediate_actions    = Column(Text, nullable=True)               # JSON array
    warning_signs        = Column(Text, nullable=True)               # JSON array
    needs_emergency      = Column(Boolean, default=False)

    # Patient context
    patient_age          = Column(Integer, nullable=True)
    patient_gender       = Column(String(15), nullable=True)
    patient_pregnant     = Column(Boolean, default=False)
    language_used        = Column(String(20), default="english")
    input_method         = Column(String(10), default="text")        # text / voice

    # Location
    user_latitude        = Column(Float, nullable=True)
    user_longitude       = Column(Float, nullable=True)

    created_at           = Column(DateTime, default=datetime.utcnow)

    user = relationship("User", back_populates="sessions")


# ── Hospital ─────────────────────────────────────────────────────────────────
class Hospital(Base):
    __tablename__ = "hospitals"

    id              = Column(Integer, primary_key=True, index=True)
    name            = Column(String(200), nullable=False)
    facility_type   = Column(SAEnum(FacilityType), default=FacilityType.GENERAL_HOSPITAL)
    address         = Column(Text)
    lga             = Column(String(80))
    state           = Column(String(60))
    phone_number    = Column(String(25))

    latitude        = Column(Float, nullable=False)
    longitude       = Column(Float, nullable=False)

    # Services offered (stored as comma-separated string for simplicity)
    services        = Column(Text, default="")            # e.g. "malaria,maternity,emergency"
    has_emergency   = Column(Boolean, default=False)
    has_maternity   = Column(Boolean, default=False)
    operating_hours = Column(String(80), default="24/7")
    is_active       = Column(Boolean, default=True)

    created_at      = Column(DateTime, default=datetime.utcnow)
