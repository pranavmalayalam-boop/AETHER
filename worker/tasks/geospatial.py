import geopandas as gpd
import geopy
import pyproj
import rasterio
from shapely.geometry import Point


def compute_affected_buffer_overlap(
    points_lon_lat: list[tuple[float, float]],
    facilities_lon_lat: list[tuple[float, float]],
    buffer_meters: float = 2000.0,
) -> list[int]:
    """Compute how many disaster points fall within a geodesic-approximated UTM buffer of each facility."""
    if not facilities_lon_lat:
        return []
    if not points_lon_lat:
        return [0 for _ in facilities_lon_lat]

    pts_gdf = gpd.GeoDataFrame(
        geometry=[Point(lon, lat) for lon, lat in points_lon_lat],
        crs="EPSG:4326",
    ).to_crs("EPSG:32646")
    fac_gdf = gpd.GeoDataFrame(
        geometry=[Point(lon, lat) for lon, lat in facilities_lon_lat],
        crs="EPSG:4326",
    ).to_crs("EPSG:32646")

    buffers = fac_gdf.geometry.buffer(buffer_meters)
    return [int(pts_gdf.geometry.within(buf).sum()) for buf in buffers]


def inspect_geospatial_capabilities() -> dict[str, str]:
    """Report installed geospatial library versions and verify basic geometry operations."""
    pt = Point(91.7458, 26.1855)
    gdf = gpd.GeoDataFrame({"name": ["AETHER-ASSAM-DEMO"]}, geometry=[pt], crs="EPSG:4326")
    projected = gdf.to_crs("EPSG:32646")
    assert len(projected) == 1
    return {
        "geopandas": gpd.__version__,
        "pyproj": pyproj.__version__,
        "rasterio": rasterio.__version__,
        "geopy": geopy.__version__,
    }
