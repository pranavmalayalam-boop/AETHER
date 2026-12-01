import geopandas as gpd
import geopy
import pyproj
import rasterio
from shapely.geometry import Point


def inspect_geospatial_capabilities() -> dict[str, str]:
    """Report installed geospatial library versions and verify basic geometry operations."""
    pt = Point(77.5946, 12.9716)
    gdf = gpd.GeoDataFrame({"name": ["AETHER-HQ"]}, geometry=[pt], crs="EPSG:4326")
    projected = gdf.to_crs("EPSG:32643")
    assert len(projected) == 1
    return {
        "geopandas": gpd.__version__,
        "pyproj": pyproj.__version__,
        "rasterio": rasterio.__version__,
        "geopy": geopy.__version__,
    }
