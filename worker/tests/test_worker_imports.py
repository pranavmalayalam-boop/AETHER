from pathlib import Path
import numpy as np

from tasks.geospatial import compute_affected_buffer_overlap, inspect_geospatial_capabilities
from tasks.vision import (
    DeterministicVisualInspector,
    inspect_runtime_capabilities,
    render_annotated_image,
)


def test_worker_cv_and_geospatial_capabilities(tmp_path: Path) -> None:
    vision = inspect_runtime_capabilities()
    assert vision["opencv_version"]
    assert "CPUExecutionProvider" in vision["onnxruntime_providers"]

    # Run deterministic CV inspector & annotation rendering on a synthetic frame
    frame = np.zeros((240, 320, 3), dtype=np.uint8)
    frame[40:180, 60:240] = (255, 255, 255)
    inspector = DeterministicVisualInspector()
    boxes = inspector.detect_image(frame)
    assert len(boxes) >= 1

    out_img = render_annotated_image(frame, boxes, tmp_path / "annotated.png")
    assert out_img.exists()

    geo = inspect_geospatial_capabilities()
    assert geo["geopandas"]
    assert geo["rasterio"]
    assert geo["pyproj"]

    overlaps = compute_affected_buffer_overlap(
        points_lon_lat=[(91.7458, 26.1855)],
        facilities_lon_lat=[(91.7510, 26.1920)],
        buffer_meters=2000.0,
    )
    assert overlaps == [1]
