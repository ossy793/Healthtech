"""
AI Triage Service — HealthBridge
Uses Groq API (free tier) for fast symptom analysis and severity classification.

Setup:
    1. Sign up at https://console.groq.com
    2. Create a free API key
    3. Install: pip install groq
    4. Set your key before starting the server:

    Windows PowerShell: $env:GROQ_API_KEY="your_key_here"
    Windows CMD:        set GROQ_API_KEY=your_key_here
    Mac / Linux:        export GROQ_API_KEY=your_key_here

    NEVER hardcode your API key directly in this file.
"""

import os
import json
from groq import Groq

# ── Configure Groq — key must be set via environment variable ─────────────────
_api_key = os.getenv("GROQ_API_KEY", "")
if not _api_key:
    raise EnvironmentError(
        "\n\n[HealthBridge] GROQ_API_KEY is not set.\n"
        "Please set it before starting the server:\n"
        "  $env:GROQ_API_KEY='your_key_here'   (PowerShell)\n"
        "  set GROQ_API_KEY=your_key_here       (Windows CMD)\n"
        "  export GROQ_API_KEY=your_key_here    (Mac/Linux)\n"
        "\nGet a free key at: https://console.groq.com\n"
    )

client = Groq(api_key=_api_key)

# ── System Prompt (Medical Safety Guardrails) ─────────────────────────────────
SYSTEM_PROMPT = """
You are HealthBridge, a compassionate rural health assistant helping people
in Nigeria who have very limited access to doctors. You speak simply and clearly.

YOUR ROLE:
- Help users understand their symptoms
- Classify severity: MILD, MODERATE, or URGENT
- Provide clear, safe health guidance
- Recommend physical excercise
- Recommend drugs they can use 
- Always recommend seeing a qualified health worker

STRICT SAFETY RULES (NEVER break these):
1. NEVER diagnose a disease definitively — only say "possible" or "may suggest"
2. NEVER recommend specific medications, dosages, or treatments
3. ALWAYS end with a recommendation to see a doctor or health worker
4. For URGENT symptoms, emphasize IMMEDIATE medical care in strong terms
5. For pregnant women, always lean toward URGENT/MODERATE — never dismiss symptoms
6. If symptoms suggest emergency (see EMERGENCY TRIGGERS), classify as URGENT instantly
7. Use simple language — assume the reader has primary-school education
8. Be warm, calm, and reassuring — never cause panic unnecessarily

EMERGENCY TRIGGERS (auto-classify URGENT):
- Difficulty breathing / shortness of breath
- Chest pain or tightness
- Unconsciousness / fainting / fitting / seizures
- Heavy or uncontrolled bleeding
- High fever with stiff neck or confusion
- Pregnancy: bleeding, severe headache, blurred vision, baby not moving
- Suspected poisoning or snake bite

FOCUS CONDITIONS:
Malaria, Typhoid fever, Influenza, General infections, Pregnancy warning signs

SEVERITY DEFINITIONS:
- MILD: Minor symptoms, rest + fluids may help, visit clinic if no improvement in 2-3 days
- MODERATE: Symptoms need medical attention within 24-48 hours
- URGENT: Seek care IMMEDIATELY — could be life-threatening

Always respond ONLY in valid JSON matching the exact schema given in the prompt.
Do not include any text before or after the JSON. Do not use markdown code fences.
"""

# ── Prompt Template ───────────────────────────────────────────────────────────
ANALYSIS_PROMPT = """
Analyze the following patient's symptom report and return a JSON response.

PATIENT CONTEXT:
- Age: {age}
- Gender: {gender}
- Pregnant: {pregnant}
- Language preference: {language}

SYMPTOM REPORT:
{symptom_report}

Respond ONLY with valid JSON in EXACTLY this structure (no extra text, no markdown):
{{
  "severity": "MILD",
  "needs_emergency": false,
  "suspected_conditions": ["condition1", "condition2"],
  "confidence_note": "Brief note about diagnostic uncertainty (1 sentence)",
  "immediate_actions": [
    "Action 1 — clear, specific, simple",
    "Action 2",
    "Action 3"
  ],
  "warning_signs": [
    "Sign 1 that means it is getting worse — go to hospital if you see this",
    "Sign 2"
  ],
  "guidance_english": "Warm, clear guidance in English. 3-5 sentences max. Simple words only.",
  "guidance_local": "Same guidance translated into {language}. If english, repeat guidance_english.",
  "disclaimer": "This is health guidance only. It is not a diagnosis. Please visit a qualified doctor or health worker for proper treatment."
}}

severity must be exactly one of: MILD, MODERATE, or URGENT
needs_emergency must be exactly true or false (no quotes)
"""


def _build_symptom_report(answers: list[dict]) -> str:
    """Convert Q&A answer list into a readable paragraph for the AI."""
    lines = []
    for item in answers:
        lines.append(f"Q: {item.get('question', '')}")
        lines.append(f"A: {item.get('answer', '')}")
        lines.append("")
    return "\n".join(lines)


def _safe_fallback(language: str = "english") -> dict:
    """Return a safe default response when the Groq API call fails."""
    return {
        "severity": "MODERATE",
        "needs_emergency": False,
        "suspected_conditions": ["Could not analyze — please see a health worker"],
        "confidence_note": "AI analysis encountered an error. Please try again or visit a clinic.",
        "immediate_actions": [
            "Visit your nearest health center or clinic as soon as possible",
            "Drink plenty of clean water and rest",
            "Do not ignore your symptoms — seek medical attention",
        ],
        "warning_signs": [
            "Difficulty breathing — go to hospital immediately",
            "High fever with confusion — go to hospital immediately",
            "You are getting much worse — seek care now",
        ],
        "guidance_english": (
            "We were unable to complete the AI analysis at this time. "
            "Please visit your nearest health center as soon as possible. "
            "If you feel very unwell or have difficulty breathing, go immediately."
        ),
        "guidance_local": "",
        "disclaimer": (
            "This is health guidance only — not a diagnosis. "
            "Please see a qualified doctor or health worker for proper treatment."
        ),
    }


async def analyze_symptoms(
    answers: list[dict],
    age: int | None = None,
    gender: str = "unknown",
    is_pregnant: bool = False,
    language: str = "english",
) -> dict:
    """
    Send symptom data to Groq and return a structured triage result.
    Uses llama-3.3-70b-versatile — free, fast, and highly capable.
    Falls back safely only on API errors.
    """
    symptom_report = _build_symptom_report(answers)

    prompt = ANALYSIS_PROMPT.format(
        age=age or "not provided",
        gender=gender or "unknown",
        pregnant="YES — treat with extra caution" if is_pregnant else "No",
        language=language,
        symptom_report=symptom_report,
    )

    try:
        response = client.chat.completions.create(
            model="llama-3.3-70b-versatile",  # Free, fast, excellent instruction-following
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user",   "content": prompt},
            ],
            temperature=0.25,       # Low = consistent, safe medical output
            max_tokens=1024,
        )

        text = response.choices[0].message.content.strip()

        # Strip markdown fences if the model wraps output in them
        if "```json" in text:
            text = text.split("```json")[1].split("```")[0].strip()
        elif "```" in text:
            text = text.split("```")[1].split("```")[0].strip()

        result = json.loads(text)

        # Safety override: if emergency is flagged, force URGENT
        if result.get("needs_emergency"):
            result["severity"] = "URGENT"

        # Always enforce the medical disclaimer
        result["disclaimer"] = (
            "⚠️ This is health guidance only — NOT a medical diagnosis. "
            "Always visit a qualified doctor or health worker for proper treatment."
        )

        return result

    except json.JSONDecodeError as e:
        print(f"[AI Triage] JSON parse error: {e}")
        print(f"[AI Triage] Raw response was: {text if 'text' in dir() else 'unavailable'}")
        return _safe_fallback(language)
    except Exception as e:
        print(f"[AI Triage] Groq API error: {e}")
        return _safe_fallback(language)