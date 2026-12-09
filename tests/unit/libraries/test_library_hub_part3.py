"""
Tests for Engineering Library Hub Part 3 — Phases J-V.

Phase J:  Standards Library
Phase K:  Standard Relationships
Phase L:  Cost Reference Model
Phase M:  Company/User Cost Data
Phase N:  RFQ Data Model
Phase O:  RFQ Generation
Phase P:  User Library
Phase Q:  Company Library
Phase R:  Canonical Write Protection
Phase S:  Structured Import
Phase T:  Import Validation
Phase U:  Structured Export
Phase V:  Workflow Traceability
"""

from __future__ import annotations

import json
import pytest


# ---------------------------------------------------------------------------
# Phase J — Standards Library
# ---------------------------------------------------------------------------

class TestStandardsLibrary:
    """STANDARDS_LIBRARY_READY=YES"""

    def test_catalog_has_records(self):
        from backend.standards_library.catalog import get_standards_catalog
        stds = get_standards_catalog()
        assert len(stds) >= 10

    def test_all_records_have_required_fields(self):
        from backend.standards_library.catalog import get_standards_catalog
        for s in get_standards_catalog():
            assert s.standard_id
            assert s.organization
            assert s.standard_number
            assert s.title
            assert s.year > 1990
            assert s.domain
            assert s.scope_summary
            assert s.validation_status

    def test_no_standard_body_text(self):
        from backend.standards_library.catalog import get_standards_catalog
        for s in get_standards_catalog():
            # scope_summary is a brief description, not full text
            assert len(s.scope_summary) < 500
            # Every record must have at least one limitation entry
            assert len(s.limitations) > 0
            # Limitation must reference metadata-only constraint
            assert any("metadata" in lim.lower() or "not reproduced" in lim.lower()
                       for lim in s.limitations)

    def test_get_standard_by_id(self):
        from backend.standards_library.catalog import get_standard_by_id
        s = get_standard_by_id("ISO-513")
        assert s is not None
        assert s.organization == "ISO"
        assert s.domain == "CUTTING_TOOLS"

    def test_unknown_id_returns_none(self):
        from backend.standards_library.catalog import get_standard_by_id
        assert get_standard_by_id("NONEXISTENT-99999") is None

    def test_standards_by_domain_cutting_tools(self):
        from backend.standards_library.catalog import get_standards_by_domain
        stds = get_standards_by_domain("CUTTING_TOOLS")
        assert any(s.standard_id == "ISO-513" for s in stds)

    def test_standards_for_module(self):
        from backend.standards_library.catalog import get_standards_for_module
        stds = get_standards_for_module("backend.cutting_tools.cutting_parameters")
        assert any(s.standard_id == "ISO-513" for s in stds)

    def test_api_list(self):
        from backend.api.standards_library import list_standards
        result = list_standards()
        assert result["total"] >= 10
        assert "note" in result
        assert "standards" in result

    def test_api_summary_has_domains(self):
        from backend.api.standards_library import standards_summary
        result = standards_summary()
        assert "by_domain" in result
        assert "CUTTING_TOOLS" in result["by_domain"]
        assert "DRAWING_GDT" in result["by_domain"]

    def test_api_detail(self):
        from backend.api.standards_library import get_standard
        s = get_standard("ISO-513")
        assert s["standard_id"] == "ISO-513"
        assert "note" in s

    def test_api_detail_not_found(self):
        from fastapi import HTTPException
        from backend.api.standards_library import get_standard
        with pytest.raises(HTTPException) as exc_info:
            get_standard("FAKE-999")
        assert exc_info.value.status_code == 404

    def test_hub_shows_standards_engineering_preview(self):
        from backend.api.libraries import _build_registry
        import backend.api.libraries as _mod
        _mod._REGISTRY = None
        reg = _build_registry()
        stds = next(r for r in reg if r.library_type == "STANDARDS")
        assert stds.status == "ENGINEERING_PREVIEW"
        assert stds.record_count >= 10
        assert stds.api_prefix == "/api/standards"


# ---------------------------------------------------------------------------
# Phase K — Standard Relationships
# ---------------------------------------------------------------------------

class TestStandardRelationships:
    """STANDARDS_RELATIONSHIPS_READY=YES"""

    def test_relationships_exist(self):
        from backend.standards_library.catalog import get_relationships
        rels = get_relationships()
        assert len(rels) >= 5

    def test_material_relationship(self):
        from backend.standards_library.catalog import get_standards_for_relationship
        stds = get_standards_for_relationship("MATERIAL_TO_STANDARD")
        assert len(stds) > 0
        ids = [s.standard_id for s in stds]
        assert "ISO-513" in ids

    def test_tool_interface_relationship(self):
        from backend.standards_library.catalog import get_standards_for_relationship
        stds = get_standards_for_relationship("TOOL_INTERFACE_TO_STANDARD")
        ids = [s.standard_id for s in stds]
        assert "ISO-26623-1" in ids or "ISO-7388-1" in ids

    def test_drawing_gdt_relationship(self):
        from backend.standards_library.catalog import get_standards_for_relationship
        stds = get_standards_for_relationship("DRAWING_GDT_TO_STANDARD")
        ids = [s.standard_id for s in stds]
        assert "ISO-1101" in ids

    def test_nc_gcode_relationship(self):
        from backend.standards_library.catalog import get_standards_for_relationship
        stds = get_standards_for_relationship("NC_GCODE_TO_STANDARD")
        ids = [s.standard_id for s in stds]
        assert "ISO-6983-1" in ids

    def test_api_relationships_endpoint(self):
        from backend.api.standards_library import list_relationships
        result = list_relationships()
        assert result["relationship_count"] >= 5
        assert "MATERIAL_TO_STANDARD" in result["relationships"]


# ---------------------------------------------------------------------------
# Phase L — Cost Reference Model
# ---------------------------------------------------------------------------

class TestCostReferenceModel:
    """COST_REFERENCE_MODEL_READY=YES"""

    def test_canonical_records_exist(self):
        from backend.cost_library.models import list_cost_records, CostScope
        canonical = list_cost_records(scope=CostScope.CANONICAL)
        assert len(canonical) >= 3

    def test_canonical_records_are_placeholders(self):
        from backend.cost_library.models import list_cost_records, CostScope, CostProvenance
        for r in list_cost_records(scope=CostScope.CANONICAL):
            assert r.provenance == CostProvenance.CANONICAL_PLACEHOLDER
            assert r.rate == 0.0
            assert "PLACEHOLDER" in r.note.upper() or "placeholder" in r.note.lower()

    def test_canonical_record_has_required_fields(self):
        from backend.cost_library.models import list_cost_records, CostScope
        r = list_cost_records(scope=CostScope.CANONICAL)[0]
        assert r.cost_record_id
        assert r.cost_type
        assert r.scope == CostScope.CANONICAL
        assert r.unit
        assert r.currency

    def test_api_list(self):
        from backend.api.cost_library import list_cost_data
        result = list_cost_data()
        assert result["total"] >= 3
        assert "records" in result
        assert "note" in result

    def test_api_summary(self):
        from backend.api.cost_library import cost_summary
        result = cost_summary()
        assert result["canonical_records_read_only"] is True
        assert result["total"] >= 3

    def test_hub_shows_cost_data_engineering_preview(self):
        from backend.api.libraries import _build_registry
        import backend.api.libraries as _mod
        _mod._REGISTRY = None
        reg = _build_registry()
        cd = next(r for r in reg if r.library_type == "COST_DATA")
        assert cd.status == "ENGINEERING_PREVIEW"
        assert cd.api_prefix == "/api/cost-data"


# ---------------------------------------------------------------------------
# Phase M — Company/User Cost Data
# ---------------------------------------------------------------------------

class TestCompanyUserCostData:
    """COMPANY_COST_DATA_READY=YES"""

    def test_create_company_cost_record(self):
        from backend.cost_library.models import create_cost_record, CostScope, CostProvenance
        r = create_cost_record(
            scope=CostScope.COMPANY,
            cost_type="MACHINE_HOURLY",
            rate=85.0,
            unit="EUR/h",
            currency="EUR",
            source="COMPANY_PROVIDED",
            note="VMC-1 rate from finance dept.",
        )
        assert r.scope == CostScope.COMPANY
        assert r.provenance == CostProvenance.COMPANY_PROVIDED
        assert r.rate == 85.0

    def test_create_user_cost_record(self):
        from backend.cost_library.models import create_cost_record, CostScope, CostProvenance
        r = create_cost_record(
            scope=CostScope.USER,
            cost_type="LABOR_HOURLY",
            rate=42.0,
            unit="EUR/h",
            currency="EUR",
        )
        assert r.scope == CostScope.USER
        assert r.provenance == CostProvenance.USER_PROVIDED

    def test_cannot_create_canonical_scope(self):
        from backend.cost_library.models import create_cost_record
        with pytest.raises(ValueError, match="CANONICAL"):
            create_cost_record(
                scope="CANONICAL",
                cost_type="MACHINE_HOURLY",
                rate=0.0,
                unit="EUR/h",
                currency="EUR",
            )

    def test_cannot_delete_canonical_record(self):
        from backend.cost_library.models import list_cost_records, delete_cost_record, CostScope
        canonical = list_cost_records(scope=CostScope.CANONICAL)
        with pytest.raises(PermissionError):
            delete_cost_record(canonical[0].cost_record_id)

    def test_cannot_update_canonical_record(self):
        from backend.cost_library.models import list_cost_records, update_cost_record, CostScope
        canonical = list_cost_records(scope=CostScope.CANONICAL)
        with pytest.raises(PermissionError):
            update_cost_record(canonical[0].cost_record_id, rate=999.0)

    def test_company_record_provenance_explicit(self):
        from backend.cost_library.models import create_cost_record, get_cost_record, CostScope
        r = create_cost_record(
            scope=CostScope.COMPANY,
            cost_type="ENERGY_KWH",
            rate=0.18,
            unit="EUR/kWh",
            currency="EUR",
        )
        fetched = get_cost_record(r.cost_record_id)
        assert fetched is not None
        assert fetched.provenance == "COMPANY_PROVIDED"

    def test_api_create_and_delete(self):
        from backend.api.cost_library import create_cost, delete_cost
        from backend.api.cost_library import CostCreateBody
        body = CostCreateBody(
            scope="USER",
            cost_type="SETUP_HOUR",
            rate=30.0,
            unit="EUR/h",
            currency="EUR",
        )
        result = create_cost(body)
        assert result["scope"] == "USER"
        assert result["rate"] == 30.0
        delete_result = delete_cost(result["cost_record_id"])
        assert delete_result["deleted"] is True


# ---------------------------------------------------------------------------
# Phase N — RFQ Data Model
# ---------------------------------------------------------------------------

class TestRfqDataModel:
    """RFQ_DATA_MODEL_READY=YES"""

    def test_rfq_model_has_required_fields(self):
        from backend.cost_library.rfq import RfqRecord
        from dataclasses import fields
        field_names = {f.name for f in fields(RfqRecord)}
        required = {
            "rfq_id", "quantity", "material", "process",
            "material_cost", "machine_cost", "labor_cost",
            "tooling_cost", "overhead_pct", "margin_pct",
            "total_cost", "quote_price", "currency",
        }
        assert required.issubset(field_names)

    def test_create_rfq(self):
        from backend.cost_library.rfq import create_rfq
        r = create_rfq(part_id="PART-001", quantity=10, material="C45")
        assert r.rfq_id.startswith("RFQ-")
        assert r.quantity == 10
        assert r.material == "C45"

    def test_missing_values_are_not_provided(self):
        from backend.cost_library.rfq import create_rfq
        r = create_rfq(part_id="PART-002")
        assert r.total_cost == "NOT_PROVIDED"
        assert r.quote_price == "NOT_PROVIDED"
        assert r.setup_time_h == "NOT_PROVIDED"


# ---------------------------------------------------------------------------
# Phase O — RFQ Generation
# ---------------------------------------------------------------------------

class TestRfqGeneration:
    """RFQ_GENERATION_READY=YES"""

    def test_total_computed_when_all_costs_provided(self):
        from backend.cost_library.rfq import create_rfq
        r = create_rfq(
            material_cost=50.0,
            machine_cost=80.0,
            labor_cost=40.0,
            tooling_cost=20.0,
            quality_cost=5.0,
            other_cost=0.0,
            overhead_pct=20.0,
            margin_pct=15.0,
        )
        # sum = 195.0, overhead → 234.0, margin → 269.1
        assert isinstance(r.total_cost, float)
        assert isinstance(r.quote_price, float)
        assert r.total_cost > 195.0
        assert r.quote_price > r.total_cost

    def test_partial_costs_give_not_provided(self):
        from backend.cost_library.rfq import create_rfq
        r = create_rfq(material_cost=50.0)
        assert r.total_cost == "NOT_PROVIDED"

    def test_no_commercial_fabrication(self):
        from backend.cost_library.rfq import create_rfq
        r = create_rfq()
        assert r.total_cost == "NOT_PROVIDED"
        assert r.quote_price == "NOT_PROVIDED"

    def test_api_create_rfq(self):
        from backend.api.cost_library import create_rfq_endpoint
        from backend.api.cost_library import RfqCreateBody
        body = RfqCreateBody(part_id="P-001", quantity=5, material="Aluminium 6082")
        result = create_rfq_endpoint(body)
        assert "rfq_id" in result
        assert result["total_cost"] == "NOT_PROVIDED"
        assert "note" in result

    def test_api_rfq_list(self):
        from backend.api.cost_library import create_rfq_endpoint, list_rfqs_endpoint
        from backend.api.cost_library import RfqCreateBody
        create_rfq_endpoint(RfqCreateBody(part_id="LIST-TEST"))
        result = list_rfqs_endpoint()
        assert result["total"] >= 1


# ---------------------------------------------------------------------------
# Phase P — User Library
# ---------------------------------------------------------------------------

class TestUserLibrary:
    """USER_LIBRARY_READY=YES"""

    def test_create_user_record(self):
        from backend.user_library.store import create_record, LibraryOwner
        r = create_record(
            owner=LibraryOwner.USER,
            category="tools",
            name="Custom end mill 10mm",
            data={"name": "Custom end mill 10mm", "tool_type": "END_MILL", "diameter_mm": 10.0},
        )
        assert r.owner == LibraryOwner.USER
        assert r.category == "tools"
        assert r.validation_status == "VALIDATED"

    def test_create_requires_valid_owner(self):
        from backend.user_library.store import create_record
        with pytest.raises(ValueError, match="Invalid owner"):
            create_record(
                owner="ADMIN",
                category="tools",
                name="Bad record",
                data={"name": "Bad", "tool_type": "X"},
            )

    def test_read_user_records(self):
        from backend.user_library.store import create_record, list_records, LibraryOwner
        create_record(
            owner=LibraryOwner.USER,
            category="machines",
            name="My Machine",
            data={"name": "My Machine", "machine_type": "MILLING"},
        )
        recs = list_records(owner=LibraryOwner.USER)
        assert any(r.category == "machines" for r in recs)

    def test_update_user_record(self):
        from backend.user_library.store import create_record, update_record, LibraryOwner
        r = create_record(
            owner=LibraryOwner.USER,
            category="tools",
            name="Tool to update",
            data={"name": "Tool to update", "tool_type": "DRILL"},
        )
        updated = update_record(r.record_id, name="Updated Tool Name")
        assert updated.name == "Updated Tool Name"

    def test_delete_user_record(self):
        from backend.user_library.store import create_record, delete_record, get_record, LibraryOwner
        r = create_record(
            owner=LibraryOwner.USER,
            category="tools",
            name="Tool to delete",
            data={"name": "Tool to delete", "tool_type": "DRILL"},
        )
        ok = delete_record(r.record_id)
        assert ok is True
        assert get_record(r.record_id) is None

    def test_unsupported_category_raises(self):
        from backend.user_library.store import create_record, LibraryOwner
        with pytest.raises(ValueError, match="not supported"):
            create_record(
                owner=LibraryOwner.USER,
                category="NONEXISTENT_CATEGORY",
                name="Bad",
                data={},
            )


# ---------------------------------------------------------------------------
# Phase Q — Company Library
# ---------------------------------------------------------------------------

class TestCompanyLibrary:
    """COMPANY_LIBRARY_READY=YES"""

    def test_create_company_record(self):
        from backend.user_library.store import create_record, LibraryOwner
        r = create_record(
            owner=LibraryOwner.COMPANY,
            category="fixtures",
            name="Company vise 200mm",
            data={
                "name": "Company vise 200mm",
                "fixture_type": "VISE_JAWS",
            },
        )
        assert r.owner == LibraryOwner.COMPANY
        assert r.provenance == "COMPANY_PROVIDED"

    def test_company_records_separate_from_user(self):
        from backend.user_library.store import (
            create_record, list_records, LibraryOwner
        )
        create_record(
            owner=LibraryOwner.COMPANY,
            category="cost_data",
            name="Company machine rate",
            data={
                "name": "Company machine rate",
                "cost_type": "MACHINE_HOURLY",
                "rate": 95.0,
                "unit": "EUR/h",
                "currency": "EUR",
            },
        )
        company_recs = list_records(owner=LibraryOwner.COMPANY)
        user_recs = list_records(owner=LibraryOwner.USER)
        company_ids = {r.record_id for r in company_recs}
        user_ids = {r.record_id for r in user_recs}
        assert company_ids.isdisjoint(user_ids)

    def test_hub_shows_company_library_engineering_preview(self):
        from backend.api.libraries import _build_registry
        import backend.api.libraries as _mod
        _mod._REGISTRY = None
        reg = _build_registry()
        co = next(r for r in reg if r.library_type == "COMPANY_LIBRARY")
        assert co.status == "ENGINEERING_PREVIEW"
        assert co.api_prefix == "/api/user-library"


# ---------------------------------------------------------------------------
# Phase R — Canonical Write Protection
# ---------------------------------------------------------------------------

class TestCanonicalWriteProtection:
    """CANONICAL_LIBRARY_WRITE_PROTECTION_READY=YES"""

    def test_attempt_canonical_edit_rejected(self):
        from backend.user_library.store import attempt_canonical_edit
        result = attempt_canonical_edit("CANONICAL-MACHINE-VMC-01")
        assert result["result"] == "REJECTED"
        assert "read-only" in result["reason"].lower()

    def test_cannot_delete_canonical_cost_record(self):
        from backend.cost_library.models import list_cost_records, delete_cost_record, CostScope
        canonical = list_cost_records(scope=CostScope.CANONICAL)
        for r in canonical:
            with pytest.raises(PermissionError):
                delete_cost_record(r.cost_record_id)

    def test_cannot_update_canonical_cost_record(self):
        from backend.cost_library.models import list_cost_records, update_cost_record, CostScope
        canonical = list_cost_records(scope=CostScope.CANONICAL)
        with pytest.raises(PermissionError):
            update_cost_record(canonical[0].cost_record_id, rate=999.0)

    def test_user_copy_allowed(self):
        from backend.user_library.store import create_record, LibraryOwner, LibraryRecordKind
        r = create_record(
            owner=LibraryOwner.USER,
            category="machines",
            name="User copy of VMC-01",
            data={"name": "User copy of VMC-01", "machine_type": "MILLING"},
            kind=LibraryRecordKind.USER_COPY,
            source_canonical_id="CANONICAL-MACHINE-VMC-01",
        )
        assert r.kind == LibraryRecordKind.USER_COPY
        assert r.source_canonical_id == "CANONICAL-MACHINE-VMC-01"
        assert r.validation_status == "VALIDATED"

    def test_company_copy_allowed(self):
        from backend.user_library.store import create_record, LibraryOwner, LibraryRecordKind
        r = create_record(
            owner=LibraryOwner.COMPANY,
            category="tools",
            name="Company copy drill 5mm",
            data={"name": "Company copy drill 5mm", "tool_type": "DRILL"},
            kind=LibraryRecordKind.COMPANY_COPY,
            source_canonical_id="CANONICAL-DRILL-5MM",
        )
        assert r.kind == LibraryRecordKind.COMPANY_COPY
        assert r.validation_status == "VALIDATED"

    def test_api_write_protection_endpoint(self):
        from backend.api.user_library import write_protection_test
        result = write_protection_test(canonical_record_id="CANONICAL-MACHINE-VMC-01")
        assert result["result"] == "REJECTED"
        assert "CANONICAL_LIBRARY_WRITE_PROTECTION_READY" in result["write_protection"]


# ---------------------------------------------------------------------------
# Phase S/T — Structured Import and Validation
# ---------------------------------------------------------------------------

class TestStructuredImport:
    """LIBRARY_STRUCTURED_IMPORT_READY=YES  LIBRARY_IMPORT_VALIDATION_READY=YES"""

    def test_csv_import_valid(self):
        from backend.user_library.importer import parse_and_validate
        csv_content = "name,tool_type,diameter_mm\nImported drill 6mm,DRILL,6.0\nImported mill 8mm,END_MILL,8.0\n"
        preview = parse_and_validate(content=csv_content, fmt="csv", category="tools", owner="USER")
        assert preview.parse_error is None
        assert preview.total_rows == 2
        assert preview.valid_rows == 2

    def test_json_import_valid(self):
        from backend.user_library.importer import parse_and_validate
        data = json.dumps([
            {"name": "JSON tool A", "tool_type": "DRILL"},
            {"name": "JSON tool B", "tool_type": "END_MILL"},
        ])
        preview = parse_and_validate(content=data, fmt="json", category="tools", owner="USER")
        assert preview.parse_error is None
        assert preview.valid_rows == 2

    def test_import_missing_required_fields_produces_errors(self):
        from backend.user_library.importer import parse_and_validate
        data = json.dumps([{"name": "No type record"}])
        preview = parse_and_validate(content=data, fmt="json", category="tools", owner="USER")
        assert preview.invalid_rows == 1
        assert any("tool_type" in e for e in preview.rows[0].errors)

    def test_import_duplicate_names_rejected(self):
        from backend.user_library.importer import parse_and_validate
        data = json.dumps([
            {"name": "Duplicate drill", "tool_type": "DRILL"},
            {"name": "Duplicate drill", "tool_type": "DRILL"},
        ])
        preview = parse_and_validate(content=data, fmt="json", category="tools", owner="USER")
        assert preview.invalid_rows >= 1

    def test_invalid_data_not_committed_without_commit_flag(self):
        from backend.user_library.importer import parse_and_validate
        data = json.dumps([{"name": ""}])  # empty name, invalid
        preview = parse_and_validate(content=data, fmt="json", category="tools", owner="USER")
        assert preview.committed is False
        assert len(preview.committed_ids) == 0

    def test_commit_valid_rows_only(self):
        from backend.user_library.importer import parse_and_validate, commit_import
        data = json.dumps([
            {"name": "Valid import tool", "tool_type": "DRILL"},
            {"name": ""},  # invalid
        ])
        preview = parse_and_validate(content=data, fmt="json", category="tools", owner="USER")
        committed = commit_import(preview, category="tools", owner="USER")
        assert committed.committed is True
        assert len(committed.committed_ids) == 1

    def test_unsupported_format_returns_error(self):
        from backend.user_library.importer import parse_and_validate
        preview = parse_and_validate(content="data", fmt="XML", category="tools", owner="USER")
        assert preview.parse_error is not None

    def test_invalid_category_returns_error(self):
        from backend.user_library.importer import parse_and_validate
        preview = parse_and_validate(content="[]", fmt="json", category="ROCKETS", owner="USER")
        assert preview.parse_error is not None

    def test_validation_checks_negative_rate(self):
        from backend.user_library.importer import parse_and_validate
        data = json.dumps([
            {
                "name": "Bad cost record",
                "cost_type": "MACHINE_HOURLY",
                "rate": -10.0,
                "unit": "EUR/h",
                "currency": "EUR",
            }
        ])
        preview = parse_and_validate(content=data, fmt="json", category="cost_data", owner="USER")
        assert preview.invalid_rows == 1
        assert any("rate" in e for e in preview.rows[0].errors)


# ---------------------------------------------------------------------------
# Phase U — Structured Export
# ---------------------------------------------------------------------------

class TestStructuredExport:
    """LIBRARY_STRUCTURED_EXPORT_READY=YES"""

    def _make_user_record(self):
        from backend.user_library.store import create_record, LibraryOwner
        return create_record(
            owner=LibraryOwner.USER,
            category="tools",
            name="Export test tool",
            data={"name": "Export test tool", "tool_type": "DRILL"},
        )

    def test_json_export(self):
        from backend.user_library.exporter import export_records
        self._make_user_record()
        content = export_records(fmt="json", owner="USER", category="tools")
        data = json.loads(content)
        assert data["total"] >= 1
        assert any(r.get("name") == "Export test tool" or
                   r.get("data", {}).get("name") == "Export test tool"
                   for r in data["records"])

    def test_csv_export_non_empty(self):
        from backend.user_library.exporter import export_records
        self._make_user_record()
        content = export_records(fmt="csv", owner="USER", category="tools")
        assert len(content) > 0
        lines = content.decode().strip().split("\n")
        assert len(lines) >= 2  # header + at least 1 row

    def test_unsupported_format_raises(self):
        from backend.user_library.exporter import export_records
        with pytest.raises(ValueError, match="Unsupported format"):
            export_records(fmt="PDF")

    def test_export_only_valid_by_default(self):
        from backend.user_library.store import create_record, LibraryOwner
        from backend.user_library.exporter import export_records
        # Create a record with missing required field → REJECTED
        create_record(
            owner=LibraryOwner.USER,
            category="tools",
            name="",  # empty name → invalid
            data={},
        )
        content = export_records(fmt="json", owner="USER", category="tools", only_valid=True)
        data = json.loads(content)
        # all exported rows should have validation_status == VALIDATED
        for r in data["records"]:
            assert r.get("validation_status") == "VALIDATED"


# ---------------------------------------------------------------------------
# Phase V — Workflow Traceability
# ---------------------------------------------------------------------------

class TestWorkflowTraceability:
    """LIBRARY_USAGE_TRACEABILITY_READY=YES"""

    def test_record_usage(self):
        from backend.user_library.traceability import record_usage, get_traces_for_workflow
        t = record_usage(
            workflow_id="WF-001",
            step="CUTTING_DATA_LOOKUP",
            library_type="CUTTING_DATA",
            record_id="CD-ISO-P-5MM",
            revision="1",
            source="backend.cutting_tools.cutting_parameters",
            provenance="MANUFACTURER_STARTING_VALUE",
            value_used={"rpm_min": 1000, "rpm_max": 7321},
        )
        assert t.trace_id.startswith("TRACE-")
        traces = get_traces_for_workflow("WF-001")
        assert any(tr.trace_id == t.trace_id for tr in traces)

    def test_trace_has_required_fields(self):
        from backend.user_library.traceability import record_usage
        t = record_usage(
            workflow_id="WF-002",
            step="TOOL_SELECTION",
            library_type="CUTTING_TOOLS",
            record_id="CT-CoroDrill-860",
            revision="1",
            source="backend.cutting_tools",
            provenance="LIBRARY_EVIDENCE",
        )
        assert t.library_type == "CUTTING_TOOLS"
        assert t.record_id == "CT-CoroDrill-860"
        assert t.revision == "1"
        assert t.source
        assert t.provenance

    def test_get_trace_by_id(self):
        from backend.user_library.traceability import record_usage, get_trace
        t = record_usage(
            workflow_id="WF-003",
            step="MACHINE_LOOKUP",
            library_type="MACHINES",
            record_id="MACHINE-001",
            revision="1",
            source="backend.machines",
            provenance="LIBRARY_EVIDENCE",
        )
        fetched = get_trace(t.trace_id)
        assert fetched is not None
        assert fetched.trace_id == t.trace_id

    def test_traces_filtered_by_workflow(self):
        from backend.user_library.traceability import record_usage, get_traces_for_workflow
        for step in ["A", "B", "C"]:
            record_usage(
                workflow_id="WF-FILTER-TEST",
                step=step,
                library_type="MATERIALS",
                record_id=f"MAT-{step}",
                revision="1",
                source="backend.materials",
                provenance="LIBRARY_EVIDENCE",
            )
        traces = get_traces_for_workflow("WF-FILTER-TEST")
        assert len(traces) >= 3

    def test_api_create_trace(self):
        from backend.api.user_library import create_trace
        from backend.api.user_library import TraceCreateBody
        body = TraceCreateBody(
            workflow_id="WF-API-001",
            step="FIXTURE_LOOKUP",
            library_type="FIXTURES",
            record_id="std-vise-jaw-100mm",
            revision="1",
            source="backend.manufacturing.fixture_seed",
            provenance="LIBRARY_EVIDENCE",
        )
        result = create_trace(body)
        assert "trace_id" in result
        assert result["library_type"] == "FIXTURES"

    def test_api_list_traces(self):
        from backend.api.user_library import create_trace, list_all_traces
        from backend.api.user_library import TraceCreateBody
        create_trace(TraceCreateBody(
            workflow_id="WF-LIST-TEST",
            step="A",
            library_type="CUTTING_DATA",
            record_id="CD-01",
            revision="1",
            source="src",
            provenance="MANUFACTURER_STARTING_VALUE",
        ))
        result = list_all_traces(workflow_id="WF-LIST-TEST")
        assert result["total"] >= 1


# ---------------------------------------------------------------------------
# Hub integration — updated counts (Phase J-V)
# ---------------------------------------------------------------------------

class TestHubIntegrationPart3:
    """Hub reflects all Phase J-V additions."""

    def setup_method(self):
        import backend.api.libraries as _mod
        _mod._REGISTRY = None

    def test_hub_total_types_14(self):
        from backend.api.libraries import _build_registry
        reg = _build_registry()
        assert len(reg) == 14

    def test_hub_standards_present(self):
        from backend.api.libraries import _build_registry
        reg = _build_registry()
        stds = next(r for r in reg if r.library_type == "STANDARDS")
        assert stds.status == "ENGINEERING_PREVIEW"
        assert stds.record_count >= 10

    def test_hub_cost_data_has_api(self):
        from backend.api.libraries import _build_registry
        reg = _build_registry()
        cd = next(r for r in reg if r.library_type == "COST_DATA")
        assert cd.api_prefix == "/api/cost-data"

    def test_hub_user_library_engineering_preview(self):
        from backend.api.libraries import _build_registry
        reg = _build_registry()
        ul = next(r for r in reg if r.library_type == "USER_LIBRARY")
        assert ul.status == "ENGINEERING_PREVIEW"
        assert ul.api_prefix == "/api/user-library"

    def test_hub_company_library_present(self):
        from backend.api.libraries import _build_registry
        reg = _build_registry()
        co = next(r for r in reg if r.library_type == "COMPANY_LIBRARY")
        assert co.status == "ENGINEERING_PREVIEW"

    def test_hub_total_records_at_least_165(self):
        from backend.api.libraries import _build_registry
        reg = _build_registry()
        total = sum(r.record_count for r in reg)
        assert total >= 165
