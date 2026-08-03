from datetime import timedelta
from sqlalchemy import select, func, text
from sqlalchemy.ext.asyncio import AsyncSession
from app.models import TheftFlag, FlagStatus, Transformer, Feeder
from app.transformer_health.analyzer import analyze_transformer_health
from app.losses.calculator import compute_energy_balance, _strip_tz
from app.solar.analyzer import analyze_solar_potential
from app.ev.analyzer import analyze_ev_readiness


async def generate_recommendations(session: AsyncSession, tenant_id: str) -> dict:
    max_time = await session.scalar(text("SELECT MAX(time) FROM meter_readings WHERE tenant_id = :tid"), {"tid": tenant_id})
    if not max_time:
        return {"recommendations": [], "summary": {"total_recommendations": 0, "total_potential_savings_inr": 0, "by_category": {}, "by_priority": {}}}

    start = max_time - timedelta(days=30)
    recs = []
    rec_id = 0

    # 1. LOSS_REDUCTION — High-loss DTs
    feeders = (await session.execute(select(Feeder).where(Feeder.tenant_id == tenant_id))).scalars().all()
    for f in feeders:
        dts = (await session.execute(select(Transformer).where(Transformer.feeder_id == f.feeder_id))).scalars().all()
        for dt in dts:
            balance = await compute_energy_balance(session, tenant_id, "DT", str(dt.dt_id), start, max_time)
            if balance["loss_pct"] > 20:
                rec_id += 1
                savings = balance["loss_kwh"] * 0.3 * 8  # recover 30% at ₹8/kWh
                recs.append({
                    "id": rec_id, "priority": 1 if balance["loss_pct"] > 30 else 2,
                    "category": "LOSS_REDUCTION",
                    "title": f"High losses at {dt.dt_name} ({balance['loss_pct']:.1f}%)",
                    "description": f"DT {dt.dt_name} under feeder {f.feeder_name} has {balance['loss_pct']:.1f}% losses. {balance['loss_kwh']:.0f} kWh lost in last 30 days.",
                    "impact": "High" if balance["loss_pct"] > 25 else "Medium",
                    "estimated_savings_inr": round(savings),
                    "affected_assets": [dt.dt_name, f.feeder_name],
                    "action_items": ["Conduct energy audit on DT", "Check meter accuracy for all consumers", "Inspect for unauthorized connections"],
                })

    # 2. THEFT_ACTION — Unresolved flags
    theft_count = await session.scalar(select(func.count(TheftFlag.flag_id)).where(
        TheftFlag.tenant_id == tenant_id, TheftFlag.status == FlagStatus.NEW))
    theft_loss = await session.scalar(select(func.coalesce(func.sum(TheftFlag.estimated_loss_inr), 0)).where(
        TheftFlag.tenant_id == tenant_id, TheftFlag.status == FlagStatus.NEW))
    if theft_count and theft_count > 0:
        rec_id += 1
        recs.append({
            "id": rec_id, "priority": 1,
            "category": "THEFT_ACTION",
            "title": f"{theft_count} unresolved theft flags — ₹{float(theft_loss):,.0f} at risk",
            "description": f"There are {theft_count} meters flagged for potential theft/tampering that need investigation.",
            "impact": "High",
            "estimated_savings_inr": round(float(theft_loss)),
            "affected_assets": [],
            "action_items": ["Review theft flags in Investigation dashboard", "Dispatch field inspection teams", "Confirm or dismiss each flag"],
        })

    # 3. TRANSFORMER_UPGRADE — Unhealthy DTs
    health_data = await analyze_transformer_health(session, tenant_id)
    for dt in health_data:
        if dt["risk_level"] in ("HIGH", "CRITICAL"):
            rec_id += 1
            recs.append({
                "id": rec_id, "priority": 1 if dt["risk_level"] == "CRITICAL" else 2,
                "category": "TRANSFORMER_UPGRADE",
                "title": f"{dt['dt_name']} at {dt['risk_level']} risk (health: {dt['health_score']})",
                "description": dt["recommendation"],
                "impact": "High" if dt["risk_level"] == "CRITICAL" else "Medium",
                "estimated_savings_inr": 50000 if dt["risk_level"] == "CRITICAL" else 20000,
                "affected_assets": [dt["dt_name"], dt["feeder_name"]],
                "action_items": dt["issues"],
            })

    # 4. SOLAR_OPPORTUNITY
    solar = await analyze_solar_potential(session, tenant_id)
    if solar["aggregate"]["total_candidates"] > 5:
        rec_id += 1
        recs.append({
            "id": rec_id, "priority": 3,
            "category": "SOLAR_OPPORTUNITY",
            "title": f"{solar['aggregate']['total_candidates']} consumers are solar candidates ({solar['aggregate']['total_potential_solar_kw']:.0f} kW potential)",
            "description": f"Based on daytime consumption analysis, {solar['aggregate']['total_candidates']} consumers could benefit from rooftop solar installation.",
            "impact": "Medium",
            "estimated_savings_inr": round(solar["aggregate"]["total_potential_savings_kwh_month"] * 8),
            "affected_assets": [],
            "action_items": ["Send solar assessment offers to candidate consumers", "Partner with solar installers", "Set up net metering billing"],
        })

    # 5. EV_PREPARATION
    ev = await analyze_ev_readiness(session, tenant_id)
    if ev["summary"]["critical_dts"] > 0:
        rec_id += 1
        recs.append({
            "id": rec_id, "priority": 3,
            "category": "EV_PREPARATION",
            "title": f"{ev['summary']['critical_dts']} DTs need upgrade for EV readiness",
            "description": f"These transformers cannot support more than 5 Level-2 EV chargers. As EV adoption grows, these will become bottlenecks.",
            "impact": "Low",
            "estimated_savings_inr": 0,
            "affected_assets": [t["dt_name"] for t in ev["transformers"] if t["ev_chargers_supportable_l2"] < 5],
            "action_items": ["Plan capacity augmentation", "Consider load management/smart charging", "Monitor EV adoption in the area"],
        })

    recs.sort(key=lambda x: x["priority"])

    by_category = {}
    by_priority = {}
    total_savings = 0
    for r in recs:
        by_category[r["category"]] = by_category.get(r["category"], 0) + 1
        by_priority[r["priority"]] = by_priority.get(r["priority"], 0) + 1
        total_savings += r["estimated_savings_inr"]

    return {
        "recommendations": recs,
        "summary": {
            "total_recommendations": len(recs),
            "total_potential_savings_inr": round(total_savings),
            "by_category": by_category,
            "by_priority": by_priority,
        },
    }
