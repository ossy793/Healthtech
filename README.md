# 🌿 HealthBridge — AI-Powered Rural Health Assistant

> AI-powered health triage for rural communities in Nigeria.
> Works on low-end smartphones. No Docker required. Runs fully locally.

---

## 📋 Quick Overview

HealthBridge helps people in rural Nigeria understand their health symptoms,
classify severity (mild / moderate / urgent), and find nearby hospitals —
all through a simple mobile-friendly web app powered by Google's Gemini AI.

**⚠️ This is guidance only — not a medical diagnosis.**

---

## 🗂️ Project Structure

```
rural-health-assistant/
├── backend/
│   ├── main.py                  ← FastAPI entry point
│   ├── models.py                ← Database models (User, TriageSession, Hospital)
│   ├── database.py              ← SQLite/PostgreSQL connection
│   ├── requirements.txt         ← Python dependencies
│   ├── routes/
│   │   ├── triage.py            ← /analyze-symptoms endpoints
│   │   ├── hospitals.py         ← /nearby-hospitals endpoints
│   │   ├── voice.py             ← /voice-input (YarnGPT TTS)
│   │   ├── health_info.py       ← /health-info disease library
│   │   └── users.py             ← /users/register
│   └── services/
│       ├── ai_triage.py         ← Gemini AI integration + safety guardrails
│       ├── hospital_service.py  ← Haversine distance + recommendation engine
│       └── voice_service.py     ← YarnGPT integration
│
├── frontend/
│   ├── index.html               ← Single-page mobile app (all screens)
│   ├── styles.css               ← Full mobile-first stylesheet
│   ├── app.js                   ← All frontend logic (navigation, API calls, voice, map)
│   └── assets/                  ← (Icons, images if needed)
│
├── data/
│   └── sample_hospitals.csv     ← 30 sample Nigerian hospitals (auto-seeded)
│
├── README.md                    ← This file
└── run_instructions.txt         ← Quick-start commands
```

---

## ⚡ Quick Start (5 minutes)

### Step 1 — Get a free Gemini API key
1. Go to https://aistudio.google.com/
2. Click **"Get API key"** → Create new key
3. Copy the key

### Step 2 — Set up the backend

```bash
# Navigate to backend folder
cd rural-health-assistant/backend

# Create a Python virtual environment
python -m venv venv

# Activate it
# On Windows:
venv\Scripts\activate
# On Mac/Linux:
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### Step 3 — Set environment variable

```bash
# Windows (Command Prompt):
set GEMINI_API_KEY=your_api_key_here

# Windows (PowerShell):
$env:GEMINI_API_KEY="your_api_key_here"

# Mac/Linux:
export GEMINI_API_KEY=your_api_key_here
```

### Step 4 — Run the backend

```bash
uvicorn main:app --reload --port 8000
```

You should see:
```
INFO:     Uvicorn running on http://127.0.0.1:8000
INFO:     [Hospital Seed] Inserted 30 hospitals from CSV.
```

The API docs are at: **http://localhost:8000/docs**

### Step 5 — Open the frontend

Simply open `frontend/index.html` in your browser.

> **Or** serve it locally for better experience:
> ```bash
> cd frontend
> python -m http.server 3000
> # Then open http://localhost:3000
> ```

---

## 🎯 API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/analyze-symptoms` | POST | Full symptom analysis via Gemini AI |
| `/analyze-symptoms/quick` | POST | Quick single-message analysis |
| `/analyze-symptoms/questions` | GET | Get the symptom questionnaire |
| `/triage-result/{token}` | GET | Retrieve a past triage session |
| `/nearby-hospitals` | GET | Find hospitals by GPS location |
| `/nearby-hospitals/search` | GET | Search by state/LGA |
| `/nearby-hospitals/all` | GET | All hospitals for map display |
| `/voice-input` | POST | Text-to-speech via YarnGPT |
| `/voice-input/languages` | GET | Supported languages |
| `/health-info` | GET | Disease library overview |
| `/health-info/{disease}` | GET | Full disease information |
| `/users/register` | POST | Register a user (phone-based) |
| `/docs` | GET | Interactive API documentation |

---

## 🤖 AI Prompt Design

The Gemini system prompt enforces:
- **Role clarity** — health assistant, not doctor
- **Safety guardrails** — never recommend drugs or dosages
- **Emergency detection** — auto-escalates to URGENT for red-flag symptoms
- **Pregnancy caution** — extra conservative for pregnant users
- **Simple language** — primary-school reading level
- **Structured JSON output** — severity, conditions, actions, warnings

---

## 🏥 Hospital Recommendation Algorithm

```
For each hospital in database:
  1. Calculate Haversine distance from user GPS
  2. Apply scoring:
     - Closer = higher base score
     - Emergency services bonus (for URGENT cases)
     - Maternity bonus (for pregnant users)
     - Facility type match (PHC for mild, General Hospital for moderate/urgent)
  3. Sort by score descending
  4. Return top 3–5 results
```

---

## 🎙️ Voice & Language Support

**Speech-to-text:** Browser's Web Speech API (free, no server needed)
- Works in Chrome and Edge
- Supports: English (Nigeria), Yorùbá, Hausa, Ìgbò

**Text-to-speech:** Two options
1. Browser's built-in `speechSynthesis` (fallback, always works)
2. YarnGPT (local server) for authentic Nigerian voice

**YarnGPT Setup (optional):**
```bash
pip install yarngpt
python -c "from yarngpt.server import launch; launch()"
# Starts at http://localhost:7860
```

---

## 🌐 Database Configuration

**Default (SQLite — zero setup):**
```
sqlite+aiosqlite:///./healthbridge.db
```

**Production (PostgreSQL):**
```bash
export DATABASE_URL=postgresql+asyncpg://user:password@localhost:5432/healthbridge
```

---

## 📦 Packaging as ZIP

```bash
# From the parent folder
zip -r healthbridge-hackathon.zip rural-health-assistant/ \
    --exclude "*/venv/*" \
    --exclude "*/__pycache__/*" \
    --exclude "*/healthbridge.db" \
    --exclude "*/.git/*"
```

**On Windows:**
Right-click the `rural-health-assistant` folder → Send to → Compressed (zipped) folder
(then delete `venv/`, `__pycache__/`, and `healthbridge.db` before zipping)

---

## ⚠️ Ethics & Safety

- All AI responses include a mandatory medical disclaimer
- The system never diagnoses — only provides guidance
- Emergency symptoms are always escalated to URGENT
- User data stored only with explicit consent
- No personal data leaves the local machine by default
- NDPR (Nigeria Data Protection Regulation) compliant consent flow

---

## 🚀 Hackathon Demo Tips

1. **No internet?** The app works offline with demo data (no API key needed)
2. **API key not set?** The app shows realistic demo results automatically
3. **Location permission denied?** Hospital list still shows — just without distance sorting
4. **Voice not working?** Use the text questionnaire instead

---

## 🔮 Future Roadmap

- SMS fallback via Africa's Talking API
- PWA (installable offline app)
- Community health worker dashboard
- Integration with NHIS/state health systems
- Pan-African hospital database expansion
- Epidemic early-warning system
