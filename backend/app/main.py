from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from app.core.config import get_settings
from app.db.session import check_database_connectivity
from app.navic.nmea import NmeaParseError, parse_nmea_sentence
from app.services.queue import JobQueueService
from app.services.storage import StorageService

settings = get_settings()

app = FastAPI(
    title=f"{settings.app_name} API",
    version="0.1.0",
    description="AETHER Disaster Intelligence Platform Backend",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class NmeaParseRequest(BaseModel):
    sentence: str
    require_checksum: bool = True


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


@app.post("/api/navic/parse-nmea")
def parse_navic_nmea_endpoint(payload: NmeaParseRequest) -> dict[str, object]:
    try:
        msg = parse_nmea_sentence(payload.sentence, require_checksum=payload.require_checksum)
    except NmeaParseError as exc:
        return {"valid": False, "error": str(exc)}
    return {
        "valid": True,
        "talker": msg.talker,
        "sentence_type": msg.sentence_type,
        "is_navic": msg.is_navic,
        "is_proprietary": msg.is_proprietary,
        "checksum_valid": msg.checksum_valid,
        "parsed": msg.parsed,
    }
