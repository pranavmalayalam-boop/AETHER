"""NavIC (IRNSS) receiver telemetry, NMEA 0183, RINEX, and geodesy parsers."""

from app.navic.geodesy import ecef_to_geodetic, geodesic_distance_meters, geodetic_to_ecef, transform_coordinates
from app.navic.nmea import NavICNmeaMessage, parse_nmea_sentence, verify_nmea_checksum
from app.navic.rinex import (
    RinexNavRecord,
    RinexNavigationFile,
    RinexObservationFile,
    parse_rinex_navigation,
    parse_rinex_observation,
)
from app.navic.serial_reader import list_serial_ports, read_navic_nmea_batch

__all__ = [
    "NavICNmeaMessage",
    "RinexNavRecord",
    "RinexNavigationFile",
    "RinexObservationFile",
    "ecef_to_geodetic",
    "geodesic_distance_meters",
    "geodetic_to_ecef",
    "list_serial_ports",
    "parse_nmea_sentence",
    "parse_rinex_navigation",
    "parse_rinex_observation",
    "read_navic_nmea_batch",
    "transform_coordinates",
    "verify_nmea_checksum",
]
