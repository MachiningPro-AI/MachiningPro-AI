"""Decision Package export service.

Formats:
  JSON   — full structured package           → YES
  PDF    — human-readable report (reportlab) → YES
  XLSX   — tabular data (openpyxl)           → YES
  DOCX   — OOXML (no python-docx required)  → YES
  CSV    — tabular operations/tools/params   → YES
  ZIP    — JSON + NC text + XLSX bundle      → YES

Safety:
  NC text exported with ENGINEERING_PREVIEW label.
  NC_PROGRAM_CAN_DISPATCH_CNC=NO embedded in every export.
  PRODUCTION_READY=NO embedded in every export.

DECISION_PACKAGE_PDF_EXPORT=YES
DECISION_PACKAGE_DOCX_EXPORT=YES
DECISION_PACKAGE_XLSX_EXPORT=YES
DECISION_PACKAGE_CSV_EXPORT=YES
DECISION_PACKAGE_JSON_EXPORT=YES
DECISION_PACKAGE_ZIP_EXPORT=YES
"""
from __future__ import annotations

import io
import json
import zipfile
from datetime import UTC, datetime
from typing import Any

# ---------------------------------------------------------------------------
# Safety metadata embedded in every export
# ---------------------------------------------------------------------------

_SAFETY_FOOTER = (
    "ENGINEERING PREVIEW — NOT PRODUCTION APPROVED — "
    "NC_PROGRAM_CAN_DISPATCH_CNC=NO — PRODUCTION_READY=NO — "
    "REAL_MACHINE_WRITE_ENABLED=NO"
)

_SAFETY_META: dict[str, Any] = {
    "PRODUCTION_READY": False,
    "NC_PROGRAM_CAN_DISPATCH_CNC": False,
    "REAL_MACHINE_WRITE_ENABLED": False,
    "AUTONOMOUS_WORKFLOW_CAN_APPROVE_PRODUCTION": False,
    "engineering_status": "ENGINEERING_PREVIEW",
}


# ---------------------------------------------------------------------------
# JSON export
# ---------------------------------------------------------------------------

def export_json(result_dict: dict, nc_text: str | None = None) -> bytes:
    """Export the full workflow result + optional NC text as JSON."""
    payload = {
        "export_format": "MachiningPro-AutonomousWorkflow-JSON",
        "export_version": "1.0",
        "exported_at": _now_iso(),
        "safety": _SAFETY_META,
        "workflow": _sanitise(result_dict),
    }
    if nc_text:
        payload["nc_program"] = {
            "text": nc_text,
            "engineering_preview": True,
            "nc_program_can_dispatch_cnc": False,
            "production_release": False,
        }
    return json.dumps(payload, indent=2, default=str).encode()


# ---------------------------------------------------------------------------
# PDF export (reportlab)
# ---------------------------------------------------------------------------

def export_pdf(result_dict: dict, nc_text: str | None = None) -> bytes:
    """Generate a structured PDF engineering report using reportlab."""
    try:
        from reportlab.lib import colors
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
        from reportlab.lib.units import mm
        from reportlab.platypus import (
            Paragraph,
            SimpleDocTemplate,
            Spacer,
            Table,
            TableStyle,
        )
    except ImportError:
        raise RuntimeError("reportlab is required for PDF export") from None

    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=A4,
        leftMargin=20 * mm, rightMargin=20 * mm,
        topMargin=20 * mm, bottomMargin=20 * mm,
    )
    styles = getSampleStyleSheet()
    H1 = styles["Heading1"]
    H2 = styles["Heading2"]
    BODY = styles["Normal"]
    MONO = ParagraphStyle(
        "Mono", fontName="Courier", fontSize=7,
        leading=10, wordWrap="CJK",
    )
    WARN = ParagraphStyle(
        "Warn", parent=BODY, textColor=colors.HexColor("#b45309"),
        fontName="Helvetica-Bold", fontSize=9,
    )

    story = []

    def h1(txt: str) -> None:
        story.append(Paragraph(txt, H1))

    def h2(txt: str) -> None:
        story.append(Paragraph(txt, H2))

    def para(txt: str, style=BODY) -> None:
        story.append(Paragraph(txt, style))

    def kv_table(rows: list[tuple[str, str]]) -> None:
        data = [[k, str(v)] for k, v in rows]
        tbl = Table(data, colWidths=[60 * mm, 110 * mm])
        tbl.setStyle(TableStyle([
            ("FONTSIZE", (0, 0), (-1, -1), 8),
            ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#e2e8f0")),
            ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f8fafc")),
            ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
            ("LEFTPADDING", (0, 0), (-1, -1), 4),
            ("RIGHTPADDING", (0, 0), (-1, -1), 4),
            ("TOPPADDING", (0, 0), (-1, -1), 2),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
        ]))
        story.append(tbl)

    def spacer() -> None:
        story.append(Spacer(1, 4 * mm))

    # ---- Title ----
    h1("MachiningPro AI — Engineering Decision Package")
    para(_SAFETY_FOOTER, WARN)
    spacer()

    # ---- Section 1 — Part / Input Summary ----
    h2("1. Part / Input Summary")
    file_ref = result_dict.get("request", {}).get("file_ref", "N/A")
    kv_table([
        ("File Reference", file_ref),
        ("Request ID", result_dict.get("request_id", "N/A")),
        ("Overall Status", result_dict.get("overall_status", "N/A")),
        ("Generated At", _now_iso()),
    ])
    spacer()

    # ---- Section 2 — Missing Inputs ----
    comp = result_dict.get("input_completeness") or {}
    if comp:
        h2("2. Input Completeness")
        rows = [(k, str(v)) for k, v in comp.items()
                if k not in ("can_proceed", "missing_critical", "missing_optional")]
        if rows:
            kv_table(rows)
        spacer()

    # ---- Section 3 — Process Strategy ----
    strat = result_dict.get("process_strategy") or {}
    if strat:
        h2("3. Manufacturing Strategy")
        rows = [
            ("Strategy", strat.get("strategy", "N/A")),
            ("Reason", strat.get("reason", "N/A")),
            ("Confidence", strat.get("confidence", "N/A")),
        ]
        kv_table(rows)
        spacer()

    # ---- Section 4 — Machine Selection ----
    machine = result_dict.get("machine_selection") or {}
    if machine:
        h2("4. Machine Selection")
        selected = machine.get("selected_machine") or {}
        rows = [
            ("Machine ID", selected.get("machine_id", "N/A")),
            ("Manufacturer", selected.get("manufacturer", "N/A")),
            ("Model", selected.get("model", "N/A")),
            ("Axes", selected.get("axis_count", "N/A")),
            ("Selection Status", machine.get("status", "N/A")),
        ]
        kv_table(rows)
        spacer()

    # ---- Section 5 — Tool Assignments ----
    tools = result_dict.get("tool_assignments") or []
    if tools:
        h2("5. Tool Selection")
        data = [["Op", "Tool ID", "Type", "Diameter", "Length"]]
        for t in tools[:20]:
            tl = t.get("tool") or {}
            data.append([
                str(t.get("operation_id", "")),
                str(tl.get("tool_id", "")),
                str(tl.get("tool_type", "")),
                str(tl.get("diameter_mm", "")) + " mm" if tl.get("diameter_mm") else "N/A",
                (str(tl.get("cutting_length_mm", "")) + " mm"
                 if tl.get("cutting_length_mm") else "N/A"),
            ])
        tbl = Table(data, colWidths=[20 * mm, 35 * mm, 30 * mm, 20 * mm, 20 * mm])
        tbl.setStyle(TableStyle([
            ("FONTSIZE", (0, 0), (-1, -1), 7),
            ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#e2e8f0")),
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e3a5f")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("LEFTPADDING", (0, 0), (-1, -1), 3),
            ("RIGHTPADDING", (0, 0), (-1, -1), 3),
            ("TOPPADDING", (0, 0), (-1, -1), 2),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
        ]))
        story.append(tbl)
        spacer()

    # ---- Section 6 — Operation Plan ----
    op_plan = result_dict.get("operation_plan") or {}
    ops = op_plan.get("operations") or []
    if ops:
        h2("6. Operation Plan")
        data = [["Setup", "Op ID", "Type", "Feature", "Tool"]]
        for op in ops[:20]:
            data.append([
                str(op.get("setup_id", "")),
                str(op.get("operation_id", "")),
                str(op.get("operation_type", "")),
                str(op.get("feature_id", "")),
                str(op.get("tool_id", "")),
            ])
        tbl = Table(data, colWidths=[20 * mm, 30 * mm, 30 * mm, 30 * mm, 20 * mm])
        tbl.setStyle(TableStyle([
            ("FONTSIZE", (0, 0), (-1, -1), 7),
            ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#e2e8f0")),
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e3a5f")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("LEFTPADDING", (0, 0), (-1, -1), 3),
            ("RIGHTPADDING", (0, 0), (-1, -1), 3),
            ("TOPPADDING", (0, 0), (-1, -1), 2),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
        ]))
        story.append(tbl)
        spacer()

    # ---- Section 7 — Stages Summary ----
    h2("7. Workflow Stages")
    stages = result_dict.get("stages") or []
    data = [["Stage", "Status", "Blockers"]]
    for s in stages:
        bkrs = "; ".join(s.get("blockers") or [])
        data.append([
            str(s.get("stage", "")),
            str(s.get("status", "")),
            bkrs[:60] + ("…" if len(bkrs) > 60 else ""),
        ])
    tbl = Table(data, colWidths=[60 * mm, 25 * mm, 85 * mm])
    tbl.setStyle(TableStyle([
        ("FONTSIZE", (0, 0), (-1, -1), 7),
        ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#e2e8f0")),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e3a5f")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("LEFTPADDING", (0, 0), (-1, -1), 3),
        ("RIGHTPADDING", (0, 0), (-1, -1), 3),
        ("TOPPADDING", (0, 0), (-1, -1), 2),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
    ]))
    story.append(tbl)
    spacer()

    # ---- Section 8 — Cycle Time / Cost ----
    ct = result_dict.get("cycle_time") or {}
    cost = result_dict.get("cost_analysis") or {}
    if ct or cost:
        h2("8. Cycle Time & Cost")
        rows = []
        if ct:
            rows += [
                ("Cycle Time Status", ct.get("status", "N/A")),
                ("Cutting Time", _fmt_sec(ct.get("cutting_time_s"))),
                ("Total Estimated", _fmt_sec(ct.get("total_estimated_time_s"))),
            ]
        if cost:
            rows += [
                ("Cost Status", cost.get("status", "N/A")),
                ("Total Cost", str(cost.get("total_cost", "NOT_PROVIDED"))),
                ("Currency", cost.get("currency", "N/A")),
            ]
        kv_table(rows)
        spacer()

    # ---- Section 9 — NC Preview ----
    if nc_text:
        h2("9. NC Program (Engineering Preview)")
        para(
            "⚠ NC_ENGINEERING_PREVIEW_ONLY — NOT PRODUCTION VERIFIED — "
            "NC_PROGRAM_CAN_DISPATCH_CNC=NO",
            WARN,
        )
        spacer()
        preview = "\n".join(nc_text.split("\n")[:40])
        if nc_text.count("\n") > 40:
            preview += "\n( ... )"
        story.append(Paragraph(preview.replace("\n", "<br/>"), MONO))
        spacer()

    # ---- Safety Footer ----
    h2("Engineering Safety Statement")
    para(
        "MachiningPro AI is an engineering-assistance platform. This document is an "
        "ENGINEERING PREVIEW only. It does not constitute production approval. "
        "All results require qualified engineering review before manufacturing use.",
        WARN,
    )
    kv_table([
        ("PRODUCTION_READY", "NO"),
        ("NC_PROGRAM_CAN_DISPATCH_CNC", "NO"),
        ("REAL_MACHINE_WRITE_ENABLED", "NO"),
        ("AUTONOMOUS_WORKFLOW_CAN_APPROVE_PRODUCTION", "NO"),
        ("FULL_5AXIS_PRODUCTION_VERIFICATION", "NO"),
    ])

    doc.build(story)
    return buf.getvalue()


# ---------------------------------------------------------------------------
# XLSX export (openpyxl)
# ---------------------------------------------------------------------------

def export_xlsx(result_dict: dict) -> bytes:
    """Generate structured XLSX report using openpyxl."""
    try:
        import openpyxl
        from openpyxl.styles import Alignment, Font, PatternFill
        from openpyxl.utils import get_column_letter
    except ImportError:
        raise RuntimeError("openpyxl is required for XLSX export") from None

    wb = openpyxl.Workbook()
    _HEADER_FILL = PatternFill("solid", fgColor="1E3A5F")
    _HEADER_FONT = Font(bold=True, color="FFFFFF", size=9)
    _LABEL_FONT = Font(bold=True, size=9)
    _BODY_FONT = Font(size=9)

    def _ws_header(ws, title: str) -> None:
        ws.title = title

    def _write_kv(ws, rows: list[tuple[str, str]], start_row: int = 1) -> int:
        for r, (k, v) in enumerate(rows, start=start_row):
            ws.cell(r, 1, k).font = _LABEL_FONT
            ws.cell(r, 2, str(v)).font = _BODY_FONT
        ws.column_dimensions["A"].width = 30
        ws.column_dimensions["B"].width = 50
        return start_row + len(rows)

    def _write_table(ws, headers: list[str], rows: list[list[str]], start_row: int = 1) -> int:
        for c, h in enumerate(headers, 1):
            cell = ws.cell(start_row, c, h)
            cell.fill = _HEADER_FILL
            cell.font = _HEADER_FONT
            cell.alignment = Alignment(horizontal="center")
            col_letter = get_column_letter(c)
            ws.column_dimensions[col_letter].width = max(len(h) + 4, 14)
        for r, row in enumerate(rows, start=start_row + 1):
            for c, val in enumerate(row, 1):
                ws.cell(r, c, str(val)).font = _BODY_FONT
        return start_row + len(rows) + 2

    # --- Summary sheet ---
    ws = wb.active
    _ws_header(ws, "Summary")
    rows = [
        ("Request ID", result_dict.get("request_id", "N/A")),
        ("File", result_dict.get("request", {}).get("file_ref", "N/A")),
        ("Overall Status", result_dict.get("overall_status", "N/A")),
        ("PRODUCTION_READY", "NO"),
        ("NC_PROGRAM_CAN_DISPATCH_CNC", "NO"),
        ("REAL_MACHINE_WRITE_ENABLED", "NO"),
        ("Exported At", _now_iso()),
    ]
    _write_kv(ws, rows)

    # --- Stages sheet ---
    ws2 = wb.create_sheet("Stages")
    stages = result_dict.get("stages") or []
    _write_table(ws2,
        ["Stage", "Status", "Duration (ms)", "Blockers", "Warnings"],
        [[
            str(s.get("stage", "")),
            str(s.get("status", "")),
            str(s.get("duration_ms", "")),
            "; ".join(s.get("blockers") or []),
            "; ".join(s.get("warnings") or []),
        ] for s in stages],
    )

    # --- Tools sheet ---
    ws3 = wb.create_sheet("Tools")
    tools = result_dict.get("tool_assignments") or []
    _write_table(ws3,
        ["Op ID", "Tool ID", "Tool Type", "Diameter (mm)", "Cutting Length (mm)", "Source"],
        [[
            str(t.get("operation_id", "")),
            str((t.get("tool") or {}).get("tool_id", "")),
            str((t.get("tool") or {}).get("tool_type", "")),
            str((t.get("tool") or {}).get("diameter_mm", "")),
            str((t.get("tool") or {}).get("cutting_length_mm", "")),
            str((t.get("tool") or {}).get("source", "")),
        ] for t in tools],
    )

    # --- Parameters sheet ---
    ws4 = wb.create_sheet("Parameters")
    params = result_dict.get("cutting_parameters") or []
    _write_table(ws4,
        [
            "Op ID", "Vc (m/min)", "RPM", "Fz (mm/tooth)",
            "Feed (mm/min)", "Ap (mm)", "Ae (mm)", "Source",
        ],
        [[
            str(p.get("operation_id", "")),
            str(p.get("vc_m_per_min", "N/A")),
            str(p.get("spindle_speed_rpm", "N/A")),
            str(p.get("feed_per_tooth_mm", "N/A")),
            str(p.get("feed_mm_per_min", "N/A")),
            str(p.get("axial_depth_mm", "N/A")),
            str(p.get("radial_depth_mm", "N/A")),
            str(p.get("provenance", "N/A")),
        ] for p in params],
    )

    # --- Operations sheet ---
    ws5 = wb.create_sheet("Operations")
    op_plan = result_dict.get("operation_plan") or {}
    ops = op_plan.get("operations") or []
    _write_table(ws5,
        ["Setup", "Op ID", "Type", "Feature", "Tool", "Strategy"],
        [[
            str(op.get("setup_id", "")),
            str(op.get("operation_id", "")),
            str(op.get("operation_type", "")),
            str(op.get("feature_id", "")),
            str(op.get("tool_id", "")),
            str(op.get("strategy", "")),
        ] for op in ops],
    )

    # --- Cycle Time / Cost sheet ---
    ws6 = wb.create_sheet("CycleTime-Cost")
    ct = result_dict.get("cycle_time") or {}
    cost = result_dict.get("cost_analysis") or {}
    rows6: list[tuple[str, str]] = []
    if ct:
        rows6 += [
            ("Cycle Time Status", str(ct.get("status", "N/A"))),
            ("Cutting Time (s)", str(ct.get("cutting_time_s", "N/A"))),
            ("Rapid Time (s)", str(ct.get("rapid_time_s", "N/A"))),
            ("Total Estimated (s)", str(ct.get("total_estimated_time_s", "N/A"))),
        ]
    if cost:
        rows6 += [
            ("Cost Status", str(cost.get("status", "N/A"))),
            ("Total Cost", str(cost.get("total_cost", "NOT_PROVIDED"))),
            ("Currency", str(cost.get("currency", "N/A"))),
        ]
    if not rows6:
        rows6 = [("Status", "NOT_PERFORMED")]
    _write_kv(ws6, rows6)

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


# ---------------------------------------------------------------------------
# ZIP bundle export
# ---------------------------------------------------------------------------

def export_zip(
    result_dict: dict,
    nc_text: str | None = None,
) -> bytes:
    """Bundle JSON + XLSX + NC text into a ZIP archive."""
    buf = io.BytesIO()
    request_id = result_dict.get("request_id", "unknown")

    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        # 1. JSON
        json_bytes = export_json(result_dict, nc_text)
        zf.writestr(f"decision_package_{request_id}.json", json_bytes)

        # 2. XLSX
        try:
            xlsx_bytes = export_xlsx(result_dict)
            zf.writestr(f"decision_package_{request_id}.xlsx", xlsx_bytes)
        except Exception as exc:
            zf.writestr("xlsx_error.txt", f"XLSX export failed: {exc}")

        # 3a. DOCX
        try:
            docx_bytes = export_docx(result_dict, nc_text)
            zf.writestr(f"decision_package_{request_id}.docx", docx_bytes)
        except Exception as exc:
            zf.writestr("docx_error.txt", f"DOCX export failed: {exc}")

        # 3b. CSV
        try:
            csv_bytes = export_csv(result_dict)
            zf.writestr(f"decision_package_{request_id}.csv", csv_bytes)
        except Exception as exc:
            zf.writestr("csv_error.txt", f"CSV export failed: {exc}")

        # 4. NC text
        if nc_text:
            nc_header = (
                "( ENGINEERING PREVIEW — NC_PROGRAM_CAN_DISPATCH_CNC=NO )\n"
                "( NOT PRODUCTION APPROVED — OFFLINE VALIDATION REQUIRED )\n\n"
            )
            zf.writestr(
                f"nc_program_{request_id}_ENGINEERING_PREVIEW.nc",
                (nc_header + nc_text).encode(),
            )

        # 5. README
        readme = (
            "MachiningPro AI — Engineering Decision Package\n"
            "=============================================\n\n"
            f"Request ID: {request_id}\n"
            f"Exported: {_now_iso()}\n\n"
            "Contents:\n"
            "  decision_package_*.json  — Full structured workflow data\n"
            "  decision_package_*.xlsx  — Tabular report\n"
            "  nc_program_*_ENGINEERING_PREVIEW.nc  — NC text (if generated)\n\n"
            "SAFETY\n"
            "------\n"
            f"{_SAFETY_FOOTER}\n"
        )
        zf.writestr("README.txt", readme.encode())

    return buf.getvalue()


# ---------------------------------------------------------------------------
# DOCX export (raw OOXML — no python-docx required)
# ---------------------------------------------------------------------------

def _build_report_document(result_dict: dict, nc_text: str | None = None):  # → ReportDocument
    """Build a canonical ReportDocument from an autonomous workflow result dict."""
    from backend.reports.models import (
        ReportDocument,
        ReportKeyValue,
        ReportMetadata,
        ReportProvenance,
        ReportSection,
        ReportTable,
        ReportText,
        ReportType,
        ReportUnits,
        ReportWarningBox,
        TableRow,
    )
    from backend.reports.models import ReportLanguage, ReportStatus
    import uuid

    request_id = result_dict.get("request_id", "unknown")
    file_ref = result_dict.get("request", {}).get("file_ref", "N/A")
    overall_status = result_dict.get("overall_status", "N/A")

    meta = ReportMetadata(
        report_id=str(uuid.uuid4()),
        report_type=ReportType.FULL_MANUFACTURING_REPORT,
        report_status=ReportStatus.DRAFT,
        part_reference=None,
        drawing_number=request_id[:20],
        revision=None,
        generated_at=_now_iso(),
        generated_by="MachiningPro AI Autonomous Orchestrator",
        language=ReportLanguage.EN,
        units=ReportUnits.METRIC,
        is_dispatchable=False,
        production_released=False,
        auto_approved=False,
        review_required=True,
        engineering_state_changed=False,
    )
    prov = ReportProvenance(
        source_type="autonomous_workflow",
        source_id=request_id,
        source_status=overall_status,
        engineering_state_modified=False,
        auto_approved=False,
    )

    sections = []

    # Safety section
    sections.append(ReportSection(
        section_id="safety",
        title="Safety Invariants",
        content=[ReportWarningBox(
            "ENGINEERING PREVIEW — NOT PRODUCTION APPROVED — "
            "NC_PROGRAM_CAN_DISPATCH_CNC=NO — PRODUCTION_READY=NO — "
            "REAL_MACHINE_WRITE_ENABLED=NO",
            level="ERROR",
        ), ReportKeyValue(items=[
            ("PRODUCTION_READY", "NO"),
            ("NC_PROGRAM_CAN_DISPATCH_CNC", "NO"),
            ("REAL_MACHINE_WRITE_ENABLED", "NO"),
            ("AUTONOMOUS_WORKFLOW_CAN_APPROVE_PRODUCTION", "NO"),
        ])],
    ))

    # Summary section
    machine = result_dict.get("machine_selection") or {}
    tool_sel = result_dict.get("tool_assignments") or []
    sections.append(ReportSection(
        section_id="summary",
        title="Workflow Summary",
        content=[ReportKeyValue(items=[
            ("Request ID", request_id),
            ("File", file_ref),
            ("Overall Status", overall_status),
            ("Machine", (machine.get("selected_machine") or {}).get("machine_id", "NOT_PERFORMED")),
            ("Process Strategy", str(
                (result_dict.get("process_strategy") or {}).get("strategy", "N/A")
            )),
            ("Exported At", _now_iso()),
        ])],
    ))

    # Stages section
    stages = result_dict.get("stages") or []
    if stages:
        sections.append(ReportSection(
            section_id="stages",
            title="Autonomous Stages",
            content=[ReportTable(
                headers=["Stage", "Status", "Duration (ms)"],
                rows=[TableRow([
                    str(s.get("stage", "")),
                    str(s.get("status", "")),
                    str(s.get("duration_ms", "")),
                ]) for s in stages],
            )],
        ))

    # Tools section
    if tool_sel:
        sections.append(ReportSection(
            section_id="tools",
            title="Tool Assignments",
            content=[ReportTable(
                headers=["Op ID", "Tool ID", "Type", "Diameter (mm)"],
                rows=[TableRow([
                    str(t.get("operation_id", "")),
                    str((t.get("tool") or {}).get("tool_id", "")),
                    str((t.get("tool") or {}).get("tool_type", "")),
                    str((t.get("tool") or {}).get("diameter_mm", "")),
                ]) for t in tool_sel],
            )],
        ))

    # Cycle time / cost section
    ct = result_dict.get("cycle_time") or {}
    cost = result_dict.get("cost_analysis") or {}
    ct_rows: list[tuple[str, str]] = []
    if ct:
        ct_rows += [
            ("Cutting Time", _fmt_sec(ct.get("cutting_time_s"))),
            ("Rapid Time", _fmt_sec(ct.get("rapid_time_s"))),
            ("Total Estimated", _fmt_sec(ct.get("total_estimated_time_s"))),
        ]
    if cost:
        ct_rows += [
            ("Total Cost", str(cost.get("total_cost", "NOT_PROVIDED"))),
            ("Currency", str(cost.get("currency", "N/A"))),
        ]
    if ct_rows:
        sections.append(ReportSection(
            section_id="cycle_cost",
            title="Cycle Time and Cost",
            content=[ReportKeyValue(items=ct_rows)],
        ))

    # NC program section
    if nc_text:
        nc_lines = nc_text.splitlines()
        sections.append(ReportSection(
            section_id="nc_program",
            title="NC Program (Engineering Preview)",
            content=[
                ReportWarningBox(
                    "ENGINEERING PREVIEW — NC text below is for review only. "
                    "NC_PROGRAM_CAN_DISPATCH_CNC=NO.",
                ),
                ReportText(body="\n".join(nc_lines[:60])),
            ],
        ))

    return ReportDocument(metadata=meta, provenance=prov, sections=sections)


def export_docx(result_dict: dict, nc_text: str | None = None) -> bytes:
    """Export Engineering Decision Package as DOCX (raw OOXML, no python-docx required)."""
    from backend.reports.exporters.docx_exporter import export_docx as _export_docx

    report_doc = _build_report_document(result_dict, nc_text)
    item = _export_docx(report_doc)
    return item.content


# ---------------------------------------------------------------------------
# CSV export
# ---------------------------------------------------------------------------

def export_csv(result_dict: dict) -> bytes:
    """Export operations / tools / parameters as CSV."""
    import csv
    import io as _io

    out = _io.StringIO()
    writer = csv.writer(out)

    # Safety header
    writer.writerow(["# MachiningPro AI — Engineering Decision Package CSV"])
    writer.writerow(["# PRODUCTION_READY=NO", "NC_PROGRAM_CAN_DISPATCH_CNC=NO"])
    writer.writerow([])

    # Operations
    writer.writerow(["## OPERATIONS"])
    writer.writerow(["Setup", "Op ID", "Type", "Feature", "Tool", "Strategy"])
    op_plan = result_dict.get("operation_plan") or {}
    for op in (op_plan.get("operations") or []):
        writer.writerow([
            op.get("setup_id", ""),
            op.get("operation_id", ""),
            op.get("operation_type", ""),
            op.get("feature_id", ""),
            op.get("tool_id", ""),
            op.get("strategy", ""),
        ])

    writer.writerow([])
    # Tools
    writer.writerow(["## TOOL ASSIGNMENTS"])
    writer.writerow(["Op ID", "Tool ID", "Tool Type", "Diameter (mm)", "Cutting Length (mm)"])
    for t in (result_dict.get("tool_assignments") or []):
        tool = t.get("tool") or {}
        writer.writerow([
            t.get("operation_id", ""),
            tool.get("tool_id", ""),
            tool.get("tool_type", ""),
            tool.get("diameter_mm", ""),
            tool.get("cutting_length_mm", ""),
        ])

    writer.writerow([])
    # Cutting parameters
    writer.writerow(["## CUTTING PARAMETERS"])
    writer.writerow([
        "Op ID", "Vc (m/min)", "RPM", "Fz (mm/tooth)", "Feed (mm/min)", "Ap (mm)", "Ae (mm)",
    ])
    for p in (result_dict.get("cutting_parameters") or []):
        writer.writerow([
            p.get("operation_id", ""),
            p.get("vc_m_per_min", "N/A"),
            p.get("spindle_speed_rpm", "N/A"),
            p.get("feed_per_tooth_mm", "N/A"),
            p.get("feed_mm_per_min", "N/A"),
            p.get("axial_depth_mm", "N/A"),
            p.get("radial_depth_mm", "N/A"),
        ])

    return out.getvalue().encode("utf-8")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _now_iso() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


def _fmt_sec(val: Any) -> str:
    if val is None:
        return "NOT_PROVIDED"
    try:
        s = float(val)
        if s >= 3600:
            return f"{s / 3600:.2f} h"
        if s >= 60:
            return f"{s / 60:.1f} min"
        return f"{s:.1f} s"
    except (TypeError, ValueError):
        return str(val)


def _sanitise(obj: Any, depth: int = 0) -> Any:
    """Recursively sanitise an object for JSON export — cap depth."""
    if depth > 8:
        return str(obj)
    if isinstance(obj, dict):
        return {k: _sanitise(v, depth + 1) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_sanitise(v, depth + 1) for v in obj]
    if isinstance(obj, bool | int | float | str | type(None)):
        return obj
    return str(obj)
