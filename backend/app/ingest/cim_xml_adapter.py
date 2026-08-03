from collections import defaultdict
from datetime import datetime, timezone

from lxml import etree

from .base import IngestAdapter, RawReading

_NS = "http://iec.ch/TC57/2011/MeterReadings#"

_REF_TO_FIELD: dict[str, str] = {
    "kWhImport": "kwh_import",
    "kWhExport": "kwh_export",
    "voltageAvg": "voltage_avg",
    "currentAvg": "current_avg",
    "frequency": "frequency",
    "powerFactor": "power_factor",
}


def _tag(local: str) -> str:
    return f"{{{_NS}}}{local}"


def _parse_timestamp(value: str) -> datetime:
    stripped = value.strip()
    dt = datetime.fromisoformat(stripped.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


class CIMXMLAdapter(IngestAdapter):
    """Parses IEC 61968 CIM-XML meter readings into RawReading objects.

    Each (meter_serial, timestamp) pair is collapsed into a single RawReading.
    """

    def parse(self, file_bytes: bytes) -> list[RawReading]:
        root = etree.fromstring(file_bytes)

        # key: (meter_serial, timestamp) → dict of field values
        grouped: dict[tuple[str, datetime], dict[str, float]] = defaultdict(dict)
        # preserve insertion order for deterministic output
        order: list[tuple[str, datetime]] = []

        for meter_reading in root.findall(_tag("MeterReading")):
            meter_el = meter_reading.find(_tag("Meter"))
            if meter_el is None:
                continue
            mrid_el = meter_el.find(_tag("mRID"))
            if mrid_el is None or not mrid_el.text:
                continue
            meter_serial = mrid_el.text.strip()

            interval_blocks = meter_reading.find(_tag("IntervalBlocks"))
            if interval_blocks is None:
                continue

            for interval_reading in interval_blocks.findall(_tag("IntervalReading")):
                ts_el = interval_reading.find(_tag("timeStamp"))
                rt_el = interval_reading.find(_tag("ReadingType"))
                val_el = interval_reading.find(_tag("value"))

                if ts_el is None or rt_el is None or val_el is None:
                    continue
                if not ts_el.text or not val_el.text:
                    continue

                ref = rt_el.get("ref", "")
                field = _REF_TO_FIELD.get(ref)
                if field is None:
                    continue

                ts = _parse_timestamp(ts_el.text)
                key = (meter_serial, ts)
                if key not in grouped:
                    order.append(key)
                grouped[key][field] = float(val_el.text.strip())

        readings: list[RawReading] = []
        for key in order:
            meter_serial, ts = key
            fields = grouped[key]
            reading = RawReading(
                time=ts,
                meter_serial=meter_serial,
                kwh_import=fields.get("kwh_import"),
                kwh_export=fields.get("kwh_export"),
                voltage_avg=fields.get("voltage_avg"),
                current_avg=fields.get("current_avg"),
                frequency=fields.get("frequency"),
                power_factor=fields.get("power_factor"),
            )
            readings.append(reading)

        return readings
