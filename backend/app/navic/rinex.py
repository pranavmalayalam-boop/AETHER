from dataclasses import dataclass, field


class RinexParseError(ValueError):
    """Raised when a RINEX observation or navigation file cannot be parsed."""


@dataclass(frozen=True)
class RinexObsEpoch:
    timestamp: str
    satellites: dict[str, list[float | None]]


@dataclass(frozen=True)
class RinexObservationFile:
    version: float
    file_type: str
    constellation: str
    marker_name: str | None
    approx_position_xyz: tuple[float, float, float] | None
    obs_types: dict[str, list[str]] = field(default_factory=dict)
    epochs: list[RinexObsEpoch] = field(default_factory=list)


@dataclass(frozen=True)
class RinexNavRecord:
    satellite: str
    epoch: str
    clock_bias: float
    clock_drift: float
    clock_drift_rate: float
    orbital_params: list[float]


@dataclass(frozen=True)
class RinexNavigationFile:
    version: float
    file_type: str
    constellation: str
    records: list[RinexNavRecord] = field(default_factory=list)


def _parse_rinex_floats(line: str, width: int = 19, start: int = 0) -> list[float]:
    values: list[float] = []
    idx = start
    while idx < len(line):
        chunk = line[idx : idx + width].strip()
        if chunk:
            values.append(float(chunk.replace("D", "E").replace("d", "e")))
        idx += width
    return values


def parse_rinex_observation(content: str) -> RinexObservationFile:
    """Parse RINEX v2/v3/v4 observation files with NavIC ('I') constellation support."""
    lines = content.splitlines()
    if not lines:
        raise RinexParseError("Empty RINEX observation file.")

    version = 0.0
    file_type = ""
    constellation = ""
    marker_name: str | None = None
    approx_xyz: tuple[float, float, float] | None = None
    obs_types: dict[str, list[str]] = {}
    header_end = None

    for idx, line in enumerate(lines):
        label = line[60:].strip()
        if label == "RINEX VERSION / TYPE":
            version = float(line[:9].strip())
            file_type = line[20:21].strip()
            constellation = line[40:41].strip() or "M"
        elif label == "MARKER NAME":
            marker_name = line[:60].strip() or None
        elif label == "APPROX POSITION XYZ":
            coords = [float(x) for x in line[:60].split()[:3]]
            if len(coords) == 3:
                approx_xyz = (coords[0], coords[1], coords[2])
        elif label == "SYS / # / OBS TYPES":
            sys_code = line[0:1].strip()
            if sys_code:
                obs_types[sys_code] = line[7:60].split()
        elif label == "# / TYPES OF OBSERV":
            obs_types.setdefault(constellation or "I", []).extend(line[10:60].split())
        elif label == "END OF HEADER":
            header_end = idx
            break

    if header_end is None or version == 0.0:
        raise RinexParseError("Missing RINEX VERSION / TYPE or END OF HEADER.")

    epochs: list[RinexObsEpoch] = []
    idx = header_end + 1
    while idx < len(lines):
        line = lines[idx]
        if version >= 3.0 and line.startswith(">"):
            parts = line[1:].split()
            timestamp = " ".join(parts[:6])
            num_sats = int(parts[7]) if len(parts) > 7 else 0
            sats: dict[str, list[float | None]] = {}
            for sat_offset in range(1, num_sats + 1):
                if idx + sat_offset >= len(lines):
                    break
                sat_line = lines[idx + sat_offset]
                sat_id = sat_line[:3].strip()
                obs_vals: list[float | None] = []
                pos = 3
                while pos < len(sat_line):
                    raw_val = sat_line[pos : pos + 14].strip()
                    obs_vals.append(float(raw_val) if raw_val else None)
                    pos += 16
                sats[sat_id] = obs_vals
            epochs.append(RinexObsEpoch(timestamp=timestamp, satellites=sats))
            idx += num_sats + 1
        else:
            idx += 1

    return RinexObservationFile(
        version=version,
        file_type=file_type,
        constellation=constellation,
        marker_name=marker_name,
        approx_position_xyz=approx_xyz,
        obs_types=obs_types,
        epochs=epochs,
    )


def parse_rinex_navigation(content: str) -> RinexNavigationFile:
    """Parse RINEX v3/v4 navigation files containing NavIC ('I') broadcast ephemerides."""
    lines = content.splitlines()
    if not lines:
        raise RinexParseError("Empty RINEX navigation file.")

    version = 0.0
    file_type = ""
    constellation = ""
    header_end = None

    for idx, line in enumerate(lines):
        label = line[60:].strip()
        if label == "RINEX VERSION / TYPE":
            version = float(line[:9].strip())
            file_type = line[20:21].strip()
            constellation = line[40:41].strip() or "M"
        elif label == "END OF HEADER":
            header_end = idx
            break

    if header_end is None or version == 0.0:
        raise RinexParseError("Missing RINEX navigation header or END OF HEADER.")

    records: list[RinexNavRecord] = []
    idx = header_end + 1
    while idx < len(lines):
        line = lines[idx]
        if not line.strip():
            idx += 1
            continue
        if version >= 3.0 and line[0] in {"I", "G", "R", "E", "C", "J", "S"}:
            sat_id = line[:3].strip()
            epoch = line[4:23].strip()
            clocks = _parse_rinex_floats(line, width=19, start=23)
            orbital: list[float] = []
            for offset in range(1, 8):
                if idx + offset < len(lines):
                    orbital.extend(_parse_rinex_floats(lines[idx + offset], width=19, start=4))
            records.append(
                RinexNavRecord(
                    satellite=sat_id,
                    epoch=epoch,
                    clock_bias=clocks[0] if len(clocks) > 0 else 0.0,
                    clock_drift=clocks[1] if len(clocks) > 1 else 0.0,
                    clock_drift_rate=clocks[2] if len(clocks) > 2 else 0.0,
                    orbital_params=orbital,
                )
            )
            idx += 8
        else:
            idx += 1

    return RinexNavigationFile(
        version=version,
        file_type=file_type,
        constellation=constellation,
        records=records,
    )
