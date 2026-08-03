import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models import WebhookConfig


async def dispatch_webhook(session: AsyncSession, tenant_id: str, event: str, payload: dict):
    """Send webhook to all registered URLs for this event."""
    result = await session.execute(
        select(WebhookConfig).where(
            WebhookConfig.tenant_id == tenant_id,
            WebhookConfig.is_active == 1,
        )
    )
    configs = result.scalars().all()

    results = []
    async with httpx.AsyncClient(timeout=5) as client:
        for config in configs:
            if event in (config.events or []):
                try:
                    resp = await client.post(config.url, json={"event": event, "tenant_id": str(tenant_id), "data": payload})
                    results.append({"url": config.url, "status": resp.status_code})
                except Exception as e:
                    results.append({"url": config.url, "status": "error", "message": str(e)})
    return results
