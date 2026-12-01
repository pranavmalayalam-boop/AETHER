from geographiclib.geodesic import Geodesic
from pyproj import Transformer

_ECEF_TO_GEODETIC = Transformer.from_crs("EPSG:4978", "EPSG:4326", always_xy=True)
_GEODETIC_TO_ECEF = Transformer.from_crs("EPSG:4326", "EPSG:4978", always_xy=True)


def geodesic_distance_meters(lat1: float, lon1: float, lat2: float, lon2: float) -> dict[str, float]:
    """Compute WGS84 ellipsoid geodesic distance and forward/back azimuths via GeographicLib."""
    result = Geodesic.WGS84.Inverse(lat1, lon1, lat2, lon2)
    return {
        "distance_m": float(result["s12"]),
        "azimuth_deg": float(result["azi1"]),
        "back_azimuth_deg": float(result["azi2"]),
    }


def ecef_to_geodetic(x_m: float, y_m: float, z_m: float) -> tuple[float, float, float]:
    """Convert NavIC ECEF (X, Y, Z) meters to (latitude, longitude, ellipsoidal height m)."""
    lon, lat, alt = _ECEF_TO_GEODETIC.transform(x_m, y_m, z_m)
    return (float(lat), float(lon), float(alt))


def geodetic_to_ecef(lat: float, lon: float, alt_m: float = 0.0) -> tuple[float, float, float]:
    """Convert (latitude, longitude, height m) to ECEF (X, Y, Z) meters."""
    x_m, y_m, z_m = _GEODETIC_TO_ECEF.transform(lon, lat, alt_m)
    return (float(x_m), float(y_m), float(z_m))


def transform_coordinates(
    x: float,
    y: float,
    source_crs: str = "EPSG:4326",
    target_crs: str = "EPSG:32643",
) -> tuple[float, float]:
    """Transform coordinates between two CRS definitions using PyProj (lon/lat order for EPSG:4326)."""
    transformer = Transformer.from_crs(source_crs, target_crs, always_xy=True)
    tx, ty = transformer.transform(x, y)
    return (float(tx), float(ty))
