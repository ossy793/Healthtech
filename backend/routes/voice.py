"""
Voice Routes — HealthBridge
POST /voice-input  → text-to-speech via YarnGPT
GET  /voice-input/languages → supported language list
"""

from fastapi import APIRouter
from pydantic import BaseModel
from services.voice_service import text_to_speech, get_supported_languages

router = APIRouter()


class TTSRequest(BaseModel):
    text: str
    language: str = "english"


@router.post("")
@router.post("/")
async def tts(request: TTSRequest):
    """Convert health guidance text to speech using YarnGPT."""
    result = await text_to_speech(request.text, request.language)
    return result


@router.get("/languages")
async def languages():
    """Return list of supported languages."""
    return {"languages": get_supported_languages()}
