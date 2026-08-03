import csv
import io
from datetime import datetime, timezone

from .base import IngestAdapter, RawReading

_FLOAT_FIELDS = (
    "kwh_import",
    "kwh_export",
    "voltage_avg",
    "current_avg",
    "frequency",
    "power_factor",
)


def _parse_float(value: str) -> float | None:
    stripped = value.strip()
    if stripped == "":
        return None
    return float(stripped)


def _parse_timestamp(value: str) -> datetime:
    stripped = value.strip()
    dt = datetime.fromisoformat(stripped.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


class CSVAdapter(IngestAdapter):
    """Parses UTF-8 (BOM-aware) CSV meter readings into RawReading objects.

    Expected columns (order-independent):
        time, meter_serial, kwh_import, kwh_export, voltage_avg,
        current_avg, frequency, power_factor
    """

    def parse(self, file_bytes: bytes) -> list[RawReading]:
        text = file_bytes.decode("utf-8-sig")  # strips UTF-8 BOM if present
        reader = csv.DictReader(io.StringIO(text))
        readings: list[RawReading] = []
        for row in reader:
            reading = RawReading(
                time=_parse_timestamp(row["time"]),
                meter_serial=row["meter_serial"].strip(),
            )
            for field in _FLOAT_FIELDS:
                if field in row:
                    setattr(reading, field, _parse_float(row[field]))
            readings.append(reading)
        return readings
