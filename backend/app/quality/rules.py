from dataclasses import dataclass
from app.ingest.base import RawReading

VOLTAGE_MIN = 180.0
VOLTAGE_MAX = 260.0
FREQUENCY_MIN = 49.5
FREQUENCY_MAX = 50.5


@dataclass
class QualityIssue:
    meter_serial: str
    time_start: str
    time_end: str
    issue_type: str  # MISSING, OUT_OF_RANGE, DUPLICATE, GAP
    action_taken: str  # FLAGGED, INTERPOLATED, DROPPED
    detail: str = ""


def validate_reading(reading: RawReading) -> tuple[int, list[QualityIssue]]:
    """Returns (quality_score 0-100, list of issues)"""
    score = 100
    issues: list[QualityIssue] = []
    time_str = reading.time.isoformat()

    def add_issue(issue_type: str, action_taken: str, detail: str) -> None:
        issues.append(
            QualityIssue(
                meter_serial=reading.meter_serial,
                time_start=time_str,
                time_end=time_str,
                issue_type=issue_type,
                action_taken=action_taken,
                detail=detail,
            )
        )

    # Missing field checks: -15 each
    for field_name in ("voltage_avg", "current_avg", "frequency", "power_factor"):
        value = getattr(reading, field_name)
        if value is None:
            score -= 15
            add_issue("MISSING", "FLAGGED", f"{field_name} is missing")

    # Voltage out of range: -20
    if reading.voltage_avg is not None and not (VOLTAGE_MIN <= reading.voltage_avg <= VOLTAGE_MAX):
        score -= 20
        add_issue(
            "OUT_OF_RANGE",
            "FLAGGED",
            f"voltage_avg {reading.voltage_avg} outside [{VOLTAGE_MIN}, {VOLTAGE_MAX}]",
        )

    # Frequency out of range: -10
    if reading.frequency is not None and not (FREQUENCY_MIN <= reading.frequency <= FREQUENCY_MAX):
        score -= 10
        add_issue(
            "OUT_OF_RANGE",
            "FLAGGED",
            f"frequency {reading.frequency} outside [{FREQUENCY_MIN}, {FREQUENCY_MAX}]",
        )

    # Negative kwh_import: -25
    if reading.kwh_import is not None and reading.kwh_import < 0:
        score -= 25
        add_issue("OUT_OF_RANGE", "FLAGGED", f"kwh_import {reading.kwh_import} is negative")

    # Negative kwh_export: -25
    if reading.kwh_export is not None and reading.kwh_export < 0:
        score -= 25
        add_issue("OUT_OF_RANGE", "FLAGGED", f"kwh_export {reading.kwh_export} is negative")

    # Minimum score is 0
    score = max(score, 0)

    return score, issues
