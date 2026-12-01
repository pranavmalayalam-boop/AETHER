import pytest

from app.navic.geodesy import ecef_to_geodetic, geodesic_distance_meters, geodetic_to_ecef
from app.navic.nmea import NmeaParseError, compute_nmea_checksum, parse_nmea_sentence
from app.navic.rinex import parse_rinex_navigation, parse_rinex_observation


def _with_checksum(payload: str) -> str:
    return f"${payload}*{compute_nmea_checksum(payload)}"


def test_parse_navic_gigga_and_proprietary() -> None:
    sentence = _with_checksum("GIGGA,123519.00,1258.2960,N,07735.6760,E,1,07,0.9,920.0,M,0.0,M,,")
    msg = parse_nmea_sentence(sentence)
    assert msg.is_navic is True
    assert msg.talker == "GI"
    assert msg.sentence_type == "GGA"
    assert msg.parsed["num_satellites"] == 7
    assert pytest.approx(msg.parsed["latitude"], abs=1e-4) == 12.9716
    assert pytest.approx(msg.parsed["longitude"], abs=1e-4) == 77.5946

    prop = parse_nmea_sentence(_with_checksum("PIN,NAVIC,LOCK,7"))
    assert prop.is_proprietary is True
    assert prop.is_navic is True

    with pytest.raises(NmeaParseError):
        parse_nmea_sentence("$GIGGA,123519.00*00")


def test_parse_nmea_gsa_system_id_4_navic() -> None:
    gsa = _with_checksum("GNGSA,A,3,01,02,03,04,05,,,,,,,,1.8,1.0,1.5,4")
    msg = parse_nmea_sentence(gsa)
    assert msg.is_navic is True
    assert msg.parsed["system_id"] == "4"
    assert len(msg.parsed["prns"]) == 5


def test_parse_rinex_obs_and_nav_navic() -> None:
    obs_text = (
        "     3.04           OBSERVATION DATA    I (IRNSS)           RINEX VERSION / TYPE\n"
        "AETHER_NAVIC                                                MARKER NAME\n"
        "  1344162.1000  6068650.2000  1429356.3000                  APPROX POSITION XYZ\n"
        "I    2 C5A L5A                                              SYS / # / OBS TYPES\n"
        "                                                            END OF HEADER\n"
        "> 2026 12 01 05 00  0.0000000  0  1\n"
        "I01  38123456.78901 199876543.21009\n"
    )
    obs = parse_rinex_observation(obs_text)
    assert obs.version == 3.04
    assert obs.constellation == "I"
    assert "I" in obs.obs_types
    assert len(obs.epochs) == 1
    assert "I01" in obs.epochs[0].satellites

    nav_text = (
        "     3.04           N: GNSS NAV DATA    I (IRNSS)           RINEX VERSION / TYPE\n"
        "                                                            END OF HEADER\n"
        "I01 2026 12 01 04 00 00-1.234567890123D-04 1.000000000000D-11 0.000000000000D+00\n"
        "     1.000000000000D+01 2.000000000000D+01 3.000000000000D-09 4.000000000000D+00\n"
        "     5.000000000000D-06 6.000000000000D-03 7.000000000000D-06 6.493000000000D+03\n"
        "     1.440000000000D+04 1.000000000000D-08 2.000000000000D-01 3.000000000000D-08\n"
        "     5.000000000000D-01 1.000000000000D+02 4.000000000000D-01-4.000000000000D-09\n"
        "     1.000000000000D-10 0.000000000000D+00 2.447000000000D+03 0.000000000000D+00\n"
        "     2.000000000000D+00 0.000000000000D+00 1.000000000000D-09 1.000000000000D+00\n"
        "     1.440000000000D+04\n"
    )
    nav = parse_rinex_navigation(nav_text)
    assert nav.constellation == "I"
    assert len(nav.records) == 1
    assert nav.records[0].satellite == "I01"


def test_geodesy_and_ecef_roundtrip() -> None:
    x, y, z = geodetic_to_ecef(12.9716, 77.5946, 920.0)
    lat, lon, alt = ecef_to_geodetic(x, y, z)
    assert pytest.approx(lat, abs=1e-6) == 12.9716
    assert pytest.approx(lon, abs=1e-6) == 77.5946
    assert pytest.approx(alt, abs=1e-2) == 920.0

    geo = geodesic_distance_meters(12.9716, 77.5946, 13.0827, 80.2707)
    assert geo["distance_m"] > 280_000
