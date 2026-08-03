from datetime import timedelta
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession
from app.models import Transformer, Feeder
import numpy as np

L1_KW = 3.3
L2_KW = 7.2


async def analyze_ev_readiness(session: AsyncSession, tenant_id: str) -> dict:
    max_time = await session.scalar(text("SELECT MAX(time) FROM meter_readings WHERE tenant_id = :tid"), {"tid": tenant_id})
    if not max_time:
        return {"feeders": [], "transformers": [], "summary": {"total_spare_capacity_kw": 0, "total_l1_chargers": 0, "total_l2_chargers": 0, "critical_dts": 0}}

    start = max_time - timedelta(days=30)

    # Per-DT analysis
    dt_sql = text("""
        SELECT t.dt_id, t.dt_name, t.rated_capacity_kva, f.feeder_name,
            MAX(sub.hourly_kwh) as peak_load_kw
        FROM transformers t
        JOIN feeders f ON t.feeder_id = f.feeder_id
        LEFT JOIN (
            SELECT m.dt_id, date_trunc('hour', mr.time) as hr, SUM(mr.kwh_import) as hourly_kwh
            FROM meter_readings mr JOIN meters m ON mr.meter_id = m.meter_id
            WHERE mr.tenant_id = :tid AND mr.time >= :start AND m.meter_type IN ('DT', 'CONSUMER')
            GROUP BY m.dt_id, hr
        ) sub ON sub.dt_id = t.dt_id
        WHERE t.tenant_id = :tid
        GROUP BY t.dt_id, t.dt_name, t.rated_capacity_kva, f.feeder_name
    """)
    result = await session.execute(dt_sql, {"tid": tenant_id, "start": start})
    dt_rows = result.fetchall()

    transformers = []
    total_spare = 0
    total_l1 = 0
    total_l2 = 0
    critical = 0

    for row in dt_rows:
        dt_id, dt_name, rated_kva, feeder_name, peak_kw = row
        rated_kva = float(rated_kva or 100)
        peak_kw = float(peak_kw or 0)
        spare = max(0, rated_kva - peak_kw)
        l1 = int(spare / L1_KW)
        l2 = int(spare / L2_KW)

        # Night load profile
        night_sql = text("""
            SELECT EXTRACT(HOUR FROM mr.time) as hr, AVG(mr.kwh_import) as avg_kwh
            FROM meter_readings mr JOIN meters m ON mr.meter_id = m.meter_id
            WHERE m.dt_id = :dt_id AND mr.tenant_id = :tid AND mr.time >= :start
              AND EXTRACT(HOUR FROM mr.time) IN (22,23,0,1,2,3,4,5)
            GROUP BY hr ORDER BY hr
        """)
        night_result = await session.execute(night_sql, {"dt_id": str(dt_id), "tid": tenant_id, "start": start})
        night_profile = [{"hour": int(r[0]), "avg_kwh": round(float(r[1]), 2)} for r in night_result.fetchall()]

        spare_pct = (spare / rated_kva * 100) if rated_kva > 0 else 0
        is_critical = l2 < 5
        if is_critical:
            critical += 1

        risk_msg = "Can handle EV adoption" if l2 > 10 else "Limited capacity — upgrade needed for mass EV" if l2 > 3 else "Critical — cannot support significant EV load"

        transformers.append({
            "dt_name": dt_name, "feeder_name": feeder_name,
            "rated_kva": rated_kva, "current_peak_load_kw": round(peak_kw, 1),
            "spare_capacity_kw": round(spare, 1),
            "spare_capacity_pct": round(spare_pct, 1),
            "ev_chargers_supportable_l1": l1, "ev_chargers_supportable_l2": l2,
            "risk_if_10pct_evs": risk_msg,
            "night_load_profile": night_profile,
        })

        total_spare += spare
        total_l1 += l1
        total_l2 += l2

    # Per-feeder summary
    feeders_result = await session.execute(select(Feeder).where(Feeder.tenant_id == tenant_id))
    feeders = []
    for f in feeders_result.scalars():
        feeder_dts = [t for t in transformers if t["feeder_name"] == f.feeder_name]
        feeder_spare = sum(t["spare_capacity_kw"] for t in feeder_dts)
        feeders.append({
            "feeder_name": f.feeder_name, "rated_kva": 500,
            "current_peak_load_kw": sum(t["current_peak_load_kw"] for t in feeder_dts),
            "spare_capacity_kw": round(feeder_spare, 1),
            "ev_chargers_supportable_l1": int(feeder_spare / L1_KW),
            "ev_chargers_supportable_l2": int(feeder_spare / L2_KW),
            "night_spare_capacity_kw": round(feeder_spare * 1.3, 1),
            "recommendation": "Adequate for initial EV rollout" if feeder_spare > 100 else "Capacity augmentation recommended",
        })

    return {
        "feeders": feeders,
        "transformers": sorted(transformers, key=lambda x: x["spare_capacity_kw"]),
        "summary": {
            "total_spare_capacity_kw": round(total_spare, 1),
            "total_l1_chargers": total_l1,
            "total_l2_chargers": total_l2,
            "critical_dts": critical,
        },
    }
