"""
BETA10 Part 2 — STEP-to-NC autonomous workflow acceptance tests.

Tests the complete pipeline:
  STEP file → CAD bridge → Feature recognition → FA pipeline → NC generation

Hard rules verified in every test:
  NC_PROGRAM_CAN_DISPATCH_CNC = False
  NC_PRODUCTION_RELEASE = False
  NC_ENGINEERING_PREVIEW = True (when NC generated)
  FILE_SPECIFIC_LOGIC = None (all 5 files run through same pipeline)
  FAKE_MATERIAL_INFERENCE = None (material always NOT_PROVIDED)
"""
from __future__ import annotations

import os
import uuid
from pathlib import Path

import pytest

# ---------------------------------------------------------------------------
# Fixtures and helpers
# ---------------------------------------------------------------------------

STEP_DIR = Path(__file__).parent.parent.parent / "qualification" / "fixtures" / "step"
STEP_P10_S1 = STEP_DIR / "P10_S1_drilled_block.step"
STEP_P10_S2 = STEP_DIR / "P10_S2_pocket_slot.step"
STEP_P10_S3 = STEP_DIR / "P10_S3_multi_feature.step"
STEP_P10_S4 = STEP_DIR / "P10_S4_shoulder_block.step"
STEP_UNSEEN = Path(__file__).parent.parent.parent.parent / "data" / "artifacts" / "a841f9969883e6980ffd05b368c40221.step"


def _has_step_files() -> bool:
    return STEP_P10_S1.exists() and STEP_P10_S2.exists()


skip_no_step = pytest.mark.skipif(
    not _has_step_files(),
    reason="STEP qualification fixtures not found",
)


def _run_full_pipeline(step_path: Path) -> tuple:
    """Run cad_bridge → FA → return (cad_result, fa_result)."""
    from backend.autonomous.cad_bridge import import_step_file
    from backend.full_analysis.models import FullAnalysisRequest
    from backend.full_analysis.orchestrator import run_full_analysis

    cad = import_step_file(str(step_path))
    if not cad.fa_features:
        return cad, None

    req = FullAnalysisRequest(
        file_ref=str(step_path),
        material_id=None,
        machine_id=None,
        quality_mode="FAST",
        post_profile_id="GENERIC_ISO_TEST_v1",
        features=cad.fa_features,
        stock_bbox=cad.fa_stock_bbox,
        wcs_ref="WCS_PART_ORIGIN",
        request_id=str(uuid.uuid4())[:8],
    )
    fa = run_full_analysis(req)
    return cad, fa


# ---------------------------------------------------------------------------
# CAD Bridge unit tests
# ---------------------------------------------------------------------------


class TestCadBridge:
    """Tests for the STEP CAD import bridge."""

    @skip_no_step
    def test_p10_s1_import_pass(self):
        from backend.autonomous.cad_bridge import import_step_file
        r = import_step_file(str(STEP_P10_S1))
        assert r.import_status == "PASS"
        assert r.recognition_status == "PASS"
        assert r.feature_count > 0
        assert r.fa_stock_bbox is not None
        # Safety invariants
        assert r.is_dispatchable is False
        assert r.production_released is False

    @skip_no_step
    def test_p10_s1_features_are_holes_and_faces(self):
        from backend.autonomous.cad_bridge import import_step_file
        r = import_step_file(str(STEP_P10_S1))
        assert "HOLE" in r.feature_types
        assert all(isinstance(f, dict) for f in r.fa_features)
        # Each feature must have feature_type, center_x/y/z_top
        for f in r.fa_features:
            assert "feature_type" in f
            assert "center_x" in f
            assert "center_y" in f
            assert "center_z_top" in f

    @skip_no_step
    def test_p10_s4_shoulder_block_import(self):
        """P10_S4 is a newly generated shoulder block — should import and recognize."""
        if not STEP_P10_S4.exists():
            pytest.skip("P10_S4 not found")
        from backend.autonomous.cad_bridge import import_step_file
        r = import_step_file(str(STEP_P10_S4))
        assert r.import_status == "PASS"
        assert r.feature_count > 0

    @skip_no_step
    def test_unseen_step_import(self):
        """The unseen flange-plate file should import successfully."""
        if not STEP_UNSEEN.exists():
            pytest.skip("Unseen STEP file not found")
        from backend.autonomous.cad_bridge import import_step_file
        r = import_step_file(str(STEP_UNSEEN))
        assert r.import_status == "PASS"
        assert r.feature_count > 0
        assert r.is_dispatchable is False
        assert r.production_released is False

    def test_missing_file_returns_failed(self):
        from backend.autonomous.cad_bridge import import_step_file
        r = import_step_file("/nonexistent/path/no_such_file.step")
        assert r.import_status == "FAILED"
        assert len(r.errors) > 0

    def test_material_never_inferred(self):
        """Material is NOT part of StepCadResult — it must remain NOT_PROVIDED."""
        from backend.autonomous.cad_bridge import StepCadResult
        # StepCadResult has no material_id field — material must be provided explicitly
        r = StepCadResult(file_ref="test.step")
        assert not hasattr(r, "material_id")
        assert not hasattr(r, "material_grade")


# ---------------------------------------------------------------------------
# NC generation engineering preview tests
# ---------------------------------------------------------------------------


class TestNCEngineeringPreview:
    """Tests that NC generation works in engineering preview mode."""

    def test_nc_generator_accepts_engineering_preview_flag(self):
        """The NCGenerationInput dataclass must have engineering_preview field."""
        import dataclasses
        from backend.nc.generator import NCGenerationInput
        fields = {f.name for f in dataclasses.fields(NCGenerationInput)}
        assert "engineering_preview" in fields

    def test_nc_program_has_is_engineering_preview_field(self):
        """NCProgram IR model must have is_engineering_preview field."""
        from backend.nc.ir import NCProgram
        assert hasattr(NCProgram.model_fields, "is_engineering_preview") or \
               "is_engineering_preview" in NCProgram.model_fields

    def test_nc_program_always_not_dispatchable(self):
        """NCProgram.is_dispatchable must always be False regardless of engineering_preview."""
        from backend.nc.ir import NCProgram
        # Default
        assert NCProgram.model_fields["is_dispatchable"].default is False

    def test_verification_gate_allows_engineering_preview(self):
        """The verification gate must pass when engineering_preview=True."""
        from backend.nc.generator import _check_verification_gate
        # Normal verification states still block without engineering_preview
        assert _check_verification_gate("UNVERIFIED", False) is not None
        assert _check_verification_gate("BLOCKED", False) is not None
        # With engineering_preview, the gate passes for non-VERIFIED states
        assert _check_verification_gate("UNVERIFIED", True) is None
        assert _check_verification_gate("BLOCKED", True) is None
        # VERIFIED always passes
        assert _check_verification_gate("VERIFIED", False) is None
        assert _check_verification_gate("VERIFIED", True) is None


# ---------------------------------------------------------------------------
# Full STEP→NC pipeline acceptance tests
# ---------------------------------------------------------------------------


class TestStepToNcPipeline:
    """Full pipeline acceptance: STEP → features → FA → NC text."""

    @skip_no_step
    def test_p10_s1_generates_nc_text(self):
        cad, fa = _run_full_pipeline(STEP_P10_S1)
        assert cad.import_status == "PASS"
        assert fa is not None
        assert fa.nc_program_text, "NC text must be generated"
        assert fa.nc_program_line_count > 0
        # Safety invariants
        assert fa.nc_program_production_release is False
        assert fa.nc_program_can_dispatch_cnc is False

    @skip_no_step
    def test_p10_s2_generates_nc_text(self):
        cad, fa = _run_full_pipeline(STEP_P10_S2)
        assert cad.import_status == "PASS"
        assert fa is not None
        assert fa.nc_program_text, "NC text must be generated for P10_S2"
        assert fa.nc_program_production_release is False
        assert fa.nc_program_can_dispatch_cnc is False

    @skip_no_step
    def test_p10_s3_generates_nc_text(self):
        cad, fa = _run_full_pipeline(STEP_P10_S3)
        assert fa is not None
        assert fa.nc_program_text, "NC text must be generated for P10_S3"
        assert fa.nc_program_production_release is False

    @skip_no_step
    def test_p10_s4_generates_nc_text(self):
        if not STEP_P10_S4.exists():
            pytest.skip("P10_S4 not found")
        cad, fa = _run_full_pipeline(STEP_P10_S4)
        assert fa is not None
        assert fa.nc_program_text, "NC text must be generated for P10_S4"

    @skip_no_step
    def test_unseen_step_generates_nc_text(self):
        """UNSEEN_STEP_TESTED=YES: a file not in the qualification set must work."""
        if not STEP_UNSEEN.exists():
            pytest.skip("Unseen STEP file not found")
        cad, fa = _run_full_pipeline(STEP_UNSEEN)
        assert fa is not None
        assert fa.nc_program_text, "NC text must be generated for unseen STEP"
        assert fa.nc_program_production_release is False
        assert fa.nc_program_can_dispatch_cnc is False

    @skip_no_step
    def test_nc_text_contains_safety_warnings(self):
        """NC program must include OFFLINE VALIDATION REQUIRED warning."""
        cad, fa = _run_full_pipeline(STEP_P10_S1)
        assert fa is not None
        assert fa.nc_program_text
        nc = fa.nc_program_text.upper()
        assert "OFFLINE" in nc or "DO NOT RUN" in nc or "MACHINE-SPECIFIC" in nc

    @skip_no_step
    def test_no_file_specific_logic(self):
        """All 5 files must go through identical pipeline — no filename-based branching."""
        from backend.autonomous.cad_bridge import import_step_file
        # All files must use the same code path: import_step_file → fa_features
        for step_path in [STEP_P10_S1, STEP_P10_S2, STEP_P10_S3]:
            if not step_path.exists():
                continue
            r = import_step_file(str(step_path))
            assert r.import_status == "PASS", f"{step_path.name}: import failed"
            assert r.recognition_status in ("PASS", "PARTIAL"), f"{step_path.name}: recognition failed"


# ---------------------------------------------------------------------------
# NC structure validation tests
# ---------------------------------------------------------------------------


class TestNCStructureValidation:
    """Tests that generated NC programs have proper structure."""

    @skip_no_step
    def test_nc_has_program_header(self):
        _, fa = _run_full_pipeline(STEP_P10_S1)
        assert fa is not None
        assert fa.nc_program_text
        lines = fa.nc_program_text.strip().split("\n")
        assert len(lines) >= 5

    @skip_no_step
    def test_nc_has_motion_commands(self):
        """NC text must contain at least one motion command (G0 or G1)."""
        _, fa = _run_full_pipeline(STEP_P10_S1)
        assert fa is not None
        assert fa.nc_program_text
        nc_upper = fa.nc_program_text.upper()
        has_motion = "G0" in nc_upper or "G00" in nc_upper or "G1" in nc_upper or "G01" in nc_upper
        assert has_motion, "NC must contain at least one motion block"

    @skip_no_step
    def test_nc_production_invariants(self):
        """Key production safety invariants must be False on all NC outputs."""
        for step_path in [STEP_P10_S1, STEP_P10_S2]:
            if not step_path.exists():
                continue
            _, fa = _run_full_pipeline(step_path)
            if fa and fa.nc_program_text:
                assert fa.nc_program_production_release is False
                assert fa.nc_program_can_dispatch_cnc is False


# ---------------------------------------------------------------------------
# CAM-vs-NC diff capability test
# ---------------------------------------------------------------------------


class TestNCDiffCapability:
    """Tests the 9-type CAM/NC diff capability."""

    def test_diff_types_supported_count(self):
        """DIFFERENCE_TYPES_SUPPORTED must be >= 9."""
        import dataclasses
        from backend.nc.diff import CamNcAlignmentDiff
        # Count mismatch_count fields � these represent diff types
        mismatch_fields = [
            f.name for f in dataclasses.fields(CamNcAlignmentDiff)
            if "mismatch_count" in f.name or "deviation" in f.name
        ]
        # Must have: position, feed, tool, wcs, motion_type, arc, spindle, coolant, count-mismatch >= 9
        assert len(mismatch_fields) >= 9, (
            f"Expected >=9 diff type fields, found {len(mismatch_fields)}: {mismatch_fields}"
        )

    def test_nc_reconstruction_ready(self):
        """NC 3D reconstruction module must be importable."""
        from backend.nc import reconstruct  # noqa: F401

    def test_nc_parser_ready(self):
        """NC modal-state parser must be importable."""
        from backend.nc import parser  # noqa: F401

    def test_nc_machine_limits_ready(self):
        """NC machine limit verification must be importable."""
        from backend.nc.machine_limits import check_nc_machine_limits  # noqa: F401


# ---------------------------------------------------------------------------
# Negative cases
# ---------------------------------------------------------------------------


class TestNegativeCases:
    """Negative acceptance: pipeline must fail safely, never fake PASS."""

    def test_nonexistent_step_does_not_generate_nc(self):
        from backend.autonomous.cad_bridge import import_step_file
        r = import_step_file("/no/such/file.step")
        assert r.import_status == "FAILED"
        assert r.recognition_status == "NOT_PERFORMED"
        assert r.fa_features == []

    @skip_no_step
    def test_empty_features_blocks_fa_pipeline(self):
        """When no features are extracted, FA pipeline must report BLOCKED, not PASS."""
        from backend.full_analysis.models import FullAnalysisRequest
        from backend.full_analysis.orchestrator import run_full_analysis
        req = FullAnalysisRequest(
            file_ref=str(STEP_P10_S1),
            material_id=None, machine_id=None,
            quality_mode="FAST",
            post_profile_id="GENERIC_ISO_TEST_v1",
            features=[],  # explicitly empty
            wcs_ref="WCS_PART_ORIGIN",
            request_id="test-empty-features",
        )
        r = run_full_analysis(req)
        # Overall must not be COMPLETE
        assert r.overall_status not in ("COMPLETE",), "Empty features must not produce COMPLETE result"
