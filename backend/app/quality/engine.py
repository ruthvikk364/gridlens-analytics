from dataclasses import dataclass
from datetime import datetime
from app.ingest.base import RawReading
from app.quality.rules import QualityIssue, validate_reading


@dataclass
class ScoredReading:
    time: datetime
    meter_serial: str
    kwh_import: float | None
    kwh_export: float | None
    voltage_avg: float | None
    current_avg: float | None
    frequency: float | None
    power_factor: float | None
    quality_score: int


def process_batch(readings: list[RawReading]) -> tuple[list[ScoredReading], list[QualityIssue]]:
    """
    1. Deduplicate by (meter_serial, time) — log DUPLICATE issues, keep first
    2. Validate each reading — collect issues, compute quality_score
    3. Return (scored_readings, all_issues)
    """
    all_issues: list[QualityIssue] = []
    seen: dict[tuple[str, datetime], bool] = {}
    unique_readings: list[RawReading] = []

    for reading in readings:
        key = (reading.meter_serial, reading.time)
        if key in seen:
            all_issues.append(
                QualityIssue(
                    meter_serial=reading.meter_serial,
                    time_start=reading.time.isoformat(),
                    time_end=reading.time.isoformat(),
                    issue_type="DUPLICATE",
                    action_taken="DROPPED",
                    detail=f"Duplicate reading for meter {reading.meter_serial} at {reading.time.isoformat()}",
                )
            )
        else:
            seen[key] = True
            unique_readings.append(reading)

    scored_readings: list[ScoredReading] = []
    for reading in unique_readings:
        score, issues = validate_reading(reading)
        all_issues.extend(issues)
        scored_readings.append(
            ScoredReading(
                time=reading.time,
                meter_serial=reading.meter_serial,
                kwh_import=reading.kwh_import,
                kwh_export=reading.kwh_export,
                voltage_avg=reading.voltage_avg,
                current_avg=reading.current_avg,
                frequency=reading.frequency,
                power_factor=reading.power_factor,
                quality_score=score,
            )
        )

    return scored_readings, all_issues
