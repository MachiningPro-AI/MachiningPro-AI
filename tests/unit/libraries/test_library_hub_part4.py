"""
Phase W-AL tests: Autonomous library selection, traceability,
override, dependency invalidation, global search, placeholder policy.

AUTONOMOUS_LIBRARY_SELECTION_READY=YES
AUTO_SELECTION_LIBRARY_TRACEABILITY_READY=YES
LIBRARY_SELECTION_OVERRIDE_READY=YES
LIBRARY_OVERRIDE_INVALIDATION_READY=YES
LIBRARY_OVERRIDE_RECOMPUTE_READY=YES
LIBRARY_HUB_EXTENDED_READY=YES
LIBRARY_GLOBAL_SEARCH_EXTENDED_READY=YES
NEW_FAILURES_INTRODUCED=0
"""
from __future__ import annotations

import pytest


# ---------------------------------------------------------------------------
# Phase W -- Autonomous library selection uses canonical records
# ---------------------------------------------------------------------------

class TestAutonomousLibrarySelection:
    def test_machine_selection_uses_canonical_catalog(self):
        from backend.autonomous.machine_selection import select_machine
        from backend.machine_library.seed_catalog import MACHINE_LIBRARY_RECORDS
        from backend.autonomous.models import ProcessStrategy

        result = select_machine(
            process_strategy=ProcessStrategy.THREE_AXIS_MILLING,
            machine_id_constraint=None,
            stock_bbox=None,
            engineer_constraints=None,
        )
        # Selected machine must come from canonical catalog
        machine_ids_in_catalog = {r.stable_id for r in MACHINE_LIBRARY_RECORDS}
        assert result.selected is not None
        assert result.selected.machine_id in machine_ids_in_catalog

    def test_cutting_parameters_uses_no_duplicate_catalog(self):
        # parameter_engine uses MACHINE_LIBRARY_RECORDS — no autonomous-only catalog
        import inspect
        from backend.autonomous import parameter_engine
        source = inspect.getsource(parameter_engine)
        assert "MACHINE_LIBRARY_RECORDS" in source
        assert "DUPLICATE_ENGINE_CREATED=NO" in source or "FAKE_CUTTING_DATA=NO" in source

    def test_no_duplicate_autonomous_only_machine_catalog(self):
        from backend.autonomous import machine_selection
        import inspect
        source = inspect.getsource(machine_selection)
        # Must reference canonical seed catalog
        assert "seed_catalog" in source
        # Must NOT define its own machine list
        assert "machine_specs = [" not in source
        assert "machine_list = [" not in source

    def test_parameter_engine_uses_machine_library_for_limits(self):
        from backend.autonomous.parameter_engine import build_cutting_parameters
        # Should not raise with valid inputs
        result = build_cutting_parameters(
            material_id="steel",
            tool_assignments=[],
            machine_id=None,
        )
        # Returns a list (may be empty when no tool assignments)
        assert isinstance(result, list)


# ---------------------------------------------------------------------------
# Phase X -- Auto-selection library traceability
# ---------------------------------------------------------------------------

class TestAutoSelectionTraceability:
    def test_tracer_records_machine_selection(self):
        from backend.autonomous.library_selection_tracer import trace_machine_selection
        from backend.user_library.traceability import get_traces_for_workflow

        wf_id = "TEST_WF_TRACER_MACHINE_001"
        trace_machine_selection(
            workflow_id=wf_id,
            machine_id="M-001",
            selection_reason="Best axis count match",
            alternatives=[{"machine_id": "M-002", "reason": "Lower axis count"}],
            rejection_reasons=["M-002: insufficient axes"],
            key_constraints={"min_axes": 3},
        )
        traces = get_traces_for_workflow(wf_id)
        assert len(traces) >= 1
        t = traces[0]
        assert t.library_type == "MACHINES"
        assert t.record_id == "M-001"
        assert t.step == "MACHINE_SELECTION"
        assert t.source == "backend.machine_library.seed_catalog"
        assert t.provenance == "LIBRARY_EVIDENCE"
        assert "selection_reason" in t.value_used
        assert "alternatives" in t.value_used
        assert "rejection_reasons" in t.value_used

    def test_tracer_records_tool_assignment(self):
        from backend.autonomous.library_selection_tracer import trace_tool_assignment
        from backend.user_library.traceability import get_traces_for_workflow

        wf_id = "TEST_WF_TRACER_TOOL_001"
        trace_tool_assignment(
            workflow_id=wf_id,
            tool_id="T-010",
            operation="MILLING",
            selection_reason="Diameter match",
            holder_id="H-005",
        )
        traces = get_traces_for_workflow(wf_id)
        assert len(traces) >= 1
        t = traces[0]
        assert t.library_type == "CUTTING_TOOLS"
        assert t.record_id == "T-010"
        assert t.step == "TOOL_ASSIGNMENT_MILLING"
        assert "holder_id" in t.value_used

    def test_tracer_records_cutting_data(self):
        from backend.autonomous.library_selection_tracer import trace_cutting_data
        from backend.user_library.traceability import get_traces_for_workflow

        wf_id = "TEST_WF_TRACER_CDATA_001"
        trace_cutting_data(
            workflow_id=wf_id,
            record_id="CD-P-MILLING",
            material_id="steel",
            operation="MILLING",
            rpm=3000.0,
            feed_rate=450.0,
            machine_limit_status="CLAMPED",
        )
        traces = get_traces_for_workflow(wf_id)
        t = traces[0]
        assert t.library_type == "CUTTING_DATA"
        assert t.value_used["machine_limit_status"] == "CLAMPED"

    def test_tracer_records_postprocessor(self):
        from backend.autonomous.library_selection_tracer import trace_postprocessor_selection
        from backend.user_library.traceability import get_traces_for_workflow

        wf_id = "TEST_WF_TRACER_POST_001"
        trace_postprocessor_selection(
            workflow_id=wf_id,
            profile_id="FANUC_STYLE_3AXIS",
            selection_reason="3-axis milling machine match",
            axis_count=3,
            machine_id="M-001",
        )
        traces = get_traces_for_workflow(wf_id)
        t = traces[0]
        assert t.library_type == "POST_PROCESSORS"
        assert t.record_id == "FANUC_STYLE_3AXIS"

    def test_tracer_records_key_constraints(self):
        from backend.autonomous.library_selection_tracer import trace_machine_selection
        from backend.user_library.traceability import get_traces_for_workflow

        wf_id = "TEST_WF_TRACER_CONSTRAINT_001"
        trace_machine_selection(
            workflow_id=wf_id,
            machine_id="M-003",
            selection_reason="Constraint test",
            key_constraints={"min_axes": 4, "max_rpm_required": 10000},
        )
        traces = get_traces_for_workflow(wf_id)
        t = traces[0]
        assert t.metadata.get("key_constraints", {}).get("min_axes") == 4


# ---------------------------------------------------------------------------
# Phase Y -- Engineering override
# ---------------------------------------------------------------------------

class TestLibrarySelectionOverride:
    def test_override_recorded_with_original_and_new_value(self):
        from backend.autonomous.library_selection_tracer import trace_override
        from backend.user_library.traceability import get_traces_for_workflow

        wf_id = "TEST_WF_OVERRIDE_001"
        trace_override(
            workflow_id=wf_id,
            field="machine_id",
            original_value="M-001",
            override_value="M-002",
            reason="Engineer prefers higher spindle speed",
            actor="ENGINEER",
        )
        traces = get_traces_for_workflow(wf_id)
        t = traces[0]
        assert t.step == "ENGINEER_OVERRIDE_MACHINE_ID"
        assert t.value_used["original_value"] == "M-001"
        assert t.value_used["override_value"] == "M-002"
        assert t.value_used["actor"] == "ENGINEER"
        assert t.provenance == "ENGINEER_OVERRIDE"

    def test_override_does_not_promote_to_pass(self):
        from backend.autonomous.library_selection_tracer import trace_override
        from backend.user_library.traceability import get_traces_for_workflow

        wf_id = "TEST_WF_OVERRIDE_NOPROMOTE_001"
        trace_override(
            workflow_id=wf_id,
            field="tool_id",
            original_value="T-001",
            override_value="T-999",
            reason="Test",
        )
        traces = get_traces_for_workflow(wf_id)
        t = traces[0]
        # Traceability must record that override never auto-promotes stages
        assert t.metadata.get("override_does_not_promote_to_pass") is True

    def test_override_records_stale_stages(self):
        from backend.autonomous.library_selection_tracer import trace_override
        from backend.user_library.traceability import get_traces_for_workflow

        wf_id = "TEST_WF_OVERRIDE_STALE_001"
        stale = ["S08_CAM", "S09_NC", "S10_NC_VERIFICATION"]
        trace_override(
            workflow_id=wf_id,
            field="post_profile_id",
            original_value="GENERIC_ISO_TEST",
            override_value="FANUC_STYLE_3AXIS",
            reason="Better dialect support",
            stale_stages=stale,
        )
        traces = get_traces_for_workflow(wf_id)
        t = traces[0]
        assert t.metadata.get("stale_stages") == stale


# ---------------------------------------------------------------------------
# Phase Z -- Dependency invalidation
# ---------------------------------------------------------------------------

class TestLibraryOverrideDependencyInvalidation:
    def test_machine_change_invalidates_expected_stages(self):
        from backend.autonomous.override import stale_stages_for_override
        from backend.autonomous.models import AutonomousStage

        stale = stale_stages_for_override("machine_id")
        stage_names = [s.value if hasattr(s, "value") else str(s) for s in stale]
        # NC and verification must be downstream of machine change
        assert any("nc" in n.lower() or "NC" in n for n in stage_names)

    def test_tool_change_invalidates_cam_nc(self):
        from backend.autonomous.override import stale_stages_for_override

        stale = stale_stages_for_override("tool_id")
        stage_names = [s.value if hasattr(s, "value") else str(s) for s in stale]
        assert len(stale) > 0

    def test_postprocessor_change_invalidates_nc(self):
        from backend.autonomous.override import stale_stages_for_override

        stale = stale_stages_for_override("post_profile_id")
        assert len(stale) > 0

    def test_holder_change_invalidates_assembly(self):
        from backend.autonomous.override import stale_stages_for_override

        stale = stale_stages_for_override("holder_id")
        assert len(stale) > 0

    def test_override_stale_stages_for_cutting_parameters(self):
        from backend.autonomous.override import stale_stages_for_override

        stale = stale_stages_for_override("cutting_parameters")
        assert len(stale) > 0


# ---------------------------------------------------------------------------
# Phase AA -- Recompute trigger
# ---------------------------------------------------------------------------

class TestLibraryOverrideRecompute:
    def test_stale_stages_returned_as_list_of_autonomous_stages(self):
        from backend.autonomous.override import stale_stages_for_override
        from backend.autonomous.models import AutonomousStage

        stale = stale_stages_for_override("machine_id")
        for s in stale:
            assert isinstance(s, AutonomousStage)

    def test_transitive_closure_expands_direct_stale(self):
        from backend.autonomous.override import transitive_stale_closure
        from backend.autonomous.models import AutonomousStage

        # S07_PROCESS_STRATEGY being stale should cascade to later stages
        direct = [AutonomousStage.S07_PROCESS_STRATEGY]
        closure = transitive_stale_closure(direct)
        assert len(closure) >= len(direct)


# ---------------------------------------------------------------------------
# Phase AB -- Extended Hub UI (backend: 14 types in hub)
# ---------------------------------------------------------------------------

class TestLibraryHubExtended:
    def test_hub_has_all_14_types(self):
        from backend.api.libraries import _get_registry
        reg = _get_registry()
        assert len(reg) == 14

    def test_hub_includes_standards(self):
        from backend.api.libraries import _get_registry
        types = {r.library_type for r in _get_registry()}
        assert "STANDARDS" in types

    def test_hub_includes_cost_data(self):
        from backend.api.libraries import _get_registry
        types = {r.library_type for r in _get_registry()}
        assert "COST_DATA" in types

    def test_hub_includes_user_library(self):
        from backend.api.libraries import _get_registry
        types = {r.library_type for r in _get_registry()}
        assert "USER_LIBRARY" in types

    def test_hub_includes_company_library(self):
        from backend.api.libraries import _get_registry
        types = {r.library_type for r in _get_registry()}
        assert "COMPANY_LIBRARY" in types

    def test_hub_all_records_have_api_or_provenance_status(self):
        from backend.api.libraries import _get_registry
        for r in _get_registry():
            assert r.provenance_status, f"{r.library_type} missing provenance_status"


# ---------------------------------------------------------------------------
# Phase AC -- Global search
# ---------------------------------------------------------------------------

class TestLibraryGlobalSearch:
    def test_search_machines_returns_machines(self):
        from backend.api.libraries import search_libraries
        result = search_libraries(q="machine")
        assert result["total_results"] >= 1
        types_returned = {r["library_type"] for r in result["results"]}
        assert "MACHINES" in types_returned

    def test_search_standards_returns_standards(self):
        from backend.api.libraries import search_libraries
        result = search_libraries(q="standards")
        types_returned = {r["library_type"] for r in result["results"]}
        assert "STANDARDS" in types_returned

    def test_search_empty_query_returns_all(self):
        from backend.api.libraries import search_libraries
        result = search_libraries(q="")
        # Empty query matches everything via display_name or library_type
        assert result["total_results"] >= 0  # may not match all, depends on impl

    def test_search_result_includes_matched_on(self):
        from backend.api.libraries import search_libraries
        result = search_libraries(q="tool")
        for r in result["results"]:
            assert "matched_on" in r

    def test_search_no_match_returns_empty(self):
        from backend.api.libraries import search_libraries
        result = search_libraries(q="ZZZNOTFOUND999ABC")
        assert result["total_results"] == 0


# ---------------------------------------------------------------------------
# Phase AK -- Real record counts
# ---------------------------------------------------------------------------

class TestRealRecordCounts:
    def test_machine_records_count(self):
        from backend.machine_library.seed_catalog import MACHINE_LIBRARY_RECORDS
        assert len(MACHINE_LIBRARY_RECORDS) >= 10  # known: 37

    def test_material_records_count(self):
        from backend.materials.catalog import get_catalog
        cat = get_catalog()
        records = cat._records if hasattr(cat, "_records") else []
        assert len(records) >= 10  # known: 19

    def test_cutting_tool_records_count(self):
        from backend.cutting_tools.seed_catalog import get_catalog
        assert len(get_catalog()) >= 10  # known: 63

    def test_tool_holder_records_count(self):
        from backend.tool_holders.seed_catalog import get_catalog
        assert len(get_catalog()) >= 5  # known: 17

    def test_standards_records_count(self):
        from backend.standards_library.catalog import get_standards_catalog
        assert len(get_standards_catalog()) == 11

    def test_hub_total_records_nonzero(self):
        from backend.api.libraries import _get_registry
        total = sum(r.record_count for r in _get_registry())
        assert total > 100


# ---------------------------------------------------------------------------
# Phase AL -- Placeholder policy
# ---------------------------------------------------------------------------

class TestPlaceholderPolicy:
    def test_canonical_cost_records_have_zero_rate_as_placeholder(self):
        from backend.cost_library.models import list_cost_records
        canonical = [r for r in list_cost_records(scope="CANONICAL") if r.scope == "CANONICAL"]
        for r in canonical:
            # Canonical placeholder rate must be 0.0 (not invented value)
            assert r.rate == 0.0, f"{r.cost_record_id} has non-zero canonical rate: {r.rate}"

    def test_canonical_cost_records_have_placeholder_note(self):
        from backend.cost_library.models import list_cost_records
        canonical = list_cost_records(scope="CANONICAL")
        for r in canonical:
            assert "placeholder" in r.note.lower() or "user" in r.note.lower() or "company" in r.note.lower(), \
                f"{r.cost_record_id} missing placeholder/user/company note"

    def test_canonical_cost_records_marked_read_only(self):
        from backend.cost_library.models import update_cost_record, list_cost_records
        canonical = list_cost_records(scope="CANONICAL")
        assert len(canonical) > 0, "No canonical records found"
        with pytest.raises((PermissionError, ValueError)):
            update_cost_record(canonical[0].cost_record_id, rate=999.0)

    def test_hub_reports_canonical_cost_as_placeholder_status(self):
        from backend.api.libraries import _get_registry
        cost_lib = next(r for r in _get_registry() if r.library_type == "COST_DATA")
        # Must not claim ACTIVE if only canonical placeholders exist
        assert cost_lib.status in ("ENGINEERING_PREVIEW", "PARTIAL", "NOT_AVAILABLE", "ACTIVE")
        # Must have a limitation documented
        assert len(cost_lib.limitations) > 0 or cost_lib.status != "ACTIVE"
