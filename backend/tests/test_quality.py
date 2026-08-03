from datetime import datetime, timezone
from app.ingest.base import RawReading
from app.quality.rules import validate_reading
from app.quality.engine import process_batch, ScoredReading


def _reading(**overrides) -> RawReading:
    defaults = dict(
        time=datetime(2024, 1, 15, 10, 0, tzinfo=timezone.utc),
        meter_serial="MTR001",
        kwh_import=150.0, kwh_export=0.0,
        voltage_avg=230.0, current_avg=5.0,
        frequency=50.0, power_factor=0.95,
    )
    defaults.update(overrides)
    return RawReading(**defaults)


def test_valid_reading_scores_100():
    score, issues = validate_reading(_reading())
    assert score == 100
    assert issues == []


def test_voltage_out_of_range_low():
    score, issues = validate_reading(_reading(voltage_avg=150.0))
    assert score < 100
    assert any(i.issue_type == "OUT_OF_RANGE" for i in issues)


def test_voltage_out_of_range_high():
    score, issues = validate_reading(_reading(voltage_avg=280.0))
    assert score < 100


def test_negative_kwh_flagged():
    score, issues = validate_reading(_reading(kwh_import=-5.0))
    assert score < 100
    assert any(i.issue_type == "OUT_OF_RANGE" for i in issues)


def test_missing_voltage_flagged():
    score, issues = validate_reading(_reading(voltage_avg=None))
    assert score < 100
    assert any(i.issue_type == "MISSING" for i in issues)


def test_process_batch_deduplicates():
    r1 = _reading(time=datetime(2024, 1, 15, 10, 0, tzinfo=timezone.utc))
    r2 = _reading(time=datetime(2024, 1, 15, 10, 0, tzinfo=timezone.utc))
    r3 = _reading(time=datetime(2024, 1, 15, 10, 3, tzinfo=timezone.utc))
    scored, issues = process_batch([r1, r2, r3])
    assert len(scored) == 2
    assert any(i.issue_type == "DUPLICATE" for i in issues)


def test_process_batch_all_readings_have_scores():
    readings = [
        _reading(time=datetime(2024, 1, 15, 10, 0, tzinfo=timezone.utc)),
        _reading(time=datetime(2024, 1, 15, 10, 3, tzinfo=timezone.utc)),
    ]
    scored, _ = process_batch(readings)
    assert all(isinstance(s, ScoredReading) for s in scored)
    assert all(s.quality_score == 100 for s in scored)
