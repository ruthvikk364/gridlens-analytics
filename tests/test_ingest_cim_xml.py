from pathlib import Path

from app.ingest.cim_xml_adapter import CIMXMLAdapter

FIXTURE_PATH = Path(__file__).parent / "fixtures" / "sample_readings.xml"


def test_cim_xml_parses_readings():
    adapter = CIMXMLAdapter()
    data = FIXTURE_PATH.read_bytes()
    readings = adapter.parse(data)
    assert len(readings) == 3  # MTR001 has 2 timestamps, MTR002 has 1


def test_cim_xml_extracts_meter_serial():
    adapter = CIMXMLAdapter()
    data = FIXTURE_PATH.read_bytes()
    readings = adapter.parse(data)
    serials = {r.meter_serial for r in readings}
    assert serials == {"MTR001", "MTR002"}


def test_cim_xml_extracts_kwh():
    adapter = CIMXMLAdapter()
    data = FIXTURE_PATH.read_bytes()
    readings = adapter.parse(data)
    mtr001_first = [r for r in readings if r.meter_serial == "MTR001"][0]
    assert mtr001_first.kwh_import == 150.5
    assert mtr001_first.voltage_avg == 230.2
