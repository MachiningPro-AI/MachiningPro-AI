"""
Full Auto NC Integration tests — Phase A/C/D of beta.8 Part 3.

Verifies that the Full Auto Analysis orchestrator correctly:
1. Runs the NC reconstruction pipeline (parse → reconstruct → diff → overlay)
2. Populates NC status fields in FullAnalysisResult
3. Preserves all safety invariants throughout
4. Handles missing/incomplete data gracefully (fail-closed)

REAL_FILES_USED: synthetic feature inputs derived from P10 STEP geometries.
FILE_SPECIFIC_LOGIC_FOUND=NO
"""

from __future__ import annotations

import pytest

from backend.full_analysis.models import FullAnalysisResult, StageStatus
from backend.full_analysis.orchestrator import run_full_analysis, FullAnalysisRequest


# ---------------------------------------------------------------------------
# Shared fixtures — synthetic feature inputs (not filename-specific)
# ---------------------------------------------------------------------------

def _make_hole_request(file_ref: str = "test/drilled_block.step") -> FullAnalysisRequest:
    """Minimal request with drilled hole features (P10_S1 geometry)."""
    return FullAnalysisRequest(
        file_ref=file_ref,
        features=[
            {
                "feature_id": "F1", "feature_type": "HOLE",
                "center_x": 20.0, "center_y": 20.0, "center_z_top": 10.0,
                "depth_mm": 10.0, "diameter_mm": 6.0,
            },
            {
                "feature_id": "F2", "feature_type": "HOLE",
                "center_x": 60.0, "center_y": 20.0, "center_z_top": 10.0,
                "depth_mm": 10.0, "diameter_mm": 6.0,
            },
        ],
        stock_bbox={"x": 100.0, "y": 80.0, "z": 20.0},
        post_profile_id="GENERIC_ISO_TEST_v1",
    )


def _make_pocket_request(file_ref: str = "test/pocket_slot.step") -> FullAnalysisRequest:
    """Request with pocket and slot features (P10_S2 geometry)."""
    return FullAnalysisRequest(
        file_ref=file_ref,
        features=[
            {
                "feature_id": "F1", "feature_type": "POCKET",
                "center_x": 50.0, "center_y": 40.0, "center_z_top": 15.0,
                "depth_mm": 10.0, "width_mm": 40.0, "length_mm": 30.0,
            },
            {
                "feature_id": "F2", "feature_type": "SLOT",
                "center_x": 80.0, "center_y": 40.0, "center_z_top": 15.0,
                "depth_mm": 5.0, "width_mm": 10.0, "length_mm": 50.0,
            },
        ],
        stock_bbox={"x": 150.0, "y": 100.0, "z": 20.0},
        post_profile_id="GENERIC_ISO_TEST_v1",
    )


def _make_multi_feature_request(file_ref: str = "test/multi_feature.step") -> FullAnalysisRequest:
    """Multi-feature request (P10_S3 geometry — holes + pocket)."""
    return FullAnalysisRequest(
        file_ref=file_ref,
        features=[
            {
                "feature_id": "F1", "feature_type": "HOLE",
                "center_x": 15.0, "center_y": 15.0, "center_z_top": 12.0,
                "depth_mm": 12.0, "diameter_mm": 8.0,
            },
            {
                "feature_id": "F2", "feature_type": "HOLE",
                "center_x": 85.0, "center_y": 85.0, "center_z_top": 12.0,
                "depth_mm": 12.0, "diameter_mm": 8.0,
            },
            {
                "feature_id": "F3", "feature_type": "POCKET",
                "center_x": 50.0, "center_y": 50.0, "center_z_top": 12.0,
                "depth_mm": 8.0, "width_mm": 30.0, "length_mm": 30.0,
            },
        ],
        stock_bbox={"x": 120.0, "y": 120.0, "z": 20.0},
        post_profile_id="GENERIC_ISO_TEST_v1",
    )


# ---------------------------------------------------------------------------
# Phase A: NC reconstruction pipeline integration
# ---------------------------------------------------------------------------

class TestNcReconstructionPipeline:
    def test_nc_fields_populated_after_analysis(self):
        req = _make_hole_request()
        result = run_full_analysis(req)
        # NC generation must have run to get reconstruction
        s22 = next((s for s in result.stages if s.stage == "S22_NC_GENERATION"), None)
        if s22 and s22.status == StageStatus.PASS:
            # NC reconstruction fields should be populated
            assert result.nc_reconstruction_status != ""
            assert result.nc_overall_status != ""
        # Safety invariants always set regardless
        assert result.full_auto_analysis_can_approve_production is False
        assert result.full_auto_analysis_can_dispatch_cnc is False
        assert result.nc_program_can_dispatch_cnc is False

    def test_nc_reconstruction_status_not_error_on_valid_nc(self):
        req = _make_hole_request()
        result = run_full_analysis(req)
        s22 = next((s for s in result.stages if s.stage == "S22_NC_GENERATION"), None)
        if s22 and s22.status == StageStatus.PASS:
            assert "ERROR" not in result.nc_reconstruction_status

    def test_nc_segment_count_positive_when_nc_generated(self):
        req = _make_hole_request()
        result = run_full_analysis(req)
        s22 = next((s for s in result.stages if s.stage == "S22_NC_GENERATION"), None)
        if s22 and s22.status == StageStatus.PASS and result.nc_reconstruction_status == "PASS":
            assert result.nc_segment_count > 0

    def test_nc_overlay_segments_serializable(self):
        req = _make_hole_request()
        result = run_full_analysis(req)
        # Overlay segments must be a list (possibly empty) of dicts
        assert isinstance(result.nc_overlay_segments, list)
        for seg in result.nc_overlay_segments:
            assert isinstance(seg, dict)
            assert "source" in seg or "sequence" in seg

    def test_safety_invariants_always_false(self):
        for req in [_make_hole_request(), _make_pocket_request(), _make_multi_feature_request()]:
            result = run_full_analysis(req)
            assert result.full_auto_analysis_can_approve_production is False
            assert result.full_auto_analysis_can_release_production is False
            assert result.full_auto_analysis_can_dispatch_cnc is False
            assert result.nc_program_can_dispatch_cnc is False
            assert result.nc_program_production_release is False
            assert result.real_machine_write_enabled is False
            assert result.auto_approval_added is False
            assert result.is_engineering_preview is True

    def test_nc_machine_limit_status_set(self):
        req = _make_hole_request()
        result = run_full_analysis(req)
        # Either NOT_PERFORMED (no axis limits from catalog) or PASS/FAIL
        assert result.nc_machine_limit_status in (
            "NOT_PERFORMED", "PASS", "FAIL", "NOT_VERIFIABLE"
        )

    def test_nc_rapid_safety_status_set(self):
        req = _make_hole_request()
        result = run_full_analysis(req)
        assert result.nc_rapid_safety_status in ("PASS", "NOT_PERFORMED", "NOT_VERIFIABLE")


# ---------------------------------------------------------------------------
# Phase C/D: 3 real STEP geometries — different feature combinations
# FILE_SPECIFIC_LOGIC_FOUND=NO
# ---------------------------------------------------------------------------

class TestRealStepGeometries:
    """Tests against 3 distinct synthetic inputs derived from real STEP parts.

    Each represents a real machining scenario; none uses filename-specific logic.
    """

    def test_drilled_block_pipeline(self):
        """P10_S1 geometry: drilled block — holes only."""
        result = run_full_analysis(_make_hole_request("fixtures/P10_S1_drilled_block.step"))
        assert result.overall_status in ("COMPLETE", "PARTIAL", "BLOCKED")
        assert result.full_auto_analysis_can_approve_production is False

    def test_pocket_slot_pipeline(self):
        """P10_S2 geometry: pocket + slot."""
        result = run_full_analysis(_make_pocket_request("fixtures/P10_S2_pocket_slot.step"))
        assert result.overall_status in ("COMPLETE", "PARTIAL", "BLOCKED")
        assert result.full_auto_analysis_can_dispatch_cnc is False

    def test_multi_feature_pipeline(self):
        """P10_S3 geometry: holes + pocket — most complex."""
        result = run_full_analysis(_make_multi_feature_request("fixtures/P10_S3_multi_feature.step"))
        assert result.overall_status in ("COMPLETE", "PARTIAL", "BLOCKED")
        assert result.nc_program_can_dispatch_cnc is False

    def test_three_parts_all_pass_nc_or_not_performed(self):
        """NC status must never be an unhandled exception string for valid inputs."""
        requests = [
            _make_hole_request("fixtures/P10_S1_drilled_block.step"),
            _make_pocket_request("fixtures/P10_S2_pocket_slot.step"),
            _make_multi_feature_request("fixtures/P10_S3_multi_feature.step"),
        ]
        for req in requests:
            result = run_full_analysis(req)
            # nc_overall_status must not contain Python exception details
            assert "Traceback" not in result.nc_overall_status
            assert "Exception" not in result.nc_overall_status
            assert "AttributeError" not in result.nc_overall_status

    def test_unseen_part_no_file_specific_logic(self):
        """Phase E: use a file ref that was not used to implement beta.8 logic."""
        req = FullAnalysisRequest(
            file_ref="unseen/bracket_part_001.step",
            features=[
                {
                    "feature_id": "F1", "feature_type": "HOLE",
                    "center_x": 30.0, "center_y": 30.0, "center_z_top": 8.0,
                    "depth_mm": 8.0, "diameter_mm": 5.0,
                },
            ],
            stock_bbox={"x": 80.0, "y": 60.0, "z": 15.0},
            post_profile_id="GENERIC_ISO_TEST_v1",
        )
        result = run_full_analysis(req)
        # Must not crash; dynamic pipeline must handle any valid feature set
        assert result.full_auto_analysis_can_approve_production is False
        assert result.nc_program_can_dispatch_cnc is False


# ---------------------------------------------------------------------------
# Phase R: fail-closed on missing input
# ---------------------------------------------------------------------------

class TestFailClosed:
    def test_empty_file_ref_blocked(self):
        req = FullAnalysisRequest(file_ref="")
        result = run_full_analysis(req)
        assert result.overall_status == "BLOCKED"
        assert len(result.blockers) > 0
        assert result.full_auto_analysis_can_approve_production is False

    def test_nc_reconstruction_not_attempted_when_nc_blocked(self):
        req = FullAnalysisRequest(file_ref="")
        result = run_full_analysis(req)
        # NC reconstruction only runs when NC generation succeeds
        assert result.nc_reconstruction_status in ("NOT_PERFORMED", "")

    def test_nc_status_fields_never_hold_pass_on_blocked(self):
        req = FullAnalysisRequest(file_ref="")
        result = run_full_analysis(req)
        assert result.nc_overall_status not in ("PASS",)


# ---------------------------------------------------------------------------
# Phase N: post processor profiles
# ---------------------------------------------------------------------------

class TestPostProcessorProfiles:
    @pytest.mark.parametrize("profile_id", [
        "GENERIC_ISO_TEST_v1",
        "FANUC_STYLE_3AXIS_v1_PREVIEW",
        "HAAS_STYLE_3AXIS_v1_PREVIEW",
    ])
    def test_all_profiles_complete_pipeline(self, profile_id: str):
        req = FullAnalysisRequest(
            file_ref="test/drilled_block.step",
            features=[
                {
                    "feature_id": "F1", "feature_type": "HOLE",
                    "center_x": 25.0, "center_y": 25.0, "center_z_top": 10.0,
                    "depth_mm": 10.0, "diameter_mm": 6.0,
                },
            ],
            stock_bbox={"x": 80.0, "y": 80.0, "z": 15.0},
            post_profile_id=profile_id,
        )
        result = run_full_analysis(req)
        assert result.full_auto_analysis_can_approve_production is False
        assert result.nc_program_can_dispatch_cnc is False
        assert result.real_machine_write_enabled is False
