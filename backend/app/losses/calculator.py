from datetime import datetime

from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Feeder, Meter, MeterReading, MeterType, Transformer


def _strip_tz(dt: datetime) -> datetime:
    """Strip timezone info for TIMESTAMP WITHOUT TIME ZONE columns."""
    if dt.tzinfo is not None:
        return dt.replace(tzinfo=None)
    return dt


async def compute_energy_balance(
    session: AsyncSession,
    tenant_id: str,
    level: str,  # "FEEDER" or "DT"
    level_id: str,
    start: datetime,
    end: datetime,
) -> dict:
    """
    Compute energy balance for a feeder or DT.
    - energy_input = sum(kwh_import) from the FEEDER/DT meter itself
    - energy_consumed = sum(kwh_import) from all CONSUMER meters under it
    - technical_loss = energy_input - energy_consumed (simplified)
    - loss_pct = (technical_loss / energy_input) * 100 if energy_input > 0
    """
    start = _strip_tz(start)
    end = _strip_tz(end)

    if level == "FEEDER":
        meter_type = MeterType.FEEDER
        id_col = Meter.feeder_id
    else:
        meter_type = MeterType.DT
        id_col = Meter.dt_id

    # Energy input: sum from the FEEDER or DT meter itself
    input_q = (
        select(func.coalesce(func.sum(MeterReading.kwh_import), 0.0))
        .join(Meter, MeterReading.meter_id == Meter.meter_id)
        .where(
            MeterReading.tenant_id == tenant_id,
            Meter.meter_type == meter_type,
            id_col == level_id,
            MeterReading.time >= start,
            MeterReading.time < end,
        )
    )
    input_result = await session.execute(input_q)
    energy_input = float(input_result.scalar() or 0.0)

    # Energy consumed: sum from all CONSUMER meters under the feeder/DT
    consumed_q = (
        select(func.coalesce(func.sum(MeterReading.kwh_import), 0.0))
        .join(Meter, MeterReading.meter_id == Meter.meter_id)
        .where(
            MeterReading.tenant_id == tenant_id,
            Meter.meter_type == MeterType.CONSUMER,
            id_col == level_id,
            MeterReading.time >= start,
            MeterReading.time < end,
        )
    )
    consumed_result = await session.execute(consumed_q)
    energy_consumed = float(consumed_result.scalar() or 0.0)

    loss_kwh = energy_input - energy_consumed
    loss_pct = (loss_kwh / energy_input * 100) if energy_input > 0 else 0.0

    return {
        "energy_input_kwh": round(energy_input, 4),
        "energy_consumed_kwh": round(energy_consumed, 4),
        "loss_kwh": round(loss_kwh, 4),
        "loss_pct": round(loss_pct, 4),
    }


async def compute_atc_loss(
    session: AsyncSession,
    tenant_id: str,
    start: datetime,
    end: datetime,
    feeder_id: str | None = None,
) -> dict:
    """
    AT&C Loss % = (Energy Input - Energy Consumed) / Energy Input * 100
    Simplified version without billing data.
    """
    start = _strip_tz(start)
    end = _strip_tz(end)

    base_filter = [
        MeterReading.tenant_id == tenant_id,
        MeterReading.time >= start,
        MeterReading.time < end,
    ]

    feeder_filter = list(base_filter)
    if feeder_id is not None:
        feeder_filter.append(Meter.feeder_id == feeder_id)

    # Energy input: sum from FEEDER meters (or DT meters if no feeder meters exist)
    input_q = (
        select(func.coalesce(func.sum(MeterReading.kwh_import), 0.0))
        .join(Meter, MeterReading.meter_id == Meter.meter_id)
        .where(Meter.meter_type == MeterType.FEEDER, *feeder_filter)
    )
    input_result = await session.execute(input_q)
    energy_input = float(input_result.scalar() or 0.0)

    # Energy consumed: sum from CONSUMER meters
    consumed_q = (
        select(func.coalesce(func.sum(MeterReading.kwh_import), 0.0))
        .join(Meter, MeterReading.meter_id == Meter.meter_id)
        .where(Meter.meter_type == MeterType.CONSUMER, *feeder_filter)
    )
    consumed_result = await session.execute(consumed_q)
    energy_consumed = float(consumed_result.scalar() or 0.0)

    loss_kwh = energy_input - energy_consumed
    atc_loss_pct = (loss_kwh / energy_input * 100) if energy_input > 0 else 0.0

    return {
        "energy_input_kwh": round(energy_input, 4),
        "energy_consumed_kwh": round(energy_consumed, 4),
        "loss_kwh": round(loss_kwh, 4),
        "atc_loss_pct": round(atc_loss_pct, 4),
    }


async def compute_loss_trend(
    session: AsyncSession,
    tenant_id: str,
    start: datetime,
    end: datetime,
    interval: str = "daily",
    feeder_id: str | None = None,
) -> list[dict]:
    """
    Returns list of {date, energy_input_kwh, energy_consumed_kwh, loss_pct} per interval.
    Uses TimescaleDB time_bucket for efficient grouping.
    """
    start = _strip_tz(start)
    end = _strip_tz(end)

    bucket_map = {"daily": "1 day", "weekly": "1 week", "monthly": "1 month"}
    bucket = bucket_map.get(interval, "1 day")

    feeder_clause = ""
    if feeder_id is not None:
        feeder_clause = f"AND m.feeder_id = '{feeder_id}'"

    sql = text(f"""
        SELECT
            time_bucket('{bucket}', mr.time) AS bucket,
            SUM(CASE WHEN m.meter_type = 'FEEDER' THEN mr.kwh_import ELSE 0 END) AS energy_input,
            SUM(CASE WHEN m.meter_type = 'CONSUMER' THEN mr.kwh_import ELSE 0 END) AS energy_consumed
        FROM meter_readings mr
        JOIN meters m ON mr.meter_id = m.meter_id
        WHERE mr.tenant_id = :tenant_id
          AND mr.time >= :start
          AND mr.time < :end
          {feeder_clause}
        GROUP BY bucket
        ORDER BY bucket
    """)

    result = await session.execute(
        sql, {"tenant_id": str(tenant_id), "start": start, "end": end}
    )
    rows = result.fetchall()

    trend = []
    for row in rows:
        bucket_dt, energy_input, energy_consumed = row
        energy_input = float(energy_input or 0.0)
        energy_consumed = float(energy_consumed or 0.0)
        loss_kwh = energy_input - energy_consumed
        loss_pct = (loss_kwh / energy_input * 100) if energy_input > 0 else 0.0
        trend.append(
            {
                "date": bucket_dt.isoformat() if hasattr(bucket_dt, "isoformat") else str(bucket_dt),
                "energy_input_kwh": round(energy_input, 4),
                "energy_consumed_kwh": round(energy_consumed, 4),
                "loss_pct": round(loss_pct, 4),
            }
        )
    return trend


async def compute_loss_heatmap(
    session: AsyncSession,
    tenant_id: str,
    start: datetime,
    end: datetime,
) -> list[dict]:
    """
    Returns list of {dt_id, dt_name, lat, lng, loss_pct} for map visualization.
    Computes loss at each DT that has lat/lng coordinates.
    """
    start = _strip_tz(start)
    end = _strip_tz(end)

    sql = text("""
        SELECT
            t.dt_id,
            t.dt_name,
            t.lat,
            t.lng,
            COALESCE(SUM(CASE WHEN m.meter_type = 'DT' THEN mr.kwh_import ELSE 0 END), 0) AS dt_input,
            COALESCE(SUM(CASE WHEN m.meter_type = 'CONSUMER' THEN mr.kwh_import ELSE 0 END), 0) AS consumer_consumed
        FROM transformers t
        LEFT JOIN meters m ON m.dt_id = t.dt_id AND m.tenant_id = t.tenant_id
        LEFT JOIN meter_readings mr
            ON mr.meter_id = m.meter_id
            AND mr.time >= :start
            AND mr.time < :end
        WHERE t.tenant_id = :tenant_id
          AND t.lat IS NOT NULL
          AND t.lng IS NOT NULL
        GROUP BY t.dt_id, t.dt_name, t.lat, t.lng
    """)

    result = await session.execute(
        sql, {"tenant_id": str(tenant_id), "start": start, "end": end}
    )
    rows = result.fetchall()

    heatmap = []
    for row in rows:
        dt_id, dt_name, lat, lng, dt_input, consumer_consumed = row
        dt_input = float(dt_input or 0.0)
        consumer_consumed = float(consumer_consumed or 0.0)
        loss_kwh = dt_input - consumer_consumed
        loss_pct = (loss_kwh / dt_input * 100) if dt_input > 0 else 0.0
        heatmap.append(
            {
                "dt_id": str(dt_id),
                "dt_name": dt_name,
                "lat": lat,
                "lng": lng,
                "loss_pct": round(loss_pct, 4),
            }
        )
    return heatmap
