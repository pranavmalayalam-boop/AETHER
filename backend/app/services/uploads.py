import csv
import io
import json
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.core.security import build_safe_storage_key, validate_upload_metadata
from app.db.base import UploadedAsset, new_id
from app.navic.service import import_nmea_log, import_rinex_log
from app.services.storage import StorageService


def inspect_structured_upload(asset_type: str, raw_bytes: bytes) -> dict[str, object]:
    """Extract safe summary metadata for GeoJSON, CSV, or NavIC log files."""
    if asset_type == "geojson":
        parsed = json.loads(raw_bytes.decode("utf-8"))
        features = parsed.get("features", []) if isinstance(parsed, dict) else []
        return {"geojson_type": parsed.get("type"), "feature_count": len(features)}

    if asset_type == "csv":
        text = raw_bytes.decode("utf-8")
        reader = csv.reader(io.StringIO(text))
        rows = list(reader)
        headers = rows[0] if rows else []
        return {"columns": headers[:25], "row_count": max(0, len(rows) - 1)}

    if asset_type == "navic_log":
        text = raw_bytes.decode("utf-8", errors="replace")
        line_count = len([ln for ln in text.splitlines() if ln.strip()])
        is_rinex = "RINEX VERSION / TYPE" in text
        return {"line_count": line_count, "format": "rinex" if is_rinex else "nmea_0183"}

    return {}


def register_signed_upload_asset(
    db: Session,
    *,
    mission_id: str,
    asset_type: str,
    source_label: str,
    filename: str,
    mime_type: str,
    file_size_bytes: int,
    temporal_phase: str = "during",
    acquired_at: datetime | None = None,
    width_px: int | None = None,
    height_px: int | None = None,
    duration_sec: float | None = None,
    storage_service: StorageService | None = None,
) -> tuple[UploadedAsset, dict[str, object]]:
    """Validate upload metadata, reserve a safe storage key, and issue signed upload info if configured."""
    safe_name, sha256 = validate_upload_metadata(
        asset_type=asset_type,
        filename=filename,
        mime_type=mime_type,
        file_size_bytes=file_size_bytes,
    )
    asset_id = new_id("ast")
    storage_key = build_safe_storage_key(mission_id, asset_id, safe_name)

    signed_upload: dict[str, object] = {
        "mode": "metadata_registered_no_object_storage",
        "storage_key": storage_key,
    }
    svc = storage_service or StorageService()
    if svc.is_configured:
        res = svc.create_signed_upload_url(storage_key)
        signed_upload = {
            "mode": "supabase_signed_upload",
            "storage_key": storage_key,
            "signed_url": res.get("signed_url") or res.get("signedURL") or "",
            "token": res.get("token"),
        }

    asset = UploadedAsset(
        id=asset_id,
        mission_id=mission_id,
        asset_type=asset_type,
        source_label=source_label,
        filename=safe_name,
        safe_storage_key=storage_key,
        mime_type=mime_type,
        file_size_bytes=file_size_bytes,
        sha256_checksum=sha256,
        width_px=width_px,
        height_px=height_px,
        duration_sec=duration_sec,
        acquired_at=acquired_at or datetime.now(timezone.utc),
        temporal_phase=temporal_phase,
        metadata_json=json.dumps({"upload_mode": signed_upload["mode"]}),
        validation_status="validated",
        is_demo=False,
    )
    db.add(asset)
    db.flush()
    return asset, signed_upload


def ingest_direct_file_asset(
    db: Session,
    *,
    mission_id: str,
    asset_type: str,
    source_label: str,
    filename: str,
    mime_type: str,
    raw_bytes: bytes,
    temporal_phase: str = "during",
) -> tuple[UploadedAsset, dict[str, object]]:
    """Validate and process small direct uploads (images, GeoJSON, CSV, NavIC logs) safely."""
    safe_name, sha256 = validate_upload_metadata(
        asset_type=asset_type,
        filename=filename,
        mime_type=mime_type,
        file_size_bytes=len(raw_bytes),
        head_bytes=raw_bytes[:16],
    )
    asset_id = new_id("ast")
    storage_key = build_safe_storage_key(mission_id, asset_id, safe_name)
    meta = inspect_structured_upload(asset_type, raw_bytes)

    navic_import_summary: dict[str, object] | None = None
    if asset_type == "navic_log":
        text = raw_bytes.decode("utf-8", errors="replace")
        if meta.get("format") == "rinex":
            kind = "navigation" if "NAV DATA" in text else "observation"
            navic_import_summary = import_rinex_log(db, mission_id=mission_id, content=text, file_kind=kind)
        else:
            navic_import_summary = import_nmea_log(db, mission_id=mission_id, content=text)
        meta["navic_import"] = navic_import_summary

    asset = UploadedAsset(
        id=asset_id,
        mission_id=mission_id,
        asset_type=asset_type,
        source_label=source_label,
        filename=safe_name,
        safe_storage_key=storage_key,
        mime_type=mime_type,
        file_size_bytes=len(raw_bytes),
        sha256_checksum=sha256,
        acquired_at=datetime.now(timezone.utc),
        temporal_phase=temporal_phase,
        metadata_json=json.dumps(meta),
        validation_status="validated",
        is_demo=False,
    )
    db.add(asset)
    db.flush()
    return asset, meta
