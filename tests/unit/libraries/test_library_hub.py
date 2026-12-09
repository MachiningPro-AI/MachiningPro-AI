"""
Tests for the Engineering Library Hub API — beta.11 Part 2.

PHASE A: Library audit completeness
PHASE B: Canonical library metadata
PHASE C: Library types coverage
"""

from __future__ import annotations

import pytest

# ---------------------------------------------------------------------------
# Phase A — Library audit completeness
# ---------------------------------------------------------------------------

class TestLibraryAuditComplete:
    """LIBRARY_AUDIT_COMPLETE=YES"""

    def setup_method(self):
        import backend.api.libraries as _mod
        from backend.api.libraries import _build_registry
        _mod._REGISTRY = None  # force fresh build for each test
        self.reg = _build_registry()

    def test_registry_builds(self):
        assert self.reg is not None
        assert len(self.reg) >= 13

    def test_machines_found(self):
        types = {r.library_type for r in self.reg}
        assert "MACHINES" in types

    def test_materials_found(self):
        types = {r.library_type for r in self.reg}
        assert "MATERIALS" in types

    def test_cutting_tools_found(self):
        types = {r.library_type for r in self.reg}
        assert "CUTTING_TOOLS" in types

    def test_tool_holders_found(self):
        types = {r.library_type for r in self.reg}
        assert "TOOL_HOLDERS" in types

    def test_cutting_data_found(self):
        types = {r.library_type for r in self.reg}
        assert "CUTTING_DATA" in types

    def test_post_processors_found(self):
        types = {r.library_type for r in self.reg}
        assert "POST_PROCESSORS" in types

    def test_fixtures_found(self):
        types = {r.library_type for r in self.reg}
        assert "FIXTURES" in types

    def test_all_required_types_present(self):
        required = {
            "MACHINES", "MATERIALS", "CUTTING_TOOLS", "TOOL_HOLDERS",
            "CUTTING_DATA", "FIXTURES", "POST_PROCESSORS", "COST_DATA",
            "CONTROLLERS", "STANDARDS", "WORKHOLDING", "USER_LIBRARY",
        }
        types = {r.library_type for r in self.reg}
        missing = required - types
        assert not missing, f"Missing library types: {missing}"


# ---------------------------------------------------------------------------
# Phase B — Canonical library metadata
# ---------------------------------------------------------------------------

class TestCanonicalLibraryMetadata:
    """CANONICAL_LIBRARY_METADATA_READY=YES"""

    def setup_method(self):
        import backend.api.libraries as _mod
        from backend.api.libraries import _build_registry
        _mod._REGISTRY = None
        self.reg = _build_registry()
        self.by_type = {r.library_type: r for r in self.reg}

    def test_every_record_has_library_type(self):
        for r in self.reg:
            assert r.library_type, f"Empty library_type in record: {r}"

    def test_every_record_has_display_name(self):
        for r in self.reg:
            assert r.display_name, f"Empty display_name: {r.library_type}"

    def test_every_record_has_status(self):
        valid = {"ACTIVE", "PREVIEW", "ENGINEERING_PREVIEW", "PARTIAL", "NOT_AVAILABLE"}
        for r in self.reg:
            assert r.status in valid, f"{r.library_type} has invalid status: {r.status}"

    def test_every_record_has_provenance(self):
        for r in self.reg:
            assert r.provenance, f"Empty provenance: {r.library_type}"

    def test_every_record_has_source_module_or_empty(self):
        for r in self.reg:
            assert isinstance(r.source_module, str), f"source_module must be str: {r.library_type}"

    def test_record_count_non_negative(self):
        for r in self.reg:
            assert r.record_count >= 0, f"Negative record_count: {r.library_type}"

    def test_machines_record_count(self):
        m = self.by_type["MACHINES"]
        assert m.record_count == 37

    def test_cutting_tools_record_count(self):
        t = self.by_type["CUTTING_TOOLS"]
        assert t.record_count == 63

    def test_tool_holders_record_count(self):
        h = self.by_type["TOOL_HOLDERS"]
        assert h.record_count == 17

    def test_materials_record_count(self):
        m = self.by_type["MATERIALS"]
        assert m.record_count == 19

    def test_cutting_data_record_count(self):
        c = self.by_type["CUTTING_DATA"]
        assert c.record_count == 6

    def test_fixtures_record_count(self):
        f = self.by_type["FIXTURES"]
        assert f.record_count == 3

    def test_post_processors_record_count(self):
        p = self.by_type["POST_PROCESSORS"]
        assert p.record_count == 3


# ---------------------------------------------------------------------------
# Phase C — Library type status correctness
# ---------------------------------------------------------------------------

class TestLibraryTypeStatus:
    """Active, preview, and unavailable statuses are correctly classified."""

    def setup_method(self):
        import backend.api.libraries as _mod
        from backend.api.libraries import _build_registry
        _mod._REGISTRY = None
        reg = _build_registry()
        self.by_type = {r.library_type: r for r in reg}

    def test_machines_status_active(self):
        assert self.by_type["MACHINES"].status == "ACTIVE"

    def test_cutting_tools_status_active(self):
        assert self.by_type["CUTTING_TOOLS"].status == "ACTIVE"

    def test_tool_holders_status_active(self):
        assert self.by_type["TOOL_HOLDERS"].status == "ACTIVE"

    def test_materials_status_preview(self):
        assert self.by_type["MATERIALS"].status == "PREVIEW"

    def test_cutting_data_engineering_preview(self):
        assert self.by_type["CUTTING_DATA"].status == "ENGINEERING_PREVIEW"

    def test_post_processors_engineering_preview(self):
        assert self.by_type["POST_PROCESSORS"].status == "ENGINEERING_PREVIEW"

    def test_controllers_engineering_preview(self):
        # Promoted from NOT_AVAILABLE in Part 2 (controller_library.catalog)
        assert self.by_type["CONTROLLERS"].status == "ENGINEERING_PREVIEW"

    def test_standards_engineering_preview(self):
        # Promoted from NOT_AVAILABLE in Part 3 (standards_library.catalog)
        assert self.by_type["STANDARDS"].status == "ENGINEERING_PREVIEW"

    def test_user_library_engineering_preview(self):
        # Promoted from NOT_AVAILABLE in Part 3 (user_library.store)
        assert self.by_type["USER_LIBRARY"].status == "ENGINEERING_PREVIEW"


# ---------------------------------------------------------------------------
# Hub API endpoints
# ---------------------------------------------------------------------------

class TestLibraryHubAPI:
    """GET /api/libraries/ — full hub summary."""

    def setup_method(self):
        import backend.api.libraries as _mod
        _mod._REGISTRY = None

    def test_get_library_hub_returns_dict(self):
        from backend.api.libraries import get_library_hub
        hub = get_library_hub()
        assert isinstance(hub, dict)

    def test_hub_has_total_libraries(self):
        from backend.api.libraries import get_library_hub
        hub = get_library_hub()
        assert hub["total_libraries"] >= 13

    def test_hub_has_active_libraries(self):
        from backend.api.libraries import get_library_hub
        hub = get_library_hub()
        assert hub["active_libraries"] >= 3

    def test_hub_has_total_records(self):
        from backend.api.libraries import get_library_hub
        hub = get_library_hub()
        assert hub["total_records"] >= 100

    def test_hub_has_libraries_list(self):
        from backend.api.libraries import get_library_hub
        hub = get_library_hub()
        assert isinstance(hub["libraries"], list)
        assert len(hub["libraries"]) >= 13

    def test_hub_version_beta11(self):
        from backend.api.libraries import get_library_hub
        hub = get_library_hub()
        assert "beta.11" in hub["version"]


class TestLibrarySummaryAPI:
    """GET /api/libraries/summary"""

    def setup_method(self):
        import backend.api.libraries as _mod
        _mod._REGISTRY = None

    def test_summary_has_by_status(self):
        from backend.api.libraries import get_library_summary
        summary = get_library_summary()
        assert "by_status" in summary
        assert "ACTIVE" in summary["by_status"]

    def test_summary_has_library_types(self):
        from backend.api.libraries import get_library_summary
        summary = get_library_summary()
        assert isinstance(summary["library_types"], list)
        assert len(summary["library_types"]) >= 13

    def test_summary_library_type_entries_have_required_fields(self):
        from backend.api.libraries import get_library_summary
        summary = get_library_summary()
        for entry in summary["library_types"]:
            assert "library_type" in entry
            assert "status" in entry
            assert "record_count" in entry


class TestLibraryDetailAPI:
    """GET /api/libraries/{library_type}"""

    def setup_method(self):
        import backend.api.libraries as _mod
        _mod._REGISTRY = None

    def test_get_machines_detail(self):
        from backend.api.libraries import get_library_detail
        detail = get_library_detail("machines")
        assert detail["library_type"] == "MACHINES"
        assert detail["record_count"] == 37

    def test_get_cutting_tools_detail(self):
        from backend.api.libraries import get_library_detail
        detail = get_library_detail("cutting_tools")
        assert detail["library_type"] == "CUTTING_TOOLS"
        assert detail["record_count"] == 63

    def test_get_materials_detail(self):
        from backend.api.libraries import get_library_detail
        detail = get_library_detail("materials")
        assert detail["library_type"] == "MATERIALS"

    def test_get_tool_holders_detail(self):
        from backend.api.libraries import get_library_detail
        detail = get_library_detail("tool_holders")
        assert detail["library_type"] == "TOOL_HOLDERS"

    def test_detail_case_insensitive(self):
        from backend.api.libraries import get_library_detail
        detail_upper = get_library_detail("MACHINES")
        detail_lower = get_library_detail("machines")
        assert detail_upper["library_type"] == detail_lower["library_type"]

    def test_invalid_type_raises_404(self):
        from fastapi import HTTPException

        from backend.api.libraries import get_library_detail
        with pytest.raises(HTTPException) as exc_info:
            get_library_detail("nonexistent_type")
        assert exc_info.value.status_code == 404

    def test_unavailable_type_still_returned(self):
        from backend.api.libraries import get_library_detail
        # WORKHOLDING is a stable NOT_AVAILABLE type
        detail = get_library_detail("workholding")
        assert detail["library_type"] == "WORKHOLDING"
        assert detail["status"] == "NOT_AVAILABLE"


# ---------------------------------------------------------------------------
# Provenance and data integrity
# ---------------------------------------------------------------------------

class TestLibraryProvenance:
    """NO_FAKE_CATALOG_DATA=YES — all records sourced from real canonical modules."""

    def setup_method(self):
        import backend.api.libraries as _mod
        from backend.api.libraries import _build_registry
        _mod._REGISTRY = None
        self.reg = _build_registry()

    def test_machines_provenance_library_evidence(self):
        m = next(r for r in self.reg if r.library_type == "MACHINES")
        assert "LIBRARY_EVIDENCE" in m.provenance_status

    def test_cutting_tools_provenance_library_evidence(self):
        t = next(r for r in self.reg if r.library_type == "CUTTING_TOOLS")
        assert "LIBRARY_EVIDENCE" in t.provenance_status

    def test_cutting_data_manufacturer_starting_value(self):
        c = next(r for r in self.reg if r.library_type == "CUTTING_DATA")
        assert "MANUFACTURER_STARTING_VALUE" in c.provenance_status

    def test_post_processors_test_only(self):
        p = next(r for r in self.reg if r.library_type == "POST_PROCESSORS")
        assert p.metadata.get("certification_status") == "TEST_ONLY"

    def test_no_record_has_fabricated_provenance(self):
        forbidden = {"FABRICATED", "INVENTED", "FAKE"}
        for r in self.reg:
            for f in forbidden:
                assert f not in r.provenance.upper(), (
                    f"{r.library_type} has forbidden provenance word: {f}"
                )

    def test_unavailable_libraries_have_limitations(self):
        unavailable = [r for r in self.reg if r.status == "NOT_AVAILABLE"]
        for r in unavailable:
            assert r.limitations, f"{r.library_type} unavailable but no limitation noted"
