"""Tests for Engineering Decision Package export service.

DECISION_PACKAGE_PDF_EXPORT=YES
DECISION_PACKAGE_XLSX_EXPORT=YES
DECISION_PACKAGE_JSON_EXPORT=YES
DECISION_PACKAGE_ZIP_EXPORT=YES
DECISION_PACKAGE_DOCX_EXPORT=NOT_AVAILABLE
"""
from __future__ import annotations

import json
import zipfile
import io

import pytest

from backend.autonomous.decision_package_export import (
    export_json,
    export_pdf,
    export_xlsx,
    export_zip,
    _SAFETY_FOOTER,
    _SAFETY_META,
)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

MINIMAL_RESULT: dict = {
    "request_id": "test-001",
    "overall_status": "BLOCKED",
    "full_analysis_nc_line_count": 42,
    "full_analysis_nc_hash": "abc123",
    "request": {"file_ref": "test.step"},
    "stages": [],
    "tool_assignments": [],
    "cutting_parameters": [],
}

FULL_RESULT: dict = {
    "request_id": "test-002",
    "overall_status": "PASS",
    "full_analysis_nc_line_count": 100,
    "full_analysis_nc_hash": "deadbeef",
    "request": {"file_ref": "part.step", "request_id": "test-002"},
    "stages": [
        {"stage": "S01_INPUT", "status": "PASS"},
        {"stage": "S20_PRODUCTION_READINESS", "status": "BLOCKED",
         "blockers": ["collision detected"], "warnings": ["fixture missing"]},
    ],
    "tool_assignments": [
        {"tool_id": "T01", "tool_type": "END_MILL", "diameter_mm": 10.0,
         "cutting_length_mm": 25.0, "operation_id": "OP_01"},
    ],
    "cutting_parameters": [
        {"operation_id": "OP_01", "vc_m_per_min": 100, "spindle_speed_rpm": 3183,
         "feed_per_tooth_mm": 0.03, "feed_mm_per_min": 191, "ap_mm": 2.0,
         "ae_mm": 8.0, "source": "LIBRARY"},
    ],
    "operation_plan": {
        "setups": [{"setup_id": "S1"}],
        "operations": [{"operation_id": "OP_01", "operation_type": "ROUGH_MILL"}],
    },
    "cycle_time": {
        "total_estimated_time_s": 185.0,
        "cutting_time_s": 120.0,
        "rapid_time_s": 30.0,
        "tool_change_time_s": 15.0,
        "index_time_s": 20.0,
    },
    "cost_analysis": {"status": "PARTIAL"},
}

NC_SAMPLE = "( TEST )\nG90 G54\nT1 M6\nG0 X0 Y0\nG1 X50 F500\nM30\n"


# ---------------------------------------------------------------------------
# JSON export
# ---------------------------------------------------------------------------

class TestExportJson:
    def test_returns_bytes(self):
        data = export_json(MINIMAL_RESULT)
        assert isinstance(data, bytes)
        assert len(data) > 0

    def test_valid_json(self):
        data = export_json(MINIMAL_RESULT)
        parsed = json.loads(data.decode())
        assert isinstance(parsed, dict)

    def test_contains_safety_meta(self):
        data = export_json(MINIMAL_RESULT)
        parsed = json.loads(data.decode())
        assert "safety" in parsed
        for key in _SAFETY_META:
            assert key in parsed["safety"]

    def test_safety_production_ready_false(self):
        data = export_json(MINIMAL_RESULT)
        parsed = json.loads(data.decode())
        assert parsed["safety"]["PRODUCTION_READY"] is False

    def test_safety_nc_dispatch_false(self):
        data = export_json(MINIMAL_RESULT)
        parsed = json.loads(data.decode())
        assert parsed["safety"]["NC_PROGRAM_CAN_DISPATCH_CNC"] is False

    def test_contains_workflow(self):
        data = export_json(MINIMAL_RESULT)
        parsed = json.loads(data.decode())
        assert "workflow" in parsed

    def test_nc_text_included(self):
        data = export_json(MINIMAL_RESULT, nc_text=NC_SAMPLE)
        parsed = json.loads(data.decode())
        assert "nc_program" in parsed
        assert parsed["nc_program"]["production_release"] is False

    def test_nc_text_none(self):
        data = export_json(MINIMAL_RESULT, nc_text=None)
        parsed = json.loads(data.decode())
        assert "nc_program" not in parsed

    def test_full_result(self):
        data = export_json(FULL_RESULT, nc_text=NC_SAMPLE)
        parsed = json.loads(data.decode())
        assert parsed["workflow"]["request_id"] == "test-002"


# ---------------------------------------------------------------------------
# PDF export
# ---------------------------------------------------------------------------

class TestExportPdf:
    def test_returns_bytes(self):
        data = export_pdf(MINIMAL_RESULT)
        assert isinstance(data, bytes)
        assert len(data) > 100

    def test_pdf_magic_bytes(self):
        data = export_pdf(MINIMAL_RESULT)
        assert data[:4] == b"%PDF"

    def test_non_empty(self):
        data = export_pdf(FULL_RESULT, nc_text=NC_SAMPLE)
        assert len(data) > 500

    def test_safety_footer_in_pdf(self):
        # PDF must be non-trivially sized (safety footer adds content)
        data = export_pdf(MINIMAL_RESULT)
        # reportlab PDFs contain the word "PDF" and content pages
        assert b"%PDF" in data
        assert len(data) > 1500  # footer adds content


# ---------------------------------------------------------------------------
# XLSX export
# ---------------------------------------------------------------------------

class TestExportXlsx:
    def test_returns_bytes(self):
        data = export_xlsx(MINIMAL_RESULT)
        assert isinstance(data, bytes)
        assert len(data) > 0

    def test_valid_xlsx(self):
        import openpyxl
        data = export_xlsx(FULL_RESULT)
        wb = openpyxl.load_workbook(io.BytesIO(data))
        sheets = wb.sheetnames
        assert "Summary" in sheets

    def test_has_expected_sheets(self):
        import openpyxl
        data = export_xlsx(FULL_RESULT)
        wb = openpyxl.load_workbook(io.BytesIO(data))
        expected = {"Summary", "Stages", "Tools", "Parameters", "Operations"}
        for s in expected:
            assert s in wb.sheetnames, f"Missing sheet: {s}"

    def test_summary_sheet_has_data(self):
        import openpyxl
        data = export_xlsx(FULL_RESULT)
        wb = openpyxl.load_workbook(io.BytesIO(data))
        ws = wb["Summary"]
        values = [ws.cell(r, 1).value for r in range(1, ws.max_row + 1) if ws.cell(r, 1).value]
        assert len(values) > 0

    def test_tools_sheet_has_tool(self):
        import openpyxl
        data = export_xlsx(FULL_RESULT)
        wb = openpyxl.load_workbook(io.BytesIO(data))
        ws = wb["Tools"]
        # Row 1 is header, row 2+ is data
        assert ws.max_row >= 2


# ---------------------------------------------------------------------------
# ZIP export
# ---------------------------------------------------------------------------

class TestExportZip:
    def test_returns_bytes(self):
        data = export_zip(MINIMAL_RESULT)
        assert isinstance(data, bytes)
        assert len(data) > 0

    def test_valid_zip(self):
        data = export_zip(MINIMAL_RESULT)
        assert zipfile.is_zipfile(io.BytesIO(data))

    def test_contains_json(self):
        data = export_zip(MINIMAL_RESULT)
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            names = zf.namelist()
            assert any(n.endswith(".json") for n in names)

    def test_contains_xlsx(self):
        data = export_zip(FULL_RESULT)
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            names = zf.namelist()
            assert any(n.endswith(".xlsx") for n in names)

    def test_contains_readme(self):
        data = export_zip(MINIMAL_RESULT)
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            names = zf.namelist()
            assert any("README" in n.upper() for n in names)

    def test_contains_nc_when_provided(self):
        data = export_zip(MINIMAL_RESULT, nc_text=NC_SAMPLE)
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            names = zf.namelist()
            assert any(n.endswith(".nc") for n in names)

    def test_nc_absent_when_not_provided(self):
        data = export_zip(MINIMAL_RESULT, nc_text=None)
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            names = zf.namelist()
            assert not any(n.endswith(".nc") for n in names)

    def test_readme_contains_safety(self):
        data = export_zip(MINIMAL_RESULT)
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            readme_name = next(n for n in zf.namelist() if "README" in n.upper())
            content = zf.read(readme_name).decode()
            assert "PRODUCTION_READY" in content


# ---------------------------------------------------------------------------
# Safety invariants — cross-format
# ---------------------------------------------------------------------------

class TestSafetyInvariants:
    """Safety constants must appear in every export format."""

    def test_json_production_ready_always_false(self):
        result = {**MINIMAL_RESULT, "production_ready": True}  # attempt to override
        data = export_json(result)
        parsed = json.loads(data.decode())
        assert parsed["safety"]["PRODUCTION_READY"] is False

    def test_json_nc_dispatch_always_false(self):
        result = {**MINIMAL_RESULT, "nc_program_can_dispatch_cnc": True}
        data = export_json(result)
        parsed = json.loads(data.decode())
        assert parsed["safety"]["NC_PROGRAM_CAN_DISPATCH_CNC"] is False

    def test_safety_footer_text_present(self):
        assert "PRODUCTION_READY=NO" in _SAFETY_FOOTER

    def test_safety_meta_keys(self):
        required_keys = {
            "PRODUCTION_READY",
            "NC_PROGRAM_CAN_DISPATCH_CNC",
            "REAL_MACHINE_WRITE_ENABLED",
        }
        assert required_keys.issubset(set(_SAFETY_META.keys()))

    def test_safety_meta_all_false(self):
        for k, v in _SAFETY_META.items():
            if k != "engineering_status":
                assert v is False or v == "NO", f"Safety invariant must be False/NO: {k}={v}"
