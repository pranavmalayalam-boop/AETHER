from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import func, select

from app.api.intelligence_ops import router as intelligence_router
from app.api.missions_assets import router as missions_router
from app.core.config import get_settings
from app.core.security import RateLimitMiddleware, SecurityHeadersMiddleware
from app.db.base import Mission
from app.db.session import SessionLocal, check_database_connectivity, init_db_schema
from app.services.demo_seed import seed_demo_flood_mission
from app.services.queue import JobQueueService
from app.services.storage import StorageService

settings = get_settings()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db_schema()
    with SessionLocal() as db:
        count = db.execute(select(func.count(Mission.id))).scalar_one()
        if count == 0:
            seed_demo_flood_mission(db, reset=False)
    yield


app = FastAPI(
    title=f"{settings.app_name} API",
    version="1.0.0",
    description="AETHER — Agentic Disaster Intelligence Platform (NavIC + AI + Geospatial)",
    lifespan=lifespan,
)

app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(RateLimitMiddleware, max_requests_per_minute=settings.rate_limit_per_minute)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(Exception)
async def safe_exception_handler(_request: Request, _exc: Exception) -> JSONResponse:
    return JSONResponse(
        status_code=500,
        content={"detail": "An internal error occurred while processing the request."},
    )


@app.get("/api/health")
def health_check() -> dict[str, object]:
    db_status = check_database_connectivity()
    queue_status = JobQueueService(settings).check_redis_health()
    storage_configured = StorageService(settings).is_configured
    return {
        "status": "ok",
        "service": settings.app_name,
        "environment": settings.app_env,
        "database": db_status,
        "redis_queue": queue_status,
        "storage_configured": storage_configured,
    }


app.include_router(missions_router)
app.include_router(intelligence_router)
