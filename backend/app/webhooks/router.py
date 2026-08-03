from fastapi import APIRouter, Depends, Query
from sqlalchemy import select, delete
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel
from app.db import get_db
from app.models import WebhookConfig

router = APIRouter(prefix="/webhooks", tags=["webhooks"])


class WebhookCreate(BaseModel):
    url: str
    events: list[str]


@router.post("")
async def register_webhook(req: WebhookCreate, tenant_id: str = Query(...), db: AsyncSession = Depends(get_db)):
    wh = WebhookConfig(tenant_id=tenant_id, url=req.url, events=req.events)
    db.add(wh)
    await db.commit()
    return {"webhook_id": str(wh.webhook_id), "url": wh.url, "events": wh.events}


@router.get("")
async def list_webhooks(tenant_id: str = Query(...), db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(WebhookConfig).where(WebhookConfig.tenant_id == tenant_id))
    return [{"webhook_id": str(w.webhook_id), "url": w.url, "events": w.events, "is_active": w.is_active}
            for w in result.scalars()]


@router.delete("/{webhook_id}")
async def delete_webhook(webhook_id: str, tenant_id: str = Query(...), db: AsyncSession = Depends(get_db)):
    await db.execute(delete(WebhookConfig).where(
        WebhookConfig.webhook_id == webhook_id, WebhookConfig.tenant_id == tenant_id))
    await db.commit()
    return {"deleted": webhook_id}
