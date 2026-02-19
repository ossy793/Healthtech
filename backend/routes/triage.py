"""
Triage Routes — HealthBridge
POST /analyze-symptoms  → full symptom questionnaire analysis
GET  /triage-result/{session_id} → retrieve past session
"""

import uuid
import json
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from pydantic import BaseModel
from typing import Optional

from database import get_db
from models import TriageSession, SeverityLevel
from services.ai_triage import analyze_symptoms
from services.hospital_service import find_nearest_hospitals

router = APIRouter()
result_router = APIRouter()


# ── Schemas ───────────────────────────────────────────────────────────────────
class SymptomAnswer(BaseModel):
    question: str
    answer: str

class TriageRequest(BaseModel):
    answers: list[SymptomAnswer]
    age: Optional[int] = None
    gender: Optional[str] = "unknown"
    is_pregnant: bool = False
    language: str = "english"
    latitude: Optional[float] = None
    longitude: Optional[float] = None

class QuickTriageRequest(BaseModel):
    """One-line symptom description — for voice or SMS users."""
    message: str
    age: Optional[int] = None
    is_pregnant: bool = False
    language: str = "english"
    latitude: Optional[float] = None
    longitude: Optional[float] = None


# ── Symptom questionnaire (returned to frontend) ──────────────────────────────
QUESTIONS = [
    {
        "id": "q_main",
        "text": "What is your main health problem today?",
        "type": "text",
        "placeholder": "e.g. I have fever and headache"
    },
    {
        "id": "q_duration",
        "text": "How long have you had this problem?",
        "type": "choice",
        "options": ["Less than 1 day", "1–3 days", "4–7 days", "More than 1 week"]
    },
    {
        "id": "q_fever",
        "text": "Do you have fever (body feels very hot)?",
        "type": "choice",
        "options": ["Yes — very high fever", "Yes — mild fever", "No fever", "Not sure"]
    },
    {
        "id": "q_extra",
        "text": "Do you also have any of these? (select all that apply)",
        "type": "multi",
        "options": [
            "Headache", "Vomiting or nausea", "Diarrhoea (loose stool)",
            "Body weakness", "Difficulty breathing", "Chest pain",
            "Skin rash", "None of these"
        ]
    },
    {
        "id": "q_eating",
        "text": "Can you eat food and drink water?",
        "type": "choice",
        "options": ["Yes, normally", "A little bit", "No — I cannot eat or drink"]
    },
    {
        "id": "q_medication",
        "text": "Have you taken any medicine for this?",
        "type": "choice",
        "options": ["Yes", "No"]
    },
]


@router.get("/questions")
async def get_questions():
    """Return the symptom questionnaire to the frontend."""
    return {"questions": QUESTIONS, "total": len(QUESTIONS)}


@router.post("")
@router.post("/")
async def analyze(request: TriageRequest, db: AsyncSession = Depends(get_db)):
    """
    Full symptom analysis via Gemini AI.
    Returns severity, guidance, and nearby hospital recommendations.
    """
    answers_dicts = [{"question": a.question, "answer": a.answer} for a in request.answers]

    # AI analysis
    ai_result = await analyze_symptoms(
        answers=answers_dicts,
        age=request.age,
        gender=request.gender,
        is_pregnant=request.is_pregnant,
        language=request.language,
    )

    # Hospital recommendations if location provided
    hospitals = []
    if request.latitude is not None and request.longitude is not None:
        hospitals = await find_nearest_hospitals(
            db=db,
            user_lat=request.latitude,
            user_lon=request.longitude,
            severity=ai_result.get("severity", "MODERATE"),
            is_pregnant=request.is_pregnant,
        )

    # Persist session
    session_token = str(uuid.uuid4())
    severity_val = ai_result.get("severity", "MODERATE").lower()
    try:
        sev_enum = SeverityLevel(severity_val)
    except ValueError:
        sev_enum = SeverityLevel.MODERATE

    session = TriageSession(
        session_token=session_token,
        symptom_report=json.dumps(answers_dicts),
        severity=sev_enum,
        suspected_conditions=json.dumps(ai_result.get("suspected_conditions", [])),
        ai_guidance=ai_result.get("guidance_english", ""),
        immediate_actions=json.dumps(ai_result.get("immediate_actions", [])),
        warning_signs=json.dumps(ai_result.get("warning_signs", [])),
        needs_emergency=ai_result.get("needs_emergency", False),
        patient_age=request.age,
        patient_gender=request.gender,
        patient_pregnant=request.is_pregnant,
        language_used=request.language,
        input_method="text",
        user_latitude=request.latitude,
        user_longitude=request.longitude,
    )
    db.add(session)
    await db.commit()
    await db.refresh(session)

    return {
        "session_id": session.id,
        "session_token": session_token,
        "triage": ai_result,
        "hospitals": hospitals,
    }


@router.post("/quick")
async def quick_analyze(request: QuickTriageRequest, db: AsyncSession = Depends(get_db)):
    """
    Single-message triage — for voice input or SMS-style queries.
    Low-bandwidth optimized.
    """
    answers = [{"question": "Describe your symptoms", "answer": request.message}]

    ai_result = await analyze_symptoms(
        answers=answers,
        age=request.age,
        is_pregnant=request.is_pregnant,
        language=request.language,
    )

    hospitals = []
    if request.latitude is not None and request.longitude is not None:
        hospitals = await find_nearest_hospitals(
            db=db,
            user_lat=request.latitude,
            user_lon=request.longitude,
            severity=ai_result.get("severity", "MODERATE"),
            is_pregnant=request.is_pregnant,
            max_results=2,
        )

    return {"triage": ai_result, "hospitals": hospitals}


# ── Result retrieval ───────────────────────────────────────────────────────────
@result_router.get("/{session_token}")
async def get_result(session_token: str, db: AsyncSession = Depends(get_db)):
    """Retrieve a previously saved triage session by token."""
    result = await db.execute(
        select(TriageSession).where(TriageSession.session_token == session_token)
    )
    session = result.scalar_one_or_none()

    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    return {
        "session_id": session.id,
        "severity": session.severity.value if session.severity else "unknown",
        "guidance": session.ai_guidance,
        "conditions": json.loads(session.suspected_conditions or "[]"),
        "actions": json.loads(session.immediate_actions or "[]"),
        "warnings": json.loads(session.warning_signs or "[]"),
        "needs_emergency": session.needs_emergency,
        "created_at": session.created_at.isoformat(),
    }
