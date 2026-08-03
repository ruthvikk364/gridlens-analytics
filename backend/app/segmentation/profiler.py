from datetime import timedelta
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession
import numpy as np


async def segment_consumers(session, tenant_id: str, feeder_id: str | None = None) -> dict:
    max_time = await session.scalar(text("SELECT MAX(time) FROM meter_readings WHERE tenant_id = :tid"), {"tid": tenant_id})
    if not max_time:
        return {"segments": [], "summary": {"total_consumers": 0, "avg_consumption": 0, "peak_demand_hour": 0}}

    start = max_time - timedelta(days=30)
    feeder_clause = f"AND m.feeder_id = '{feeder_id}'" if feeder_id else ""

    # Per-meter features
    sql = text(f"""
        SELECT m.meter_serial, m.meter_id,
            AVG(mr.kwh_import) as avg_kwh,
            STDDEV(mr.kwh_import) as std_kwh
        FROM meter_readings mr JOIN meters m ON mr.meter_id = m.meter_id
        WHERE m.meter_type = 'CONSUMER' AND mr.tenant_id = :tid AND mr.time >= :start
          {feeder_clause}
        GROUP BY m.meter_serial, m.meter_id
    """)
    result = await session.execute(sql, {"tid": tenant_id, "start": start})
    meters = result.fetchall()

    if not meters:
        return {"segments": [], "summary": {"total_consumers": 0, "avg_consumption": 0, "peak_demand_hour": 0}}

    # Hourly profile per meter
    hourly_sql = text(f"""
        SELECT m.meter_serial, EXTRACT(HOUR FROM mr.time) as hr, AVG(mr.kwh_import) as avg_kwh
        FROM meter_readings mr JOIN meters m ON mr.meter_id = m.meter_id
        WHERE m.meter_type = 'CONSUMER' AND mr.tenant_id = :tid AND mr.time >= :start
          {feeder_clause}
        GROUP BY m.meter_serial, hr
    """)
    hourly_result = await session.execute(hourly_sql, {"tid": tenant_id, "start": start})
    hourly_data = {}
    for row in hourly_result.fetchall():
        serial, hr, avg = row
        hourly_data.setdefault(serial, {})[int(hr)] = float(avg)

    segments = {"Heavy Commercial": [], "High Residential": [], "Medium Residential": [],
                "Low/Subsidized": [], "Night Industrial": [], "Irregular": []}

    for meter in meters:
        serial, meter_id, avg_kwh, std_kwh = meter
        avg_kwh = float(avg_kwh or 0)
        std_kwh = float(std_kwh or 0)
        variability = std_kwh / avg_kwh if avg_kwh > 0 else 0

        hourly = hourly_data.get(serial, {})
        peak_hour = max(hourly, key=hourly.get) if hourly else 12

        # Night ratio (22:00-06:00)
        night_kwh = sum(hourly.get(h, 0) for h in list(range(22, 24)) + list(range(0, 6)))
        total_kwh = sum(hourly.values()) if hourly else 1
        night_ratio = night_kwh / total_kwh if total_kwh > 0 else 0

        # Daily avg (hourly avg * 24)
        daily_kwh = avg_kwh * 24

        entry = {"meter_serial": serial, "avg_daily_kwh": round(daily_kwh, 1), "peak_hour": peak_hour}

        if variability > 0.6:
            segments["Irregular"].append(entry)
        elif night_ratio > 0.4:
            segments["Night Industrial"].append(entry)
        elif daily_kwh > 30 and 10 <= peak_hour <= 17:
            segments["Heavy Commercial"].append(entry)
        elif daily_kwh > 15 and 18 <= peak_hour <= 22:
            segments["High Residential"].append(entry)
        elif daily_kwh >= 5:
            segments["Medium Residential"].append(entry)
        else:
            segments["Low/Subsidized"].append(entry)

    descriptions = {
        "Heavy Commercial": "High consumption with daytime peak — commercial/industrial loads",
        "High Residential": "Above-average consumption with evening peak — AC, appliances",
        "Medium Residential": "Moderate consumption — typical household",
        "Low/Subsidized": "Low consumption — may qualify for subsidized tariff",
        "Night Industrial": "Significant nighttime usage — cold storage, pumps, industrial",
        "Irregular": "Highly variable consumption — needs investigation",
    }

    segment_list = []
    for name, meters_list in segments.items():
        if meters_list:
            avg = np.mean([m["avg_daily_kwh"] for m in meters_list])
            peak = max(set(m["peak_hour"] for m in meters_list), key=lambda h: sum(1 for m in meters_list if m["peak_hour"] == h))
            segment_list.append({
                "name": name, "description": descriptions[name],
                "count": len(meters_list), "avg_daily_kwh": round(float(avg), 1),
                "peak_hour": peak, "meters": meters_list,
            })

    segment_list.sort(key=lambda x: x["avg_daily_kwh"], reverse=True)

    all_daily = [m["avg_daily_kwh"] for s in segment_list for m in s["meters"]]
    total_consumers = len(all_daily)
    avg_consumption = round(float(np.mean(all_daily)), 1) if all_daily else 0

    # Global peak hour
    global_hourly_sql = text(f"""
        SELECT EXTRACT(HOUR FROM mr.time) as hr, SUM(mr.kwh_import) as total
        FROM meter_readings mr JOIN meters m ON mr.meter_id = m.meter_id
        WHERE m.meter_type = 'CONSUMER' AND mr.tenant_id = :tid AND mr.time >= :start
          {feeder_clause}
        GROUP BY hr ORDER BY total DESC LIMIT 1
    """)
    peak_result = await session.execute(global_hourly_sql, {"tid": tenant_id, "start": start})
    peak_row = peak_result.first()
    peak_demand_hour = int(peak_row[0]) if peak_row else 20

    return {
        "segments": segment_list,
        "summary": {"total_consumers": total_consumers, "avg_consumption": avg_consumption, "peak_demand_hour": peak_demand_hour},
    }


async def get_load_profile(session, tenant_id: str, feeder_id: str | None = None) -> dict:
    max_time = await session.scalar(text("SELECT MAX(time) FROM meter_readings WHERE tenant_id = :tid"), {"tid": tenant_id})
    if not max_time:
        return {"hours": []}

    start = max_time - timedelta(days=30)
    feeder_clause = f"AND m.feeder_id = '{feeder_id}'" if feeder_id else ""

    sql = text(f"""
        SELECT EXTRACT(HOUR FROM mr.time) as hr,
            AVG(mr.kwh_import) as avg_kwh,
            MAX(mr.kwh_import) as peak_kwh,
            MIN(mr.kwh_import) as min_kwh
        FROM meter_readings mr JOIN meters m ON mr.meter_id = m.meter_id
        WHERE m.meter_type = 'CONSUMER' AND mr.tenant_id = :tid AND mr.time >= :start
          {feeder_clause}
        GROUP BY hr ORDER BY hr
    """)
    result = await session.execute(sql, {"tid": tenant_id, "start": start})
    hours = [{"hour": int(r[0]), "avg_kwh": round(float(r[1]), 2),
              "peak_kwh": round(float(r[2]), 2), "min_kwh": round(float(r[3]), 2)}
             for r in result.fetchall()]

    return {"hours": hours}
