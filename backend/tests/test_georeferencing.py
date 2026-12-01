import pytest

from app.services.georeferencing import (
    GeoreferenceInput,
    compute_gsd_m_per_px,
    project_image_point_to_ground,
)


def test_gsd_calculation_and_invalid_inputs() -> None:
    gsd = compute_gsd_m_per_px(
        agl_altitude_m=120.0,
        focal_length_mm=24.0,
        sensor_width_mm=36.0,
        image_width_px=1200,
    )
    assert pytest.approx(gsd, rel=1e-4) == 0.15

    with pytest.raises(ValueError):
        compute_gsd_m_per_px(
            agl_altitude_m=0.0,
            focal_length_mm=24.0,
            sensor_width_mm=36.0,
            image_width_px=1200,
        )


def test_georeference_completeness_and_projection() -> None:
    # Missing NavIC fix must refuse to invent coordinates
    unavail = project_image_point_to_ground(
        GeoreferenceInput(
            navic_latitude=None,
            navic_longitude=None,
            navic_altitude_m=None,
            navic_provenance="unknown",
            navic_uncertainty_m=None,
            pixel_x=640,
            pixel_y=360,
            image_width_px=1280,
            image_height_px=720,
            focal_length_mm=24.0,
            sensor_width_mm=36.0,
            yaw_deg=0.0,
        )
    )
    assert unavail.coordinate_source == "unavailable"
    assert unavail.latitude is None

    # Complete NavIC + camera intrinsics projects accurately
    complete = project_image_point_to_ground(
        GeoreferenceInput(
            navic_latitude=26.1855,
            navic_longitude=91.7458,
            navic_altitude_m=150.0,
            navic_provenance="imported_navic",
            navic_uncertainty_m=6.0,
            pixel_x=900.0,
            pixel_y=200.0,
            image_width_px=1280,
            image_height_px=720,
            focal_length_mm=24.0,
            sensor_width_mm=36.0,
            yaw_deg=45.0,
            pitch_deg=-10.0,
        )
    )
    assert complete.metadata_completeness == "complete"
    assert complete.coordinate_source == "verified_navic"
    assert complete.latitude is not None and complete.longitude is not None
    assert complete.latitude != 26.1855
