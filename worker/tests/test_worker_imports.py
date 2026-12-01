from tasks.geospatial import inspect_geospatial_capabilities
from tasks.vision import inspect_runtime_capabilities


def test_worker_cv_and_geospatial_capabilities() -> None:
    vision = inspect_runtime_capabilities()
    assert vision["opencv_version"]
    assert "CPUExecutionProvider" in vision["onnxruntime_providers"]

    geo = inspect_geospatial_capabilities()
    assert geo["geopandas"]
    assert geo["rasterio"]
    assert geo["pyproj"]
