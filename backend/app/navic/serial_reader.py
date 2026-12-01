import serial
from serial.tools import list_ports

from app.navic.nmea import NavICNmeaMessage, NmeaParseError, parse_nmea_sentence


def list_serial_ports() -> list[dict[str, str]]:
    """Enumerate available USB/serial ports for NavIC receivers."""
    return [
        {
            "device": port.device,
            "description": port.description or "",
            "hwid": port.hwid or "",
        }
        for port in list_ports.comports()
    ]


def read_navic_nmea_batch(
    port: str,
    baudrate: int = 115200,
    max_lines: int = 20,
    timeout: float = 1.0,
) -> list[NavICNmeaMessage]:
    """Read and parse a batch of NMEA sentences from a connected NavIC serial receiver."""
    if not port:
        raise RuntimeError("No NavIC serial port configured (NAVIC_SERIAL_PORT is empty).")

    messages: list[NavICNmeaMessage] = []
    with serial.Serial(port=port, baudrate=baudrate, timeout=timeout) as ser:
        for _ in range(max_lines):
            raw_line = ser.readline().decode("ascii", errors="ignore").strip()
            if not raw_line:
                continue
            try:
                messages.append(parse_nmea_sentence(raw_line))
            except NmeaParseError:
                continue
    return messages
