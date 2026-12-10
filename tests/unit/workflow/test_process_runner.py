"""Regression tests for ProcessPlanningRunner — KL-PROCESSBUG-01.

Verifies that ProcessPlanBuilder is called with its canonical contract
(plan_id, part_id, provenance) and that plan.engineering_status is used
instead of the removed plan.status attribute.
"""
from __future__ import annotations

import pytest

from backend.workflow.enums import StageStatus, WorkflowObjective
from backend.workflow.models import WorkflowContext
from backend.workflow.stage_runners.process_runner import ProcessPlanningRunner


def _ctx(**overrides) -> WorkflowContext:
    base = dict(
        workflow_id="WF_TEST_PROCESS",
        part_reference="PUMP_MANIFOLD_TEST",
        revision="R1",
        source_file_ref=None,
        material_ref=None,
        quantity=1,
        stock_ref=None,
        objective=WorkflowObjective.BALANCED,
    )
    base.update(overrides)
    ctx = WorkflowContext(**base)
    return ctx


class TestProcessPlanningRunnerBlocked:
    """A) features_ref missing → BLOCKED."""

    def test_blocked_when_no_features_ref(self):
        ctx = _ctx()
        assert ctx.features_ref is None
        runner = ProcessPlanningRunner()
        result = runner.run(ctx)
        assert result.status is StageStatus.BLOCKED

    def test_blocked_sets_no_process_ref(self):
        ctx = _ctx()
        runner = ProcessPlanningRunner()
        runner.run(ctx)
        assert ctx.process_ref is None


class TestProcessPlanningRunnerWithFeatures:
    """B) features_ref present → no TypeError from ProcessPlanBuilder constructor."""

    def test_no_constructor_type_error(self):
        ctx = _ctx()
        ctx.features_ref = "FEATURES_WF_TEST_PROCESS"
        runner = ProcessPlanningRunner()
        # Must not raise TypeError for missing positional arguments
        result = runner.run(ctx)
        assert result.status is not None

    def test_returns_stage_result(self):
        ctx = _ctx()
        ctx.features_ref = "FEATURES_WF_TEST_PROCESS"
        runner = ProcessPlanningRunner()
        result = runner.run(ctx)
        from backend.workflow.models import StageResult
        assert isinstance(result, StageResult)


class TestProcessPlanningRunnerEmptyPlan:
    """C) Empty canonical plan → PARTIAL, INCOMPLETE, process_ref set, review_required."""

    def test_empty_plan_status_partial(self):
        ctx = _ctx()
        ctx.features_ref = "FEATURES_WF_TEST_PROCESS"
        runner = ProcessPlanningRunner()
        result = runner.run(ctx)
        # Empty plan → PlanStatus.INCOMPLETE → StageStatus.PARTIAL
        assert result.status is StageStatus.PARTIAL

    def test_empty_plan_status_incomplete_in_output_refs(self):
        ctx = _ctx()
        ctx.features_ref = "FEATURES_WF_TEST_PROCESS"
        runner = ProcessPlanningRunner()
        result = runner.run(ctx)
        assert "INCOMPLETE" in result.output_refs.get("plan_status", "")

    def test_process_ref_set_on_incomplete(self):
        ctx = _ctx()
        ctx.features_ref = "FEATURES_WF_TEST_PROCESS"
        runner = ProcessPlanningRunner()
        runner.run(ctx)
        assert ctx.process_ref is not None
        assert "PROCESS_" in ctx.process_ref

    def test_review_required_on_incomplete(self):
        ctx = _ctx()
        ctx.features_ref = "FEATURES_WF_TEST_PROCESS"
        runner = ProcessPlanningRunner()
        result = runner.run(ctx)
        assert result.review_required is True

    def test_warning_message_present(self):
        ctx = _ctx()
        ctx.features_ref = "FEATURES_WF_TEST_PROCESS"
        runner = ProcessPlanningRunner()
        result = runner.run(ctx)
        assert any("incomplete" in w.lower() for w in result.warnings)

    def test_plan_id_in_output_refs(self):
        ctx = _ctx()
        ctx.features_ref = "FEATURES_WF_TEST_PROCESS"
        runner = ProcessPlanningRunner()
        result = runner.run(ctx)
        assert result.output_refs.get("plan_id", "").startswith("PP_")

    def test_provenance_contains_plan_status(self):
        ctx = _ctx()
        ctx.features_ref = "FEATURES_WF_TEST_PROCESS"
        runner = ProcessPlanningRunner()
        result = runner.run(ctx)
        assert "plan_status" in result.provenance


class TestProcessPlanningRunnerNoLegacyStatus:
    """D) No access to plan.status (legacy attribute) anywhere in runner."""

    def test_plan_engineering_status_used_not_status(self):
        """Verify runner reads engineering_status not .status from plan object."""
        import inspect

        import backend.workflow.stage_runners.process_runner as mod
        source = inspect.getsource(mod)
        # Must not access .status directly (plan.status would fail — field removed)
        # Allow result.status and StageStatus references
        lines = source.splitlines()
        for line in lines:
            stripped = line.strip()
            # Skip comments and string literals
            if stripped.startswith("#"):
                continue
            # plan.status or plan\.status access is the bug
            if "plan.status" in line:
                pytest.fail(
                    f"Legacy plan.status access found: {line!r}\n"
                    "Must use plan.engineering_status instead."
                )
