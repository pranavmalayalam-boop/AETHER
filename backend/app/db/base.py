from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid4().hex[:12]}"


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    """SQLAlchemy declarative base for all AETHER operational tables."""


class Mission(Base):
    __tablename__ = "missions"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: new_id("mis"))
    code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    disaster_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    location_name: Mapped[str] = mapped_column(String(200), nullable=False)
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    coordinate_source: Mapped[str] = mapped_column(String(32), nullable=False, default="manual")
    priority: Mapped[str] = mapped_column(String(16), nullable=False, default="high", index=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="active", index=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )


class UploadedAsset(Base):
    __tablename__ = "uploaded_assets"
    __table_args__ = (Index("ix_assets_mission_type", "mission_id", "asset_type"),)

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: new_id("ast"))
    mission_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("missions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    asset_type: Mapped[str] = mapped_column(String(32), nullable=False)
    source_label: Mapped[str] = mapped_column(String(120), nullable=False, default="User Upload")
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    safe_storage_key: Mapped[str] = mapped_column(String(512), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(120), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    sha256_checksum: Mapped[str] = mapped_column(String(64), nullable=False)
    width_px: Mapped[int | None] = mapped_column(Integer, nullable=True)
    height_px: Mapped[int | None] = mapped_column(Integer, nullable=True)
    duration_sec: Mapped[float | None] = mapped_column(Float, nullable=True)
    acquired_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    temporal_phase: Mapped[str] = mapped_column(String(32), nullable=False, default="during")
    metadata_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    validation_status: Mapped[str] = mapped_column(String(32), nullable=False, default="validated")
    preview_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class NavICReceiver(Base):
    __tablename__ = "navic_receivers"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: new_id("nvr"))
    receiver_code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    model: Mapped[str] = mapped_column(String(120), nullable=False)
    navigation_system: Mapped[str] = mapped_column(String(64), nullable=False, default="NavIC / IRNSS")
    connection_mode: Mapped[str] = mapped_column(String(32), nullable=False, default="nmea_log")
    serial_port: Mapped[str | None] = mapped_column(String(64), nullable=True)
    baud_rate: Mapped[int | None] = mapped_column(Integer, nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="disconnected")
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    metadata_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class NavICPositionRecord(Base):
    __tablename__ = "navic_position_records"
    __table_args__ = (Index("ix_navic_mission_time", "mission_id", "recorded_at"),)

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: new_id("nvp"))
    mission_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("missions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    receiver_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("navic_receivers.id", ondelete="SET NULL"), nullable=True
    )
    navigation_system: Mapped[str] = mapped_column(String(64), nullable=False, default="NavIC / IRNSS")
    talker_id: Mapped[str] = mapped_column(String(16), nullable=False, default="GI")
    sentence_type: Mapped[str] = mapped_column(String(32), nullable=False, default="GGA")
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    altitude_m: Mapped[float | None] = mapped_column(Float, nullable=True)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    fix_status: Mapped[str] = mapped_column(String(32), nullable=False, default="valid")
    satellites_used: Mapped[int | None] = mapped_column(Integer, nullable=True)
    signal_info_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    hdop: Mapped[float | None] = mapped_column(Float, nullable=True)
    position_uncertainty_m: Mapped[float | None] = mapped_column(Float, nullable=True)
    crs: Mapped[str] = mapped_column(String(32), nullable=False, default="EPSG:4326")
    provenance: Mapped[str] = mapped_column(String(32), nullable=False, default="imported_navic")
    import_method: Mapped[str] = mapped_column(String(32), nullable=False, default="nmea_file")
    validation_status: Mapped[str] = mapped_column(String(32), nullable=False, default="valid")
    raw_sentence: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class GeoreferenceRecord(Base):
    __tablename__ = "georeference_records"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: new_id("geo"))
    mission_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("missions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    asset_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("uploaded_assets.id", ondelete="SET NULL"), nullable=True
    )
    navic_record_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("navic_position_records.id", ondelete="SET NULL"), nullable=True
    )
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    altitude_m: Mapped[float | None] = mapped_column(Float, nullable=True)
    camera_pitch_deg: Mapped[float | None] = mapped_column(Float, nullable=True)
    camera_roll_deg: Mapped[float | None] = mapped_column(Float, nullable=True)
    camera_yaw_deg: Mapped[float | None] = mapped_column(Float, nullable=True)
    focal_length_mm: Mapped[float | None] = mapped_column(Float, nullable=True)
    sensor_width_mm: Mapped[float | None] = mapped_column(Float, nullable=True)
    gsd_m_per_px: Mapped[float | None] = mapped_column(Float, nullable=True)
    image_width_px: Mapped[int | None] = mapped_column(Integer, nullable=True)
    image_height_px: Mapped[int | None] = mapped_column(Integer, nullable=True)
    coordinate_source: Mapped[str] = mapped_column(String(32), nullable=False, default="unavailable")
    georeferencing_method: Mapped[str] = mapped_column(String(120), nullable=False, default="unprojected")
    position_uncertainty_m: Mapped[float | None] = mapped_column(Float, nullable=True)
    metadata_completeness: Mapped[str] = mapped_column(String(32), nullable=False, default="insufficient")
    reference_latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    reference_longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    positional_error_m: Mapped[float | None] = mapped_column(Float, nullable=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class Detection(Base):
    __tablename__ = "detections"
    __table_args__ = (Index("ix_detections_mission_class", "mission_id", "object_class"),)

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: new_id("det"))
    mission_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("missions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    asset_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("uploaded_assets.id", ondelete="SET NULL"), nullable=True
    )
    georeference_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("georeference_records.id", ondelete="SET NULL"), nullable=True
    )
    object_class: Mapped[str] = mapped_column(String(32), nullable=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    bbox_x1: Mapped[float] = mapped_column(Float, nullable=False)
    bbox_y1: Mapped[float] = mapped_column(Float, nullable=False)
    bbox_x2: Mapped[float] = mapped_column(Float, nullable=False)
    bbox_y2: Mapped[float] = mapped_column(Float, nullable=False)
    frame_index: Mapped[int | None] = mapped_column(Integer, nullable=True)
    frame_timestamp_sec: Mapped[float | None] = mapped_column(Float, nullable=True)
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    damage_category: Mapped[str] = mapped_column(String(32), nullable=False, default="unknown")
    provenance: Mapped[str] = mapped_column(String(32), nullable=False, default="demo_sample")
    model_name: Mapped[str] = mapped_column(String(120), nullable=False, default="deterministic-adapter")
    detected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class DamageAssessment(Base):
    __tablename__ = "damage_assessments"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: new_id("dmg"))
    mission_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("missions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    asset_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("uploaded_assets.id", ondelete="SET NULL"), nullable=True
    )
    detection_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("detections.id", ondelete="SET NULL"), nullable=True
    )
    target_type: Mapped[str] = mapped_column(String(32), nullable=False)
    severity: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    evidence_summary: Mapped[str] = mapped_column(Text, nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    verification_status: Mapped[str] = mapped_column(String(32), nullable=False, default="visual_estimation")
    before_asset_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    after_asset_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    assessed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class ProcessingJob(Base):
    __tablename__ = "processing_jobs"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: new_id("job"))
    mission_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("missions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    job_type: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="queued", index=True)
    progress_pct: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    current_stage: Mapped[str] = mapped_column(String(120), nullable=False, default="queued")
    queue_job_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    asset_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    result_summary_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class AgentExecution(Base):
    __tablename__ = "agent_executions"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: new_id("agt"))
    mission_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("missions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    job_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("processing_jobs.id", ondelete="SET NULL"), nullable=True
    )
    agent_name: Mapped[str] = mapped_column(String(64), nullable=False)
    step_order: Mapped[int] = mapped_column(Integer, nullable=False)
    depends_on_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")
    execution_mode: Mapped[str] = mapped_column(String(32), nullable=False, default="deterministic_rule")
    input_summary_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    output_summary_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    evidence_refs_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    confidence: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class RiskAssessment(Base):
    __tablename__ = "risk_assessments"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: new_id("rsk"))
    mission_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("missions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    zone_name: Mapped[str] = mapped_column(String(200), nullable=False)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    priority_score: Mapped[float] = mapped_column(Float, nullable=False, index=True)
    priority_category: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    factor_breakdown_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    supporting_evidence: Mapped[str] = mapped_column(Text, nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    recommended_action: Mapped[str] = mapped_column(Text, nullable=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False, default=0.75)
    assessed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class Facility(Base):
    __tablename__ = "facilities"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: new_id("fac"))
    mission_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("missions.id", ondelete="CASCADE"), nullable=True, index=True
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    facility_type: Mapped[str] = mapped_column(String(32), nullable=False)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    capacity: Mapped[int | None] = mapped_column(Integer, nullable=True)
    operational_status: Mapped[str] = mapped_column(String(32), nullable=False, default="operational")
    source: Mapped[str] = mapped_column(String(64), nullable=False, default="demo_dataset")
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class RoadSegment(Base):
    __tablename__ = "road_segments"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: new_id("rd"))
    mission_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("missions.id", ondelete="CASCADE"), nullable=True, index=True
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    start_lat: Mapped[float] = mapped_column(Float, nullable=False)
    start_lon: Mapped[float] = mapped_column(Float, nullable=False)
    end_lat: Mapped[float] = mapped_column(Float, nullable=False)
    end_lon: Mapped[float] = mapped_column(Float, nullable=False)
    geometry_geojson: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    accessibility_status: Mapped[str] = mapped_column(String(32), nullable=False, default="unverified")
    surface_type: Mapped[str] = mapped_column(String(64), nullable=False, default="paved")
    verified_source: Mapped[str] = mapped_column(String(64), nullable=False, default="unverified")
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class EmergencyResource(Base):
    __tablename__ = "emergency_resources"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: new_id("res"))
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    resource_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    quantity_total: Mapped[int] = mapped_column(Integer, nullable=False)
    quantity_available: Mapped[int] = mapped_column(Integer, nullable=False)
    base_location_name: Mapped[str] = mapped_column(String(200), nullable=False)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="available")
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class ResourceAssignment(Base):
    __tablename__ = "resource_assignments"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: new_id("asn"))
    mission_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("missions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    resource_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("emergency_resources.id", ondelete="CASCADE"), nullable=False, index=True
    )
    risk_assessment_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("risk_assessments.id", ondelete="SET NULL"), nullable=True
    )
    quantity_assigned: Mapped[int] = mapped_column(Integer, nullable=False)
    target_location_name: Mapped[str] = mapped_column(String(200), nullable=False)
    target_latitude: Mapped[float] = mapped_column(Float, nullable=False)
    target_longitude: Mapped[float] = mapped_column(Float, nullable=False)
    distance_km: Mapped[float] = mapped_column(Float, nullable=False)
    route_status: Mapped[str] = mapped_column(
        String(64), nullable=False, default="illustrative_unverified_road"
    )
    route_geojson: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    rationale: Mapped[str] = mapped_column(Text, nullable=False)
    deployment_status: Mapped[str] = mapped_column(String(32), nullable=False, default="recommended")
    assigned_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: new_id("aud"))
    actor: Mapped[str] = mapped_column(String(120), nullable=False)
    action: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    resource_type: Mapped[str] = mapped_column(String(64), nullable=False)
    resource_id: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="success")
    detail: Mapped[str] = mapped_column(Text, nullable=False, default="")
    ip_address: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False, index=True)
