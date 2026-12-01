from dataclasses import dataclass, field
from typing import Any


class NmeaParseError(ValueError):
    """Raised when an NMEA 0183 or NavIC receiver sentence is malformed or fails checksum."""


def compute_nmea_checksum(payload: str) -> str:
    """Compute the two-hex-digit XOR checksum for an NMEA payload (without '$' or '*HH')."""
    checksum = 0
    for ch in payload:
        checksum ^= ord(ch)
    return f"{checksum:02X}"


def verify_nmea_checksum(sentence: str) -> bool:
    """Validate NMEA 0183 XOR checksum if present; returns False if missing or mismatched."""
    raw = sentence.strip()
    if not raw.startswith("$") or "*" not in raw:
        return False
    body, _, expected = raw[1:].partition("*")
    if len(expected) < 2:
        return False
    return compute_nmea_checksum(body) == expected[:2].upper()


def _nmea_coord_to_decimal(coord: str, hemisphere: str) -> float | None:
    if not coord or not hemisphere:
        return None
    dot_idx = coord.find(".")
    if dot_idx < 3:
        return None
    deg_len = dot_idx - 2
    degrees = int(coord[:deg_len])
    minutes = float(coord[deg_len:])
    decimal = degrees + (minutes / 60.0)
    if hemisphere.upper() in {"S", "W"}:
        decimal = -decimal
    return round(decimal, 8)


@dataclass(frozen=True)
class NavICNmeaMessage:
    raw: str
    talker: str
    sentence_type: str
    is_navic: bool
    is_proprietary: bool
    checksum_valid: bool
    fields: list[str]
    parsed: dict[str, Any] = field(default_factory=dict)


def parse_nmea_sentence(sentence: str, require_checksum: bool = True) -> NavICNmeaMessage:
    """Parse NMEA 0183 and NavIC receiver messages (GI talker, NMEA 4.11+ sysID=4, and $P proprietary)."""
    raw = sentence.strip()
    if not raw.startswith("$"):
        raise NmeaParseError("Sentence must start with '$'.")

    has_checksum = "*" in raw
    checksum_valid = verify_nmea_checksum(raw) if has_checksum else False
    if require_checksum and not checksum_valid:
        raise NmeaParseError("Missing or invalid NMEA 0183 checksum.")

    body = raw[1:].split("*", 1)[0]
    parts = body.split(",")
    header = parts[0].upper()
    fields = parts[1:]

    is_proprietary = header.startswith("P")
    if is_proprietary:
        talker = "P"
        sentence_type = header
        is_navic = header.startswith(("PIN", "PNVC", "PNAV", "PSTM", "PAIR"))
        parsed = {"vendor_tag": header, "payload": fields}
        return NavICNmeaMessage(
            raw=raw,
            talker=talker,
            sentence_type=sentence_type,
            is_navic=is_navic,
            is_proprietary=True,
            checksum_valid=checksum_valid,
            fields=fields,
            parsed=parsed,
        )

    if len(header) < 5:
        raise NmeaParseError(f"Invalid NMEA header '{header}'.")

    talker = header[:2]
    sentence_type = header[2:]
    parsed: dict[str, Any] = {}
    is_navic = talker == "GI"

    if sentence_type == "GGA" and len(fields) >= 9:
        parsed = {
            "utc_time": fields[0] or None,
            "latitude": _nmea_coord_to_decimal(fields[1], fields[2]),
            "longitude": _nmea_coord_to_decimal(fields[3], fields[4]),
            "fix_quality": int(fields[5]) if fields[5].isdigit() else None,
            "num_satellites": int(fields[6]) if fields[6].isdigit() else None,
            "hdop": float(fields[7]) if fields[7] else None,
            "altitude_m": float(fields[8]) if fields[8] else None,
        }
    elif sentence_type == "RMC" and len(fields) >= 9:
        parsed = {
            "utc_time": fields[0] or None,
            "status": fields[1] or None,
            "latitude": _nmea_coord_to_decimal(fields[2], fields[3]),
            "longitude": _nmea_coord_to_decimal(fields[4], fields[5]),
            "speed_knots": float(fields[6]) if fields[6] else None,
            "course_deg": float(fields[7]) if fields[7] else None,
            "date": fields[8] or None,
        }
    elif sentence_type == "GSA" and len(fields) >= 17:
        system_id = fields[17] if len(fields) > 17 else None
        if system_id == "4":
            is_navic = True
        parsed = {
            "mode": fields[0] or None,
            "fix_type": int(fields[1]) if fields[1].isdigit() else None,
            "prns": [p for p in fields[2:14] if p],
            "pdop": float(fields[14]) if fields[14] else None,
            "hdop": float(fields[15]) if fields[15] else None,
            "vdop": float(fields[16]) if fields[16] else None,
            "system_id": system_id,
        }
    elif sentence_type == "GSV" and len(fields) >= 3:
        system_id = fields[-1] if (len(fields) - 3) % 4 == 1 else None
        if system_id == "4":
            is_navic = True
        parsed = {
            "total_messages": int(fields[0]) if fields[0].isdigit() else None,
            "message_number": int(fields[1]) if fields[1].isdigit() else None,
            "satellites_in_view": int(fields[2]) if fields[2].isdigit() else None,
            "system_id": system_id,
        }

    return NavICNmeaMessage(
        raw=raw,
        talker=talker,
        sentence_type=sentence_type,
        is_navic=is_navic,
        is_proprietary=False,
        checksum_valid=checksum_valid,
        fields=fields,
        parsed=parsed,
    )
