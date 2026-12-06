"""FastAPI application entry point for TRUTHGRAPH."""

from contextlib import asynccontextmanager
from datetime import datetime, timezone
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.models.schemas import HealthResponse, Investigation
from app.routers.investigations import router as investigations_router
from app.services import database
from app.services.demo_service import build_demo_investigation, get_demo_presets

settings = get_settings()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    database.init_db()
    yield


app = FastAPI(
    title="TRUTHGRAPH API",
    description="Digital evidence investigation, claim verification, and mutation lineage API.",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(investigations_router)


@app.get("/api/health", response_model=HealthResponse, tags=["System"])
def health_check() -> HealthResponse:
    """Return service health, AI availability, and database readiness."""
    db_ok = True
    try:
        database.init_db()
    except Exception:
        db_ok = False

    return HealthResponse(
        status="ok",
        service="truthgraph-backend",
        version="0.1.0",
        gemini_configured=settings.gemini_configured,
        database_ready=db_ok,
        timestamp=datetime.now(timezone.utc).isoformat(),
    )


@app.get("/api/demo/sample", response_model=Investigation, tags=["Demo"])
def get_demo_sample() -> Investigation:
    """Return the clearly labelled synthetic demonstration investigation."""
    return build_demo_investigation()


@app.get("/api/demo/presets", tags=["Demo"])
def get_presets() -> dict[str, dict[str, str]]:
    """Return synthetic sample input presets for quick demonstration."""
    return get_demo_presets()
