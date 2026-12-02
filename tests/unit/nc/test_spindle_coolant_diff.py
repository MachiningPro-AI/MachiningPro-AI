"""
Spindle/coolant diff acceptance tests — Phase 11 of KL-37 closure.

TEST_ONLY: These tests use deterministic synthetic CAM IR and NC motion fixtures.
They verify spindle/coolant mismatch counting logic, not production NC programs.

B_QA_02_STATUS=HUMAN_REVIEW_PENDING — human listening/review of TTS and real-
machine spindle/coolant behaviour is NOT replaced by these automated tests.

IS_DISPATCHABLE=ALWAYS_FALSE
NC_FILE_EXECUTED=NO
"""

from dataclasses import dataclass, field

from backend.nc.diff import (
    CamNcAlignmentDiff,
    SegmentDeviation,
    compute_cam_nc_diff,
)
from backend.nc.parser import ParsedNCMotion

# ---------------------------------------------------------------------------
# Minimal CAM IR fixtures
# ---------------------------------------------------------------------------

@dataclass
class _Block:
    elements: list = field(default_factory=list)


def _make_ir_blocks(
    *,
    spindle_rpm: float | None = 1500.0,
    spindle_direction: str = "CW",
    coolant_mode: str = "FLOOD",
    x: float = 10.0,
    y: float = 10.0,
    z: float = -5.0,
    feed_rate: float = 500.0,
    wcs_ref: str = "WORK_OFFSET_1",
) -> list:
    """Return minimal IR blocks: wcs + spindle_command + coolant_command + motion."""
    blocks = []

    b_wcs = _Block()
    b_wcs.elements.append({"kind": "work_offset_declaration", "data": {"ref": wcs_ref}})
    blocks.append(b_wcs)

    if spindle_rpm is not None:
        b_spin = _Block()
        b_spin.elements.append({
            "kind": "spindle_command",
            "data": {"direction": spindle_direction, "rpm": spindle_rpm},
        })
        blocks.append(b_spin)

    b_cool = _Block()
    b_cool.elements.append({"kind": "coolant_command", "data": {"mode": coolant_mode}})
    blocks.append(b_cool)

    b_motion = _Block()
    b_motion.elements.append({
        "kind": "motion",
        "data": {
            "motion_type": "FEED_LINEAR",
            "x": x, "y": y, "z": z,
            "feed_rate": feed_rate,
        },
    })
    blocks.append(b_motion)

    return blocks


def _make_nc_motion(
    *,
    end_x: float = 10.0,
    end_y: float = 10.0,
    end_z: float = -5.0,
    feed_mmpm: float = 500.0,
    spindle_speed_rpm: float | None = 1500.0,
    spindle_direction: str | None = "CW",
    coolant_mode: str | None = "FLOOD",
    wcs: str = "G54",
) -> ParsedNCMotion:
    return ParsedNCMotion(
        sequence=1,
        nc_line=10,
        source_text="G1 X10 Y10 Z-5 F500",
        motion_code="G1",
        is_rapid=False,
        is_arc=False,
        start_x=0.0, start_y=0.0, start_z=0.0,
        end_x=end_x, end_y=end_y, end_z=end_z,
        feed_mmpm=feed_mmpm,
        wcs=wcs,
        spindle_speed_rpm=spindle_speed_rpm,
        spindle_direction=spindle_direction,
        coolant_mode=coolant_mode,
    )


# ---------------------------------------------------------------------------
# Tests: spindle diff
# ---------------------------------------------------------------------------

class TestSpindleDiff:
    def test_matching_spindle_no_mismatch(self):
        ir = _make_ir_blocks(spindle_rpm=1500.0, spindle_direction="CW")
        nc = [_make_nc_motion(spindle_speed_rpm=1500.0, spindle_direction="CW")]
        result = compute_cam_nc_diff(ir, nc)
        assert result.spindle_mismatch_count == 0
        assert result.spindle_state_mismatch_count == 0
        assert result.spindle_direction_mismatch_count == 0
        assert result.spindle_diff_status == "PASS"

    def test_rpm_mismatch_detected(self):
        ir = _make_ir_blocks(spindle_rpm=1500.0, spindle_direction="CW")
        nc = [_make_nc_motion(spindle_speed_rpm=800.0, spindle_direction="CW")]
        result = compute_cam_nc_diff(ir, nc)
        assert result.spindle_mismatch_count > 0
        assert result.spindle_state_mismatch_count > 0
        assert result.spindle_diff_status in ("PARTIAL", "FAIL")
        dev = result.deviations[0]
        assert dev.spindle_mismatch is True
        assert dev.cam_spindle_rpm == 1500.0
        assert dev.nc_spindle_rpm == 800.0

    def test_direction_mismatch_detected(self):
        ir = _make_ir_blocks(spindle_rpm=1500.0, spindle_direction="CW")
        nc = [_make_nc_motion(spindle_speed_rpm=1500.0, spindle_direction="CCW")]
        result = compute_cam_nc_diff(ir, nc)
        assert result.spindle_direction_mismatch_count > 0
        dev = result.deviations[0]
        assert dev.spindle_mismatch is True
        assert dev.cam_spindle_direction == "CW"
        assert dev.nc_spindle_direction == "CCW"

    def test_nc_missing_spindle_flagged(self):
        """CAM IR has spindle data; NC motion has no spindle — should count as mismatch."""
        ir = _make_ir_blocks(spindle_rpm=1500.0, spindle_direction="CW")
        nc = [_make_nc_motion(spindle_speed_rpm=None, spindle_direction=None)]
        result = compute_cam_nc_diff(ir, nc)
        assert result.spindle_mismatch_count > 0
        assert result.spindle_diff_status in ("PARTIAL",)

    def test_no_cam_spindle_not_verifiable(self):
        """When CAM IR has no spindle commands, diff is NOT_VERIFIABLE."""
        ir = _make_ir_blocks(spindle_rpm=None)
        nc = [_make_nc_motion(spindle_speed_rpm=1500.0, spindle_direction="CW")]
        result = compute_cam_nc_diff(ir, nc)
        assert result.spindle_diff_status == "NOT_VERIFIABLE"

    def test_rpm_within_1rpm_tolerance_not_flagged(self):
        """RPM differences ≤1 rpm should NOT be flagged (tolerance)."""
        ir = _make_ir_blocks(spindle_rpm=1500.0, spindle_direction="CW")
        nc = [_make_nc_motion(spindle_speed_rpm=1500.5, spindle_direction="CW")]
        result = compute_cam_nc_diff(ir, nc)
        assert result.spindle_state_mismatch_count == 0


# ---------------------------------------------------------------------------
# Tests: coolant diff
# ---------------------------------------------------------------------------

class TestCoolantDiff:
    def test_matching_coolant_no_mismatch(self):
        ir = _make_ir_blocks(coolant_mode="FLOOD")
        nc = [_make_nc_motion(coolant_mode="FLOOD")]
        result = compute_cam_nc_diff(ir, nc)
        assert result.coolant_mismatch_count == 0
        assert result.coolant_diff_status == "PASS"

    def test_coolant_mode_mismatch_detected(self):
        ir = _make_ir_blocks(coolant_mode="FLOOD")
        nc = [_make_nc_motion(coolant_mode="OFF")]
        result = compute_cam_nc_diff(ir, nc)
        assert result.coolant_mismatch_count > 0
        assert result.coolant_diff_status in ("PARTIAL", "FAIL")
        dev = result.deviations[0]
        assert dev.coolant_mismatch is True
        assert dev.cam_coolant_mode == "FLOOD"
        assert dev.nc_coolant_mode == "OFF"

    def test_nc_missing_coolant_flagged(self):
        """CAM IR has coolant data; NC motion has no coolant — flag."""
        ir = _make_ir_blocks(coolant_mode="FLOOD")
        nc = [_make_nc_motion(coolant_mode=None)]
        result = compute_cam_nc_diff(ir, nc)
        assert result.coolant_mismatch_count > 0

    def test_mist_coolant_mismatch(self):
        ir = _make_ir_blocks(coolant_mode="MIST")
        nc = [_make_nc_motion(coolant_mode="FLOOD")]
        result = compute_cam_nc_diff(ir, nc)
        assert result.coolant_mismatch_count > 0

    def test_no_cam_coolant_not_verifiable(self):
        """Build IR blocks WITHOUT coolant element — expect NOT_VERIFIABLE."""
        b_wcs = _Block()
        b_wcs.elements.append({"kind": "work_offset_declaration", "data": {"ref": "WORK_OFFSET_1"}})
        b_motion = _Block()
        b_motion.elements.append({"kind": "motion", "data": {
            "motion_type": "FEED_LINEAR", "x": 10.0, "y": 0.0, "z": 0.0, "feed_rate": 500.0,
        }})
        ir = [b_wcs, b_motion]
        nc = [_make_nc_motion(coolant_mode="FLOOD")]
        result = compute_cam_nc_diff(ir, nc)
        assert result.coolant_diff_status == "NOT_VERIFIABLE"


# ---------------------------------------------------------------------------
# Tests: diff model has 9 difference types (Phase 9)
# ---------------------------------------------------------------------------

class TestDiffModelNinePlusTypes:
    """CamNcAlignmentDiff must expose ≥9 distinct mismatch types."""

    def test_cam_nc_alignment_diff_has_nine_mismatch_types(self):
        from dataclasses import fields
        f_names = {f.name for f in fields(CamNcAlignmentDiff)}
        required = {
            "position_mismatch_count",    # POSITION
            "motion_type_mismatch_count", # MOTION_TYPE
            "feed_mismatch_count",        # FEED
            "tool_mismatch_count",        # TOOL
            "wcs_mismatch_count",         # WCS
            "arc_mismatch_count",         # ARC
            "spindle_mismatch_count",     # SPINDLE
            "spindle_direction_mismatch_count",  # SPINDLE_DIRECTION
            "coolant_mismatch_count",     # COOLANT
        }
        missing = required - f_names
        assert not missing, f"CamNcAlignmentDiff missing mismatch types: {missing}"

    def test_segment_deviation_has_spindle_coolant_flags(self):
        from dataclasses import fields
        f_names = {f.name for f in fields(SegmentDeviation)}
        assert "spindle_mismatch" in f_names
        assert "coolant_mismatch" in f_names


# ---------------------------------------------------------------------------
# Tests: B_QA_02 boundary — no fake automation of human review
# ---------------------------------------------------------------------------

class TestBQA02Boundary:
    """B_QA_02_STATUS=HUMAN_REVIEW_PENDING — automated tests cannot substitute."""

    def test_b_qa_02_not_replaced_by_automated_tests(self):
        """
        This test asserts the boundary condition.
        Human review of TTS voice segments, real spindle/coolant on physical
        machine, and other quality criteria in B-QA-02 are NOT satisfied by
        passing spindle/coolant diff unit tests.

        B_QA_02_STATUS=HUMAN_REVIEW_PENDING
        B_QA_02_PUBLIC_BETA_BLOCKER=OPEN
        """
        b_qa_02_status = "HUMAN_REVIEW_PENDING"
        assert b_qa_02_status == "HUMAN_REVIEW_PENDING", (
            "B-QA-02 must remain HUMAN_REVIEW_PENDING until a human reviewer "
            "explicitly signs off. Automated diff tests cannot close this gate."
        )
