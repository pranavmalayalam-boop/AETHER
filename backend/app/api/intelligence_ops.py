import json

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.orchestrator import run_agentic_workflow
from app.core.config import get_settings
from app.core.security import require_operator_access
from app.db.base import (
    AgentExecution,
    AuditLog,
    DamageAssessment,
    Detection,
    EmergencyResource,
    Facility,
    GeoreferenceRecord,
    Mission,
    NavICPositionRecord,
    NavICReceiver,
    ProcessingJob,
    ResourceAssignment,
    RiskAssessment,
    RoadSegment,
)
from app.db.session import check_database_connectivity, get_db
from app.navic.geodesy import geodesic_distance_meters
from app.navic.rinex import RinexParseError
from app.navic.serial_reader import list_serial_ports
from app.navic.service import (
    ISRO_NAVIC_REFERENCE_URL,
    evaluate_navic_accuracy,
    import_nmea_log,
    import_rinex_log,
    record_manual_coordinate,
)
from app.schemas.api import (
    AssignmentCreate,
    AssignmentStatusUpdate,
    GeoreferenceProjectRequest,
    NavICManualPositionRequest,
    NavICNmeaImportRequest,
    NavICRinexImportRequest,
    ResourceCreate,
    ResourceUpdate,
)
from app.services.audit import record_audit_event
from app.services.exports import (
    export_detections_csv,
    export_detections_geojson,
    generate_mission_report,
    validate_geojson_payload,
)
from app.services.georeferencing import GeoreferenceInput, project_image_point_to_ground
from app.services.queue import JobQueueService
from app.services.resource_planner import evaluate_route_status, plan_resource_deployments
from app.services.storage import StorageService

router = APIRouter(prefix="/api", tags=["intelligence-ops"])


@router.get("/navic/status")
def get_navic_status(db: Session = Depends(get_db)) -> dict[str, object]:
    receivers = db.execute(select(NavICReceiver)).scalars().all()
    ports = list_serial_ports()
    return {
        "designated_constellation": "NavIC / IRNSS (ISRO)",
        "reference_url": ISRO_NAVIC_REFERENCE_URL,
        "browser_geolocation_enabled": False,
        "hardware_serial_ports": ports,
        "receivers": [
            {
                "id": r.id,
                "receiver_code": r.receiver_code,
                "model": r.model,
                "navigation_system": r.navigation_system,
                "connection_mode": r.connection_mode,
                "status": r.status,
                "last_seen_at": r.last_seen_at.isoformat() if r.last_seen_at else None,
                "is_demo": r.is_demo,
            }
            for r in receivers
        ],
    }


@router.get("/navic/records")
def list_navic_records(
    mission_id: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> list[dict[str, object]]:
    stmt = select(NavICPositionRecord).order_by(NavICPositionRecord.recorded_at.desc())
    if mission_id:
        stmt = stmt.where(NavICPositionRecord.mission_id == mission_id)
    rows = db.execute(stmt).scalars().all()
    return [
        {
            "id": r.id,
            "mission_id": r.mission_id,
            "receiver_id": r.receiver_id,
            "navigation_system": r.navigation_system,
            "talker_id": r.talker_id,
            "sentence_type": r.sentence_type,
            "latitude": r.latitude,
            "longitude": r.longitude,
            "altitude_m": r.altitude_m,
            "recorded_at": r.recorded_at.isoformat(),
            "fix_status": r.fix_status,
            "satellites_used": r.satellites_used,
            "hdop": r.hdop,
            "position_uncertainty_m": r.position_uncertainty_m,
            "crs": r.crs,
            "provenance": r.provenance,
            "import_method": r.import_method,
            "validation_status": r.validation_status,
            "signal_info": json.loads(r.signal_info_json or "{}"),
            "is_demo": r.is_demo,
        }
        for r in rows
    ]


@router.post("/navic/import-nmea", status_code=status.HTTP_201_CREATED)
def import_navic_nmea_endpoint(
    payload: NavICNmeaImportRequest,
    actor: str = Depends(require_operator_access),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    if db.get(Mission, payload.mission_id) is None:
        raise HTTPException(status_code=404, detail="Mission not found.")
    result = import_nmea_log(
        db,
        mission_id=payload.mission_id,
        content=payload.content,
        receiver_code=payload.receiver_code,
        receiver_model=payload.receiver_model,
        is_demo=False,
    )
    record_audit_event(
        db,
        actor=actor,
        action="navic.import_nmea",
        resource_type="navic_position_record",
        resource_id=payload.mission_id,
        detail=f"Imported {result['imported_count']} NavIC fix(es), rejected {result['rejected_non_navic']} non-NavIC",
    )
    db.commit()
    return result


@router.post("/navic/import-rinex", status_code=status.HTTP_201_CREATED)
def import_navic_rinex_endpoint(
    payload: NavICRinexImportRequest,
    actor: str = Depends(require_operator_access),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    if db.get(Mission, payload.mission_id) is None:
        raise HTTPException(status_code=404, detail="Mission not found.")
    try:
        result = import_rinex_log(
            db,
            mission_id=payload.mission_id,
            content=payload.content,
            file_kind=payload.file_kind,
            receiver_code=payload.receiver_code,
        )
    except RinexParseError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    record_audit_event(
        db,
        actor=actor,
        action="navic.import_rinex",
        resource_type="navic_position_record",
        resource_id=payload.mission_id,
        detail=f"Parsed RINEX {payload.file_kind} log",
    )
    db.commit()
    return result


@router.post("/navic/manual", status_code=status.HTTP_201_CREATED)
def add_manual_coordinate_endpoint(
    payload: NavICManualPositionRequest,
    actor: str = Depends(require_operator_access),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    if db.get(Mission, payload.mission_id) is None:
        raise HTTPException(status_code=404, detail="Mission not found.")
    rec = record_manual_coordinate(
        db,
        mission_id=payload.mission_id,
        latitude=payload.latitude,
        longitude=payload.longitude,
        altitude_m=payload.altitude_m,
        note=payload.note,
    )
    record_audit_event(
        db,
        actor=actor,
        action="navic.manual_coordinate",
        resource_type="navic_position_record",
        resource_id=rec.id,
        detail="Recorded manual coordinate entry (labelled MANUAL, non-NavIC)",
    )
    db.commit()
    return {"id": rec.id, "provenance": rec.provenance, "navigation_system": rec.navigation_system}


@router.get("/navic/accuracy/{mission_id}")
def get_navic_accuracy(mission_id: str, db: Session = Depends(get_db)) -> dict[str, object]:
    if db.get(Mission, mission_id) is None:
        raise HTTPException(status_code=404, detail="Mission not found.")
    report = evaluate_navic_accuracy(db, mission_id)
    db.commit()
    return report


@router.get("/georeference")
def list_georeference_records(
    mission_id: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> list[dict[str, object]]:
    stmt = select(GeoreferenceRecord).order_by(GeoreferenceRecord.timestamp.desc())
    if mission_id:
        stmt = stmt.where(GeoreferenceRecord.mission_id == mission_id)
    rows = db.execute(stmt).scalars().all()
    return [
        {
            "id": g.id,
            "mission_id": g.mission_id,
            "asset_id": g.asset_id,
            "navic_record_id": g.navic_record_id,
            "latitude": g.latitude,
            "longitude": g.longitude,
            "altitude_m": g.altitude_m,
            "gsd_m_per_px": g.gsd_m_per_px,
            "coordinate_source": g.coordinate_source,
            "georeferencing_method": g.georeferencing_method,
            "position_uncertainty_m": g.position_uncertainty_m,
            "metadata_completeness": g.metadata_completeness,
            "reference_latitude": g.reference_latitude,
            "reference_longitude": g.reference_longitude,
            "positional_error_m": g.positional_error_m,
            "timestamp": g.timestamp.isoformat(),
            "is_demo": g.is_demo,
        }
        for g in rows
    ]


@router.post("/georeference/project", status_code=status.HTTP_201_CREATED)
def project_georeference_endpoint(
    payload: GeoreferenceProjectRequest,
    actor: str = Depends(require_operator_access),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    mission = db.get(Mission, payload.mission_id)
    if mission is None:
        raise HTTPException(status_code=404, detail="Mission not found.")

    navic_rec = None
    if payload.navic_record_id:
        navic_rec = db.get(NavICPositionRecord, payload.navic_record_id)
    else:
        navic_rec = db.execute(
            select(NavICPositionRecord)
            .where(NavICPositionRecord.mission_id == payload.mission_id)
            .order_by(NavICPositionRecord.recorded_at.desc())
            .limit(1)
        ).scalar_one_or_none()

    proj = project_image_point_to_ground(
        GeoreferenceInput(
            navic_latitude=navic_rec.latitude if navic_rec else None,
            navic_longitude=navic_rec.longitude if navic_rec else None,
            navic_altitude_m=navic_rec.altitude_m if navic_rec else None,
            navic_provenance=navic_rec.provenance if navic_rec else "unknown",
            navic_uncertainty_m=navic_rec.position_uncertainty_m if navic_rec else None,
            pixel_x=payload.pixel_x,
            pixel_y=payload.pixel_y,
            image_width_px=payload.image_width_px,
            image_height_px=payload.image_height_px,
            focal_length_mm=payload.focal_length_mm,
            sensor_width_mm=payload.sensor_width_mm,
            yaw_deg=payload.yaw_deg,
            pitch_deg=payload.pitch_deg,
            gsd_m_per_px=payload.gsd_m_per_px,
        )
    )

    err_m = None
    if (
        proj.latitude is not None
        and proj.longitude is not None
        and payload.reference_latitude is not None
        and payload.reference_longitude is not None
    ):
        err_m = round(
            geodesic_distance_meters(
                proj.latitude,
                proj.longitude,
                payload.reference_latitude,
                payload.reference_longitude,
            )["distance_m"],
            3,
        )

    rec = GeoreferenceRecord(
        mission_id=payload.mission_id,
        asset_id=payload.asset_id,
        navic_record_id=navic_rec.id if navic_rec else None,
        latitude=proj.latitude,
        longitude=proj.longitude,
        altitude_m=proj.altitude_m,
        camera_pitch_deg=payload.pitch_deg,
        camera_yaw_deg=payload.yaw_deg,
        focal_length_mm=payload.focal_length_mm,
        sensor_width_mm=payload.sensor_width_mm,
        gsd_m_per_px=proj.gsd_m_per_px,
        image_width_px=payload.image_width_px,
        image_height_px=payload.image_height_px,
        coordinate_source=proj.coordinate_source,
        georeferencing_method=proj.georeferencing_method,
        position_uncertainty_m=proj.position_uncertainty_m,
        metadata_completeness=proj.metadata_completeness,
        reference_latitude=payload.reference_latitude,
        reference_longitude=payload.reference_longitude,
        positional_error_m=err_m,
        is_demo=mission.is_demo,
    )
    db.add(rec)
    record_audit_event(
        db,
        actor=actor,
        action="georeference.project",
        resource_type="georeference_record",
        resource_id=rec.id,
        detail=f"Method={rec.georeferencing_method}, completeness={rec.metadata_completeness}",
    )
    db.commit()
    return {
        "id": rec.id,
        "latitude": rec.latitude,
        "longitude": rec.longitude,
        "coordinate_source": rec.coordinate_source,
        "georeferencing_method": rec.georeferencing_method,
        "position_uncertainty_m": rec.position_uncertainty_m,
        "metadata_completeness": rec.metadata_completeness,
        "positional_error_m": rec.positional_error_m,
    }


@router.get("/geospatial/layers")
def get_geospatial_layers(
    mission_id: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    m_filter_det = [Detection.mission_id == mission_id] if mission_id else []
    m_filter_dmg = [DamageAssessment.mission_id == mission_id] if mission_id else []
    m_filter_fac = [Facility.mission_id == mission_id] if mission_id else []
    m_filter_rd = [RoadSegment.mission_id == mission_id] if mission_id else []
    m_filter_rsk = [RiskAssessment.mission_id == mission_id] if mission_id else []

    detections = db.execute(select(Detection).where(*m_filter_det)).scalars().all()
    damages = db.execute(select(DamageAssessment).where(*m_filter_dmg)).scalars().all()
    facilities = db.execute(select(Facility).where(*m_filter_fac)).scalars().all()
    roads = db.execute(select(RoadSegment).where(*m_filter_rd)).scalars().all()
    risks = db.execute(select(RiskAssessment).where(*m_filter_rsk)).scalars().all()
    resources = db.execute(select(EmergencyResource)).scalars().all()

    return {
        "detections": [
            {
                "id": d.id,
                "object_class": d.object_class,
                "confidence": d.confidence,
                "damage_category": d.damage_category,
                "latitude": d.latitude,
                "longitude": d.longitude,
                "provenance": d.provenance,
                "is_demo": d.is_demo,
            }
            for d in detections
            if d.latitude is not None and d.longitude is not None
        ],
        "damages": [
            {
                "id": dm.id,
                "target_type": dm.target_type,
                "severity": dm.severity,
                "latitude": dm.latitude,
                "longitude": dm.longitude,
                "verification_status": dm.verification_status,
                "is_demo": dm.is_demo,
            }
            for dm in damages
            if dm.latitude is not None and dm.longitude is not None
        ],
        "facilities": [
            {
                "id": f.id,
                "name": f.name,
                "facility_type": f.facility_type,
                "latitude": f.latitude,
                "longitude": f.longitude,
                "operational_status": f.operational_status,
                "capacity": f.capacity,
            }
            for f in facilities
        ],
        "roads": [
            {
                "id": r.id,
                "name": r.name,
                "start_lat": r.start_lat,
                "start_lon": r.start_lon,
                "end_lat": r.end_lat,
                "end_lon": r.end_lon,
                "accessibility_status": r.accessibility_status,
                "verified_source": r.verified_source,
            }
            for r in roads
        ],
        "risk_zones": [
            {
                "id": rk.id,
                "zone_name": rk.zone_name,
                "priority_score": rk.priority_score,
                "priority_category": rk.priority_category,
                "latitude": rk.latitude,
                "longitude": rk.longitude,
                "recommended_action": rk.recommended_action,
            }
            for rk in risks
        ],
        "resources": [
            {
                "id": res.id,
                "name": res.name,
                "resource_type": res.resource_type,
                "quantity_available": res.quantity_available,
                "latitude": res.latitude,
                "longitude": res.longitude,
            }
            for res in resources
        ],
    }


@router.post("/agents/run/{mission_id}")
def run_agents_for_mission(
    mission_id: str,
    actor: str = Depends(require_operator_access),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    if db.get(Mission, mission_id) is None:
        raise HTTPException(status_code=404, detail="Mission not found.")

    job = ProcessingJob(
        mission_id=mission_id,
        job_type="full_agent_pipeline",
        status="queued",
        progress_pct=0,
        current_stage="queued",
    )
    db.add(job)
    db.flush()

    summary = run_agentic_workflow(db, mission_id=mission_id, job=job)
    record_audit_event(
        db,
        actor=actor,
        action="agents.run_pipeline",
        resource_type="mission",
        resource_id=mission_id,
        detail="Executed 7-agent workflow synchronously in deterministic mode.",
    )
    db.commit()
    return {"job_id": job.id, "status": job.status, "summary": summary}


@router.get("/agents/executions")
def list_agent_executions(
    mission_id: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> list[dict[str, object]]:
    stmt = select(AgentExecution).order_by(AgentExecution.created_at.desc(), AgentExecution.step_order.asc())
    if mission_id:
        stmt = stmt.where(AgentExecution.mission_id == mission_id)
    rows = db.execute(stmt.limit(100)).scalars().all()
    return [
        {
            "id": a.id,
            "mission_id": a.mission_id,
            "job_id": a.job_id,
            "agent_name": a.agent_name,
            "step_order": a.step_order,
            "depends_on": json.loads(a.depends_on_json or "[]"),
            "status": a.status,
            "execution_mode": a.execution_mode,
            "input_summary": json.loads(a.input_summary_json or "{}"),
            "output_summary": json.loads(a.output_summary_json or "{}"),
            "evidence_refs": json.loads(a.evidence_refs_json or "[]"),
            "confidence": a.confidence,
            "error_message": a.error_message,
            "started_at": a.started_at.isoformat() if a.started_at else None,
            "completed_at": a.completed_at.isoformat() if a.completed_at else None,
        }
        for a in rows
    ]


@router.get("/jobs")
def list_processing_jobs(
    mission_id: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> list[dict[str, object]]:
    stmt = select(ProcessingJob).order_by(ProcessingJob.created_at.desc())
    if mission_id:
        stmt = stmt.where(ProcessingJob.mission_id == mission_id)
    rows = db.execute(stmt.limit(50)).scalars().all()
    return [
        {
            "id": j.id,
            "mission_id": j.mission_id,
            "job_type": j.job_type,
            "status": j.status,
            "progress_pct": j.progress_pct,
            "current_stage": j.current_stage,
            "attempts": j.attempts,
            "error_message": j.error_message,
            "result_summary": json.loads(j.result_summary_json or "{}"),
            "created_at": j.created_at.isoformat(),
            "completed_at": j.completed_at.isoformat() if j.completed_at else None,
        }
        for j in rows
    ]


@router.get("/risk/{mission_id}")
def list_risk_assessments(mission_id: str, db: Session = Depends(get_db)) -> list[dict[str, object]]:
    rows = db.execute(
        select(RiskAssessment)
        .where(RiskAssessment.mission_id == mission_id)
        .order_by(RiskAssessment.priority_score.desc())
    ).scalars().all()
    return [
        {
            "id": r.id,
            "mission_id": r.mission_id,
            "zone_name": r.zone_name,
            "latitude": r.latitude,
            "longitude": r.longitude,
            "priority_score": r.priority_score,
            "priority_category": r.priority_category,
            "factor_breakdown": json.loads(r.factor_breakdown_json or "{}"),
            "supporting_evidence": r.supporting_evidence,
            "explanation": r.explanation,
            "recommended_action": r.recommended_action,
            "confidence": r.confidence,
            "assessed_at": r.assessed_at.isoformat(),
            "is_demo": r.is_demo,
        }
        for r in rows
    ]


@router.get("/resources")
def list_resources(db: Session = Depends(get_db)) -> list[dict[str, object]]:
    rows = db.execute(select(EmergencyResource).order_by(EmergencyResource.name.asc())).scalars().all()
    return [
        {
            "id": r.id,
            "name": r.name,
            "resource_type": r.resource_type,
            "quantity_total": r.quantity_total,
            "quantity_available": r.quantity_available,
            "base_location_name": r.base_location_name,
            "latitude": r.latitude,
            "longitude": r.longitude,
            "status": r.status,
            "is_demo": r.is_demo,
        }
        for r in rows
    ]


@router.post("/resources", status_code=status.HTTP_201_CREATED)
def create_resource(
    payload: ResourceCreate,
    actor: str = Depends(require_operator_access),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    res = EmergencyResource(
        name=payload.name,
        resource_type=payload.resource_type,
        quantity_total=payload.quantity_total,
        quantity_available=payload.quantity_total,
        base_location_name=payload.base_location_name,
        latitude=payload.latitude,
        longitude=payload.longitude,
        status="available",
        is_demo=False,
    )
    db.add(res)
    record_audit_event(
        db,
        actor=actor,
        action="resource.create",
        resource_type="emergency_resource",
        resource_id=res.id,
        detail=f"Registered {res.quantity_total}x {res.name}",
    )
    db.commit()
    return {"id": res.id, "name": res.name}


@router.patch("/resources/{resource_id}")
def update_resource(
    resource_id: str,
    payload: ResourceUpdate,
    actor: str = Depends(require_operator_access),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    res = db.get(EmergencyResource, resource_id)
    if res is None:
        raise HTTPException(status_code=404, detail="Resource not found.")
    if payload.quantity_available is not None:
        if payload.quantity_available > res.quantity_total:
            raise HTTPException(status_code=400, detail="Available quantity cannot exceed total quantity.")
        res.quantity_available = payload.quantity_available
    if payload.status is not None:
        res.status = payload.status
    db.commit()
    return {"id": res.id, "quantity_available": res.quantity_available, "status": res.status}


@router.get("/resources/assignments")
def list_assignments(
    mission_id: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> list[dict[str, object]]:
    stmt = select(ResourceAssignment).order_by(ResourceAssignment.assigned_at.desc())
    if mission_id:
        stmt = stmt.where(ResourceAssignment.mission_id == mission_id)
    rows = db.execute(stmt).scalars().all()
    resources = {r.id: r for r in db.execute(select(EmergencyResource)).scalars().all()}
    return [
        {
            "id": a.id,
            "mission_id": a.mission_id,
            "resource_id": a.resource_id,
            "resource_name": resources[a.resource_id].name if a.resource_id in resources else a.resource_id,
            "resource_type": resources[a.resource_id].resource_type if a.resource_id in resources else "unknown",
            "risk_assessment_id": a.risk_assessment_id,
            "quantity_assigned": a.quantity_assigned,
            "target_location_name": a.target_location_name,
            "target_latitude": a.target_latitude,
            "target_longitude": a.target_longitude,
            "distance_km": a.distance_km,
            "route_status": a.route_status,
            "route_geojson": json.loads(a.route_geojson or "{}"),
            "rationale": a.rationale,
            "deployment_status": a.deployment_status,
            "assigned_at": a.assigned_at.isoformat(),
            "is_demo": a.is_demo,
        }
        for a in rows
    ]


@router.post("/resources/assignments", status_code=status.HTTP_201_CREATED)
def assign_resource_manual(
    payload: AssignmentCreate,
    actor: str = Depends(require_operator_access),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    mission = db.get(Mission, payload.mission_id)
    resource = db.get(EmergencyResource, payload.resource_id)
    if mission is None or resource is None:
        raise HTTPException(status_code=404, detail="Mission or resource not found.")
    if payload.quantity_assigned > resource.quantity_available:
        raise HTTPException(status_code=400, detail="Insufficient available resource quantity.")

    roads = db.execute(select(RoadSegment).where(RoadSegment.mission_id == payload.mission_id)).scalars().all()
    route_status = evaluate_route_status(roads)
    dist_km = round(
        geodesic_distance_meters(
            resource.latitude, resource.longitude, payload.target_latitude, payload.target_longitude
        )["distance_m"]
        / 1000.0,
        2,
    )
    resource.quantity_available -= payload.quantity_assigned
    resource.status = "deployed" if resource.quantity_available == 0 else "partially_deployed"

    asn = ResourceAssignment(
        mission_id=payload.mission_id,
        resource_id=payload.resource_id,
        risk_assessment_id=payload.risk_assessment_id,
        quantity_assigned=payload.quantity_assigned,
        target_location_name=payload.target_location_name,
        target_latitude=payload.target_latitude,
        target_longitude=payload.target_longitude,
        distance_km=dist_km,
        route_status=route_status,
        route_geojson=json.dumps(
            {
                "type": "Feature",
                "geometry": {
                    "type": "LineString",
                    "coordinates": [
                        [resource.longitude, resource.latitude],
                        [payload.target_longitude, payload.target_latitude],
                    ],
                },
            }
        ),
        rationale=f"Operator-dispatched {payload.quantity_assigned}x {resource.name} ({dist_km} km).",
        deployment_status="dispatched",
        is_demo=mission.is_demo,
    )
    db.add(asn)
    record_audit_event(
        db,
        actor=actor,
        action="resource.assign",
        resource_type="resource_assignment",
        resource_id=asn.id,
        detail=asn.rationale,
    )
    db.commit()
    return {"id": asn.id, "deployment_status": asn.deployment_status, "route_status": asn.route_status}


@router.patch("/resources/assignments/{assignment_id}")
def update_assignment_status(
    assignment_id: str,
    payload: AssignmentStatusUpdate,
    actor: str = Depends(require_operator_access),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    asn = db.get(ResourceAssignment, assignment_id)
    if asn is None:
        raise HTTPException(status_code=404, detail="Assignment not found.")
    asn.deployment_status = payload.deployment_status
    record_audit_event(
        db,
        actor=actor,
        action="resource.assignment_status",
        resource_type="resource_assignment",
        resource_id=asn.id,
        detail=f"Updated deployment_status={asn.deployment_status}",
    )
    db.commit()
    return {"id": asn.id, "deployment_status": asn.deployment_status}


@router.post("/resources/recommend/{mission_id}")
def recommend_resources(mission_id: str, db: Session = Depends(get_db)) -> list[dict[str, object]]:
    mission = db.get(Mission, mission_id)
    if mission is None:
        raise HTTPException(status_code=404, detail="Mission not found.")
    risks = db.execute(select(RiskAssessment).where(RiskAssessment.mission_id == mission_id)).scalars().all()
    resources = db.execute(select(EmergencyResource)).scalars().all()
    roads = db.execute(select(RoadSegment).where(RoadSegment.mission_id == mission_id)).scalars().all()
    planned = plan_resource_deployments(
        disaster_type=mission.disaster_type,
        risk_zones=risks,
        resources=resources,
        roads=roads,
    )
    return [
        {
            "resource_id": p.resource_id,
            "resource_name": p.resource_name,
            "resource_type": p.resource_type,
            "quantity_assigned": p.quantity_assigned,
            "target_location_name": p.target_location_name,
            "distance_km": p.distance_km,
            "route_status": p.route_status,
            "rationale": p.rationale,
        }
        for p in planned
    ]


@router.get("/exports/{mission_id}/csv")
def export_csv_endpoint(mission_id: str, db: Session = Depends(get_db)) -> Response:
    if db.get(Mission, mission_id) is None:
        raise HTTPException(status_code=404, detail="Mission not found.")
    csv_body = export_detections_csv(db, mission_id)
    return Response(
        content=csv_body,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="aether_{mission_id}_detections.csv"'},
    )


@router.get("/exports/{mission_id}/geojson")
def export_geojson_endpoint(mission_id: str, db: Session = Depends(get_db)) -> Response:
    if db.get(Mission, mission_id) is None:
        raise HTTPException(status_code=404, detail="Mission not found.")
    payload = export_detections_geojson(db, mission_id)
    if not validate_geojson_payload(payload):
        raise HTTPException(status_code=500, detail="Generated GeoJSON failed RFC 7946 validation.")
    return Response(
        content=json.dumps(payload, indent=2),
        media_type="application/geo+json; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="aether_{mission_id}_detections.geojson"'},
    )


@router.get("/exports/{mission_id}/report")
def export_report_endpoint(mission_id: str, db: Session = Depends(get_db)) -> dict[str, object]:
    try:
        return generate_mission_report(db, mission_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/system/status")
def system_status_endpoint(request: Request) -> dict[str, object]:
    settings = get_settings()
    return {
        "app_name": settings.app_name,
        "environment": settings.app_env,
        "auth_required": settings.require_api_key,
        "database": check_database_connectivity(),
        "redis_queue": JobQueueService(settings).check_redis_health(),
        "storage_configured": StorageService(settings).is_configured,
        "external_llm_configured": bool(settings.openai_api_key),
        "navic_serial_ports": list_serial_ports(),
        "client_host": request.client.host if request.client else "unknown",
    }


@router.get("/system/audit-logs")
def list_audit_logs(limit: int = Query(default=50, ge=1, le=200), db: Session = Depends(get_db)) -> list[dict[str, object]]:
    rows = db.execute(select(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit)).scalars().all()
    return [
        {
            "id": a.id,
            "actor": a.actor,
            "action": a.action,
            "resource_type": a.resource_type,
            "resource_id": a.resource_id,
            "status": a.status,
            "detail": a.detail,
            "created_at": a.created_at.isoformat(),
        }
        for a in rows
    ]


@router.get("/system/isro-overview")
def isro_space_overview() -> dict[str, object]:
    return {
        "disclaimer": (
            "Informational architecture overview only. AETHER does not claim official ISRO affiliation, "
            "endorsement, or direct access to restricted satellite feeds."
        ),
        "navic_reference_url": ISRO_NAVIC_REFERENCE_URL,
        "integrations": [
            {
                "name": "ISRO Disaster Management Support (DMS) Alignment",
                "role": "Structured ingestion interfaces for post-event damage mapping and rapid situational briefings.",
            },
            {
                "name": "Earth Observation & High-Resolution Optical Imagery",
                "role": "Wide-area regional damage screening, baseline land-cover comparison, and flood-extent delineation.",
            },
            {
                "name": "Synthetic Aperture Radar (SAR)",
                "role": "All-weather, day-and-night surface water & structural backscatter change detection during cloud cover.",
            },
            {
                "name": "Hyperspectral Imagery",
                "role": "Future spectral band interface for vegetation stress, water contamination, and landslide moisture mapping.",
            },
            {
                "name": "UAV Observations + NavIC Positioning",
                "role": "High-resolution sub-decimeter tactical inspection paired with ISRO NavIC receiver NMEA/RINEX logs.",
            },
        ],
    }
