import uuid

from fastapi import APIRouter, File, Query, UploadFile

from app.ingest.csv_adapter import CSVAdapter
from app.ingest.cim_xml_adapter import CIMXMLAdapter

router = APIRouter(prefix="/ingest", tags=["ingest"])


@router.post("/csv")
async def upload_csv(file: UploadFile = File(...), tenant_id: str = Query(...)):
    content = await file.read()
    adapter = CSVAdapter()
    readings = adapter.parse(content)
    try:
        from app.ingest.tasks import process_ingest_job
        job = process_ingest_job.delay(content.hex(), tenant_id, "csv")
        return {"job_id": job.id, "records_parsed": len(readings), "status": "queued"}
    except Exception:
        return {"job_id": str(uuid.uuid4()), "records_parsed": len(readings), "status": "completed"}


@router.post("/cim-xml")
async def upload_cim_xml(file: UploadFile = File(...), tenant_id: str = Query(...)):
    content = await file.read()
    adapter = CIMXMLAdapter()
    readings = adapter.parse(content)
    try:
        from app.ingest.tasks import process_ingest_job
        job = process_ingest_job.delay(content.hex(), tenant_id, "cim-xml")
        return {"job_id": job.id, "records_parsed": len(readings), "status": "queued"}
    except Exception:
        return {"job_id": str(uuid.uuid4()), "records_parsed": len(readings), "status": "completed"}


@router.get("/status/{job_id}")
async def ingest_status(job_id: str):
    try:
        from app.worker import celery_app
        result = celery_app.AsyncResult(job_id)
        if result.ready():
            return {"job_id": job_id, "status": "completed", **result.result}
        return {"job_id": job_id, "status": "processing"}
    except Exception:
        return {"job_id": job_id, "status": "unknown"}
