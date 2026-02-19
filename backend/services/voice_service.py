"""
Voice Service — HealthBridge
YarnGPT integration for multilingual text-to-speech.
Browser Web Speech API handles speech-to-text (client-side).
"""

import os
import httpx

# YarnGPT runs as a local Gradio server (localhost:7860 by default)
YARNGPT_URL = os.getenv("YARNGPT_URL", "http://localhost:7860")

SUPPORTED_LANGUAGES = {
    "english": {"code": "en", "yarngpt_voice": "idera"},
    "yoruba":  {"code": "yo", "yarngpt_voice": "tunde"},
    "hausa":   {"code": "ha", "yarngpt_voice": "amina"},
    "igbo":    {"code": "ig", "yarngpt_voice": "chisom"},
    "pidgin":  {"code": "pcm","yarngpt_voice": "idera"},
}


async def text_to_speech(text: str, language: str = "english") -> dict:
    """
    Send text to YarnGPT and return audio URL or base64.
    Falls back to browser TTS instruction if YarnGPT is unavailable.

    YarnGPT GitHub: https://github.com/saheedniyi02/yarngpt
    Setup:
        pip install yarngpt
        python -c "from yarngpt.server import launch; launch()"
        # This starts a local Gradio API at http://localhost:7860
    """
    lang_config = SUPPORTED_LANGUAGES.get(language, SUPPORTED_LANGUAGES["english"])
    voice = lang_config["yarngpt_voice"]

    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            # YarnGPT Gradio API endpoint
            response = await client.post(
                f"{YARNGPT_URL}/api/predict",
                json={
                    "data": [text, voice, 1.0]   # text, speaker, speed
                },
            )
            response.raise_for_status()
            data = response.json()

            # Gradio returns audio file path or base64
            audio_url = data.get("data", [None])[0]
            return {
                "success": True,
                "audio_url": audio_url,
                "language": language,
                "voice": voice,
            }

    except Exception as e:
        print(f"[Voice Service] YarnGPT unavailable ({e}) — using browser TTS fallback")
        return {
            "success": False,
            "fallback": "browser_tts",
            "text": text,
            "language_code": lang_config["code"],
            "message": "YarnGPT not running. Browser will read text aloud instead.",
        }


def get_supported_languages() -> list[dict]:
    return [
        {"code": key, "name": key.capitalize(), "yarngpt_voice": val["yarngpt_voice"]}
        for key, val in SUPPORTED_LANGUAGES.items()
    ]
