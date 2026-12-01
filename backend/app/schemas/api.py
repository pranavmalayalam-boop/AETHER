from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


DisasterType = Literal["flood", "earthquake", "cyclone", "landslide", "wildfire", "other"]
PriorityLevel = Literal["critical", "high", "medium", "low"]
MissionStatus = Literal["active", "monitoring", "resolved", "archived"]
CoordinateSource = Literal["verified_navic", "imported_navic", "manual", "demo", "unknown"]
AssetType = Literal[
    "satellite_imagery",
    "uav_image",
    "uav_video",
    "historical_imagery",
    "before_after_pair",
    "geojson",
    "csv",
    "navic_log",
]
TemporalPhase = Literal["before", "during", "after", "baseline", "unknown"]
ObjectClass = Literal["person", "vehicle", "building", "road", "affected_region"]
DamageSeverity = Literal["none", "low", "moderate", "severe", "destroyed", "unknown"]
ResourceType = Literal[
    "ambulance",
    "rescue_team",
    "fire_service",
    "boat",
    "medical_supplies",
    "food_water",
    "rescue_equipment",
]


class MissionCreate(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    disaster_type: DisasterType
    description: str = Field(default="", max_length=2000)
    location_name: str = Field(min_length=2, max_length=200)
    latitude: float | None = Field(default=None, ge=-90.0, le=90.0)
    longitude: float | None = Field(default=None, ge=-180.0, le=180.0)
    coordinate_source: CoordinateSource = "manual"
    priority: PriorityLevel = "high"
    started_at: datetime | None = None


class MissionUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=3, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    location_name: str | None = Field(default=None, min_length=2, max_length=200)
    latitude: float | None = Field(default=None, ge=-90.0, le=90.0)
    longitude: float | None = Field(default=None, ge=-180.0, le=180.0)
    priority: PriorityLevel | None = None
    status: MissionStatus | None = None


class SignedUploadRequest(BaseModel):
    mission_id: str = Field(min_length=3, max_length=64)
    asset_type: AssetType
    source_label: str = Field(default="User Upload", min_length=2, max_length=120)
    filename: str = Field(min_length=3, max_length=180)
    mime_type: str = Field(min_length=3, max_length=120)
    file_size_bytes: int = Field(gt=0)
    temporal_phase: TemporalPhase = "during"
    width_px: int | None = Field(default=None, gt=0)
    height_px: int | None = Field(default=None, gt=0)
    duration_sec: float | None = Field(default=None, gt=0)


class DetectionCreate(BaseModel):
    mission_id: str = Field(min_length=3, max_length=64)
    asset_id: str | None = None
    object_class: ObjectClass
    confidence: float = Field(ge=0.0, le=1.0)
    bbox_x1: float = Field(ge=0.0, le=1.0)
    bbox_y1: float = Field(ge=0.0, le=1.0)
    bbox_x2: float = Field(ge=0.0, le=1.0)
    bbox_y2: float = Field(ge=0.0, le=1.0)
    latitude: float | None = Field(default=None, ge=-90.0, le=90.0)
    longitude: float | None = Field(default=None, ge=-180.0, le=180.0)
    damage_category: DamageSeverity = "unknown"
    frame_index: int | None = Field(default=None, ge=0)
    frame_timestamp_sec: float | None = Field(default=None, ge=0.0)


class DamageAssessmentCreate(BaseModel):
    mission_id: str = Field(min_length=3, max_length=64)
    asset_id: str | None = None
    detection_id: str | None = None
    target_type: Literal["building", "road", "infrastructure", "flood_impact", "other"]
    severity: DamageSeverity
    confidence: float = Field(ge=0.0, le=1.0)
    latitude: float | None = Field(default=None, ge=-90.0, le=90.0)
    longitude: float | None = Field(default=None, ge=-180.0, le=180.0)
    evidence_summary: str = Field(min_length=3, max_length=1000)
    explanation: str = Field(min_length=3, max_length=2000)
    verification_status: Literal["visual_estimation", "field_verified"] = "visual_estimation"
    before_asset_id: str | None = None
    after_asset_id: str | None = None


class NavICNmeaImportRequest(BaseModel):
    mission_id: str = Field(min_length=3, max_length=64)
    content: str = Field(min_length=6, max_length=500000)
    receiver_code: str = Field(default="NAVIC-LOG-IMPORT", min_length=2, max_length=64)
    receiver_model: str = Field(default="Imported NavIC NMEA 0183 Receiver", max_length=120)


class NavICRinexImportRequest(BaseModel):
    mission_id: str = Field(min_length=3, max_length=64)
    content: str = Field(min_length=20, max_length=1000000)
    file_kind: Literal["observation", "navigation"] = "observation"
    receiver_code: str = Field(default="NAVIC-RINEX-IMPORT", min_length=2, max_length=64)


class NavICManualPositionRequest(BaseModel):
    mission_id: str = Field(min_length=3, max_length=64)
    latitude: float = Field(ge=-90.0, le=90.0)
    longitude: float = Field(ge=-180.0, le=180.0)
    altitude_m: float | None = Field(default=None, ge=-500.0, le=50000.0)
    note: str = Field(default="", max_length=300)


class GeoreferenceProjectRequest(BaseModel):
    mission_id: str = Field(min_length=3, max_length=64)
    asset_id: str | None = None
    navic_record_id: str | None = None
    pixel_x: float | None = Field(default=None, ge=0.0)
    pixel_y: float | None = Field(default=None, ge=0.0)
    image_width_px: int | None = Field(default=None, gt=0)
    image_height_px: int | None = Field(default=None, gt=0)
    focal_length_mm: float | None = Field(default=None, gt=0.0)
    sensor_width_mm: float | None = Field(default=None, gt=0.0)
    yaw_deg: float | None = None
    pitch_deg: float | None = 0.0
    gsd_m_per_px: float | None = Field(default=None, gt=0.0)
    reference_latitude: float | None = Field(default=None, ge=-90.0, le=90.0)
    reference_longitude: float | None = Field(default=None, ge=-180.0, le=180.0)


class ResourceCreate(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    resource_type: ResourceType
    quantity_total: int = Field(gt=0, le=100000)
    base_location_name: str = Field(min_length=2, max_length=200)
    latitude: float = Field(ge=-90.0, le=90.0)
    longitude: float = Field(ge=-180.0, le=180.0)


class ResourceUpdate(BaseModel):
    quantity_available: int | None = Field(default=None, ge=0)
    status: Literal["available", "partially_deployed", "deployed", "maintenance"] | None = None


class AssignmentCreate(BaseModel):
    mission_id: str = Field(min_length=3, max_length=64)
    resource_id: str = Field(min_length=3, max_length=64)
    risk_assessment_id: str | None = None
    quantity_assigned: int = Field(gt=0)
    target_location_name: str = Field(min_length=2, max_length=200)
    target_latitude: float = Field(ge=-90.0, le=90.0)
    target_longitude: float = Field(ge=-180.0, le=180.0)


class AssignmentStatusUpdate(BaseModel):
    deployment_status: Literal["recommended", "dispatched", "en_route", "on_site", "completed", "cancelled"]
