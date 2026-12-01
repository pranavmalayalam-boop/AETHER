import json
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.security import UploadValidationError, require_operator_access
from app.db.base import (
    AgentExecution,
    DamageAssessment,
    Detection,
    EmergencyResource,
    Facility,
    Mission,
    NavICPositionRecord,
    NavICReceiver,
    ProcessingJob,
    RiskAssessment,
    UploadedAsset,
    new_id,
)
from app.db.session import get_db
from app.navic.serial_reader import list_serial_ports
from app.schemas.api import (
    DamageAssessmentCreate,
    DetectionCreate,
    MissionCreate,
    MissionUpdate,
    SignedUploadRequest,
)
from app.services.audit import record_audit_event
from app.services.demo_seed import seed_demo_flood_mission
from app.services.uploads import ingest_direct_file_asset, register_signed_upload_asset

router = APIRouter(prefix="/api", tags=["missions-assets"])


def _serialize_mission(m: Mission) -> dict[str, object]:
    return {
        "id": m.id,
        "code": m.code,
        "title": m.title,
        "disaster_type": m.disaster_type,
        "description": m.description,
        "location_name": m.location_name,
        "latitude": m.latitude,
        "longitude": m.longitude,
        "coordinate_source": m.coordinate_source,
        "priority": m.priority,
        "status": m.status,
        "started_at": m.started_at.isoformat(),
        "is_demo": m.is_demo,
        "created_at": m.created_at.isoformat(),
        "updated_at": m.updated_at.isoformat(),
    }


@router.get("/dashboard/summary")
def get_dashboard_summary(
    mission_id: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    mission_filter = [Mission.id == mission_id] if mission_id else []
    det_filter = [Detection.mission_id == mission_id] if mission_id else []
    dmg_filter = [DamageAssessment.mission_id == mission_id] if mission_id else []
    risk_filter = [RiskAssessment.mission_id == mission_id] if mission_id else []
    job_filter = [ProcessingJob.mission_id == mission_id] if mission_id else []
    navic_filter = [NavICPositionRecord.mission_id == mission_id] if mission_id else []

    active_missions = db.execute(
        select(func.count(Mission.id)).where(Mission.status == "active", *mission_filter)
    ).scalar_one()
    total_detections = db.execute(select(func.count(Detection.id)).where(*det_filter)).scalar_one()

    class_rows = db.execute(
        select(Detection.object_class, func.count(Detection.id))
        .where(*det_filter)
        .group_by(Detection.object_class)
    ).all()
    class_counts = {row[0]: row[1] for row in class_rows}

    damaged_infra = db.execute(
        select(func.count(DamageAssessment.id)).where(
            DamageAssessment.severity.in_(["moderate", "severe", "destroyed"]),
            *dmg_filter,
        )
    ).scalar_one()
    severity_rows = db.execute(
        select(DamageAssessment.severity, func.count(DamageAssessment.id))
        .where(*dmg_filter)
        .group_by(DamageAssessment.severity)
    ).all()
    severity_counts = {row[0]: row[1] for row in severity_rows}

    critical_locations = db.execute(
        select(func.count(RiskAssessment.id)).where(
            RiskAssessment.priority_category == "critical",
            *risk_filter,
        )
    ).scalar_one()

    available_resources = (
        db.execute(select(func.coalesce(func.sum(EmergencyResource.quantity_available), 0))).scalar_one()
    )
    pending_jobs = db.execute(
        select(func.count(ProcessingJob.id)).where(
            ProcessingJob.status.in_(["queued", "running"]),
            *job_filter,
        )
    ).scalar_one()

    receivers = db.execute(select(NavICReceiver)).scalars().all()
    navic_records_count = db.execute(
        select(func.count(NavICPositionRecord.id)).where(*navic_filter)
    ).scalar_one()

    last_agent = db.execute(
        select(AgentExecution).order_by(AgentExecution.completed_at.desc()).limit(1)
    ).scalar_one_or_none()
    recent_agents = db.execute(
        select(AgentExecution)
        .where(*([AgentExecution.mission_id == mission_id] if mission_id else []))
        .order_by(AgentExecution.created_at.desc())
        .limit(7)
    ).scalars().all()

    priority_zones = db.execute(
        select(RiskAssessment).where(*risk_filter).order_by(RiskAssessment.priority_score.desc()).limit(5)
    ).scalars().all()

    return {
        "active_missions": active_missions,
        "total_detections": total_detections,
        "detected_people": class_counts.get("person", 0),
        "detected_vehicles": class_counts.get("vehicle", 0),
        "identified_buildings": class_counts.get("building", 0),
        "damaged_infrastructure": damaged_infra,
        "critical_locations": critical_locations,
        "available_resources": available_resources,
        "pending_jobs": pending_jobs,
        "navic_status": {
            "receivers_count": len(receivers),
            "records_count": navic_records_count,
            "primary_status": receivers[0].status if receivers else "disconnected",
            "hardware_ports_detected": len(list_serial_ports()),
        },
        "last_analysis_update": (
            last_agent.completed_at.isoformat() if last_agent and last_agent.completed_at else None
        ),
        "detection_breakdown": class_counts,
        "damage_breakdown": severity_counts,
        "priority_zones": [
            {
                "id": z.id,
                "zone_name": z.zone_name,
                "priority_score": z.priority_score,
                "priority_category": z.priority_category,
                "latitude": z.latitude,
                "longitude": z.longitude,
                "recommended_action": z.recommended_action,
                "is_demo": z.is_demo,
            }
            for z in priority_zones
        ],
        "recent_agent_activity": [
            {
                "id": a.id,
                "agent_name": a.agent_name,
                "status": a.status,
                "confidence": a.confidence,
                "completed_at": a.completed_at.isoformat() if a.completed_at else None,
            }
            for a in recent_agents
        ],
    }


@router.get("/missions")
def list_missions(db: Session = Depends(get_db)) -> list[dict[str, object]]:
    rows = db.execute(select(Mission).order_by(Mission.created_at.desc())).scalars().all()
    return [_serialize_mission(m) for m in rows]


@router.post("/missions", status_code=status.HTTP_201_CREATED)
def create_mission(
    payload: MissionCreate,
    request: Request,
    actor: str = Depends(require_operator_access),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    mission = Mission(
        id=new_id("mis"),
        code=f"MIS-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{new_id('x')[-4:].upper()}",
        title=payload.title,
        disaster_type=payload.disaster_type,
        description=payload.description,
        location_name=payload.location_name,
        latitude=payload.latitude,
        longitude=payload.longitude,
        coordinate_source=payload.coordinate_source,
        priority=payload.priority,
        status="active",
        started_at=payload.started_at or datetime.now(timezone.utc),
        is_demo=payload.coordinate_source == "demo",
    )
    db.add(mission)
    db.flush()
    record_audit_event(
        db,
        actor=actor,
        action="mission.create",
        resource_type="mission",
        resource_id=mission.id,
        detail=f"Created mission '{mission.title}' ({mission.disaster_type})",
        ip_address=request.client.host if request.client else None,
    )
    db.commit()
    return _serialize_mission(mission)


@router.patch("/missions/{mission_id}")
def update_mission(
    mission_id: str,
    payload: MissionUpdate,
    request: Request,
    actor: str = Depends(require_operator_access),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    mission = db.get(Mission, mission_id)
    if mission is None:
        raise HTTPException(status_code=404, detail="Mission not found.")
    for field_name, val in payload.model_dump(exclude_unset=True).items():
        setattr(mission, field_name, val)
    record_audit_event(
        db,
        actor=actor,
        action="mission.update",
        resource_type="mission",
        resource_id=mission.id,
        detail=f"Updated mission status={mission.status}, priority={mission.priority}",
        ip_address=request.client.host if request.client else None,
    )
    db.commit()
    return _serialize_mission(mission)


@router.post("/missions/demo/reset")
def reset_demo_mission(
    request: Request,
    actor: str = Depends(require_operator_access),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    mission = seed_demo_flood_mission(db, reset=True)
    record_audit_event(
        db,
        actor=actor,
        action="mission.demo_reset",
        resource_type="mission",
        resource_id=mission.id,
        detail="Reset DEMO FLOOD RESPONSE — INDIA mission and re-ran 7-agent pipeline.",
        ip_address=request.client.host if request.client else None,
    )
    db.commit()
    return {"reset": True, "mission": _serialize_mission(mission)}


@router.get("/assets")
def list_assets(
    mission_id: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> list[dict[str, object]]:
    stmt = select(UploadedAsset).order_by(UploadedAsset.created_at.desc())
    if mission_id:
        stmt = stmt.where(UploadedAsset.mission_id == mission_id)
    rows = db.execute(stmt).scalars().all()
    return [
        {
            "id": a.id,
            "mission_id": a.mission_id,
            "asset_type": a.asset_type,
            "source_label": a.source_label,
            "filename": a.filename,
            "safe_storage_key": a.safe_storage_key,
            "mime_type": a.mime_type,
            "file_size_bytes": a.file_size_bytes,
            "temporal_phase": a.temporal_phase,
            "acquired_at": a.acquired_at.isoformat() if a.acquired_at else None,
            "validation_status": a.validation_status,
            "metadata": json.loads(a.metadata_json or "{}"),
            "is_demo": a.is_demo,
            "created_at": a.created_at.isoformat(),
        }
        for a in rows
    ]


@router.post("/assets/signed-upload", status_code=status.HTTP_201_CREATED)
def create_signed_upload(
    payload: SignedUploadRequest,
    request: Request,
    actor: str = Depends(require_operator_access),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    if db.get(Mission, payload.mission_id) is None:
        raise HTTPException(status_code=404, detail="Mission not found.")
    try:
        asset, signed_info = register_signed_upload_asset(
            db,
            mission_id=payload.mission_id,
            asset_type=payload.asset_type,
            source_label=payload.source_label,
            filename=payload.filename,
            mime_type=payload.mime_type,
            file_size_bytes=payload.file_size_bytes,
            temporal_phase=payload.temporal_phase,
            width_px=payload.width_px,
            height_px=payload.height_px,
            duration_sec=payload.duration_sec,
        )
    except UploadValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    record_audit_event(
        db,
        actor=actor,
        action="asset.signed_upload",
        resource_type="uploaded_asset",
        resource_id=asset.id,
        detail=f"Validated upload metadata for {asset.filename} ({asset.asset_type})",
        ip_address=request.client.host if request.client else None,
    )
    db.commit()
    return {"asset_id": asset.id, "filename": asset.filename, "upload": signed_info}


@router.post("/assets/upload", status_code=status.HTTP_201_CREATED)
async def upload_direct_asset(
    request: Request,
    mission_id: str = Form(...),
    asset_type: str = Form(...),
    source_label: str = Form("User Upload"),
    temporal_phase: str = Form("during"),
    file: UploadFile = File(...),
    actor: str = Depends(require_operator_access),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    if db.get(Mission, mission_id) is None:
        raise HTTPException(status_code=404, detail="Mission not found.")
    raw_bytes = await file.read()
    try:
        asset, meta = ingest_direct_file_asset(
            db,
            mission_id=mission_id,
            asset_type=asset_type,
            source_label=source_label,
            filename=file.filename or "",
            mime_type=file.content_type or "application/octet-stream",
            raw_bytes=raw_bytes,
            temporal_phase=temporal_phase,
        )
    except UploadValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Failed to parse uploaded file: {exc}") from exc

    record_audit_event(
        db,
        actor=actor,
        action="asset.upload",
        resource_type="uploaded_asset",
        resource_id=asset.id,
        detail=f"Uploaded {asset.filename} ({asset.file_size_bytes} bytes)",
        ip_address=request.client.host if request.client else None,
    )
    db.commit()
    return {"asset_id": asset.id, "filename": asset.filename, "metadata": meta}


@router.get("/detections")
def list_detections(
    mission_id: str | None = Query(default=None),
    object_class: str | None = Query(default=None),
    damage_category: str | None = Query(default=None),
    min_confidence: float = Query(default=0.0, ge=0.0, le=1.0),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    filters = [Detection.confidence >= min_confidence]
    if mission_id:
        filters.append(Detection.mission_id == mission_id)
    if object_class:
        filters.append(Detection.object_class == object_class)
    if damage_category:
        filters.append(Detection.damage_category == damage_category)

    total = db.execute(select(func.count(Detection.id)).where(*filters)).scalar_one()
    rows = db.execute(
        select(Detection)
        .where(*filters)
        .order_by(Detection.confidence.desc(), Detection.detected_at.desc())
        .limit(limit)
        .offset(offset)
    ).scalars().all()

    return {
        "total": total,
        "limit": limit,
        "offset": offset,
        "items": [
            {
                "id": d.id,
                "mission_id": d.mission_id,
                "asset_id": d.asset_id,
                "georeference_id": d.georeference_id,
                "object_class": d.object_class,
                "confidence": d.confidence,
                "bbox": [d.bbox_x1, d.bbox_y1, d.bbox_x2, d.bbox_y2],
                "frame_index": d.frame_index,
                "frame_timestamp_sec": d.frame_timestamp_sec,
                "latitude": d.latitude,
                "longitude": d.longitude,
                "damage_category": d.damage_category,
                "provenance": d.provenance,
                "model_name": d.model_name,
                "detected_at": d.detected_at.isoformat(),
                "is_demo": d.is_demo,
            }
            for d in rows
        ],
    }


@router.post("/detections", status_code=status.HTTP_201_CREATED)
def create_detection(
    payload: DetectionCreate,
    actor: str = Depends(require_operator_access),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    mission = db.get(Mission, payload.mission_id)
    if mission is None:
        raise HTTPException(status_code=404, detail="Mission not found.")
    det = Detection(
        mission_id=payload.mission_id,
        asset_id=payload.asset_id,
        object_class=payload.object_class,
        confidence=payload.confidence,
        bbox_x1=payload.bbox_x1,
        bbox_y1=payload.bbox_y1,
        bbox_x2=payload.bbox_x2,
        bbox_y2=payload.bbox_y2,
        latitude=payload.latitude,
        longitude=payload.longitude,
        damage_category=payload.damage_category,
        frame_index=payload.frame_index,
        frame_timestamp_sec=payload.frame_timestamp_sec,
        provenance="manual_annotation",
        model_name="operator-annotation",
        is_demo=mission.is_demo,
    )
    db.add(det)
    record_audit_event(
        db,
        actor=actor,
        action="detection.create",
        resource_type="detection",
        resource_id=det.id,
        detail=f"Added {det.object_class} detection",
    )
    db.commit()
    return {"id": det.id, "object_class": det.object_class}


@router.get("/damage-assessments")
def list_damage_assessments(
    mission_id: str | None = Query(default=None),
    severity: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> list[dict[str, object]]:
    stmt = select(DamageAssessment).order_by(DamageAssessment.assessed_at.desc())
    if mission_id:
        stmt = stmt.where(DamageAssessment.mission_id == mission_id)
    if severity:
        stmt = stmt.where(DamageAssessment.severity == severity)
    rows = db.execute(stmt).scalars().all()
    return [
        {
            "id": d.id,
            "mission_id": d.mission_id,
            "asset_id": d.asset_id,
            "detection_id": d.detection_id,
            "target_type": d.target_type,
            "severity": d.severity,
            "confidence": d.confidence,
            "latitude": d.latitude,
            "longitude": d.longitude,
            "evidence_summary": d.evidence_summary,
            "explanation": d.explanation,
            "verification_status": d.verification_status,
            "before_asset_id": d.before_asset_id,
            "after_asset_id": d.after_asset_id,
            "assessed_at": d.assessed_at.isoformat(),
            "is_demo": d.is_demo,
        }
        for d in rows
    ]


@router.post("/damage-assessments", status_code=status.HTTP_201_CREATED)
def create_damage_assessment(
    payload: DamageAssessmentCreate,
    actor: str = Depends(require_operator_access),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    mission = db.get(Mission, payload.mission_id)
    if mission is None:
        raise HTTPException(status_code=404, detail="Mission not found.")
    dmg = DamageAssessment(
        mission_id=payload.mission_id,
        asset_id=payload.asset_id,
        detection_id=payload.detection_id,
        target_type=payload.target_type,
        severity=payload.severity,
        confidence=payload.confidence,
        latitude=payload.latitude,
        longitude=payload.longitude,
        evidence_summary=payload.evidence_summary,
        explanation=payload.explanation,
        verification_status=payload.verification_status,
        before_asset_id=payload.before_asset_id,
        after_asset_id=payload.after_asset_id,
        is_demo=mission.is_demo,
    )
    db.add(dmg)
    record_audit_event(
        db,
        actor=actor,
        action="damage.create",
        resource_type="damage_assessment",
        resource_id=dmg.id,
        detail=f"{dmg.target_type} rated {dmg.severity} ({dmg.verification_status})",
    )
    db.commit()
    return {"id": dmg.id, "severity": dmg.severity, "verification_status": dmg.verification_status}
