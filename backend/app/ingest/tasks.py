import asyncio

from app.db import async_session
from app.ingest.base import RawReading
from app.ingest.csv_adapter import CSVAdapter
from app.ingest.cim_xml_adapter import CIMXMLAdapter
from app.ingest.persist import persist_readings
from app.worker import celery_app

ADAPTERS = {"csv": CSVAdapter, "cim-xml": CIMXMLAdapter}


@celery_app.task(name="ingest.process")
def process_ingest_job(file_bytes_hex: str, tenant_id: str, format: str) -> dict:
    file_bytes = bytes.fromhex(file_bytes_hex)
    adapter = ADAPTERS[format]()
    readings = adapter.parse(file_bytes)
    count = asyncio.run(_persist(tenant_id, readings, format.upper()))
    return {"status": "completed", "records_saved": count}


async def _persist(tenant_id: str, readings: list[RawReading], source: str) -> int:
    async with async_session() as session:
        return await persist_readings(session, tenant_id, readings, source)
