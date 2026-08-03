from pathlib import Path

from app.ingest.base import RawReading
from app.ingest.csv_adapter import CSVAdapter

FIXTURE_PATH = Path(__file__).parent / "fixtures" / "sample_readings.csv"


def test_csv_adapter_parses_readings():
    adapter = CSVAdapter()
    data = FIXTURE_PATH.read_bytes()
    readings = adapter.parse(data)
    assert len(readings) == 5
    assert all(isinstance(r, RawReading) for r in readings)


def test_csv_adapter_first_reading_values():
    adapter = CSVAdapter()
    data = FIXTURE_PATH.read_bytes()
    readings = adapter.parse(data)
    r = readings[0]
    assert r.meter_serial == "MTR001"
    assert r.kwh_import == 150.5
    assert r.voltage_avg == 230.2


def test_csv_adapter_handles_empty_file():
    adapter = CSVAdapter()
    readings = adapter.parse(b"time,meter_serial,kwh_import\n")
    assert readings == []
