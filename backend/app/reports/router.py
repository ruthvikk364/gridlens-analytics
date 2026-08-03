from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession
from datetime import datetime
from app.db import get_db
from app.reports.generator import generate_atc_loss_report, generate_rdss_progress_report, generate_energy_audit
from app.reports.excel_writer import write_atc_loss_excel, write_rdss_progress_excel, write_energy_audit_excel
from app.reports.pdf_writer import write_atc_loss_pdf

router = APIRouter(prefix="/reports", tags=["reports"])

REPORT_TYPES = {
    "atc_loss": {
        "generator": generate_atc_loss_report,
        "excel": write_atc_loss_excel,
        "pdf": write_atc_loss_pdf,
        "name": "ATC_Loss_Statement",
    },
    "rdss_progress": {
        "generator": generate_rdss_progress_report,
        "excel": write_rdss_progress_excel,
        "pdf": None,
        "name": "RDSS_Progress_Report",
    },
    "energy_audit": {
        "generator": generate_energy_audit,
        "excel": write_energy_audit_excel,
        "pdf": None,
        "name": "Energy_Audit_Statement",
    },
}


@router.get("/templates")
async def list_templates():
    return [
        {
            "type": k,
            "name": v["name"],
            "formats": ["json", "xlsx"] + (["pdf"] if v["pdf"] else []),
        }
        for k, v in REPORT_TYPES.items()
    ]


@router.post("/generate")
async def generate_report(
    report_type: str = Query(...),
    format: str = Query("json"),  # json, xlsx, pdf
    start: datetime = Query(...),
    end: datetime = Query(...),
    tenant_id: str = Query(...),
    db: AsyncSession = Depends(get_db),
):
    if report_type not in REPORT_TYPES:
        return {"error": f"Unknown report type. Available: {list(REPORT_TYPES.keys())}"}

    config = REPORT_TYPES[report_type]
    data = await config["generator"](db, tenant_id, start, end)

    if format == "json":
        return data
    elif format == "xlsx":
        content = config["excel"](data)
        filename = f"{config['name']}_{start.strftime('%Y%m%d')}_{end.strftime('%Y%m%d')}.xlsx"
        return Response(
            content=content,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f"attachment; filename={filename}"},
        )
    elif format == "pdf":
        if not config["pdf"]:
            return {"error": "PDF not available for this report type"}
        content = config["pdf"](data)
        filename = f"{config['name']}_{start.strftime('%Y%m%d')}_{end.strftime('%Y%m%d')}.pdf"
        return Response(
            content=content,
            media_type="application/pdf",
            headers={"Content-Disposition": f"attachment; filename={filename}"},
        )

    return {"error": f"Unknown format: {format}"}
