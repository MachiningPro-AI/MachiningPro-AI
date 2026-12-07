"""Tests for Input Completeness Engine — Phase F."""
import pytest
from backend.autonomous.models import AutonomousWorkflowRequest, InputStatus
from backend.autonomous.input_completeness import (
    check_input_completeness,
    generate_engineering_questions,
)


def _req(**kw) -> AutonomousWorkflowRequest:
    return AutonomousWorkflowRequest(file_ref="test.step", **kw)


class TestInputCompleteness:
    def test_all_missing_no_proceed(self):
        req = AutonomousWorkflowRequest(file_ref="")
        result = check_input_completeness(req)
        assert result.can_proceed is False
        assert "file_ref" in result.missing_critical

    def test_file_ref_only_can_proceed(self):
        result = check_input_completeness(_req())
        assert result.can_proceed is True
        assert result.cad_file == InputStatus.PROVIDED

    def test_material_provided(self):
        result = check_input_completeness(_req(material_id="42crmo4"))
        assert result.material == InputStatus.PROVIDED
        assert "material_id" not in result.missing_optional

    def test_material_not_provided(self):
        result = check_input_completeness(_req())
        assert result.material == InputStatus.NOT_PROVIDED
        assert "material_id" in result.missing_optional

    def test_stock_inferred_from_geometry(self):
        result = check_input_completeness(_req())
        assert result.stock == InputStatus.INFERRED_FROM_GEOMETRY

    def test_stock_provided_when_bbox(self):
        result = check_input_completeness(_req(stock_bbox={"x": 100, "y": 50, "z": 20}))
        assert result.stock == InputStatus.PROVIDED

    def test_fixture_not_provided(self):
        result = check_input_completeness(_req())
        assert result.fixture == InputStatus.NOT_PROVIDED

    def test_fixture_provided(self):
        result = check_input_completeness(_req(fixture_ref="fixture_01"))
        assert result.fixture == InputStatus.PROVIDED

    def test_commercial_rates_not_provided(self):
        result = check_input_completeness(_req())
        assert result.commercial_rates == InputStatus.NOT_PROVIDED
        assert "commercial_rates" in result.missing_optional

    def test_commercial_rates_provided(self):
        result = check_input_completeness(_req(commercial_rates={"machine_rate": 50.0}))
        assert result.commercial_rates == InputStatus.PROVIDED

    def test_machine_constraint_via_id(self):
        result = check_input_completeness(_req(machine_id="ml-haas-vf-2ss"))
        assert result.machine_constraints == InputStatus.PROVIDED

    def test_quantity_provided(self):
        result = check_input_completeness(_req(quantity=100))
        assert result.quantity == InputStatus.PROVIDED

    def test_material_never_inferred_from_filename(self):
        # Even if filename suggests material, never infer
        result = check_input_completeness(
            AutonomousWorkflowRequest(file_ref="steel_bracket.step")
        )
        assert result.material == InputStatus.NOT_PROVIDED


class TestEngineeringQuestions:
    def test_no_questions_when_fully_specified(self):
        req = _req(
            material_id="42crmo4",
            quantity=10,
            fixture_ref="f01",
            machine_id="ml-haas-vf-2ss",
            commercial_rates={"rate": 50.0},
        )
        completeness = check_input_completeness(req)
        # tolerance/surface still missing but those don't block questions
        questions = generate_engineering_questions(req, completeness)
        # At minimum tolerance/surface questions may remain
        assert all(q.field not in ("material_id", "quantity", "fixture_ref", "machine_id")
                   for q in questions)

    def test_material_question_generated(self):
        req = _req()
        completeness = check_input_completeness(req)
        questions = generate_engineering_questions(req, completeness)
        q_ids = [q.question_id for q in questions]
        assert "Q-MAT-01" in q_ids

    def test_fixture_question_generated(self):
        req = _req()
        completeness = check_input_completeness(req)
        questions = generate_engineering_questions(req, completeness)
        fields = [q.field for q in questions]
        assert "fixture_ref" in fields

    def test_question_has_impact(self):
        req = _req()
        completeness = check_input_completeness(req)
        questions = generate_engineering_questions(req, completeness)
        for q in questions:
            assert q.impact, f"Question {q.question_id} has no impact description"

    def test_question_has_stage(self):
        req = _req()
        completeness = check_input_completeness(req)
        questions = generate_engineering_questions(req, completeness)
        for q in questions:
            assert q.stage is not None

    def test_question_priority_values(self):
        req = _req()
        completeness = check_input_completeness(req)
        questions = generate_engineering_questions(req, completeness)
        valid = {"CRITICAL", "HIGH", "MEDIUM", "LOW"}
        for q in questions:
            assert q.priority in valid, f"Invalid priority: {q.priority}"
