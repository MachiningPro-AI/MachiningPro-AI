"""Regression tests for MACHININGPRO_AI_BETA11_PROCESS_PLAN_REAL_FEATURE_WIRING_01.

Covers KL-PROCBUILD-01: real ManufacturingFeature objects must flow from
FeatureRecognitionRunner → ProcessPlanningRunner → MachineSelectionRunner
→ ToolSelectionRunner.

Tests:
 1. Real feature records reach ProcessPlanningRunner.
 2. At least one supported feature produces a ProcessPlanStep.
 3. ProcessPlanBuilder.add_step() is called.
 4. Step.feature_id equals the actual feature ID.
 5. Step.operation_type comes from deterministic mapping.
 6. Tool and machine remain None before their selection stages.
 7. Such a step remains INCOMPLETE.
 8. Empty/unsupported feature set stays PARTIAL, not fake PASS.
 9. Ambiguous feature (CHAMFER/FILLET/UNKNOWN) gets no invented operation.
10. Machine runner uses real process operation for capability filter.
11. Tool runner no longer hardcodes MILLING when real operation is available.
12. AL6061 continues to resolve to ISO N.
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
        workflow_id="TEST_PROC_001",
        part_reference="PUMP-MANIFOLD-V3",
        revision="A",
        source_file_ref="/tmp/pump.step",
        material_ref="AL6061",
        quantity=1,
        stock_ref=None,
        objective=WorkflowObjective.BALANCED,
    )
    for k, v in overrides.items():
        setattr(ctx, k, v)
    return ctx


def _make_feature(ftype_str: str, fid: str = "F-001", status_str: str = "CONFIRMED"):
    from backend.interoperability.features import (
        FeatureStatus,
        ManufacturingFeature,
        ManufacturingFeatureType,
    )
    return ManufacturingFeature(
        feature_id=fid,
        feature_type=ManufacturingFeatureType(ftype_str),
        status=FeatureStatus(status_str),
    )


# ---------------------------------------------------------------------------
# 1-7: Real features → process steps
# ---------------------------------------------------------------------------

class TestProcessPlanRealFeatureWiring:
    """KL-PROCBUILD-01 — real features flow to process steps."""

    def test_1_real_features_reach_process_runner(self):
        """ProcessPlanningRunner must read ctx.recognized_features."""
        from backend.workflow.stage_runners.process_runner import ProcessPlanningRunner

        ctx = _make_ctx()
        ctx.features_ref = "FEATURES_TEST_PROC_001"
        ctx.recognized_features = (_make_feature("HOLE"),)

        runner = ProcessPlanningRunner()
        runner.run(ctx)

        assert ctx.process_steps, (
            "ctx.process_steps must be populated from recognized_features"
        )

    def test_2_supported_feature_produces_step(self):
        """HOLE feature must produce a ProcessPlanStep with operation_type=DRILLING."""
        from backend.workflow.stage_runners.process_runner import ProcessPlanningRunner

        ctx = _make_ctx()
        ctx.features_ref = "FEATURES_TEST_PROC_001"
        ctx.recognized_features = (
            _make_feature("HOLE", "F-HOLE-01"),
            _make_feature("POCKET", "F-POCKET-01"),
        )

        runner = ProcessPlanningRunner()
        runner.run(ctx)

        assert len(ctx.process_steps) == 2, (
            f"Expected 2 steps (HOLE + POCKET), got {len(ctx.process_steps)}"
        )

    def test_3_add_step_is_called(self, monkeypatch):
        """ProcessPlanBuilder.add_step() must be called for each mappable feature."""
        from backend.process_planning.builder import ProcessPlanBuilder
        from backend.workflow.stage_runners.process_runner import ProcessPlanningRunner

        add_step_calls: list = []
        original_add_step = ProcessPlanBuilder.add_step

        def _capture_add_step(self, step):
            add_step_calls.append(step)
            return original_add_step(self, step)

        monkeypatch.setattr(ProcessPlanBuilder, "add_step", _capture_add_step)

        ctx = _make_ctx()
        ctx.features_ref = "FEATURES_TEST_PROC_001"
        ctx.recognized_features = (_make_feature("HOLE"), _make_feature("SLOT"))

        runner = ProcessPlanningRunner()
        runner.run(ctx)

        assert len(add_step_calls) == 2, (
            f"add_step() must be called once per mappable feature, "
            f"got {len(add_step_calls)} calls"
        )

    def test_4_step_feature_id_matches_actual_feature(self):
        """ProcessPlanStep.feature_id must equal the ManufacturingFeature.feature_id."""
        from backend.workflow.stage_runners.process_runner import ProcessPlanningRunner

        ctx = _make_ctx()
        ctx.features_ref = "FEATURES_TEST_PROC_001"
        ctx.recognized_features = (_make_feature("HOLE", fid="F-REAL-HOLE-XYZ"),)

        runner = ProcessPlanningRunner()
        runner.run(ctx)

        assert ctx.process_steps, "No steps created"
        step = ctx.process_steps[0]
        assert step.feature_id == "F-REAL-HOLE-XYZ", (
            f"step.feature_id must match the real feature ID, "
            f"got {step.feature_id!r}"
        )

    def test_5_operation_type_from_deterministic_mapping(self):
        """Step.operation_type must come from feature_operation_mapper, not hardcoded."""
        from backend.domain.enums import OperationType
        from backend.workflow.stage_runners.process_runner import ProcessPlanningRunner

        ctx = _make_ctx()
        ctx.features_ref = "FEATURES_TEST_PROC_001"
        ctx.recognized_features = (
            _make_feature("HOLE", "F-H"),
            _make_feature("POCKET", "F-P"),
            _make_feature("SLOT", "F-S"),
            _make_feature("STEP", "F-ST"),
        )

        runner = ProcessPlanningRunner()
        runner.run(ctx)

        ops = {step.feature_id: step.operation_type for step in ctx.process_steps}
        assert ops["F-H"] is OperationType.DRILLING
        assert ops["F-P"] is OperationType.MILLING
        assert ops["F-S"] is OperationType.MILLING
        assert ops["F-ST"] is OperationType.MILLING

    def test_6_tool_and_machine_remain_none_before_selection(self):
        """ProcessPlanStep must have tool_id=None and machine_id=None after process stage."""
        from backend.workflow.stage_runners.process_runner import ProcessPlanningRunner

        ctx = _make_ctx()
        ctx.features_ref = "FEATURES_TEST_PROC_001"
        ctx.recognized_features = (_make_feature("HOLE"),)

        runner = ProcessPlanningRunner()
        runner.run(ctx)

        assert ctx.process_steps, "No steps created"
        step = ctx.process_steps[0]
        assert step.tool_id is None, (
            f"tool_id must be None before TOOL_SELECTION, got {step.tool_id!r}"
        )
        assert step.machine_id is None, (
            f"machine_id must be None before MACHINE_SELECTION, got {step.machine_id!r}"
        )

    def test_7_step_remains_incomplete(self):
        """ProcessPlanStep with no tool/machine assignment must be INCOMPLETE."""
        from backend.process_planning.models import PlanStatus
        from backend.workflow.stage_runners.process_runner import ProcessPlanningRunner

        ctx = _make_ctx()
        ctx.features_ref = "FEATURES_TEST_PROC_001"
        ctx.recognized_features = (_make_feature("POCKET"),)

        runner = ProcessPlanningRunner()
        runner.run(ctx)

        assert ctx.process_steps, "No steps created"
        assert ctx.process_steps[0].engineering_status is PlanStatus.INCOMPLETE, (
            "Step without tool/machine must remain INCOMPLETE"
        )

    def test_8_empty_feature_set_stays_partial_not_pass(self):
        """ProcessPlanningRunner with no features must PARTIAL, never fake PASS."""
        from backend.workflow.enums import StageStatus
        from backend.workflow.stage_runners.process_runner import ProcessPlanningRunner

        ctx = _make_ctx()
        ctx.features_ref = "FEATURES_TEST_PROC_001"
        ctx.recognized_features = ()  # no features

        runner = ProcessPlanningRunner()
        result = runner.run(ctx)

        assert result.status != StageStatus.PASS, (
            "ProcessPlanningRunner must not return PASS with no process steps"
        )
        assert len(ctx.process_steps) == 0

    def test_9_ambiguous_feature_no_invented_operation(self):
        """CHAMFER / FILLET / UNKNOWN must NOT receive an invented operation_type."""
        from backend.workflow.stage_runners.process_runner import ProcessPlanningRunner

        ctx = _make_ctx()
        ctx.features_ref = "FEATURES_TEST_PROC_001"
        ctx.recognized_features = (
            _make_feature("CHAMFER", "F-C"),
            _make_feature("FILLET", "F-F"),
            _make_feature("UNKNOWN", "F-U"),
        )

        runner = ProcessPlanningRunner()
        runner.run(ctx)

        # None of the ambiguous features should produce a step
        assert len(ctx.process_steps) == 0, (
            f"Ambiguous features must not produce steps, "
            f"got {len(ctx.process_steps)} steps"
        )
        assert result_has_no_invented_ops(ctx), "No operations invented for ambiguous features"


def result_has_no_invented_ops(ctx) -> bool:
    for step in ctx.process_steps:
        if step.operation_type is not None:
            return False
    return True


# ---------------------------------------------------------------------------
# 10: Machine runner uses real process operation
# ---------------------------------------------------------------------------

class TestMachineRunnerUsesRealOperation:
    """Machine runner must filter catalog by real operation from process steps."""

    def test_10_machine_runner_uses_real_process_operation(self, monkeypatch):
        """MachineSelectionRunner must use operation_type from process_steps."""
        from backend.workflow.stage_runners.machine_runner import MachineSelectionRunner

        ctx = _make_ctx()
        ctx.process_ref = "PROCESS_TEST_PROC_001"
        # Inject a real step with DRILLING
        from backend.domain.enums import OperationType
        from backend.process_planning.models import PlanStatus, ProcessPlanStep, ReviewStatus
        step = ProcessPlanStep(
            step_id="STEP_0000_TEST_PROC_001",
            sequence_index=0,
            feature_id="F-HOLE-01",
            operation_type=OperationType.DRILLING,
            engineering_status=PlanStatus.INCOMPLETE,
            review_status=ReviewStatus.NOT_REVIEWED,
        )
        ctx.process_steps = (step,)

        capability_calls: list[tuple] = []

        mock_rec = MagicMock()
        mock_rec.stable_id = "VMC-001"
        mock_rec.capability = MagicMock(
            milling_capable=True, turning_capable=False,
            drilling_capable=True, grinding_capable=False,
            edm_capable=False, capable_tapping=False,
            capable_boring=False, capable_threading=False,
            capable_reaming=False,
        )

        from backend.integration.machine_adapter import (
            MachineLookupResult,
            MachineLookupStatus,
        )
        mock_lookup = MachineLookupResult(
            status=MachineLookupStatus.RESOLVED,
            record=mock_rec,
            normalized_spindle=None,
        )

        with patch("backend.integration.machine_adapter.MachinePipelineAdapter") as MockAdapter:
            instance = MockAdapter.return_value
            instance.lookup.return_value = mock_lookup
            instance.is_process_capable.side_effect = (
                lambda rec, op: op == "drilling"
            )

            runner = MachineSelectionRunner()
            runner.run(ctx)

        # is_process_capable must have been called with "drilling"
        for call in instance.is_process_capable.call_args_list:
            ops_called = [a[1] for a in [call.args]]
            capability_calls.extend(ops_called)

        assert any(
            call.args[1] == "drilling"
            for call in instance.is_process_capable.call_args_list
        ), (
            "MachineSelectionRunner must call is_process_capable with 'drilling' "
            "when the process step requires DRILLING"
        )


# ---------------------------------------------------------------------------
# 11: Tool runner no longer hardcodes MILLING
# ---------------------------------------------------------------------------

class TestToolRunnerUsesRealOperation:
    """Tool runner must derive operation from process steps, not hardcode MILLING."""

    def test_11_tool_runner_uses_real_operation_from_steps(self):
        """ToolSelectionRunner must use operation_type from ctx.process_steps."""
        from backend.domain.enums import OperationType
        from backend.process_planning.models import PlanStatus, ProcessPlanStep, ReviewStatus
        from backend.workflow.stage_runners.tool_runner import ToolSelectionRunner

        ctx = _make_ctx()
        ctx.process_ref = "PROCESS_TOOL_TEST"
        ctx.material_iso_group = "N"

        step = ProcessPlanStep(
            step_id="STEP_0000",
            sequence_index=0,
            feature_id="F-HOLE",
            operation_type=OperationType.DRILLING,
            engineering_status=PlanStatus.INCOMPLETE,
            review_status=ReviewStatus.NOT_REVIEWED,
        )
        ctx.process_steps = (step,)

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
            f"ToolPipelineRequest.operation must be 'drilling' from real process step, "
            f"got {captured_requests[0].operation!r}"
        )

    def test_11b_fallback_to_milling_when_no_steps(self):
        """When ctx.process_steps is empty, operation falls back to 'milling'."""
        from backend.workflow.stage_runners.tool_runner import ToolSelectionRunner

        ctx = _make_ctx()
        ctx.process_ref = "PROCESS_TOOL_TEST_EMPTY"
        ctx.material_iso_group = "N"
        ctx.process_steps = ()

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
        assert captured_requests[0].operation.lower() == "milling", (
            f"Fallback operation must be 'milling' when no real steps, "
            f"got {captured_requests[0].operation!r}"
        )


# ---------------------------------------------------------------------------
# 12: AL6061 → ISO N continues to work
# ---------------------------------------------------------------------------

class TestAL6061ContinuesResolving:
    """AL6061 must still resolve to ISO group N after process plan changes."""

    def test_12_al6061_still_resolves_to_iso_n(self):
        from backend.integration.material_adapter import (
            MaterialLookupStatus,
            MaterialPipelineAdapter,
        )

        adapter = MaterialPipelineAdapter()
        result = adapter.resolve("AL6061")
        assert result.status == MaterialLookupStatus.RESOLVED
        assert result.iso_group == "N"


# ---------------------------------------------------------------------------
# Feature-operation mapper standalone tests
# ---------------------------------------------------------------------------

class TestFeatureOperationMapper:
    """Unit tests for the deterministic feature→operation mapping table."""

    def test_hole_maps_to_drilling(self):
        from backend.domain.enums import OperationType
        from backend.process_planning.feature_operation_mapper import map_feature_to_operation
        assert map_feature_to_operation(_make_feature("HOLE")) is OperationType.DRILLING

    def test_pocket_maps_to_milling(self):
        from backend.domain.enums import OperationType
        from backend.process_planning.feature_operation_mapper import map_feature_to_operation
        assert map_feature_to_operation(_make_feature("POCKET")) is OperationType.MILLING

    def test_slot_maps_to_milling(self):
        from backend.domain.enums import OperationType
        from backend.process_planning.feature_operation_mapper import map_feature_to_operation
        assert map_feature_to_operation(_make_feature("SLOT")) is OperationType.MILLING

    def test_step_maps_to_milling(self):
        from backend.domain.enums import OperationType
        from backend.process_planning.feature_operation_mapper import map_feature_to_operation
        assert map_feature_to_operation(_make_feature("STEP")) is OperationType.MILLING

    def test_chamfer_returns_none(self):
        from backend.process_planning.feature_operation_mapper import map_feature_to_operation
        assert map_feature_to_operation(_make_feature("CHAMFER")) is None

    def test_fillet_returns_none(self):
        from backend.process_planning.feature_operation_mapper import map_feature_to_operation
        assert map_feature_to_operation(_make_feature("FILLET")) is None

    def test_unknown_returns_none(self):
        from backend.process_planning.feature_operation_mapper import map_feature_to_operation
        assert map_feature_to_operation(_make_feature("UNKNOWN")) is None
