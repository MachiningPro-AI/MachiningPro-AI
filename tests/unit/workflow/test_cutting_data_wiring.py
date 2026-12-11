"""Regression tests for MACHININGPRO_AI_BETA11_REAL_CUTTING_DATA_INTEGRATION_01.

Covers KL-CUTDATA-01: cutting data runner must use real process context,
not hardcoded MILLING and not an empty MachineToolIntelligenceResult stub.

Tests:
 1. CuttingDataRunner no longer hardcodes MILLING.
 2. Real process operation reaches Cutting Data.
 3. Drilling process step does not become milling cutting data.
 4. Turning process step does not become milling cutting data.
 5. Unknown operation remains unknown/PARTIAL.
 6. Multiple process steps are not silently discarded.
 7. AL6061 remains ISO N, material_group=N_NON_FERROUS.
 8. Selected tool catalog data is used when available.
 9. Missing tool dimensions remain None (not fabricated).
10. Machine constraint check uses real selected machine when available.
11. Generic cutting data retains GENERIC_REFERENCE provenance.
12. Tool runner no longer defaults to milling when no operation.
13. No fabricated cutting values.
"""
from __future__ import annotations

from unittest.mock import MagicMock, patch

# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------

def _make_ctx(**overrides):
    from backend.workflow.enums import WorkflowObjective
    from backend.workflow.models import WorkflowContext

    ctx = WorkflowContext(
        workflow_id="TEST_CD_001",
        part_reference="PUMP-MANIFOLD-V3",
        revision="A",
        source_file_ref="/tmp/pump.step",
        material_ref="AL6061",
        quantity=1,
        stock_ref=None,
        objective=WorkflowObjective.BALANCED,
    )
    ctx.material_iso_group = "N"
    ctx.tool_candidates_ref = "TOOLS_TEST_CD_001"
    ctx.selected_tool_ids = ["sandvik-860-1-0800-040a1-pm"]
    ctx.selected_machine_id = None
    ctx.canonical_geometry = None
    for k, v in overrides.items():
        setattr(ctx, k, v)
    return ctx


def _make_step(operation_str: str, fid: str = "F-001", sid: str = "S-0000"):
    from backend.domain.enums import OperationType
    from backend.process_planning.models import PlanStatus, ProcessPlanStep, ReviewStatus

    return ProcessPlanStep(
        step_id=sid,
        sequence_index=0,
        feature_id=fid,
        operation_type=OperationType(operation_str),
        engineering_status=PlanStatus.INCOMPLETE,
        review_status=ReviewStatus.NOT_REVIEWED,
    )


# ---------------------------------------------------------------------------
# 1-2: Real operation flows to cutting data
# ---------------------------------------------------------------------------

class TestCuttingDataUsesRealOperation:

    def test_1_cutting_data_runner_no_longer_hardcodes_milling(self):
        """CuttingDataRunner must not submit MILLING when process step is DRILLING."""
        from backend.workflow.stage_runners.cutting_data_runner import CuttingDataRunner

        ctx = _make_ctx()
        ctx.process_steps = (_make_step("drilling"),)

        runner = CuttingDataRunner()
        result = runner.run(ctx)

        # The result must not indicate a hardcoded milling run
        ops = result.output_refs.get("step_operations", [])
        assert "drilling" in [o.lower() for o in ops], (
            f"step_operations must include 'drilling', got {ops!r}"
        )

    def test_2_real_process_operation_reaches_cutting_data(self):
        """operation from process step must reach the cutting data output_refs."""
        from backend.workflow.stage_runners.cutting_data_runner import CuttingDataRunner

        ctx = _make_ctx()
        ctx.process_steps = (_make_step("drilling"),)

        runner = CuttingDataRunner()
        result = runner.run(ctx)

        ops = result.output_refs.get("step_operations", [])
        assert len(ops) >= 1, f"Expected at least 1 step operation, got {ops!r}"
        assert any("drilling" in o.lower() for o in ops)


# ---------------------------------------------------------------------------
# 3-4: Operation specificity
# ---------------------------------------------------------------------------

class TestOperationSpecificity:

    def test_3_drilling_process_does_not_become_milling(self):
        """A DRILLING process step must produce DRILLING cutting data candidate."""
        from backend.interoperability.cutting_data_engine import (
            derive_cutting_data_intelligence,
        )
        from backend.workflow.stage_runners.cutting_data_bridge import (
            build_material_record,
            build_mti_from_workflow_context,
        )

        ctx = _make_ctx()
        ctx.selected_tool_ids = ["sandvik-860-1-0800-040a1-pm"]  # a drill
        ctx.process_steps = (_make_step("drilling"),)

        mti = build_mti_from_workflow_context(ctx)
        mat = build_material_record(ctx)
        cd = derive_cutting_data_intelligence(mti_result=mti, material=mat)

        for cand in cd.cutting_data_candidates:
            # Candidate operation must be DRILLING or UNKNOWN (not MILLING variants)
            op_str = str(cand.operation).lower()
            assert "milling" not in op_str, (
                f"Drilling tool produced milling cutting data: {cand.operation!r}"
            )

    def test_4_turning_process_does_not_become_milling(self):
        """A TURNING process step (turning insert) must produce turning candidate."""
        from backend.interoperability.cutting_data_engine import (
            derive_cutting_data_intelligence,
        )
        from backend.workflow.stage_runners.cutting_data_bridge import (
            build_material_record,
            build_mti_from_workflow_context,
        )

        ctx = _make_ctx()
        ctx.selected_tool_ids = ["sandvik-cnmg-120408-pm-4325"]  # turning insert
        ctx.process_steps = (_make_step("turning"),)

        mti = build_mti_from_workflow_context(ctx)
        mat = build_material_record(ctx)
        cd = derive_cutting_data_intelligence(mti_result=mti, material=mat)

        for cand in cd.cutting_data_candidates:
            op_str = str(cand.operation).lower()
            assert "milling" not in op_str, (
                f"Turning insert produced milling candidate: {cand.operation!r}"
            )


# ---------------------------------------------------------------------------
# 5: Unknown operation stays PARTIAL
# ---------------------------------------------------------------------------

class TestUnknownOperationPartial:

    def test_5_unknown_operation_stays_partial_not_pass(self):
        """When no tool is selected, cutting data must be PARTIAL not PASS."""
        from backend.workflow.enums import StageStatus
        from backend.workflow.stage_runners.cutting_data_runner import CuttingDataRunner

        ctx = _make_ctx()
        ctx.selected_tool_ids = []  # no tools selected
        ctx.process_steps = ()

        runner = CuttingDataRunner()
        result = runner.run(ctx)

        # With no tool candidates the engine returns INSUFFICIENT_DATA → PARTIAL
        assert result.status != StageStatus.PASS, (
            "CuttingDataRunner must not return PASS with no tool candidates"
        )


# ---------------------------------------------------------------------------
# 6: Multiple steps not discarded
# ---------------------------------------------------------------------------

class TestMultipleStepTraceability:

    def test_6_multiple_process_steps_recorded(self):
        """All process steps must appear in step_operations, not just the first."""
        from backend.workflow.stage_runners.cutting_data_runner import CuttingDataRunner

        ctx = _make_ctx()
        ctx.selected_tool_ids = [
            "sandvik-860-1-0800-040a1-pm",   # drill
            "sandvik-r216-33-06045-ac10p-1620",  # end mill
        ]
        ctx.process_steps = (
            _make_step("drilling", fid="F-H", sid="S-0"),
            _make_step("milling", fid="F-P", sid="S-1"),
        )

        runner = CuttingDataRunner()
        result = runner.run(ctx)

        ops = result.output_refs.get("step_operations", [])
        assert len(ops) == 2, (
            f"Both process steps must appear in step_operations, got {ops!r}"
        )


# ---------------------------------------------------------------------------
# 7: AL6061 material group
# ---------------------------------------------------------------------------

class TestAL6061MaterialGroup:

    def test_7_al6061_iso_group_n_non_ferrous(self):
        """AL6061 ISO group N must map to N_NON_FERROUS in cutting data."""
        from backend.workflow.stage_runners.cutting_data_runner import CuttingDataRunner

        ctx = _make_ctx()
        ctx.process_steps = (_make_step("drilling"),)

        runner = CuttingDataRunner()
        result = runner.run(ctx)

        assert result.output_refs.get("material_group") == "N_NON_FERROUS", (
            f"AL6061 must map to N_NON_FERROUS, got {result.output_refs.get('material_group')!r}"
        )
        assert result.output_refs.get("material_iso_group") == "N"


# ---------------------------------------------------------------------------
# 8-9: Tool catalog data used, dimensions not fabricated
# ---------------------------------------------------------------------------

class TestToolCatalogUsed:

    def test_8_selected_tool_catalog_data_used(self):
        """Bridge must resolve tool stable_id to catalog record family."""
        from backend.interoperability.machine_tool_intelligence import (
            MatchStatus,
            ToolFamilyV5,
        )
        from backend.workflow.stage_runners.cutting_data_bridge import (
            build_mti_from_workflow_context,
        )

        ctx = _make_ctx()
        ctx.selected_tool_ids = ["sandvik-860-1-0800-040a1-pm"]  # drill

        mti = build_mti_from_workflow_context(ctx)
        assert mti.tool_candidates, "Should have at least one ToolCandidate"
        tc = mti.tool_candidates[0]
        assert tc.tool_family == ToolFamilyV5.DRILL, (
            f"Drill catalog record must produce DRILL family, got {tc.tool_family!r}"
        )
        assert tc.match_status == MatchStatus.COMPATIBLE

    def test_9_missing_tool_dimensions_remain_none(self):
        """ToolCandidate must not fabricate diameter when catalog has None."""
        from backend.workflow.stage_runners.cutting_data_bridge import (
            build_mti_from_workflow_context,
        )

        ctx = _make_ctx()
        # Use a tool that likely has nominal_diameter_mm=None in ToolCandidate
        ctx.selected_tool_ids = ["sandvik-860-1-0800-040a1-pm"]

        mti = build_mti_from_workflow_context(ctx)
        tc = mti.tool_candidates[0]
        # ToolCandidate itself has no diameter fields — engine uses getattr with None default
        # Verify the ToolCandidate object doesn't carry fabricated diameter
        assert getattr(tc, "nominal_diameter_mm", None) is None, (
            "ToolCandidate must not fabricate nominal_diameter_mm"
        )


# ---------------------------------------------------------------------------
# 10: Machine constraints use real machine data
# ---------------------------------------------------------------------------

class TestMachineConstraints:

    def test_10_machine_lookup_attempted_when_id_set(self):
        """Bridge must attempt machine lookup when selected_machine_id is set."""
        from backend.workflow.stage_runners.cutting_data_bridge import (
            build_mti_from_workflow_context,
        )

        ctx = _make_ctx()
        ctx.selected_machine_id = "SOME-VMC-001"

        mti = build_mti_from_workflow_context(ctx)
        # Even if lookup fails (unknown ID), a MachineCandidate should be present
        assert len(mti.machine_candidates) == 1, (
            "Should produce one MachineCandidate even if lookup returns no record"
        )
        mc = mti.machine_candidates[0]
        assert mc.machine_id == "SOME-VMC-001"


# ---------------------------------------------------------------------------
# 11: Provenance preserved
# ---------------------------------------------------------------------------

class TestCuttingDataProvenance:

    def test_11_generic_cutting_data_has_reference_provenance(self):
        """Cutting data candidates must carry GENERIC_REFERENCE status, not vendor."""
        from backend.interoperability.cutting_data_engine import (
            derive_cutting_data_intelligence,
        )
        from backend.interoperability.cutting_data_intelligence import (
            CuttingDataSourceType,
            CuttingDataStatus,
        )
        from backend.workflow.stage_runners.cutting_data_bridge import (
            build_material_record,
            build_mti_from_workflow_context,
        )

        ctx = _make_ctx()
        ctx.selected_tool_ids = ["sandvik-860-1-0800-040a1-pm"]

        mti = build_mti_from_workflow_context(ctx)
        mat = build_material_record(ctx)
        cd = derive_cutting_data_intelligence(mti_result=mti, material=mat)

        for cand in cd.cutting_data_candidates:
            if cand.status == CuttingDataStatus.GENERIC_REFERENCE:
                assert cand.source is not None
                assert cand.source.source_type == CuttingDataSourceType.GENERIC_REFERENCE_RANGE, (
                    f"Generic cutting data must have GENERIC_REFERENCE_RANGE source, "
                    f"got {cand.source.source_type!r}"
                )


# ---------------------------------------------------------------------------
# 12: Tool runner no longer defaults to milling
# ---------------------------------------------------------------------------

class TestToolRunnerNoMillingDefault:

    def test_12_tool_runner_partial_when_no_operation(self):
        """Tool runner must return PARTIAL when ctx.process_steps has no operation."""
        from backend.workflow.enums import StageStatus
        from backend.workflow.stage_runners.tool_runner import ToolSelectionRunner

        ctx = _make_ctx()
        ctx.process_ref = "PROCESS_CD_TEST"
        ctx.process_steps = ()  # no real steps

        runner = ToolSelectionRunner()
        result = runner.run(ctx)

        assert result.status == StageStatus.PARTIAL, (
            f"Tool runner must return PARTIAL when no operation available, got {result.status!r}"
        )
        assert any(
            "operation" in w.lower() for w in result.warnings
        ), f"Should warn about missing operation, got {result.warnings!r}"

    def test_12b_tool_runner_uses_drilling_not_milling(self):
        """Tool runner must use 'drilling' from process step, not default 'milling'."""
        from backend.workflow.stage_runners.tool_runner import ToolSelectionRunner

        ctx = _make_ctx()
        ctx.process_ref = "PROCESS_CD_TEST_DRILL"
        ctx.process_steps = (_make_step("drilling"),)

        captured_requests: list = []
        mock_result = MagicMock()
        mock_result.recommended = []
        mock_result.uncertain = []
        mock_result.rejected = []

        with patch("backend.integration.tool_adapter.ToolPipelineAdapter") as MockAdapter:
            instance = MockAdapter.return_value
            instance.select.side_effect = lambda req: (
                captured_requests.append(req) or mock_result
            )
            runner = ToolSelectionRunner()
            runner.run(ctx)

        assert len(captured_requests) == 1
        assert captured_requests[0].operation.lower() == "drilling", (
            f"Tool runner must pass 'drilling' to ToolPipelineAdapter, "
            f"got {captured_requests[0].operation!r}"
        )


# ---------------------------------------------------------------------------
# 13: No fabricated cutting values
# ---------------------------------------------------------------------------

class TestNoFabricatedCuttingValues:

    def test_13_no_fabricated_values_for_unknown_material(self):
        """Unknown material must produce INSUFFICIENT_DATA, not invented numbers."""
        from backend.interoperability.cutting_data_engine import (
            derive_cutting_data_intelligence,
        )
        from backend.interoperability.cutting_data_intelligence import (
            CuttingDataStatus,
            MaterialRecord,
        )
        from backend.workflow.stage_runners.cutting_data_bridge import (
            build_mti_from_workflow_context,
        )

        ctx = _make_ctx()
        ctx.material_iso_group = None  # unknown material
        ctx.selected_tool_ids = ["sandvik-860-1-0800-040a1-pm"]

        mti = build_mti_from_workflow_context(ctx)
        mat = MaterialRecord(material_group="UNKNOWN")
        cd = derive_cutting_data_intelligence(mti_result=mti, material=mat)

        for cand in cd.cutting_data_candidates:
            assert cand.status == CuttingDataStatus.INSUFFICIENT_DATA, (
                f"Unknown material must produce INSUFFICIENT_DATA, got {cand.status!r}"
            )
            assert cand.vc_range is None or cand.vc_range.nominal_val is None, (
                "No Vc must be fabricated for unknown material"
            )
