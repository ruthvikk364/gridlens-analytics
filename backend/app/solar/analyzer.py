from datetime import timedelta
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession
import numpy as np

COST_PER_KW = 50000  # ₹50,000/kW installed
TARIFF_PER_KWH = 8.0  # ₹8/kWh avg


async def analyze_solar_potential(session: AsyncSession, tenant_id: str, feeder_id: str | None = None) -> dict:
    max_time = await session.scalar(text("SELECT MAX(time) FROM meter_readings WHERE tenant_id = :tid"), {"tid": tenant_id})
    if not max_time:
        return {"solar_candidates": [], "existing_solar": [], "aggregate": {"total_candidates": 0, "total_potential_solar_kw": 0, "total_potential_savings_kwh_month": 0}}

    start = max_time - timedelta(days=30)
    feeder_clause = f"AND m.feeder_id = '{feeder_id}'" if feeder_id else ""

    # Get per-consumer daytime vs total consumption
    sql = text(f"""
        SELECT m.meter_serial,
            SUM(mr.kwh_import) as total_kwh,
            SUM(CASE WHEN EXTRACT(HOUR FROM mr.time) BETWEEN 10 AND 16 THEN mr.kwh_import ELSE 0 END) as daytime_kwh,
            SUM(COALESCE(mr.kwh_export, 0)) as total_export,
            AVG(mr.kwh_import) as avg_hourly
        FROM meter_readings mr JOIN meters m ON mr.meter_id = m.meter_id
        WHERE m.meter_type = 'CONSUMER' AND mr.tenant_id = :tid AND mr.time >= :start
          {feeder_clause}
        GROUP BY m.meter_serial
    """)
    result = await session.execute(sql, {"tid": tenant_id, "start": start})
    rows = result.fetchall()

    # Get DT/feeder names for each meter
    meter_info_sql = text(f"""
        SELECT m.meter_serial, t.dt_name, f.feeder_name
        FROM meters m
        LEFT JOIN transformers t ON m.dt_id = t.dt_id
        LEFT JOIN feeders f ON m.feeder_id = f.feeder_id
        WHERE m.meter_type = 'CONSUMER' AND m.tenant_id = :tid {feeder_clause}
    """)
    info_result = await session.execute(meter_info_sql, {"tid": tenant_id})
    meter_info = {r[0]: {"dt_name": r[1], "feeder_name": r[2]} for r in info_result.fetchall()}

    candidates = []
    existing_solar = []

    for row in rows:
        serial, total_kwh, daytime_kwh, total_export, avg_hourly = row
        total_kwh = float(total_kwh or 0)
        daytime_kwh = float(daytime_kwh or 0)
        total_export = float(total_export or 0)
        avg_hourly = float(avg_hourly or 0)

        if total_kwh == 0:
            continue

        daytime_pct = (daytime_kwh / total_kwh * 100) if total_kwh > 0 else 0
        daily_kwh = total_kwh / 30

        # Existing solar
        if total_export > 0:
            existing_solar.append({
                "meter_serial": serial,
                "avg_daily_export_kwh": round(total_export / 30, 1),
                "avg_daily_import_kwh": round(daily_kwh, 1),
                "self_consumption_pct": round((1 - total_export / (total_kwh + total_export)) * 100, 1),
            })

        # Solar candidates: daytime consumption > 30% and daily > 5 kWh
        if daytime_pct > 30 and daily_kwh > 5:
            daytime_daily = daytime_kwh / 30
            solar_kw = round(daytime_daily * 0.3, 1)  # 30% of daytime as panel size
            monthly_savings_kwh = solar_kw * 4.5 * 30  # 4.5 peak sun hours/day in UP
            savings_pct = (monthly_savings_kwh / (daily_kwh * 30)) * 100 if daily_kwh > 0 else 0
            annual_savings_inr = monthly_savings_kwh * 12 * TARIFF_PER_KWH
            install_cost = solar_kw * COST_PER_KW
            roi_years = install_cost / annual_savings_inr if annual_savings_inr > 0 else 99

            info = meter_info.get(serial, {})
            candidates.append({
                "meter_serial": serial,
                "dt_name": info.get("dt_name", ""),
                "feeder_name": info.get("feeder_name", ""),
                "avg_daily_kwh": round(daily_kwh, 1),
                "daytime_pct": round(daytime_pct, 1),
                "estimated_solar_kw": solar_kw,
                "estimated_savings_pct": round(min(savings_pct, 100), 1),
                "roi_years": round(roi_years, 1),
                "net_metering_eligible": solar_kw <= 10,
            })

    candidates.sort(key=lambda x: x["roi_years"])

    total_kw = sum(c["estimated_solar_kw"] for c in candidates)
    total_monthly = sum(c["estimated_solar_kw"] * 4.5 * 30 for c in candidates)

    return {
        "solar_candidates": candidates,
        "existing_solar": existing_solar,
        "aggregate": {
            "total_candidates": len(candidates),
            "total_potential_solar_kw": round(total_kw, 1),
            "total_potential_savings_kwh_month": round(total_monthly, 0),
        },
    }
