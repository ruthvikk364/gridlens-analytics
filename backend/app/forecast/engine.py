"""
Demand forecasting using:
1. Simple moving average (baseline)
2. Exponential smoothing (Holt-Winters)
3. Feature-based prediction (hour-of-day, day-of-week patterns)
"""
import numpy as np
from datetime import datetime, timedelta
from sqlalchemy import select, func, text
from sqlalchemy.ext.asyncio import AsyncSession
from app.models import Meter, MeterReading, MeterType


async def forecast_demand(
    session: AsyncSession, tenant_id: str,
    horizon_days: int = 7,
    feeder_id: str | None = None,
) -> dict:
    """
    Forecast total demand for next N days based on historical patterns.
    Returns: {
        "historical": [{date, demand_kwh}...],  # last 30 days
        "forecast": [{date, demand_kwh, lower_bound, upper_bound}...],  # next N days
        "peak_forecast": {date, hour, demand_kwh},
        "avg_daily_demand": float,
        "trend": "increasing" | "decreasing" | "stable"
    }
    """
    # Get max date in DB to anchor forecast
    max_time = await session.scalar(select(func.max(MeterReading.time)).where(MeterReading.tenant_id == tenant_id))
    if not max_time:
        return {"historical": [], "forecast": [], "peak_forecast": None, "avg_daily_demand": 0, "trend": "stable"}

    # Historical: get daily total demand (sum of all CONSUMER meters) for last 30 days
    start_hist = max_time - timedelta(days=30)

    feeder_clause = ""
    if feeder_id:
        feeder_clause = f"AND m.feeder_id = '{feeder_id}'"

    sql = text(f"""
        SELECT date_trunc('day', mr.time) AS day,
               SUM(mr.kwh_import) AS total_kwh
        FROM meter_readings mr
        JOIN meters m ON mr.meter_id = m.meter_id
        WHERE mr.tenant_id = :tenant_id
          AND m.meter_type = 'CONSUMER'
          AND mr.time >= :start
          AND mr.time <= :end
          {feeder_clause}
        GROUP BY day
        ORDER BY day
    """)

    result = await session.execute(sql, {"tenant_id": tenant_id, "start": start_hist, "end": max_time})
    rows = result.fetchall()

    if not rows:
        return {"historical": [], "forecast": [], "peak_forecast": None, "avg_daily_demand": 0, "trend": "stable"}

    historical = [{"date": row[0].isoformat(), "demand_kwh": round(float(row[1]), 2)} for row in rows]
    daily_values = [float(row[1]) for row in rows]

    # Compute trend
    avg_daily = np.mean(daily_values)
    first_half = np.mean(daily_values[:len(daily_values)//2])
    second_half = np.mean(daily_values[len(daily_values)//2:])
    if second_half > first_half * 1.05:
        trend = "increasing"
    elif second_half < first_half * 0.95:
        trend = "decreasing"
    else:
        trend = "stable"

    # Forecast using exponential smoothing
    alpha = 0.3  # smoothing factor
    forecast_values = []
    level = daily_values[-1]

    for i in range(horizon_days):
        # Add day-of-week seasonality from historical
        forecast_date = max_time + timedelta(days=i+1)
        dow = forecast_date.weekday()

        # Find avg for this day of week from history
        dow_values = [daily_values[j] for j in range(len(daily_values))
                      if (rows[j][0]).weekday() == dow]
        seasonal_factor = np.mean(dow_values) / avg_daily if avg_daily > 0 and dow_values else 1.0

        predicted = level * seasonal_factor
        # Confidence interval widens with horizon
        std = np.std(daily_values) if len(daily_values) > 1 else 0
        margin = std * (1 + 0.1 * i)

        forecast_values.append({
            "date": forecast_date.strftime("%Y-%m-%d"),
            "demand_kwh": round(predicted, 2),
            "lower_bound": round(max(0, predicted - margin), 2),
            "upper_bound": round(predicted + margin, 2),
        })

        # Update level
        level = alpha * predicted + (1 - alpha) * level

    # Peak forecast (hourly pattern)
    hourly_sql = text(f"""
        SELECT EXTRACT(HOUR FROM mr.time) AS hr,
               AVG(mr.kwh_import) AS avg_kwh
        FROM meter_readings mr
        JOIN meters m ON mr.meter_id = m.meter_id
        WHERE mr.tenant_id = :tenant_id
          AND m.meter_type = 'CONSUMER'
          AND mr.time >= :start
          {feeder_clause}
        GROUP BY hr ORDER BY avg_kwh DESC LIMIT 1
    """)
    peak = await session.execute(hourly_sql, {"tenant_id": tenant_id, "start": start_hist})
    peak_row = peak.first()

    peak_forecast = None
    if peak_row:
        peak_forecast = {
            "hour": int(peak_row[0]),
            "avg_demand_kwh": round(float(peak_row[1]), 2),
        }

    return {
        "historical": historical,
        "forecast": forecast_values,
        "peak_forecast": peak_forecast,
        "avg_daily_demand": round(avg_daily, 2),
        "trend": trend,
    }
