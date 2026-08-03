from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ingest.base import RawReading
from app.models import DataQualityLog, IssueType, ActionTaken, Meter, MeterReading
from app.quality.engine import process_batch


async def persist_readings(
    session: AsyncSession,
    tenant_id: str,
    readings: list[RawReading],
    source: str,
) -> int:
    """
    1. Build meter_serial -> meter_id lookup for tenant
    2. Run process_batch() from quality engine (dedup + validate + score)
    3. Save ScoredReadings as MeterReading rows (skip unknown meter_serials)
    4. Save QualityIssues as DataQualityLog rows
    5. Commit, return count saved
    """
    # 1. Build meter_serial -> meter_id lookup for this tenant
    result = await session.execute(
        select(Meter.meter_serial, Meter.meter_id).where(
            Meter.tenant_id == tenant_id
        )
    )
    serial_to_id: dict[str, object] = {row.meter_serial: row.meter_id for row in result}

    # 2. Run quality engine: dedup + validate + score
    scored_readings, quality_issues = process_batch(readings)

    def _to_naive(dt: datetime) -> datetime:
        """Strip timezone info for TIMESTAMP WITHOUT TIME ZONE columns."""
        if dt.tzinfo is not None:
            return dt.replace(tzinfo=None)
        return dt

    # 3. Save ScoredReadings as MeterReading rows (skip unknown meter_serials)
    count = 0
    for sr in scored_readings:
        meter_id = serial_to_id.get(sr.meter_serial)
        if meter_id is None:
            continue
        reading = MeterReading(
            time=_to_naive(sr.time),
            meter_id=meter_id,
            tenant_id=tenant_id,
            kwh_import=sr.kwh_import,
            kwh_export=sr.kwh_export,
            voltage_avg=sr.voltage_avg,
            current_avg=sr.current_avg,
            frequency=sr.frequency,
            power_factor=sr.power_factor,
            quality_score=sr.quality_score,
            raw_source=source[:10] if source else None,
        )
        session.add(reading)
        count += 1

    # 4. Save QualityIssues as DataQualityLog rows
    for issue in quality_issues:
        meter_id = serial_to_id.get(issue.meter_serial)
        if meter_id is None:
            continue
        try:
            issue_type_enum = IssueType(issue.issue_type)
        except ValueError:
            continue
        try:
            action_taken_enum = ActionTaken(issue.action_taken)
        except ValueError:
            continue

        def _parse_naive(ts: str) -> datetime:
            return _to_naive(datetime.fromisoformat(ts))

        log = DataQualityLog(
            meter_id=meter_id,
            tenant_id=tenant_id,
            time_range_start=_parse_naive(issue.time_start),
            time_range_end=_parse_naive(issue.time_end),
            issue_type=issue_type_enum,
            records_affected=1,
            action_taken=action_taken_enum,
        )
        session.add(log)

    # 5. Commit and return count saved
    await session.commit()
    return count
