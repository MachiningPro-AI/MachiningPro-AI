"""
Tests for backend/nc/diff.py + roundtrip.py — CAM-vs-NC diff (Phases E/F/G, beta.8).

Includes Live Tests 1-5 specified in MACHININGPRO_AI_BETA8_3D_NC_VERIFICATION_PART1:
  LIVE_TEST_1: Identical path → PASS, all deviations=0
  LIVE_TEST_2: Position error detection → FAIL/PARTIAL, position_mismatch_count > 0
  LIVE_TEST_3: Feed mismatch detection → feed_mismatch_count > 0
  LIVE_TEST_4: Tool mismatch detection → tool_mismatch_count > 0
  LIVE_TEST_5: WCS mismatch detection → wcs_mismatch_count > 0

Safety invariants under test:
  IS_DISPATCHABLE=ALWAYS_FALSE
  CAM_NC_DIFF_EQUALS_MACHINE_VERIFICATION=NO
  NC_RECONSTRUCTED_GEOMETRY_FROM_PARSED_NC_ONLY=YES
"""

import pytest
from backend.nc.enums import NCMotionType, NCUnitMode, NCCoordinateMode
from backend.nc.ir import NCBlock, NCProgram
from backend.nc.postprocessor import GENERIC_ISO_TEST
from backend.nc.roundtrip import RoundtripInput, RoundtripResult, run_nc_roundtrip
from backend.nc.diff import CamNcAlignmentDiff, compute_cam_nc_diff
from backend.nc.parser import parse_nc_to_motions
from backend.nc.reconstruct import reconstruct_nc_path


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _program_with_motions(motions: list[tuple]) -> NCProgram:
    """Create NCProgram with motion blocks. motions = [(motion_type, x, y, z, feed_or_None)]."""
    blocks = []
    for mt, x, y, z, feed in motions:
        data = {"motion_type": mt, "x": x, "y": y, "z": z}
        if feed is not None:
            data["feed_rate"] = feed
        blocks.append(NCBlock(elements=[{"kind": "motion", "data": data}]))
    return NCProgram(
        program_number="DIFF_TEST",
        unit_mode=NCUnitMode.MM,
        coordinate_mode=NCCoordinateMode.ABSOLUTE,
        blocks=blocks,
        post_profile_id=GENERIC_ISO_TEST.profile_id,
    )


def _program_with_tool_and_motions(
    tool_number: int,
    motions: list[tuple],
) -> NCProgram:
    """NCProgram with one tool_change followed by motion blocks."""
    blocks = []
    # Preamble block with tool change
    tc_data = {"tool_number": tool_number, "tool_id": f"T{tool_number}"}
    blocks.append(NCBlock(elements=[{"kind": "tool_change", "data": tc_data}]))
    for mt, x, y, z, feed in motions:
        data = {"motion_type": mt, "x": x, "y": y, "z": z}
        if feed is not None:
            data["feed_rate"] = feed
        blocks.append(NCBlock(elements=[{"kind": "motion", "data": data}]))
    return NCProgram(
        program_number="TOOL_TEST",
        unit_mode=NCUnitMode.MM,
        coordinate_mode=NCCoordinateMode.ABSOLUTE,
        blocks=blocks,
        post_profile_id=GENERIC_ISO_TEST.profile_id,
    )


def _program_with_wcs_and_motions(
    wcs_ref: str,
    motions: list[tuple],
) -> NCProgram:
    """NCProgram with one work_offset_declaration followed by motion blocks."""
    blocks = []
    wo_data = {"ref": wcs_ref}
    blocks.append(NCBlock(elements=[{"kind": "work_offset_declaration", "data": wo_data}]))
    for mt, x, y, z, feed in motions:
        data = {"motion_type": mt, "x": x, "y": y, "z": z}
        if feed is not None:
            data["feed_rate"] = feed
        blocks.append(NCBlock(elements=[{"kind": "motion", "data": data}]))
    return NCProgram(
        program_number="WCS_TEST",
        unit_mode=NCUnitMode.MM,
        coordinate_mode=NCCoordinateMode.ABSOLUTE,
        blocks=blocks,
        post_profile_id=GENERIC_ISO_TEST.profile_id,
    )


# ---------------------------------------------------------------------------
# Safety invariants
# ---------------------------------------------------------------------------

def test_roundtrip_is_dispatchable_always_false():
    prog = _program_with_motions([(NCMotionType.RAPID_LINEAR, 0.0, 0.0, 10.0, None)])
    inp = RoundtripInput(program=prog, profile=GENERIC_ISO_TEST)
    r = run_nc_roundtrip(inp)
    assert r.is_dispatchable is False


def test_roundtrip_provenance():
    prog = _program_with_motions([(NCMotionType.RAPID_LINEAR, 0.0, 0.0, 5.0, None)])
    inp = RoundtripInput(program=prog, profile=GENERIC_ISO_TEST)
    r = run_nc_roundtrip(inp)
    assert r.provenance == "ROUNDTRIP_OFFLINE_ONLY"


def test_diff_is_dispatchable_always_false():
    diff = compute_cam_nc_diff([], [])
    assert diff.is_dispatchable is False


def test_diff_cam_nc_diff_equals_machine_verification_always_false():
    diff = compute_cam_nc_diff([], [])
    assert diff.cam_nc_diff_equals_machine_verification is False


# ---------------------------------------------------------------------------
# Empty program
# ---------------------------------------------------------------------------

def test_empty_program_returns_not_performed():
    prog = NCProgram(
        program_number="EMPTY",
        unit_mode=NCUnitMode.MM,
        coordinate_mode=NCCoordinateMode.ABSOLUTE,
        blocks=[],
        post_profile_id=GENERIC_ISO_TEST.profile_id,
    )
    inp = RoundtripInput(program=prog, profile=GENERIC_ISO_TEST)
    r = run_nc_roundtrip(inp)
    assert r.status == "NOT_PERFORMED"


# ---------------------------------------------------------------------------
# LIVE_TEST_1 — Identical path → PASS, all deviations=0
# ---------------------------------------------------------------------------

def test_live_test_1_identical_path_pass():
    """LIVE_TEST_1: Render CAM IR to NC, parse NC back, compare — all deviations must be zero."""
    motions = [
        (NCMotionType.RAPID_LINEAR, 0.0, 0.0, 10.0, None),
        (NCMotionType.FEED_LINEAR, 10.0, 0.0, 0.0, 500.0),
        (NCMotionType.FEED_LINEAR, 10.0, 10.0, 0.0, 500.0),
        (NCMotionType.RAPID_LINEAR, 0.0, 0.0, 10.0, None),
    ]
    prog = _program_with_motions(motions)
    inp = RoundtripInput(program=prog, profile=GENERIC_ISO_TEST)
    r = run_nc_roundtrip(inp)

    assert r.status == "PASS", f"Expected PASS but got {r.status}. Errors: {r.errors}"
    assert r.max_position_deviation_mm == pytest.approx(0.0, abs=1e-6)
    assert r.mean_position_deviation_mm == pytest.approx(0.0, abs=1e-6)
    assert r.rms_position_deviation_mm == pytest.approx(0.0, abs=1e-6)
    assert r.position_mismatch_count == 0
    assert r.is_dispatchable is False


def test_live_test_1_matched_count_equals_segment_count():
    """LIVE_TEST_1 variant: matched count equals segment count on identical path."""
    motions = [
        (NCMotionType.RAPID_LINEAR, 5.0, 5.0, 5.0, None),
        (NCMotionType.FEED_LINEAR, 15.0, 5.0, 0.0, 300.0),
    ]
    prog = _program_with_motions(motions)
    inp = RoundtripInput(program=prog, profile=GENERIC_ISO_TEST)
    r = run_nc_roundtrip(inp)

    assert r.status == "PASS", f"Expected PASS but got {r.status}. Errors: {r.errors}"
    assert r.matched_count == r.segment_count


# ---------------------------------------------------------------------------
# LIVE_TEST_2 — Position error detection
# ---------------------------------------------------------------------------

def test_live_test_2_position_mismatch_detected():
    """LIVE_TEST_2: If NC position deviates from CAM position by > tolerance,
    position_mismatch_count must be > 0."""
    # Build a program, then synthetically create an NC text with wrong position
    nc_text_wrong = (
        "G21\nG90\n"
        "G0 X0.000 Y0.000 Z10.000\n"   # correct
        "G1 X99.999 Y0.000 Z0.000 F500\n"   # WRONG: should be X10 not X99
    )
    parse_result = parse_nc_to_motions(
        nc_text_wrong, initial_x=0.0, initial_y=0.0, initial_z=0.0
    )
    nc_motions = parse_result.motions

    # CAM blocks expect X=10
    motions = [
        (NCMotionType.RAPID_LINEAR, 0.0, 0.0, 10.0, None),
        (NCMotionType.FEED_LINEAR, 10.0, 0.0, 0.0, 500.0),
    ]
    prog = _program_with_motions(motions)
    nc_path = reconstruct_nc_path(nc_motions)
    diff = compute_cam_nc_diff(prog.blocks, nc_motions, nc_path.segments)

    assert diff.position_mismatch_count > 0
    assert diff.max_position_deviation_mm > 0.01
    assert diff.is_dispatchable is False


def test_live_test_2_zero_deviation_on_correct_position():
    """Inverse of LIVE_TEST_2: correct positions give zero deviation."""
    nc_text = (
        "G21\nG90\n"
        "G0 X0.000 Y0.000 Z10.000\n"
        "G1 X10.000 Y0.000 Z0.000 F500\n"
    )
    parse_result = parse_nc_to_motions(
        nc_text, initial_x=0.0, initial_y=0.0, initial_z=0.0
    )
    motions = [
        (NCMotionType.RAPID_LINEAR, 0.0, 0.0, 10.0, None),
        (NCMotionType.FEED_LINEAR, 10.0, 0.0, 0.0, 500.0),
    ]
    prog = _program_with_motions(motions)
    nc_path = reconstruct_nc_path(parse_result.motions)
    diff = compute_cam_nc_diff(prog.blocks, parse_result.motions, nc_path.segments)

    assert diff.position_mismatch_count == 0
    assert diff.max_position_deviation_mm == pytest.approx(0.0, abs=1e-5)


# ---------------------------------------------------------------------------
# LIVE_TEST_3 — Feed mismatch detection
# ---------------------------------------------------------------------------

def test_live_test_3_feed_mismatch_detected():
    """LIVE_TEST_3: When NC feed differs from CAM feed by > FEED_TOLERANCE_MMPM,
    feed_mismatch_count must be > 0."""
    # CAM expects feed=500, NC text has feed=200 (> 1 mm/min tolerance)
    nc_text = (
        "G21\nG90\n"
        "G0 X0 Y0 Z0\n"
        "G1 X10 Y0 Z0 F200\n"   # feed=200, CAM expects 500
    )
    parse_result = parse_nc_to_motions(
        nc_text, initial_x=0.0, initial_y=0.0, initial_z=0.0
    )
    motions = [
        (NCMotionType.RAPID_LINEAR, 0.0, 0.0, 0.0, None),
        (NCMotionType.FEED_LINEAR, 10.0, 0.0, 0.0, 500.0),  # CAM feed=500
    ]
    prog = _program_with_motions(motions)
    nc_path = reconstruct_nc_path(parse_result.motions)
    diff = compute_cam_nc_diff(prog.blocks, parse_result.motions, nc_path.segments)

    assert diff.feed_mismatch_count > 0
    assert diff.is_dispatchable is False


def test_live_test_3_feed_match_no_mismatch():
    """LIVE_TEST_3 inverse: same feed → no feed mismatch."""
    nc_text = "G21\nG90\nG0 X0 Y0 Z0\nG1 X10 Y0 Z0 F500\n"
    parse_result = parse_nc_to_motions(
        nc_text, initial_x=0.0, initial_y=0.0, initial_z=0.0
    )
    motions = [
        (NCMotionType.RAPID_LINEAR, 0.0, 0.0, 0.0, None),
        (NCMotionType.FEED_LINEAR, 10.0, 0.0, 0.0, 500.0),
    ]
    prog = _program_with_motions(motions)
    nc_path = reconstruct_nc_path(parse_result.motions)
    diff = compute_cam_nc_diff(prog.blocks, parse_result.motions, nc_path.segments)

    assert diff.feed_mismatch_count == 0


# ---------------------------------------------------------------------------
# LIVE_TEST_4 — Tool mismatch detection
# ---------------------------------------------------------------------------

def test_live_test_4_tool_mismatch_detected():
    """LIVE_TEST_4: When NC T-word doesn't match CAM tool_number,
    tool_mismatch_count must be > 0."""
    # CAM expects tool=1, NC text has T2M6
    nc_text = (
        "G21\nG90\n"
        "T2 M6\n"           # T2, but CAM expects T1
        "G0 X0 Y0 Z0\n"
        "G1 X10 F300\n"
    )
    parse_result = parse_nc_to_motions(
        nc_text, initial_x=0.0, initial_y=0.0, initial_z=0.0
    )
    prog = _program_with_tool_and_motions(
        tool_number=1,
        motions=[
            (NCMotionType.RAPID_LINEAR, 0.0, 0.0, 0.0, None),
            (NCMotionType.FEED_LINEAR, 10.0, 0.0, 0.0, 300.0),
        ],
    )
    nc_path = reconstruct_nc_path(parse_result.motions)
    diff = compute_cam_nc_diff(prog.blocks, parse_result.motions, nc_path.segments)

    assert diff.tool_mismatch_count > 0
    assert diff.is_dispatchable is False


def test_live_test_4_tool_match_no_mismatch():
    """LIVE_TEST_4 inverse: same tool_number → no tool mismatch."""
    nc_text = (
        "G21\nG90\n"
        "T1 M6\n"
        "G0 X0 Y0 Z0\n"
        "G1 X10 F300\n"
    )
    parse_result = parse_nc_to_motions(
        nc_text, initial_x=0.0, initial_y=0.0, initial_z=0.0
    )
    prog = _program_with_tool_and_motions(
        tool_number=1,
        motions=[
            (NCMotionType.RAPID_LINEAR, 0.0, 0.0, 0.0, None),
            (NCMotionType.FEED_LINEAR, 10.0, 0.0, 0.0, 300.0),
        ],
    )
    nc_path = reconstruct_nc_path(parse_result.motions)
    diff = compute_cam_nc_diff(prog.blocks, parse_result.motions, nc_path.segments)

    assert diff.tool_mismatch_count == 0


# ---------------------------------------------------------------------------
# LIVE_TEST_5 — WCS mismatch detection
# ---------------------------------------------------------------------------

def test_live_test_5_wcs_mismatch_detected():
    """LIVE_TEST_5: When NC WCS doesn't match CAM work offset ref,
    wcs_mismatch_count must be > 0."""
    # CAM expects WORK_OFFSET_1 (G54), NC text has G55
    nc_text = (
        "G21\nG90\n"
        "G55\n"             # WCS G55, but CAM expects G54
        "G0 X0 Y0 Z0\n"
        "G1 X10 F300\n"
    )
    parse_result = parse_nc_to_motions(
        nc_text, initial_x=0.0, initial_y=0.0, initial_z=0.0
    )
    prog = _program_with_wcs_and_motions(
        wcs_ref="WORK_OFFSET_1",    # expects G54
        motions=[
            (NCMotionType.RAPID_LINEAR, 0.0, 0.0, 0.0, None),
            (NCMotionType.FEED_LINEAR, 10.0, 0.0, 0.0, 300.0),
        ],
    )
    nc_path = reconstruct_nc_path(parse_result.motions)
    diff = compute_cam_nc_diff(prog.blocks, parse_result.motions, nc_path.segments)

    assert diff.wcs_mismatch_count > 0
    assert diff.is_dispatchable is False


def test_live_test_5_wcs_match_no_mismatch():
    """LIVE_TEST_5 inverse: G54 in both → no WCS mismatch."""
    nc_text = (
        "G21\nG90\n"
        "G54\n"
        "G0 X0 Y0 Z0\n"
        "G1 X10 F300\n"
    )
    parse_result = parse_nc_to_motions(
        nc_text, initial_x=0.0, initial_y=0.0, initial_z=0.0
    )
    prog = _program_with_wcs_and_motions(
        wcs_ref="WORK_OFFSET_1",    # G54
        motions=[
            (NCMotionType.RAPID_LINEAR, 0.0, 0.0, 0.0, None),
            (NCMotionType.FEED_LINEAR, 10.0, 0.0, 0.0, 300.0),
        ],
    )
    nc_path = reconstruct_nc_path(parse_result.motions)
    diff = compute_cam_nc_diff(prog.blocks, parse_result.motions, nc_path.segments)

    assert diff.wcs_mismatch_count == 0


# ---------------------------------------------------------------------------
# Deviation statistics
# ---------------------------------------------------------------------------

def test_mean_rms_deviation_computed():
    """mean and RMS position deviation must be explicitly computed, never hardcoded zero."""
    # Build a program and corrupt NC position to create a known deviation
    nc_text = (
        "G21\nG90\n"
        "G0 X0 Y0 Z0\n"
        "G1 X10.5 Y0 Z0 F400\n"   # 0.5 mm deviation from expected X=10
    )
    parse_result = parse_nc_to_motions(
        nc_text, initial_x=0.0, initial_y=0.0, initial_z=0.0
    )
    motions = [
        (NCMotionType.RAPID_LINEAR, 0.0, 0.0, 0.0, None),
        (NCMotionType.FEED_LINEAR, 10.0, 0.0, 0.0, 400.0),
    ]
    prog = _program_with_motions(motions)
    nc_path = reconstruct_nc_path(parse_result.motions)
    diff = compute_cam_nc_diff(prog.blocks, parse_result.motions, nc_path.segments)

    # 0 deviation for first (G0 X0 matches), 0.5 for second
    assert diff.max_position_deviation_mm == pytest.approx(0.5, abs=1e-4)
    assert diff.mean_position_deviation_mm > 0.0
    assert diff.rms_position_deviation_mm > 0.0
    # mean <= max
    assert diff.mean_position_deviation_mm <= diff.max_position_deviation_mm + 1e-9


def test_roundtrip_mean_rms_zero_on_identical():
    """mean and RMS must be zero on identical CAM→NC→parse roundtrip."""
    motions = [
        (NCMotionType.RAPID_LINEAR, 0.0, 0.0, 10.0, None),
        (NCMotionType.FEED_LINEAR, 10.0, 5.0, 0.0, 300.0),
    ]
    prog = _program_with_motions(motions)
    r = run_nc_roundtrip(RoundtripInput(program=prog, profile=GENERIC_ISO_TEST))
    assert r.mean_position_deviation_mm == pytest.approx(0.0, abs=1e-6)
    assert r.rms_position_deviation_mm == pytest.approx(0.0, abs=1e-6)


# ---------------------------------------------------------------------------
# Motion type mismatch
# ---------------------------------------------------------------------------

def test_motion_type_mismatch_rapid_vs_feed():
    """G1 in NC where CAM has G0 (RAPID_LINEAR) → motion_type_mismatch_count > 0."""
    nc_text = "G21\nG90\nG1 X0 Y0 Z10 F400\n"   # G1, but CAM sends G0
    parse_result = parse_nc_to_motions(
        nc_text, initial_x=0.0, initial_y=0.0, initial_z=0.0
    )
    motions = [(NCMotionType.RAPID_LINEAR, 0.0, 0.0, 10.0, None)]
    prog = _program_with_motions(motions)
    nc_path = reconstruct_nc_path(parse_result.motions)
    diff = compute_cam_nc_diff(prog.blocks, parse_result.motions, nc_path.segments)
    assert diff.motion_type_mismatch_count > 0
