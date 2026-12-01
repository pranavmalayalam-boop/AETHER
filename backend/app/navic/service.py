import json
import math
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.base import GeoreferenceRecord, NavICPositionRecord, NavICReceiver
from app.navic.geodesy import ecef_to_geodetic, geodesic_distance_meters
from app.navic.nmea import NmeaParseError, parse_nmea_sentence
from app.navic.rinex import RinexParseError, parse_rinex_navigation, parse_rinex_observation

ISRO_NAVIC_REFERENCE_URL = "https://www.isro.gov.in/ISRO_EN/SatelliteNavigationServices.html"
TARGET_MEAN_ERROR_M = 10.0


def get_or_create_receiver(
    db: Session,
    *,
    receiver_code: str,
    model: str,
    connection_mode: str,
    status: str,
    serial_port: str | None = None,
    baud_rate: int | None = None,
    is_demo: bool = False,
) -> NavICReceiver:
    existing = db.execute(
        select(NavICReceiver).where(NavICReceiver.receiver_code == receiver_code)
    ).scalar_one_or_none()
    if existing is not None:
        existing.status = status
        existing.connection_mode = connection_mode
        existing.last_seen_at = datetime.now(timezone.utc)
        db.flush()
        return existing

    receiver = NavICReceiver(
        receiver_code=receiver_code,
        model=model,
        navigation_system="NavIC / IRNSS",
        connection_mode=connection_mode,
        serial_port=serial_port,
        baud_rate=baud_rate,
        status=status,
        last_seen_at=datetime.now(timezone.utc),
        is_demo=is_demo,
    )
    db.add(receiver)
    db.flush()
    return receiver


def import_nmea_log(
    db: Session,
    *,
    mission_id: str,
    content: str,
    receiver_code: str = "NAVIC-LOG-IMPORT",
    receiver_model: str = "Imported NavIC NMEA 0183 Receiver",
    is_demo: bool = False,
) -> dict[str, object]:
    """Import NMEA 0183 sentences, accepting only NavIC/IRNSS fixes (never GPS substitutes)."""
    receiver = get_or_create_receiver(
        db,
        receiver_code=receiver_code,
        model=receiver_model,
        connection_mode="demo_dataset" if is_demo else "nmea_log",
        status="demo_only" if is_demo else "log_imported",
        is_demo=is_demo,
    )

    imported_records: list[NavICPositionRecord] = []
    rejected_non_navic = 0
    invalid_lines = 0
    navic_system_ids_seen = False

    for line in content.splitlines():
        raw = line.strip()
        if not raw or not raw.startswith("$"):
            continue
        try:
            msg = parse_nmea_sentence(raw, require_checksum=True)
        except NmeaParseError:
            invalid_lines += 1
            continue

        if msg.sentence_type in {"GSA", "GSV"} and msg.is_navic:
            navic_system_ids_seen = True

        # Enforce non-negotiable NavIC rule: never treat pure GPS ('GP') as NavIC
        if msg.talker == "GP":
            rejected_non_navic += 1
            continue

        lat = msg.parsed.get("latitude")
        lon = msg.parsed.get("longitude")
        if lat is None or lon is None:
            continue

        if not msg.is_navic and not navic_system_ids_seen:
            rejected_non_navic += 1
            continue

        hdop = msg.parsed.get("hdop")
        uncertainty = round(float(hdop) * 5.5, 2) if hdop is not None else None
        record = NavICPositionRecord(
            mission_id=mission_id,
            receiver_id=receiver.id,
            navigation_system="NavIC / IRNSS",
            talker_id=msg.talker,
            sentence_type=msg.sentence_type,
            latitude=float(lat),
            longitude=float(lon),
            altitude_m=msg.parsed.get("altitude_m"),
            recorded_at=datetime.now(timezone.utc),
            fix_status="valid" if msg.parsed.get("fix_quality", 1) else "invalid",
            satellites_used=msg.parsed.get("num_satellites"),
            signal_info_json=json.dumps(
                {
                    "talker": msg.talker,
                    "sentence_type": msg.sentence_type,
                    "is_proprietary": msg.is_proprietary,
                    "navic_constellation_confirmed": msg.is_navic or navic_system_ids_seen,
                }
            ),
            hdop=float(hdop) if hdop is not None else None,
            position_uncertainty_m=uncertainty,
            crs="EPSG:4326",
            provenance="demo" if is_demo else "imported_navic",
            import_method="demo_seed" if is_demo else "nmea_file",
            validation_status="valid",
            raw_sentence=msg.raw,
            is_demo=is_demo,
        )
        db.add(record)
        imported_records.append(record)

    db.flush()
    return {
        "receiver_id": receiver.id,
        "imported_count": len(imported_records),
        "rejected_non_navic": rejected_non_navic,
        "invalid_lines": invalid_lines,
        "record_ids": [r.id for r in imported_records],
    }


def import_rinex_log(
    db: Session,
    *,
    mission_id: str,
    content: str,
    file_kind: str = "observation",
    receiver_code: str = "NAVIC-RINEX-IMPORT",
) -> dict[str, object]:
    """Parse RINEX observation or navigation logs and record NavIC ('I') position/metadata."""
    receiver = get_or_create_receiver(
        db,
        receiver_code=receiver_code,
        model="Imported NavIC RINEX Receiver",
        connection_mode="rinex_log",
        status="log_imported",
        is_demo=False,
    )

    if file_kind == "navigation":
        nav = parse_rinex_navigation(content)
        navic_sats = [r.satellite for r in nav.records if r.satellite.startswith("I")]
        if not navic_sats and nav.constellation != "I":
            raise RinexParseError("RINEX navigation file does not contain NavIC ('I') ephemerides.")
        return {
            "receiver_id": receiver.id,
            "file_kind": "navigation",
            "version": nav.version,
            "constellation": nav.constellation,
            "navic_ephemeris_count": len(navic_sats),
            "satellites": sorted(set(navic_sats)),
            "imported_count": 0,
        }

    obs = parse_rinex_observation(content)
    navic_sats = sorted(
        {
            sat
            for epoch in obs.epochs
            for sat in epoch.satellites
            if sat.startswith("I")
        }
    )
    if not navic_sats and obs.constellation != "I" and "I" not in obs.obs_types:
        raise RinexParseError("RINEX observation file contains no NavIC ('I') constellation data.")

    imported_count = 0
    record_ids: list[str] = []
    if obs.approx_position_xyz is not None:
        lat, lon, alt = ecef_to_geodetic(*obs.approx_position_xyz)
        rec = NavICPositionRecord(
            mission_id=mission_id,
            receiver_id=receiver.id,
            navigation_system="NavIC / IRNSS (RINEX)",
            talker_id="RINEX",
            sentence_type="OBS",
            latitude=lat,
            longitude=lon,
            altitude_m=alt,
            recorded_at=datetime.now(timezone.utc),
            fix_status="valid",
            satellites_used=len(navic_sats),
            signal_info_json=json.dumps(
                {
                    "rinex_version": obs.version,
                    "marker_name": obs.marker_name,
                    "navic_satellites": navic_sats,
                    "obs_types": obs.obs_types.get("I", []),
                    "epoch_count": len(obs.epochs),
                }
            ),
            position_uncertainty_m=15.0,
            crs="EPSG:4326",
            provenance="imported_navic",
            import_method="rinex_file",
            validation_status="valid",
            is_demo=False,
        )
        db.add(rec)
        db.flush()
        imported_count = 1
        record_ids.append(rec.id)

    return {
        "receiver_id": receiver.id,
        "file_kind": "observation",
        "version": obs.version,
        "constellation": obs.constellation,
        "navic_satellites": navic_sats,
        "epoch_count": len(obs.epochs),
        "imported_count": imported_count,
        "record_ids": record_ids,
    }


def record_manual_coordinate(
    db: Session,
    *,
    mission_id: str,
    latitude: float,
    longitude: float,
    altitude_m: float | None = None,
    note: str = "",
) -> NavICPositionRecord:
    """Persist manually entered coordinates clearly labelled as MANUAL (never NavIC-derived)."""
    rec = NavICPositionRecord(
        mission_id=mission_id,
        receiver_id=None,
        navigation_system="Manual Coordinate Entry (Non-NavIC)",
        talker_id="MANUAL",
        sentence_type="MANUAL",
        latitude=latitude,
        longitude=longitude,
        altitude_m=altitude_m,
        recorded_at=datetime.now(timezone.utc),
        fix_status="estimated",
        satellites_used=None,
        signal_info_json=json.dumps({"note": note}),
        position_uncertainty_m=None,
        crs="EPSG:4326",
        provenance="manual",
        import_method="manual",
        validation_status="unverified",
        is_demo=False,
    )
    db.add(rec)
    db.flush()
    return rec


def evaluate_navic_accuracy(db: Session, mission_id: str) -> dict[str, object]:
    """Compute honest positional error metrics against independent reference coordinates."""
    rows = db.execute(
        select(GeoreferenceRecord).where(
            GeoreferenceRecord.mission_id == mission_id,
            GeoreferenceRecord.latitude.is_not(None),
            GeoreferenceRecord.longitude.is_not(None),
            GeoreferenceRecord.reference_latitude.is_not(None),
            GeoreferenceRecord.reference_longitude.is_not(None),
        )
    ).scalars().all()

    if not rows:
        return {
            "evaluated": False,
            "message": "Accuracy not evaluated — reference coordinates unavailable.",
            "evaluated_observations": 0,
            "mean_positional_error_m": None,
            "max_positional_error_m": None,
            "rmse_m": None,
            "target_threshold_m": TARGET_MEAN_ERROR_M,
            "meets_target": None,
            "isro_reference_url": ISRO_NAVIC_REFERENCE_URL,
            "methodology": (
                "WGS84 ellipsoid geodesic inverse distance (GeographicLib) between estimated "
                "coordinates and independent surveyed reference points. ISRO published standard "
                "positioning service (SPS) specification is <20 m (2-sigma); standalone NavIC "
                "cannot be assumed to meet <=10 m without empirical reference evaluation."
            ),
        }

    errors_m: list[float] = []
    for row in rows:
        dist = geodesic_distance_meters(
            float(row.latitude),
            float(row.longitude),
            float(row.reference_latitude),
            float(row.reference_longitude),
        )["distance_m"]
        row.positional_error_m = round(dist, 3)
        errors_m.append(dist)
    db.flush()

    count = len(errors_m)
    mean_err = sum(errors_m) / count
    max_err = max(errors_m)
    rmse = math.sqrt(sum(e * e for e in errors_m) / count)
    meets = mean_err <= TARGET_MEAN_ERROR_M

    return {
        "evaluated": True,
        "message": (
            f"Evaluated across {count} reference checkpoint(s): mean error {mean_err:.2f} m "
            f"({'within' if meets else 'exceeds'} {TARGET_MEAN_ERROR_M:.1f} m target)."
        ),
        "evaluated_observations": count,
        "mean_positional_error_m": round(mean_err, 3),
        "max_positional_error_m": round(max_err, 3),
        "rmse_m": round(rmse, 3),
        "target_threshold_m": TARGET_MEAN_ERROR_M,
        "meets_target": meets,
        "isro_reference_url": ISRO_NAVIC_REFERENCE_URL,
        "methodology": (
            "WGS84 ellipsoid geodesic inverse distance (GeographicLib) comparing NavIC-referenced "
            "ground projections against independent ground-control checkpoints. Per ISRO SPS specs "
            "(<20 m 2-sigma), accuracy is reported strictly from observed reference comparisons."
        ),
    }
