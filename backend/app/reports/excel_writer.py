import io
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
from openpyxl.cell import MergedCell


def _autofit(ws) -> None:
    """Set column widths, skipping MergedCell objects."""
    for col_idx, col_cells in enumerate(ws.columns, 1):
        max_len = 0
        for cell in col_cells:
            if isinstance(cell, MergedCell):
                continue
            max_len = max(max_len, len(str(cell.value or "")))
        ws.column_dimensions[get_column_letter(col_idx)].width = min(max_len + 4, 30)

HEADER_FILL = PatternFill(start_color="1F4E79", end_color="1F4E79", fill_type="solid")
HEADER_FONT = Font(name="Calibri", bold=True, color="FFFFFF", size=11)
SUB_HEADER_FILL = PatternFill(start_color="D6E4F0", end_color="D6E4F0", fill_type="solid")
THIN_BORDER = Border(
    left=Side(style='thin'), right=Side(style='thin'),
    top=Side(style='thin'), bottom=Side(style='thin')
)


def write_atc_loss_excel(data: dict) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "AT&C Loss Statement"

    # Title
    ws.merge_cells("A1:F1")
    ws["A1"] = f"AT&C Loss Statement — {data['tenant_name']}"
    ws["A1"].font = Font(bold=True, size=14)
    ws["A2"] = f"State: {data['state']} | Period: {data['period']['start'][:10]} to {data['period']['end'][:10]}"
    ws["A2"].font = Font(size=10, color="666666")

    # Summary
    row = 4
    for label, key in [("Energy Input (kWh)", "energy_input_kwh"), ("Energy Consumed (kWh)", "energy_consumed_kwh"),
                        ("Loss (kWh)", "loss_kwh"), ("AT&C Loss %", "atc_loss_pct")]:
        ws.cell(row=row, column=1, value=label).font = Font(bold=True)
        val = data["summary"][key]
        ws.cell(row=row, column=2, value=f"{val:,.2f}%" if "pct" in key else f"{val:,.2f}")
        row += 1

    # Feeder breakdown
    row += 1
    ws.cell(row=row, column=1, value="Feeder-wise Breakdown").font = Font(bold=True, size=12)
    row += 1
    headers = ["Feeder", "Circle", "Division", "Meters", "Energy Input (kWh)", "Loss (kWh)", "Loss %"]
    for col, h in enumerate(headers, 1):
        cell = ws.cell(row=row, column=col, value=h)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.border = THIN_BORDER

    for f in data["feeders"]:
        row += 1
        vals = [f["feeder_name"], f["circle"], f["division"], f["meter_count"],
                round(f["energy_input_kwh"], 2), round(f["loss_kwh"], 2), round(f["loss_pct"], 2)]
        for col, v in enumerate(vals, 1):
            cell = ws.cell(row=row, column=col, value=v)
            cell.border = THIN_BORDER

    _autofit(ws)

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def write_rdss_progress_excel(data: dict) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "RDSS Progress"

    ws.merge_cells("A1:D1")
    ws["A1"] = f"RDSS Smart Metering Progress — {data['tenant_name']}"
    ws["A1"].font = Font(bold=True, size=14)
    ws["A2"] = f"State: {data['state']} | Period: {data['period']['start'][:10]} to {data['period']['end'][:10]}"

    row = 4
    ws.cell(row=row, column=1, value="Smart Meter Deployment").font = Font(bold=True, size=12)
    row += 1
    for label, val in [
        ("Total Installed", data["smart_meters"]["total_installed"]),
        ("Feeder Meters", data["smart_meters"]["by_type"].get("FEEDER", 0)),
        ("DT Meters", data["smart_meters"]["by_type"].get("DT", 0)),
        ("Consumer Meters", data["smart_meters"]["by_type"].get("CONSUMER", 0)),
        ("Active", data["smart_meters"]["active"]),
        ("Faulty", data["smart_meters"]["faulty"]),
        ("Operational %", f"{data['smart_meters']['operational_pct']}%"),
    ]:
        ws.cell(row=row, column=1, value=label).font = Font(bold=True)
        ws.cell(row=row, column=2, value=val)
        row += 1

    row += 1
    ws.cell(row=row, column=1, value="Data Quality").font = Font(bold=True, size=12)
    row += 1
    ws.cell(row=row, column=1, value="Avg Quality Score").font = Font(bold=True)
    ws.cell(row=row, column=2, value=f"{data['data_quality']['avg_score']}%")
    row += 1
    ws.cell(row=row, column=1, value="Total Readings").font = Font(bold=True)
    ws.cell(row=row, column=2, value=data["data_quality"]["total_readings"])

    row += 2
    ws.cell(row=row, column=1, value="Loss Reduction").font = Font(bold=True, size=12)
    row += 1
    ws.cell(row=row, column=1, value="AT&C Loss %").font = Font(bold=True)
    ws.cell(row=row, column=2, value=f"{data['loss_reduction']['atc_loss_pct']:.2f}%")

    _autofit(ws)

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def write_energy_audit_excel(data: dict) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "Energy Audit"

    ws.merge_cells("A1:G1")
    ws["A1"] = f"Energy Audit Statement — {data['tenant_name']}"
    ws["A1"].font = Font(bold=True, size=14)
    ws["A2"] = f"State: {data['state']} | Period: {data['period']['start'][:10]} to {data['period']['end'][:10]}"

    row = 4
    # Summary
    ws.cell(row=row, column=1, value="Overall AT&C Loss %").font = Font(bold=True)
    ws.cell(row=row, column=2, value=f"{data['summary']['atc_loss_pct']:.2f}%")

    row += 2
    # Feeder → DT breakdown
    headers = ["Feeder / DT", "KVA", "Consumers", "Input (kWh)", "Consumed (kWh)", "Loss (kWh)", "Loss %"]
    for col, h in enumerate(headers, 1):
        cell = ws.cell(row=row, column=col, value=h)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.border = THIN_BORDER

    for f in data["feeders"]:
        row += 1
        ws.cell(row=row, column=1, value=f["feeder_name"]).font = Font(bold=True)
        ws.cell(row=row, column=4, value=round(f["energy_input_kwh"], 2))
        ws.cell(row=row, column=5, value=round(f["energy_consumed_kwh"], 2))
        ws.cell(row=row, column=6, value=round(f["loss_kwh"], 2))
        ws.cell(row=row, column=7, value=round(f["loss_pct"], 2))
        for col in range(1, 8):
            ws.cell(row=row, column=col).fill = SUB_HEADER_FILL
            ws.cell(row=row, column=col).border = THIN_BORDER

        for dt in f.get("transformers", []):
            row += 1
            ws.cell(row=row, column=1, value=f"  └─ {dt['dt_name']}")
            ws.cell(row=row, column=2, value=dt.get("kva"))
            ws.cell(row=row, column=3, value=dt.get("consumers"))
            ws.cell(row=row, column=4, value=round(dt["energy_input_kwh"], 2))
            ws.cell(row=row, column=5, value=round(dt["energy_consumed_kwh"], 2))
            ws.cell(row=row, column=6, value=round(dt["loss_kwh"], 2))
            ws.cell(row=row, column=7, value=round(dt["loss_pct"], 2))
            for col in range(1, 8):
                ws.cell(row=row, column=col).border = THIN_BORDER

    _autofit(ws)

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
