import math
from dataclasses import dataclass

from geographiclib.geodesic import Geodesic


@dataclass(frozen=True)
class GeoreferenceInput:
    navic_latitude: float | None
    navic_longitude: float | None
    navic_altitude_m: float | None
    navic_provenance: str
    navic_uncertainty_m: float | None
    pixel_x: float | None
    pixel_y: float | None
    image_width_px: int | None
    image_height_px: int | None
    focal_length_mm: float | None
    sensor_width_mm: float | None
    yaw_deg: float | None
    pitch_deg: float | None = 0.0
    roll_deg: float | None = 0.0
    gsd_m_per_px: float | None = None
    ground_elevation_m: float = 0.0


@dataclass(frozen=True)
class GeoreferenceOutput:
    latitude: float | None
    longitude: float | None
    altitude_m: float | None
    gsd_m_per_px: float | None
    coordinate_source: str
    georeferencing_method: str
    position_uncertainty_m: float | None
    metadata_completeness: str


def compute_gsd_m_per_px(
    *,
    agl_altitude_m: float,
    focal_length_mm: float,
    sensor_width_mm: float,
    image_width_px: int,
) -> float:
    """Compute nadir ground sampling distance (meters/pixel) from pinhole camera optics."""
    if agl_altitude_m <= 0 or focal_length_mm <= 0 or sensor_width_mm <= 0 or image_width_px <= 0:
        raise ValueError("Altitude, focal length, sensor width, and image width must be positive.")
    return (agl_altitude_m * sensor_width_mm) / (focal_length_mm * image_width_px)


def project_image_point_to_ground(inp: GeoreferenceInput) -> GeoreferenceOutput:
    """
    Project a UAV/satellite image pixel to WGS84 coordinates using NavIC telemetry and camera intrinsics.
    Refuses to fabricate precise coordinates when metadata is missing.
    """
    if inp.navic_latitude is None or inp.navic_longitude is None:
        return GeoreferenceOutput(
            latitude=None,
            longitude=None,
            altitude_m=None,
            gsd_m_per_px=None,
            coordinate_source="unavailable",
            georeferencing_method="unavailable_missing_navic_fix",
            position_uncertainty_m=None,
            metadata_completeness="insufficient",
        )

    source_map = {
        "verified_navic": "verified_navic",
        "imported_navic": "verified_navic",
        "demo": "demo",
        "manual": "manual",
    }
    base_source = source_map.get(inp.navic_provenance, "estimated")

    has_pixel = inp.pixel_x is not None and inp.pixel_y is not None
    has_dims = (
        inp.image_width_px is not None
        and inp.image_width_px > 0
        and inp.image_height_px is not None
        and inp.image_height_px > 0
    )
    has_optics = (
        inp.focal_length_mm is not None
        and inp.focal_length_mm > 0
        and inp.sensor_width_mm is not None
        and inp.sensor_width_mm > 0
    )
    agl_m = (
        (inp.navic_altitude_m - inp.ground_elevation_m)
        if inp.navic_altitude_m is not None
        else None
    )

    # Check if we have full camera intrinsics + orientation for pixel projection
    if has_pixel and has_dims and inp.yaw_deg is not None and (
        inp.gsd_m_per_px is not None or (has_optics and agl_m is not None and agl_m > 0)
    ):
        gsd = (
            float(inp.gsd_m_per_px)
            if inp.gsd_m_per_px is not None
            else compute_gsd_m_per_px(
                agl_altitude_m=float(agl_m),
                focal_length_mm=float(inp.focal_length_mm),
                sensor_width_mm=float(inp.sensor_width_mm),
                image_width_px=int(inp.image_width_px),
            )
        )
        # Pixel offset relative to principal point (image center)
        dx_px = float(inp.pixel_x) - (float(inp.image_width_px) / 2.0)
        dy_px = (float(inp.image_height_px) / 2.0) - float(inp.pixel_y)

        # Account for mild camera pitch tilt (bounded to prevent tan explosion near horizon)
        pitch_rad = math.radians(max(-45.0, min(45.0, float(inp.pitch_deg or 0.0))))
        scale_pitch = 1.0 / max(0.5, math.cos(pitch_rad))

        east_local_m = dx_px * gsd
        north_local_m = dy_px * gsd * scale_pitch

        yaw_rad = math.radians(float(inp.yaw_deg))
        world_east_m = east_local_m * math.cos(yaw_rad) + north_local_m * math.sin(yaw_rad)
        world_north_m = -east_local_m * math.sin(yaw_rad) + north_local_m * math.cos(yaw_rad)

        distance_m = math.hypot(world_east_m, world_north_m)
        azimuth_deg = math.degrees(math.atan2(world_east_m, world_north_m)) % 360.0

        direct = Geodesic.WGS84.Direct(
            inp.navic_latitude,
            inp.navic_longitude,
            azimuth_deg,
            distance_m,
        )
        uncertainty = round(float(inp.navic_uncertainty_m or 12.0) + (0.05 * distance_m), 2)
        return GeoreferenceOutput(
            latitude=round(float(direct["lat2"]), 7),
            longitude=round(float(direct["lon2"]), 7),
            altitude_m=inp.ground_elevation_m,
            gsd_m_per_px=round(gsd, 5),
            coordinate_source=base_source,
            georeferencing_method="navic_pinhole_geodesic_projection",
            position_uncertainty_m=uncertainty,
            metadata_completeness="complete",
        )

    # Partial metadata: return NavIC receiver nadir position honestly marked 'partial' / 'estimated'
    nadir_uncertainty = round(float(inp.navic_uncertainty_m or 18.0) + 25.0, 2)
    return GeoreferenceOutput(
        latitude=round(inp.navic_latitude, 7),
        longitude=round(inp.navic_longitude, 7),
        altitude_m=inp.navic_altitude_m,
        gsd_m_per_px=inp.gsd_m_per_px,
        coordinate_source="demo" if base_source == "demo" else "estimated",
        georeferencing_method="navic_nadir_fallback_partial_camera_metadata",
        position_uncertainty_m=nadir_uncertainty,
        metadata_completeness="partial",
    )
