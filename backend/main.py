"""
HealthBridge — AI-Powered Rural Health Assistant
FastAPI Backend Entry Point
Run with: uvicorn main:app --reload --port 8000
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager

from backend.database import create_tables
from backend.routes import triage, hospitals, voice, health_info, users


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup tasks: initialise DB, seed hospital data."""
    await create_tables()
    from services.hospital_service import seed_hospitals_from_csv
    await seed_hospitals_from_csv()
    yield


app = FastAPI(
    title="HealthBridge Rural Health API",
    description="AI-powered health triage for rural communities in Nigeria",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Route registration ──────────────────────────────────────────────────────
app.include_router(triage.router,         prefix="/analyze-symptoms", tags=["Triage"])
app.include_router(triage.result_router,  prefix="/triage-result",    tags=["Triage"])
app.include_router(hospitals.router,      prefix="/nearby-hospitals",  tags=["Hospitals"])
app.include_router(voice.router,          prefix="/voice-input",       tags=["Voice"])
app.include_router(health_info.router,    prefix="/health-info",       tags=["Health Info"])
app.include_router(users.router,          prefix="/users",             tags=["Users"])


@app.get("/")
async def root():
    return {
        "service": "HealthBridge Rural Health API",
        "status": "running",
        "docs": "http://localhost:8000/docs",
    }


@app.get("/ping")
async def ping():
    return {"status": "ok"}