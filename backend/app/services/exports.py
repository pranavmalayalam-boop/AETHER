import csv
import io
import json

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.base import (
    AgentExecution,
    DamageAssessment,
    Detection,
    Facility,
    GeoreferenceRecord,
    Mission,
    NavICPositionRecord,
    ProcessingJob,
    ResourceAssignment,
    RiskAssessment,
    RoadSegment,
    UploadedAsset,
)
from app.navic.service import evaluate_navic_accuracy


def export_detections_csv(db: Session, mission_id: str) -> str:
    """Generate RFC 4180 CSV export for mission detections."""
    detections = db.execute(
        select(Detection).where(Detection.mission_id == mission_id).order_by(Detection.detected_at.desc())
    ).scalars().all()
    assets = {
        a.id: a
        for a in db.execute(select(UploadedAsset).where(UploadedAsset.mission_id == mission_id)).scalars().all()
    }
    georefs = {
        g.id: g
        for g in db.execute(select(GeoreferenceRecord).where(GeoreferenceRecord.mission_id == mission_id))
        .scalars()
        .all()
    }

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(
        [
            "Detection ID",
            "Mission ID",
            "Object Class",
            "Confidence",
            "Bounding Box",
            "Latitude",
            "Longitude",
            "Timestamp",
            "Source",
            "Damage Category",
            "Positioning Provenance",
        ]
    )

    for det in detections:
        asset = assets.get(det.asset_id or "")
        geo = georefs.get(det.georeference_id or "")
        bbox_str = f"[{det.bbox_x1:.4f}, {det.bbox_y1:.4f}, {det.bbox_x2:.4f}, {det.bbox_y2:.4f}]"
        source_str = asset.source_label if asset else det.model_name
        pos_prov = geo.coordinate_source if geo else ("demo" if det.is_demo else "unavailable")
        writer.writerow(
            [
                det.id,
                det.mission_id,
                det.object_class,
                f"{det.confidence:.3f}",
                bbox_str,
                f"{det.latitude:.7f}" if det.latitude is not None else "",
                f"{det.longitude:.7f}" if det.longitude is not None else "",
                det.detected_at.isoformat(),
                source_str,
                det.damage_category,
                pos_prov,
            ]
        )

    return output.getvalue()


def export_detections_geojson(db: Session, mission_id: str) -> dict[str, object]:
    """Generate a valid RFC 7946 GeoJSON FeatureCollection, omitting un-georeferenced detections."""
    detections = db.execute(
        select(Detection).where(Detection.mission_id == mission_id).order_by(Detection.detected_at.desc())
    ).scalars().all()
    assets = {
        a.id: a
        for a in db.execute(select(UploadedAsset).where(UploadedAsset.mission_id == mission_id)).scalars().all()
    }
    georefs = {
        g.id: g
        for g in db.execute(select(GeoreferenceRecord).where(GeoreferenceRecord.mission_id == mission_id))
        .scalars()
        .all()
    }

    features: list[dict[str, object]] = []
    skipped_missing_coords = 0

    for det in detections:
        if det.latitude is None or det.longitude is None:
            skipped_missing_coords += 1
            continue
        asset = assets.get(det.asset_id or "")
        geo = georefs.get(det.georeference_id or "")
        features.append(
            {
                "type": "Feature",
                "id": det.id,
                "geometry": {
                    "type": "Point",
                    "coordinates": [float(det.longitude), float(det.latitude)],
                },
                "properties": {
                    "detection_id": det.id,
                    "mission_id": det.mission_id,
                    "object_class": det.object_class,
                    "confidence": round(det.confidence, 3),
                    "bounding_box": [det.bbox_x1, det.bbox_y1, det.bbox_x2, det.bbox_y2],
                    "timestamp": det.detected_at.isoformat(),
                    "source": asset.source_label if asset else det.model_name,
                    "damage_classification": det.damage_category,
                    "positioning_method": geo.georeferencing_method if geo else (
                        "demo_reference" if det.is_demo else "mission_reference"
                    ),
                    "coordinate_source": geo.coordinate_source if geo else ("demo" if det.is_demo else "estimated"),
                },
            }
        )

    return {
        "type": "FeatureCollection",
        "metadata": {
            "mission_id": mission_id,
            "feature_count": len(features),
            "omitted_without_coordinates": skipped_missing_coords,
        },
        "features": features,
    }


def generate_mission_report(db: Session, mission_id: str) -> dict[str, object]:
    """Generate a structured intelligence report and downloadable Markdown narrative."""
    mission = db.get(Mission, mission_id)
    if mission is None:
        raise ValueError(f"Mission '{mission_id}' not found.")

    assets = db.execute(select(UploadedAsset).where(UploadedAsset.mission_id == mission_id)).scalars().all()
    detections = db.execute(select(Detection).where(Detection.mission_id == mission_id)).scalars().all()
    damages = db.execute(select(DamageAssessment).where(DamageAssessment.mission_id == mission_id)).scalars().all()
    risks = db.execute(
        select(RiskAssessment).where(RiskAssessment.mission_id == mission_id).order_by(RiskAssessment.priority_score.desc())
    ).scalars().all()
    assignments = db.execute(
        select(ResourceAssignment).where(ResourceAssignment.mission_id == mission_id)
    ).scalars().all()
    facilities = db.execute(select(Facility).where(Facility.mission_id == mission_id)).scalars().all()
    roads = db.execute(select(RoadSegment).where(RoadSegment.mission_id == mission_id)).scalars().all()
    navic_records = db.execute(
        select(NavICPositionRecord).where(NavICPositionRecord.mission_id == mission_id)
    ).scalars().all()
    jobs = db.execute(select(ProcessingJob).where(ProcessingJob.mission_id == mission_id)).scalars().all()
    agents = db.execute(select(AgentExecution).where(AgentExecution.mission_id == mission_id)).scalars().all()
    accuracy = evaluate_navic_accuracy(db, mission_id)

    class_counts: dict[str, int] = {}
    for det in detections:
        class_counts[det.object_class] = class_counts.get(det.object_class, 0) + 1

    severity_counts: dict[str, int] = {}
    for dmg in damages:
        severity_counts[dmg.severity] = severity_counts.get(dmg.severity, 0) + 1

    limitations = [
        "Visual damage assessments are automated/preliminary estimations and do not replace on-ground structural engineering inspection.",
        "Risk priority scores combine observable damage, visual people presence, and road/facility context; they are NOT verified casualty counts.",
        "Routes marked 'illustrative_unverified_road' or 'blocked_reroute' require field verification before convoy dispatch.",
    ]
    if mission.is_demo:
        limitations.insert(
            0,
            "DEMONSTRATION MISSION: Sample satellite, UAV, and NavIC datasets are clearly labelled DEMO for workflow evaluation.",
        )

    recommendations = [r.recommended_action for r in risks[:5]] or [
        "Upload georeferenced imagery and NavIC logs, then execute the 7-agent workflow."
    ]

    md_lines = [
        f"# AETHER Mission Intelligence Report — {mission.title}",
        "",
        f"- **Mission ID:** `{mission.id}` (`{mission.code}`)",
        f"- **Disaster Type:** `{mission.disaster_type}` | **Priority:** `{mission.priority}` | **Status:** `{mission.status}`",
        f"- **Location:** {mission.location_name} ({mission.latitude}, {mission.longitude}) [{mission.coordinate_source}]",
        f"- **Demo Dataset:** {'YES (Illustrative Demonstration Data)' if mission.is_demo else 'No'}",
        "",
        "## 1. Data Sources",
        *[f"- `{a.asset_type}` — {a.filename} ({a.source_label}, phase={a.temporal_phase})" for a in assets],
        "",
        "## 2. Processing Status",
        f"- Total Processing Jobs: {len(jobs)} | Agent Executions Recorded: {len(agents)}",
        "",
        "## 3. Detection Statistics",
        f"- Total Detections: {len(detections)}",
        *[f"- `{k}`: {v}" for k, v in sorted(class_counts.items())],
        "",
        "## 4. Damage Findings",
        f"- Total Assessments: {len(damages)} (all labelled visual estimation unless field-verified)",
        *[f"- `{k}`: {v}" for k, v in sorted(severity_counts.items())],
        "",
        "## 5. Priority Areas",
        *[
            f"- **{r.zone_name}** — Score `{r.priority_score}/100` (`{r.priority_category.upper()}`): {r.explanation}"
            for r in risks
        ],
        "",
        "## 6. Resource Recommendations",
        *[f"- {a.rationale}" for a in assignments],
        "",
        "## 7. Geospatial Findings",
        f"- Critical Facilities Tracked: {len(facilities)} | Road Segments Evaluated: {len(roads)}",
        "",
        "## 8. NavIC Positioning & Accuracy Evaluation",
        f"- NavIC Records: {len(navic_records)}",
        f"- Accuracy Status: {accuracy['message']}",
        f"- Methodology: {accuracy['methodology']}",
        "",
        "## 9. Limitations",
        *[f"- {lim}" for lim in limitations],
        "",
        "## 10. Recommendations",
        *[f"- {rec}" for rec in recommendations],
    ]

    return {
        "mission_id": mission.id,
        "mission_title": mission.title,
        "is_demo": mission.is_demo,
        "data_sources_count": len(assets),
        "processing_jobs_count": len(jobs),
        "detection_statistics": class_counts,
        "damage_findings": severity_counts,
        "priority_areas": [
            {
                "zone_name": r.zone_name,
                "priority_score": r.priority_score,
                "priority_category": r.priority_category,
                "recommended_action": r.recommended_action,
            }
            for r in risks
        ],
        "resource_recommendations": [
            {
                "target": a.target_location_name,
                "quantity": a.quantity_assigned,
                "distance_km": a.distance_km,
                "route_status": a.route_status,
                "rationale": a.rationale,
            }
            for a in assignments
        ],
        "geospatial_findings": {
            "facilities_count": len(facilities),
            "road_segments_count": len(roads),
        },
        "navic_positioning": {
            "records_count": len(navic_records),
            "accuracy": accuracy,
        },
        "limitations": limitations,
        "recommendations": recommendations,
        "markdown": "\n".join(md_lines),
    }


def validate_geojson_payload(payload: dict[str, object]) -> bool:
    """Validate basic RFC 7946 FeatureCollection structure."""
    if payload.get("type") != "FeatureCollection":
        return False
    features = payload.get("features")
    if not isinstance(features, list):
        return False
    for feat in features:
        if not isinstance(feat, dict) or feat.get("type") != "Feature":
            return False
        geom = feat.get("geometry")
        if not isinstance(geom, dict) or geom.get("type") != "Point":
            return False
        coords = geom.get("coordinates")
        if not isinstance(coords, list) or len(coords) != 2:
            return False
    return True
