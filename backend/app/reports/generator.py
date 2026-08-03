from datetime import datetime
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from app.models import Tenant, Meter, MeterReading, MeterType, Feeder, Transformer, TheftFlag, FlagStatus
from app.losses.calculator import compute_atc_loss, compute_energy_balance, compute_loss_trend, _strip_tz


async def generate_atc_loss_report(session: AsyncSession, tenant_id: str, start: datetime, end: datetime) -> dict:
    """Generate AT&C Loss Statement data for SERC filing."""
    start, end = _strip_tz(start), _strip_tz(end)

    tenant = (await session.execute(select(Tenant).where(Tenant.tenant_id == tenant_id))).scalar_one()

    # Overall AT&C
    overall = await compute_atc_loss(session, tenant_id, start, end)

    # Per-feeder breakdown
    feeders_result = await session.execute(select(Feeder).where(Feeder.tenant_id == tenant_id))
    feeders = feeders_result.scalars().all()

    feeder_data = []
    for f in feeders:
        balance = await compute_energy_balance(session, tenant_id, "FEEDER", str(f.feeder_id), start, end)
        # Count meters under this feeder
        meter_count = await session.scalar(
            select(func.count(Meter.meter_id)).where(Meter.tenant_id == tenant_id, Meter.feeder_id == f.feeder_id)
        )
        feeder_data.append({
            "feeder_name": f.feeder_name,
            "circle": f.circle,
            "division": f.division,
            "meter_count": meter_count or 0,
            **balance,
        })
    feeder_data.sort(key=lambda x: x["loss_pct"], reverse=True)

    # Meter stats
    total_meters = await session.scalar(select(func.count(Meter.meter_id)).where(Meter.tenant_id == tenant_id))
    active_meters = await session.scalar(select(func.count(Meter.meter_id)).where(
        Meter.tenant_id == tenant_id, Meter.status == "ACTIVE"))

    # Theft stats
    theft_flags = await session.scalar(select(func.count(TheftFlag.flag_id)).where(
        TheftFlag.tenant_id == tenant_id))
    confirmed_theft = await session.scalar(select(func.count(TheftFlag.flag_id)).where(
        TheftFlag.tenant_id == tenant_id, TheftFlag.status == FlagStatus.CONFIRMED))

    return {
        "report_type": "AT&C Loss Statement",
        "tenant_name": tenant.name,
        "state": tenant.state,
        "period": {"start": start.isoformat(), "end": end.isoformat()},
        "summary": overall,
        "feeders": feeder_data,
        "meter_stats": {"total": total_meters, "active": active_meters},
        "theft_stats": {"total_flags": theft_flags, "confirmed": confirmed_theft},
    }


async def generate_rdss_progress_report(session: AsyncSession, tenant_id: str, start: datetime, end: datetime) -> dict:
    """Generate RDSS Progress Report for MoP/REC."""
    start, end = _strip_tz(start), _strip_tz(end)
    tenant = (await session.execute(select(Tenant).where(Tenant.tenant_id == tenant_id))).scalar_one()

    total_meters = await session.scalar(select(func.count(Meter.meter_id)).where(Meter.tenant_id == tenant_id))
    by_type = {}
    for mt in ("FEEDER", "DT", "CONSUMER"):
        count = await session.scalar(select(func.count(Meter.meter_id)).where(
            Meter.tenant_id == tenant_id, Meter.meter_type == mt))
        by_type[mt] = count or 0

    active = await session.scalar(select(func.count(Meter.meter_id)).where(
        Meter.tenant_id == tenant_id, Meter.status == "ACTIVE"))
    faulty = await session.scalar(select(func.count(Meter.meter_id)).where(
        Meter.tenant_id == tenant_id, Meter.status == "FAULTY"))

    # Average data quality
    avg_quality = await session.scalar(
        select(func.avg(MeterReading.quality_score)).where(MeterReading.tenant_id == tenant_id))

    # Readings count in period
    readings_count = await session.scalar(
        select(func.count()).select_from(MeterReading).where(
            MeterReading.tenant_id == tenant_id, MeterReading.time >= start, MeterReading.time < end))

    overall = await compute_atc_loss(session, tenant_id, start, end)

    return {
        "report_type": "RDSS Progress Report",
        "tenant_name": tenant.name,
        "state": tenant.state,
        "period": {"start": start.isoformat(), "end": end.isoformat()},
        "smart_meters": {
            "total_installed": total_meters,
            "by_type": by_type,
            "active": active,
            "faulty": faulty,
            "operational_pct": round(active / total_meters * 100, 1) if total_meters else 0,
        },
        "data_quality": {
            "avg_score": round(float(avg_quality or 0), 1),
            "total_readings": readings_count,
        },
        "loss_reduction": overall,
    }


async def generate_energy_audit(session: AsyncSession, tenant_id: str, start: datetime, end: datetime) -> dict:
    """Generate Energy Audit Statement for SERC regulatory filing."""
    start, end = _strip_tz(start), _strip_tz(end)
    tenant = (await session.execute(select(Tenant).where(Tenant.tenant_id == tenant_id))).scalar_one()

    overall = await compute_atc_loss(session, tenant_id, start, end)

    # Per-feeder, per-DT breakdown
    feeders_result = await session.execute(select(Feeder).where(Feeder.tenant_id == tenant_id))
    feeders = feeders_result.scalars().all()

    feeder_audit = []
    for f in feeders:
        f_balance = await compute_energy_balance(session, tenant_id, "FEEDER", str(f.feeder_id), start, end)

        dts_result = await session.execute(select(Transformer).where(Transformer.feeder_id == f.feeder_id))
        dts = dts_result.scalars().all()

        dt_audit = []
        for dt in dts:
            dt_balance = await compute_energy_balance(session, tenant_id, "DT", str(dt.dt_id), start, end)
            dt_audit.append({"dt_name": dt.dt_name, "kva": dt.rated_capacity_kva, "consumers": dt.consumer_count, **dt_balance})
        dt_audit.sort(key=lambda x: x["loss_pct"], reverse=True)

        feeder_audit.append({
            "feeder_name": f.feeder_name, "circle": f.circle, "division": f.division,
            **f_balance, "transformers": dt_audit,
        })

    return {
        "report_type": "Energy Audit Statement",
        "tenant_name": tenant.name,
        "state": tenant.state,
        "period": {"start": start.isoformat(), "end": end.isoformat()},
        "summary": overall,
        "feeders": feeder_audit,
    }
