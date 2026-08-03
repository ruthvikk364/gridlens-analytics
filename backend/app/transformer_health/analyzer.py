from datetime import timedelta
from sqlalchemy import select, func, text
from sqlalchemy.ext.asyncio import AsyncSession
from app.models import Meter, MeterReading, MeterType, Transformer, Feeder
import numpy as np


async def analyze_transformer_health(session: AsyncSession, tenant_id: str, dt_id: str | None = None) -> list[dict]:
    q = select(Transformer, Feeder.feeder_name).join(Feeder, Transformer.feeder_id == Feeder.feeder_id).where(Transformer.tenant_id == tenant_id)
    if dt_id:
        q = q.where(Transformer.dt_id == dt_id)
    result = await session.execute(q)
    rows = result.all()

    max_time = await session.scalar(select(func.max(MeterReading.time)).where(MeterReading.tenant_id == tenant_id))
    if not max_time:
        return []
    start = max_time - timedelta(days=30)

    results = []
    for row in rows:
        dt, feeder_name = row.Transformer, row.feeder_name
        rated_kva = dt.rated_capacity_kva or 100

        # Get DT meter readings
        dt_readings = await session.execute(text("""
            SELECT mr.kwh_import, mr.voltage_avg, mr.power_factor, mr.current_avg
            FROM meter_readings mr JOIN meters m ON mr.meter_id = m.meter_id
            WHERE m.dt_id = :dt_id AND m.meter_type = 'DT' AND mr.tenant_id = :tid
              AND mr.time >= :start AND mr.time <= :end
        """), {"dt_id": str(dt.dt_id), "tid": tenant_id, "start": start, "end": max_time})
        dt_rows = dt_readings.fetchall()

        if not dt_rows:
            results.append(_empty_dt(dt, feeder_name))
            continue

        kwh_vals = [r[0] for r in dt_rows if r[0] is not None]
        voltage_vals = [r[1] for r in dt_rows if r[1] is not None]
        pf_vals = [r[2] for r in dt_rows if r[2] is not None]

        avg_kwh = np.mean(kwh_vals) if kwh_vals else 0
        avg_load_kw = avg_kwh  # hourly readings ≈ kW
        loading_pct = (avg_load_kw / rated_kva) * 100 if rated_kva > 0 else 0

        avg_voltage = np.mean(voltage_vals) if voltage_vals else 230
        voltage_violations = sum(1 for v in voltage_vals if v < 180 or v > 260)
        violation_pct = (voltage_violations / len(voltage_vals) * 100) if voltage_vals else 0

        avg_pf = np.mean(pf_vals) if pf_vals else 0.9
        # PF trend: compare first half vs second half
        if len(pf_vals) > 10:
            first_half = np.mean(pf_vals[:len(pf_vals)//2])
            second_half = np.mean(pf_vals[len(pf_vals)//2:])
            pf_trend = "degrading" if second_half < first_half * 0.98 else ("improving" if second_half > first_half * 1.02 else "stable")
        else:
            pf_trend = "stable"

        # Consumer load imbalance
        consumer_sql = text("""
            SELECT m.meter_id, AVG(mr.kwh_import) as avg_kwh
            FROM meter_readings mr JOIN meters m ON mr.meter_id = m.meter_id
            WHERE m.dt_id = :dt_id AND m.meter_type = 'CONSUMER' AND mr.tenant_id = :tid
              AND mr.time >= :start
            GROUP BY m.meter_id
        """)
        consumer_result = await session.execute(consumer_sql, {"dt_id": str(dt.dt_id), "tid": tenant_id, "start": start})
        consumer_avgs = [r[1] for r in consumer_result.fetchall() if r[1] is not None]
        load_imbalance = float(np.std(consumer_avgs) / np.mean(consumer_avgs)) if consumer_avgs and np.mean(consumer_avgs) > 0 else 0

        # Health score
        score = 100
        issues = []

        if loading_pct > 120:
            score -= 40; issues.append(f"Severely overloaded at {loading_pct:.0f}% of rated capacity")
        elif loading_pct > 100:
            score -= 25; issues.append(f"Overloaded at {loading_pct:.0f}% of rated capacity")
        elif loading_pct > 80:
            score -= 10; issues.append(f"High loading at {loading_pct:.0f}%")

        if avg_voltage < 210 or avg_voltage > 245:
            score -= 15; issues.append(f"Avg voltage {avg_voltage:.0f}V outside normal range")

        if violation_pct > 5:
            score -= 10; issues.append(f"{violation_pct:.1f}% of readings have voltage violations")

        if avg_pf < 0.80:
            score -= 20; issues.append(f"Very low power factor: {avg_pf:.2f}")
        elif avg_pf < 0.85:
            score -= 10; issues.append(f"Low power factor: {avg_pf:.2f}")

        if pf_trend == "degrading":
            score -= 10; issues.append("Power factor is degrading over time")

        if load_imbalance > 0.8:
            score -= 10; issues.append(f"High consumer load imbalance (CV={load_imbalance:.2f})")
        elif load_imbalance > 0.5:
            score -= 5; issues.append(f"Moderate load imbalance (CV={load_imbalance:.2f})")

        score = max(0, score)
        risk = "CRITICAL" if score < 40 else "HIGH" if score < 60 else "MEDIUM" if score < 80 else "LOW"

        recommendation = _recommend(risk, issues, loading_pct, avg_pf)

        results.append({
            "dt_id": str(dt.dt_id), "dt_name": dt.dt_name, "rated_kva": rated_kva,
            "feeder_name": feeder_name, "lat": dt.lat, "lng": dt.lng,
            "health_score": score, "risk_level": risk,
            "loading_pct": round(loading_pct, 1),
            "avg_voltage": round(avg_voltage, 1),
            "voltage_violations": voltage_violations,
            "avg_power_factor": round(avg_pf, 3),
            "pf_trend": pf_trend,
            "load_imbalance_score": round(load_imbalance, 3),
            "issues": issues, "recommendation": recommendation,
        })

    results.sort(key=lambda x: x["health_score"])
    return results


def _empty_dt(dt, feeder_name):
    return {"dt_id": str(dt.dt_id), "dt_name": dt.dt_name, "rated_kva": dt.rated_capacity_kva,
            "feeder_name": feeder_name, "health_score": 50, "risk_level": "MEDIUM",
            "loading_pct": 0, "avg_voltage": 0, "voltage_violations": 0,
            "avg_power_factor": 0, "pf_trend": "stable", "load_imbalance_score": 0,
            "issues": ["No data available"], "recommendation": "Install DT meter for monitoring"}


def _recommend(risk, issues, loading, pf):
    if risk == "CRITICAL":
        return "Immediate inspection required. Consider load shedding or transformer replacement."
    if risk == "HIGH":
        parts = []
        if loading > 100: parts.append("reduce load or upgrade transformer capacity")
        if pf < 0.85: parts.append("install capacitor bank for PF correction")
        return "Schedule priority maintenance. " + ", ".join(parts).capitalize() + "." if parts else "Schedule priority maintenance."
    if risk == "MEDIUM":
        return "Monitor closely. Schedule preventive maintenance within next quarter."
    return "Operating normally. Continue routine maintenance schedule."
