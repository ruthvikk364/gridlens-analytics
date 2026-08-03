"""
Three-layer theft detection:
1. Rule-based: immediate, obvious patterns
2. Statistical: peer comparison within same DT
3. ML: Isolation Forest on consumption profiles
"""
from datetime import datetime, timedelta
from dataclasses import dataclass, field

import numpy as np
from sqlalchemy import select, func, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Meter, MeterReading, MeterType, Transformer, Feeder


@dataclass
class TheftDetection:
    meter_id: str
    meter_serial: str
    detection_method: str  # RULE, STATISTICAL, ML
    anomaly_type: str
    confidence_score: int  # 0-100
    estimated_loss_kwh: float
    evidence: dict = field(default_factory=dict)


async def _latest_reading_time(session: AsyncSession, tenant_id: str) -> datetime:
    """Return the latest reading timestamp for this tenant, for windowing against historical data."""
    from sqlalchemy import text
    result = await session.execute(
        text("SELECT MAX(time) FROM meter_readings WHERE tenant_id = :tid"),
        {"tid": str(tenant_id)},
    )
    latest = result.scalar()
    return latest if latest else datetime.utcnow()


async def run_detection(
    session: AsyncSession,
    tenant_id: str,
    lookback_days: int = 30,
    end: datetime | None = None,
) -> list[TheftDetection]:
    """Run all 3 detection layers and return combined results."""
    if end is None:
        end = await _latest_reading_time(session, tenant_id)
    start = end - timedelta(days=lookback_days)

    detections = []
    detections.extend(await _rule_based(session, tenant_id, start, end))
    detections.extend(await _statistical(session, tenant_id, start, end))
    detections.extend(await _ml_anomaly(session, tenant_id, start, end))

    # Deduplicate: same meter + same method = keep highest confidence
    seen: dict[tuple[str, str], TheftDetection] = {}
    for d in detections:
        key = (d.meter_id, d.detection_method)
        if key not in seen or d.confidence_score > seen[key].confidence_score:
            seen[key] = d

    return sorted(seen.values(), key=lambda x: x.confidence_score, reverse=True)


async def _get_consumer_meters(session: AsyncSession, tenant_id: str) -> list[Meter]:
    result = await session.execute(
        select(Meter).where(
            Meter.tenant_id == tenant_id,
            Meter.meter_type == MeterType.CONSUMER,
        )
    )
    return result.scalars().all()


async def _get_dt_name(session: AsyncSession, dt_id) -> str:
    if dt_id is None:
        return "Unknown"
    result = await session.execute(
        select(Transformer.dt_name).where(Transformer.dt_id == dt_id)
    )
    name = result.scalar()
    return name or "Unknown"


async def _get_feeder_name(session: AsyncSession, feeder_id) -> str:
    if feeder_id is None:
        return "Unknown"
    result = await session.execute(
        select(Feeder.feeder_name).where(Feeder.feeder_id == feeder_id)
    )
    name = result.scalar()
    return name or "Unknown"


async def _get_daily_consumption(
    session: AsyncSession,
    tenant_id: str,
    meter_id,
    start: datetime,
    end: datetime,
) -> list[float]:
    """Return daily sum of kwh_import for a meter over the period."""
    sql = text("""
        SELECT
            date_trunc('day', time) AS day,
            COALESCE(SUM(kwh_import), 0.0) AS daily_kwh
        FROM meter_readings
        WHERE tenant_id = :tenant_id
          AND meter_id = :meter_id
          AND time >= :start
          AND time < :end
        GROUP BY day
        ORDER BY day
    """)
    result = await session.execute(
        sql,
        {"tenant_id": str(tenant_id), "meter_id": str(meter_id), "start": start, "end": end},
    )
    rows = result.fetchall()
    return [float(r[1]) for r in rows]


# ---------------------------------------------------------------------------
# Layer 1 — Rule-based detection
# ---------------------------------------------------------------------------

async def _rule_based(
    session: AsyncSession, tenant_id: str, start: datetime, end: datetime
) -> list[TheftDetection]:
    """
    Detect obvious theft patterns:
    - SUDDEN_DROP: consumption dropped >60% compared to prior period
    - ZERO_LOAD: meter reporting 0 kWh but voltage is present (meter bypass)
    - REVERSE_FLOW: negative kwh_import without solar/export setup
    """
    detections: list[TheftDetection] = []
    meters = await _get_consumer_meters(session, tenant_id)

    for meter in meters:
        mid = meter.meter_id
        mid_str = str(mid)
        serial = meter.meter_serial

        dt_name = await _get_dt_name(session, meter.dt_id)
        feeder_name = await _get_feeder_name(session, meter.feeder_id)

        # --- SUDDEN_DROP ---
        # last 7 days vs prior 7 days
        recent_end = end
        recent_start = end - timedelta(days=7)
        prior_end = recent_start
        prior_start = prior_end - timedelta(days=7)

        recent_q = (
            select(func.coalesce(func.avg(MeterReading.kwh_import), 0.0))
            .where(
                MeterReading.tenant_id == tenant_id,
                MeterReading.meter_id == mid,
                MeterReading.time >= recent_start,
                MeterReading.time < recent_end,
            )
        )
        prior_q = (
            select(func.coalesce(func.avg(MeterReading.kwh_import), 0.0))
            .where(
                MeterReading.tenant_id == tenant_id,
                MeterReading.meter_id == mid,
                MeterReading.time >= prior_start,
                MeterReading.time < prior_end,
            )
        )

        recent_avg = float((await session.execute(recent_q)).scalar() or 0.0)
        prior_avg = float((await session.execute(prior_q)).scalar() or 0.0)

        if prior_avg > 0.5:  # only flag if there was actual prior consumption
            drop_pct = (prior_avg - recent_avg) / prior_avg * 100
            if drop_pct > 60:
                confidence = min(95, int(70 + (drop_pct - 60) * 1.25))
                daily = await _get_daily_consumption(session, tenant_id, mid, start, end)
                # estimated loss: difference * 7 days
                loss_kwh = (prior_avg - recent_avg) * 24 * 7  # avg hourly reading * 7 days
                detections.append(
                    TheftDetection(
                        meter_id=mid_str,
                        meter_serial=serial,
                        detection_method="RULE",
                        anomaly_type="SUDDEN_DROP",
                        confidence_score=confidence,
                        estimated_loss_kwh=round(max(0.0, loss_kwh), 2),
                        evidence={
                            "daily_consumption": daily,
                            "recent_avg_kwh": round(recent_avg, 3),
                            "prior_avg_kwh": round(prior_avg, 3),
                            "drop_pct": round(drop_pct, 1),
                            "dt_name": dt_name,
                            "feeder_name": feeder_name,
                        },
                    )
                )

        # --- ZERO_LOAD ---
        # Avg kwh_import < 0.1 but voltage_avg > 180
        zero_q = (
            select(
                func.coalesce(func.avg(MeterReading.kwh_import), 0.0),
                func.coalesce(func.avg(MeterReading.voltage_avg), 0.0),
            )
            .where(
                MeterReading.tenant_id == tenant_id,
                MeterReading.meter_id == mid,
                MeterReading.time >= start,
                MeterReading.time < end,
            )
        )
        row = (await session.execute(zero_q)).first()
        if row:
            avg_kwh = float(row[0] or 0.0)
            avg_voltage = float(row[1] or 0.0)
            if avg_kwh < 0.1 and avg_voltage > 180:
                daily = await _get_daily_consumption(session, tenant_id, mid, start, end)
                detections.append(
                    TheftDetection(
                        meter_id=mid_str,
                        meter_serial=serial,
                        detection_method="RULE",
                        anomaly_type="ZERO_LOAD",
                        confidence_score=90,
                        estimated_loss_kwh=0.0,
                        evidence={
                            "daily_consumption": daily,
                            "avg_kwh_import": round(avg_kwh, 4),
                            "avg_voltage": round(avg_voltage, 2),
                            "dt_name": dt_name,
                            "feeder_name": feeder_name,
                        },
                    )
                )

        # --- REVERSE_FLOW ---
        # Any kwh_import < 0
        rev_q = (
            select(func.count())
            .where(
                MeterReading.tenant_id == tenant_id,
                MeterReading.meter_id == mid,
                MeterReading.time >= start,
                MeterReading.time < end,
                MeterReading.kwh_import < 0,
            )
        )
        neg_count = int((await session.execute(rev_q)).scalar() or 0)
        if neg_count > 0:
            min_q = (
                select(func.min(MeterReading.kwh_import))
                .where(
                    MeterReading.tenant_id == tenant_id,
                    MeterReading.meter_id == mid,
                    MeterReading.time >= start,
                    MeterReading.time < end,
                    MeterReading.kwh_import < 0,
                )
            )
            min_kwh = float((await session.execute(min_q)).scalar() or 0.0)
            daily = await _get_daily_consumption(session, tenant_id, mid, start, end)
            detections.append(
                TheftDetection(
                    meter_id=mid_str,
                    meter_serial=serial,
                    detection_method="RULE",
                    anomaly_type="REVERSE_FLOW",
                    confidence_score=95,
                    estimated_loss_kwh=abs(min_kwh),
                    evidence={
                        "daily_consumption": daily,
                        "negative_reading_count": neg_count,
                        "min_kwh_import": round(min_kwh, 4),
                        "dt_name": dt_name,
                        "feeder_name": feeder_name,
                    },
                )
            )

    return detections


# ---------------------------------------------------------------------------
# Layer 2 — Statistical (peer comparison within same DT)
# ---------------------------------------------------------------------------

async def _statistical(
    session: AsyncSession, tenant_id: str, start: datetime, end: datetime
) -> list[TheftDetection]:
    """
    Compare each consumer's consumption against peers on the same DT.
    Flag if consumption is < 40% of DT peer median (PEER_OUTLIER).
    Confidence based on how far below median.
    """
    detections: list[TheftDetection] = []

    # Get all DTs for this tenant
    dts_result = await session.execute(
        select(Transformer).where(Transformer.tenant_id == tenant_id)
    )
    dts = dts_result.scalars().all()

    for dt in dts:
        # Get all consumer meters under this DT
        meters_result = await session.execute(
            select(Meter).where(
                Meter.tenant_id == tenant_id,
                Meter.dt_id == dt.dt_id,
                Meter.meter_type == MeterType.CONSUMER,
            )
        )
        meters = meters_result.scalars().all()
        if len(meters) < 3:  # need enough peers for comparison
            continue

        feeder_name = await _get_feeder_name(session, dt.feeder_id)

        # Compute avg daily kwh for each meter
        meter_avgs: dict[str, float] = {}
        for meter in meters:
            avg_q = (
                select(func.coalesce(func.avg(MeterReading.kwh_import), 0.0))
                .where(
                    MeterReading.tenant_id == tenant_id,
                    MeterReading.meter_id == meter.meter_id,
                    MeterReading.time >= start,
                    MeterReading.time < end,
                )
            )
            avg = float((await session.execute(avg_q)).scalar() or 0.0)
            meter_avgs[str(meter.meter_id)] = avg

        avgs = list(meter_avgs.values())
        if not avgs:
            continue

        peer_median = float(np.median(avgs))
        if peer_median <= 0.1:
            continue  # skip DTs with near-zero median (all zero = whole area problem)

        for meter in meters:
            mid_str = str(meter.meter_id)
            meter_avg = meter_avgs[mid_str]

            if peer_median > 0 and meter_avg < 0.4 * peer_median:
                # How far below: deviation ratio (0 = at 40%, 1 = at 0%)
                deviation = (0.4 * peer_median - meter_avg) / (0.4 * peer_median)
                deviation = max(0.0, min(1.0, deviation))
                confidence = int(70 + deviation * 30)

                daily = await _get_daily_consumption(session, tenant_id, meter.meter_id, start, end)
                loss_kwh = (peer_median - meter_avg) * 24 * 30  # rough estimate over period

                detections.append(
                    TheftDetection(
                        meter_id=mid_str,
                        meter_serial=meter.meter_serial,
                        detection_method="STATISTICAL",
                        anomaly_type="PEER_OUTLIER",
                        confidence_score=confidence,
                        estimated_loss_kwh=round(max(0.0, loss_kwh), 2),
                        evidence={
                            "daily_consumption": daily,
                            "peer_median_kwh": round(peer_median, 3),
                            "meter_avg_kwh": round(meter_avg, 3),
                            "pct_of_median": round(meter_avg / peer_median * 100, 1),
                            "dt_name": dt.dt_name,
                            "feeder_name": feeder_name,
                            "peer_count": len(meters),
                        },
                    )
                )

    return detections


# ---------------------------------------------------------------------------
# Layer 3 — ML (Isolation Forest)
# ---------------------------------------------------------------------------

async def _ml_anomaly(
    session: AsyncSession, tenant_id: str, start: datetime, end: datetime
) -> list[TheftDetection]:
    """
    Use Isolation Forest on consumption feature vectors:
    - avg_daily_kwh
    - std_daily_kwh (variability)
    - avg_power_factor
    - pct_low_voltage_readings (voltage < 200V)
    - consumption_trend (slope over time)

    Flag outliers as PATTERN anomalies.
    """
    from sklearn.ensemble import IsolationForest

    meters = await _get_consumer_meters(session, tenant_id)
    if len(meters) < 5:
        return []

    # Build feature vectors for all consumer meters
    features: list[list[float]] = []
    meter_data: list[dict] = []

    for meter in meters:
        mid = meter.meter_id
        mid_str = str(mid)

        # Daily readings
        daily_sql = text("""
            SELECT
                date_trunc('day', time) AS day,
                COALESCE(SUM(kwh_import), 0.0) AS daily_kwh,
                COALESCE(AVG(power_factor), 1.0) AS avg_pf,
                COALESCE(
                    SUM(CASE WHEN voltage_avg < 200 THEN 1 ELSE 0 END)::float /
                    NULLIF(COUNT(*), 0), 0.0
                ) AS low_voltage_pct
            FROM meter_readings
            WHERE tenant_id = :tenant_id
              AND meter_id = :meter_id
              AND time >= :start
              AND time < :end
            GROUP BY day
            ORDER BY day
        """)
        result = await session.execute(
            daily_sql,
            {"tenant_id": str(tenant_id), "meter_id": mid_str, "start": start, "end": end},
        )
        rows = result.fetchall()

        if len(rows) < 7:  # need at least a week of data
            continue

        daily_kwh = [float(r[1]) for r in rows]
        avg_pf_vals = [float(r[2]) for r in rows]
        low_v_pct_vals = [float(r[3]) for r in rows]

        avg_daily_kwh = float(np.mean(daily_kwh))
        std_daily_kwh = float(np.std(daily_kwh))
        avg_power_factor = float(np.mean(avg_pf_vals))
        pct_low_voltage = float(np.mean(low_v_pct_vals))

        # Consumption trend: linear regression slope
        n = len(daily_kwh)
        x = np.arange(n, dtype=float)
        if n > 1 and np.std(x) > 0:
            slope = float(np.polyfit(x, daily_kwh, 1)[0])
        else:
            slope = 0.0

        features.append([avg_daily_kwh, std_daily_kwh, avg_power_factor, pct_low_voltage, slope])
        meter_data.append(
            {
                "meter_id": mid_str,
                "meter_serial": meter.meter_serial,
                "dt_id": meter.dt_id,
                "feeder_id": meter.feeder_id,
                "daily_kwh": daily_kwh,
                "avg_daily_kwh": avg_daily_kwh,
                "avg_power_factor": avg_power_factor,
                "pct_low_voltage": pct_low_voltage,
                "slope": slope,
            }
        )

    if len(features) < 5:
        return []

    X = np.array(features, dtype=float)

    # Replace any NaN/inf
    X = np.nan_to_num(X, nan=0.0, posinf=0.0, neginf=0.0)

    clf = IsolationForest(contamination=0.1, random_state=42, n_estimators=100)
    clf.fit(X)
    scores = clf.decision_function(X)  # negative = more anomalous

    detections: list[TheftDetection] = []
    for i, (score, md) in enumerate(zip(scores, meter_data)):
        if score < -0.1:
            # Map score to confidence: score -0.1 → 60, score -0.5 → 95
            raw_conf = 60 + (abs(score) - 0.1) / 0.4 * 35
            confidence = int(min(95, max(60, raw_conf)))

            dt_name = await _get_dt_name(session, md["dt_id"])
            feeder_name = await _get_feeder_name(session, md["feeder_id"])

            # Loss estimate: avg_daily * 30 * deviation from mean
            feature_avg = float(np.mean([f[0] for f in features]))
            excess_avg = max(0.0, feature_avg - md["avg_daily_kwh"])
            loss_kwh = excess_avg * 30

            detections.append(
                TheftDetection(
                    meter_id=md["meter_id"],
                    meter_serial=md["meter_serial"],
                    detection_method="ML",
                    anomaly_type="PATTERN",
                    confidence_score=confidence,
                    estimated_loss_kwh=round(loss_kwh, 2),
                    evidence={
                        "daily_consumption": md["daily_kwh"],
                        "avg_daily_kwh": round(md["avg_daily_kwh"], 3),
                        "avg_power_factor": round(md["avg_power_factor"], 3),
                        "pct_low_voltage": round(md["pct_low_voltage"] * 100, 1),
                        "consumption_trend_slope": round(md["slope"], 4),
                        "anomaly_score": round(float(score), 4),
                        "dt_name": dt_name,
                        "feeder_name": feeder_name,
                    },
                )
            )

    return detections
