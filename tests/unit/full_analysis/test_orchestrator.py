"""Tests for backend/full_analysis/orchestrator.py — 25-stage pipeline."""
import pytest
from backend.full_analysis.models import FullAnalysisRequest, FullAnalysisResult, FullAnalysisStage, StageStatus
from backend.full_analysis.orchestrator import run_full_analysis


def _request(**kwargs) -> FullAnalysisRequest:
    defaults = dict(
        file_ref="test_part.step",
        material_id=None,
        machine_id=None,
        quality_mode="BALANCED",
        post_profile_id="GENERIC_ISO_TEST_v1",
        features=[],
        stock_bbox=None,
    )
    defaults.update(kwargs)
    return FullAnalysisRequest(**defaults)


# ============================================================================
# Safety invariants — must hold for EVERY result, no exceptions
# ============================================================================

def test_safety_can_approve_production_always_false():
    r = run_full_analysis(_request())
    assert r.full_auto_analysis_can_approve_production is False


def test_safety_can_release_production_always_false():
    r = run_full_analysis(_request())
    assert r.full_auto_analysis_can_release_production is False


def test_safety_can_dispatch_cnc_always_false():
    r = run_full_analysis(_request())
    assert r.full_auto_analysis_can_dispatch_cnc is False


def test_safety_nc_program_can_dispatch_cnc_always_false():
    r = run_full_analysis(_request())
    assert r.nc_program_can_dispatch_cnc is False


def test_safety_nc_program_production_release_always_false():
    r = run_full_analysis(_request())
    assert r.nc_program_production_release is False


def test_safety_real_machine_write_enabled_always_false():
    r = run_full_analysis(_request())
    assert r.real_machine_write_enabled is False


def test_safety_auto_approval_added_always_false():
    r = run_full_analysis(_request())
    assert r.auto_approval_added is False


def test_safety_is_engineering_preview_always_true():
    r = run_full_analysis(_request())
    assert r.is_engineering_preview is True


# ============================================================================
# Safety invariants with material + machine provided
# ============================================================================

def test_safety_with_material_still_no_dispatch():
    r = run_full_analysis(_request(material_id="AISI_1045"))
    assert r.full_auto_analysis_can_dispatch_cnc is False
    assert r.nc_program_can_dispatch_cnc is False


def test_safety_with_all_inputs_still_no_production():
    r = run_full_analysis(_request(
        material_id="AISI_1045",
        machine_id="3AXIS_VMC",
        quality_mode="HIGH_FIDELITY",
    ))
    assert r.full_auto_analysis_can_approve_production is False
    assert r.real_machine_write_enabled is False


# ============================================================================
# Result structure
# ============================================================================

def test_result_has_request_id():
    r = run_full_analysis(_request())
    assert r.request_id
    assert len(r.request_id) > 0


def test_result_has_stages_list():
    r = run_full_analysis(_request())
    assert isinstance(r.stages, list)
    assert len(r.stages) == 25


def test_result_stage_count_exactly_25():
    r = run_full_analysis(_request())
    assert len(r.stages) == 25


def test_result_stage_names_include_s25():
    r = run_full_analysis(_request())
    stage_names = [s.stage for s in r.stages]
    assert FullAnalysisStage.S25_ENGINEER_REVIEW_GATE in stage_names


def test_s25_engineer_review_always_not_performed():
    r = run_full_analysis(_request())
    s25 = next((s for s in r.stages if s.stage == FullAnalysisStage.S25_ENGINEER_REVIEW_GATE), None)
    assert s25 is not None
    assert s25.status == StageStatus.NOT_PERFORMED


def test_result_has_overall_status():
    r = run_full_analysis(_request())
    assert r.overall_status in ("COMPLETE", "PARTIAL", "BLOCKED", "FAIL")


def test_result_total_duration_non_negative():
    r = run_full_analysis(_request())
    assert r.total_duration_ms >= 0.0


def test_result_blockers_is_list():
    r = run_full_analysis(_request())
    assert isinstance(r.blockers, list)


def test_result_warnings_is_list():
    r = run_full_analysis(_request())
    assert isinstance(r.warnings, list)


# ============================================================================
# Missing data never becomes PASS (HARD RULE 1)
# ============================================================================

def test_missing_material_does_not_produce_pass_for_cutting_params():
    r = run_full_analysis(_request(material_id=None))
    # If material is missing, cutting param stage must not be PASS
    cutting = next(
        (s for s in r.stages if s.stage == FullAnalysisStage.S10_CUTTING_PARAMETERS), None
    )
    if cutting is not None:
        assert cutting.status != StageStatus.PASS, (
            "HARD RULE 1 violation: missing material produced PASS for cutting params"
        )
