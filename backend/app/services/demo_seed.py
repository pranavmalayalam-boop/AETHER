import hashlib
import json
from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.agents.orchestrator import run_agentic_workflow
from app.db.base import (
    DamageAssessment,
    Detection,
    EmergencyResource,
    Facility,
    GeoreferenceRecord,
    Mission,
    NavICPositionRecord,
    NavICReceiver,
    ProcessingJob,
    RoadSegment,
    UploadedAsset,
)
from app.navic.nmea import compute_nmea_checksum
from app.navic.service import evaluate_navic_accuracy, import_nmea_log

DEMO_MISSION_ID = "mis_demo_flood_india"
DEMO_MISSION_CODE = "MIS-IND-DEMO-001"


def _nmea(payload: str) -> str:
    return f"${payload}*{compute_nmea_checksum(payload)}"


def seed_demo_flood_mission(db: Session, *, reset: bool = False) -> Mission:
    """
    Create or reset the reproducible 'DEMO FLOOD RESPONSE — INDIA' mission.
    All sample data is clearly labelled DEMO and uses consistent single-source-of-truth records.
    """
    existing = db.get(Mission, DEMO_MISSION_ID)
    if existing is not None and not reset:
        return existing

    if existing is not None and reset:
        db.delete(existing)
        db.execute(delete(EmergencyResource).where(EmergencyResource.is_demo.is_(True)))
        db.execute(delete(NavICReceiver).where(NavICReceiver.is_demo.is_(True)))
        db.flush()

    now = datetime.now(timezone.utc)

    mission = Mission(
        id=DEMO_MISSION_ID,
        code=DEMO_MISSION_CODE,
        title="DEMO FLOOD RESPONSE — INDIA",
        disaster_type="flood",
        description=(
            "Illustrative Brahmaputra floodplain flood-response scenario (Guwahati–Morigaon Corridor, Assam). "
            "Combines multi-temporal satellite imagery, UAV passes, NavIC NMEA logs, and 7-agent response planning."
        ),
        location_name="Guwahati–Morigaon Floodplain, Assam, India",
        latitude=26.1855,
        longitude=91.7458,
        coordinate_source="demo",
        priority="critical",
        status="active",
        started_at=now - timedelta(hours=4),
        is_demo=True,
    )
    db.add(mission)
    db.flush()

    # Sample Multi-Source & Multi-Temporal Assets
    assets_data = [
        {
            "id": "ast_demo_sat_before",
            "asset_type": "historical_imagery",
            "source_label": "DEMO Historical EO Baseline (Pre-Flood)",
            "filename": "assam_baseline_2026_10_15.tif",
            "mime_type": "image/tiff",
            "file_size_bytes": 4_200_000,
            "width_px": 2048,
            "height_px": 2048,
            "temporal_phase": "before",
            "acquired_at": now - timedelta(days=30),
        },
        {
            "id": "ast_demo_sat_during",
            "asset_type": "satellite_imagery",
            "source_label": "DEMO EO/SAR Flood Extent Sample",
            "filename": "assam_flood_extent_2026_12_01.tif",
            "mime_type": "image/tiff",
            "file_size_bytes": 5_640_000,
            "width_px": 2048,
            "height_px": 2048,
            "temporal_phase": "during",
            "acquired_at": now - timedelta(hours=3),
        },
        {
            "id": "ast_demo_uav_img",
            "asset_type": "uav_image",
            "source_label": "DEMO UAV Optical Pass #1",
            "filename": "uav_morigaon_pass01_frame.png",
            "mime_type": "image/png",
            "file_size_bytes": 1_850_000,
            "width_px": 1280,
            "height_px": 720,
            "temporal_phase": "during",
            "acquired_at": now - timedelta(hours=2),
        },
        {
            "id": "ast_demo_uav_vid",
            "asset_type": "uav_video",
            "source_label": "DEMO UAV Aerial Video Clip",
            "filename": "uav_embankment_survey.mp4",
            "mime_type": "video/mp4",
            "file_size_bytes": 18_400_000,
            "width_px": 1280,
            "height_px": 720,
            "duration_sec": 42.0,
            "temporal_phase": "during",
            "acquired_at": now - timedelta(hours=1, minutes=45),
        },
    ]

    for a in assets_data:
        db.add(
            UploadedAsset(
                id=a["id"],
                mission_id=mission.id,
                asset_type=a["asset_type"],
                source_label=a["source_label"],
                filename=a["filename"],
                safe_storage_key=f"missions/{mission.id}/{a['id']}/{a['filename']}",
                mime_type=a["mime_type"],
                file_size_bytes=a["file_size_bytes"],
                sha256_checksum=hashlib.sha256(a["filename"].encode("utf-8")).hexdigest(),
                width_px=a.get("width_px"),
                height_px=a.get("height_px"),
                duration_sec=a.get("duration_sec"),
                acquired_at=a["acquired_at"],
                temporal_phase=a["temporal_phase"],
                metadata_json=json.dumps({"demo": True, "region": "Assam, India"}),
                validation_status="validated",
                is_demo=True,
            )
        )
    db.flush()

    # Sample NavIC NMEA 0183 log (valid GI talker + NMEA 4.11 sysID=4 IRNSS)
    nmea_sample = "\n".join(
        [
            _nmea("GNGSA,A,3,01,02,03,04,05,06,,,,,,,1.6,0.9,1.3,4"),
            _nmea("GIGGA,053015.00,2611.1300,N,09144.7480,E,1,06,0.9,145.0,M,0.0,M,,"),
            _nmea("GIGGA,053115.00,2612.2400,N,09147.1200,E,1,07,0.8,148.0,M,0.0,M,,"),
            _nmea("GIGGA,053215.00,2610.5600,N,09152.3800,E,1,06,1.1,142.0,M,0.0,M,,"),
        ]
    )
    nmea_res = import_nmea_log(
        db,
        mission_id=mission.id,
        content=nmea_sample,
        receiver_code="NAVIC-DEMO-RX-01",
        receiver_model="DEMO NavIC L5/S Dual-Band Receiver",
        is_demo=True,
    )
    navic_ids: list[str] = nmea_res["record_ids"]  # type: ignore[assignment]
    navic_records = db.execute(
        select(NavICPositionRecord).where(NavICPositionRecord.id.in_(navic_ids))
    ).scalars().all()

    # Georeference records with two surveyed reference checkpoints for honest accuracy evaluation
    georef_ids: list[str] = []
    checkpoints = [
        (26.18553, 91.74584),
        (26.20405, 91.78536),
        (None, None),
    ]
    for idx, nrec in enumerate(navic_records):
        ref_lat, ref_lon = checkpoints[idx] if idx < len(checkpoints) else (None, None)
        gid = f"geo_demo_{idx+1}"
        db.add(
            GeoreferenceRecord(
                id=gid,
                mission_id=mission.id,
                asset_id="ast_demo_uav_img",
                navic_record_id=nrec.id,
                latitude=nrec.latitude,
                longitude=nrec.longitude,
                altitude_m=nrec.altitude_m,
                camera_pitch_deg=-12.0,
                camera_roll_deg=1.5,
                camera_yaw_deg=48.0,
                focal_length_mm=24.0,
                sensor_width_mm=36.0,
                gsd_m_per_px=0.085,
                image_width_px=1280,
                image_height_px=720,
                coordinate_source="demo",
                georeferencing_method="navic_pinhole_geodesic_projection",
                position_uncertainty_m=8.5,
                metadata_completeness="complete",
                reference_latitude=ref_lat,
                reference_longitude=ref_lon,
                is_demo=True,
            )
        )
        georef_ids.append(gid)
    db.flush()
    evaluate_navic_accuracy(db, mission.id)

    # Detections across Sector A (Morigaon Embankment), Sector B (Guwahati Lowlands), Sector C (Access Bridge)
    det_specs = [
        ("person", 0.91, 0.14, 0.25, 0.19, 0.38, "ast_demo_uav_img", georef_ids[0], 26.1855, 91.7458, "none", None, None),
        ("person", 0.87, 0.22, 0.28, 0.27, 0.41, "ast_demo_uav_img", georef_ids[0], 26.1862, 91.7466, "none", None, None),
        ("person", 0.84, 0.61, 0.52, 0.65, 0.64, "ast_demo_uav_vid", georef_ids[1], 26.2040, 91.7853, "none", 12, 4.0),
        ("vehicle", 0.89, 0.35, 0.48, 0.46, 0.59, "ast_demo_uav_img", georef_ids[0], 26.1848, 91.7471, "moderate", None, None),
        ("building", 0.93, 0.51, 0.18, 0.69, 0.40, "ast_demo_uav_img", georef_ids[1], 26.2045, 91.7860, "severe", None, None),
        ("building", 0.86, 0.72, 0.33, 0.88, 0.54, "ast_demo_sat_during", georef_ids[2], 26.1760, 91.8730, "destroyed", None, None),
        ("road", 0.90, 0.08, 0.68, 0.85, 0.82, "ast_demo_uav_vid", georef_ids[2], 26.1755, 91.8722, "severe", 36, 12.0),
        ("affected_region", 0.94, 0.05, 0.12, 0.92, 0.89, "ast_demo_sat_during", georef_ids[1], 26.2035, 91.7848, "severe", None, None),
    ]
    created_dets: list[Detection] = []
    for idx, spec in enumerate(det_specs, start=1):
        d = Detection(
            id=f"det_demo_{idx}",
            mission_id=mission.id,
            asset_id=spec[6],
            georeference_id=spec[7],
            object_class=spec[0],
            confidence=spec[1],
            bbox_x1=spec[2],
            bbox_y1=spec[3],
            bbox_x2=spec[4],
            bbox_y2=spec[5],
            latitude=spec[8],
            longitude=spec[9],
            damage_category=spec[10],
            frame_index=spec[11],
            frame_timestamp_sec=spec[12],
            provenance="demo_sample",
            model_name="DEMO-YOLOv8n-Flood-Adapter",
            is_demo=True,
        )
        db.add(d)
        created_dets.append(d)
    db.flush()

    # Damage assessments linked to detections & multi-temporal before/after pair
    for idx, d in enumerate(created_dets, start=1):
        if d.damage_category == "none":
            continue
        db.add(
            DamageAssessment(
                id=f"dmg_demo_{idx}",
                mission_id=mission.id,
                asset_id=d.asset_id,
                detection_id=d.id,
                target_type="flood_impact" if d.object_class == "affected_region" else d.object_class,
                severity=d.damage_category,
                confidence=round(d.confidence * 0.9, 3),
                latitude=d.latitude,
                longitude=d.longitude,
                evidence_summary=f"Multi-temporal EO & UAV comparison ({d.object_class}, conf={d.confidence:.2f}).",
                explanation=(
                    f"Visual estimation indicates {d.damage_category} flood impact relative to pre-flood baseline."
                ),
                verification_status="visual_estimation",
                before_asset_id="ast_demo_sat_before",
                after_asset_id="ast_demo_sat_during",
                is_demo=True,
            )
        )

    # Facilities & Road Network
    facilities = [
        ("fac_demo_1", "GMCH Emergency Hospital (Guwahati)", "hospital", 26.1544, 91.7695, 450, "operational"),
        ("fac_demo_2", "Dispur Relief & Evacuation Camp", "shelter", 26.1432, 91.7898, 600, "operational"),
        ("fac_demo_3", "SDRF Riverfront Helipad", "helipad", 26.1920, 91.7510, 4, "operational"),
        ("fac_demo_4", "Morigaon Primary Health Centre", "hospital", 26.2520, 92.3420, 120, "strained"),
    ]
    for fid, name, ftype, lat, lon, cap, status in facilities:
        db.add(
            Facility(
                id=fid,
                mission_id=mission.id,
                name=name,
                facility_type=ftype,
                latitude=lat,
                longitude=lon,
                capacity=cap,
                operational_status=status,
                source="demo_dataset",
                is_demo=True,
            )
        )

    roads = [
        ("rd_demo_1", "NH-27 Guwahati Bypass", 26.1544, 91.7695, 26.1855, 91.7458, "accessible", "highway", "demo_field_report"),
        ("rd_demo_2", "Brahmaputra South Embankment Rd", 26.1855, 91.7458, 26.2040, 91.7853, "partially_blocked", "paved", "uav_visual"),
        ("rd_demo_3", "Morigaon Lowland Approach", 26.2040, 91.7853, 26.1760, 91.8730, "flooded_impassable", "paved", "satellite_sar"),
        ("rd_demo_4", "North Feeder Link", 26.1920, 91.7510, 26.1755, 91.8722, "unverified", "gravel", "unverified"),
    ]
    for rid, name, slat, slon, elat, elon, acc, surf, vsrc in roads:
        db.add(
            RoadSegment(
                id=rid,
                mission_id=mission.id,
                name=name,
                start_lat=slat,
                start_lon=slon,
                end_lat=elat,
                end_lon=elon,
                geometry_geojson=json.dumps(
                    {
                        "type": "LineString",
                        "coordinates": [[slon, slat], [elon, elat]],
                    }
                ),
                accessibility_status=acc,
                surface_type=surf,
                verified_source=vsrc,
                is_demo=True,
            )
        )

    # Emergency Resources
    resources = [
        ("res_demo_1", "SDRF Inflatable Swift-Water Boat Unit", "boat", 6, 5, "Uzan Bazar Staging Dock", 26.1912, 91.7490),
        ("res_demo_2", "NDRF Urban Flood Rescue Squad", "rescue_team", 4, 4, "Khanapara Response Base", 26.1248, 91.8205),
        ("res_demo_3", "108 ALS Emergency Ambulance", "ambulance", 5, 4, "GMCH Dispatch Hub", 26.1544, 91.7695),
        ("res_demo_4", "Emergency Medical & Trauma Kits", "medical_supplies", 40, 35, "Dispur Relief Depot", 26.1432, 91.7898),
        ("res_demo_5", "Clean Water & Dry Ration Packs", "food_water", 100, 90, "Dispur Relief Depot", 26.1432, 91.7898),
        ("res_demo_6", "Fire & Dewatering Pump Tender", "fire_service", 3, 3, "Pan Bazar Fire Station", 26.1852, 91.7434),
    ]
    for resid, name, rtype, tot, avail, base_loc, lat, lon in resources:
        db.add(
            EmergencyResource(
                id=resid,
                name=name,
                resource_type=rtype,
                quantity_total=tot,
                quantity_available=avail,
                base_location_name=base_loc,
                latitude=lat,
                longitude=lon,
                status="available",
                is_demo=True,
            )
        )
    db.flush()

    job = ProcessingJob(
        id="job_demo_seed_001",
        mission_id=mission.id,
        job_type="full_agent_pipeline",
        status="queued",
        progress_pct=0,
        current_stage="initialized",
    )
    db.add(job)
    db.flush()

    run_agentic_workflow(db, mission_id=mission.id, job=job)
    db.commit()
    return mission
