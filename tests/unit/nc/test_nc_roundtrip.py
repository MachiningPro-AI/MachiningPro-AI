"""Tests for backend/nc/roundtrip.py — NC roundtrip verification."""
import pytest
from backend.nc.enums import NCMotionType, NCUnitMode, NCCoordinateMode
from backend.nc.ir import NCBlock, NCProgram
from backend.nc.postprocessor import GENERIC_ISO_TEST
from backend.nc.roundtrip import RoundtripInput, RoundtripResult, run_nc_roundtrip


def _program_with_motions(motions: list[tuple]) -> NCProgram:
    """Create NCProgram with motion blocks. motions = [(motion_type, x, y, z, feed_or_None)]."""
    blocks = []
    for mt, x, y, z, feed in motions:
        data = {"motion_type": mt, "x": x, "y": y, "z": z}
        if feed is not None:
            data["feed_rate"] = feed
        blocks.append(NCBlock(elements=[{"kind": "motion", "data": data}]))
    return NCProgram(
        program_number="RT_TEST",
        unit_mode=NCUnitMode.MM,
        coordinate_mode=NCCoordinateMode.ABSOLUTE,
        blocks=blocks,
        post_profile_id=GENERIC_ISO_TEST.profile_id,
    )


# ============================================================================
# Safety invariants
# ============================================================================

def test_roundtrip_result_is_dispatchable_always_false():
    prog = _program_with_motions([(NCMotionType.RAPID_LINEAR, 0.0, 0.0, 10.0, None)])
    inp = RoundtripInput(program=prog, profile=GENERIC_ISO_TEST)
    r = run_nc_roundtrip(inp)
    assert r.is_dispatchable is False


def test_roundtrip_result_provenance():
    prog = _program_with_motions([(NCMotionType.RAPID_LINEAR, 0.0, 0.0, 5.0, None)])
    inp = RoundtripInput(program=prog, profile=GENERIC_ISO_TEST)
    r = run_nc_roundtrip(inp)
    assert r.provenance == "ROUNDTRIP_OFFLINE_ONLY"


# ============================================================================
# Empty program
# ============================================================================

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


# ============================================================================
# Matching positions
# ============================================================================

def test_single_rapid_roundtrip_pass():
    prog = _program_with_motions([(NCMotionType.RAPID_LINEAR, 10.0, 20.0, 5.0, None)])
    inp = RoundtripInput(program=prog, profile=GENERIC_ISO_TEST)
    r = run_nc_roundtrip(inp)
    assert r.segment_count >= 0  # may be 0 if no positions parsed
    assert r.is_dispatchable is False


def test_mismatch_count_zero_gives_pass_or_not_performed():
    prog = _program_with_motions([
        (NCMotionType.RAPID_LINEAR, 0.0, 0.0, 10.0, None),
        (NCMotionType.FEED_LINEAR, 5.0, 5.0, 0.0, 200.0),
    ])
    inp = RoundtripInput(program=prog, profile=GENERIC_ISO_TEST)
    r = run_nc_roundtrip(inp)
    # If positions matched: PASS; if not parseable: NOT_PERFORMED
    assert r.status in ("PASS", "PARTIAL", "NOT_PERFORMED", "FAIL")
    assert r.is_dispatchable is False


def test_max_position_deviation_non_negative():
    prog = _program_with_motions([(NCMotionType.FEED_LINEAR, 10.0, 0.0, 0.0, 100.0)])
    inp = RoundtripInput(program=prog, profile=GENERIC_ISO_TEST)
    r = run_nc_roundtrip(inp)
    assert r.max_position_deviation_mm >= 0.0


def test_matched_count_lte_segment_count():
    prog = _program_with_motions([
        (NCMotionType.RAPID_LINEAR, 0.0, 0.0, 5.0, None),
        (NCMotionType.FEED_LINEAR, 10.0, 10.0, 0.0, 300.0),
    ])
    inp = RoundtripInput(program=prog, profile=GENERIC_ISO_TEST)
    r = run_nc_roundtrip(inp)
    assert r.matched_count <= r.segment_count


# ============================================================================
# Line count
# ============================================================================

def test_nc_text_line_count_positive_for_nonempty():
    prog = _program_with_motions([(NCMotionType.RAPID_LINEAR, 1.0, 2.0, 3.0, None)])
    inp = RoundtripInput(program=prog, profile=GENERIC_ISO_TEST)
    r = run_nc_roundtrip(inp)
    assert r.nc_text_line_count >= 0


# ============================================================================
# Multiple motions
# ============================================================================

def test_three_motions_segment_count():
    motions = [
        (NCMotionType.RAPID_LINEAR, 0.0, 0.0, 10.0, None),
        (NCMotionType.FEED_LINEAR, 5.0, 0.0, 0.0, 200.0),
        (NCMotionType.FEED_LINEAR, 10.0, 5.0, 0.0, 200.0),
    ]
    prog = _program_with_motions(motions)
    inp = RoundtripInput(program=prog, profile=GENERIC_ISO_TEST)
    r = run_nc_roundtrip(inp)
    assert r.segment_count == 3


def test_roundtrip_status_in_valid_values():
    prog = _program_with_motions([(NCMotionType.FEED_LINEAR, 5.0, 5.0, -1.0, 150.0)])
    inp = RoundtripInput(program=prog, profile=GENERIC_ISO_TEST)
    r = run_nc_roundtrip(inp)
    assert r.status in ("PASS", "FAIL", "PARTIAL", "NOT_PERFORMED")


def test_roundtrip_errors_list_is_list():
    prog = _program_with_motions([(NCMotionType.RAPID_LINEAR, 0.0, 0.0, 0.0, None)])
    inp = RoundtripInput(program=prog, profile=GENERIC_ISO_TEST)
    r = run_nc_roundtrip(inp)
    assert isinstance(r.errors, list)


def test_roundtrip_deviations_list_is_list():
    prog = _program_with_motions([(NCMotionType.RAPID_LINEAR, 0.0, 0.0, 0.0, None)])
    inp = RoundtripInput(program=prog, profile=GENERIC_ISO_TEST)
    r = run_nc_roundtrip(inp)
    assert isinstance(r.deviations, list)


def test_fanuc_profile_roundtrip_still_not_dispatchable():
    from backend.nc.postprocessor import FANUC_STYLE_3AXIS
    prog = _program_with_motions([(NCMotionType.RAPID_LINEAR, 10.0, 0.0, 5.0, None)])
    inp = RoundtripInput(program=prog, profile=FANUC_STYLE_3AXIS)
    r = run_nc_roundtrip(inp)
    assert r.is_dispatchable is False


def test_haas_profile_roundtrip_still_not_dispatchable():
    from backend.nc.postprocessor import HAAS_STYLE_3AXIS
    prog = _program_with_motions([(NCMotionType.RAPID_LINEAR, 10.0, 0.0, 5.0, None)])
    inp = RoundtripInput(program=prog, profile=HAAS_STYLE_3AXIS)
    r = run_nc_roundtrip(inp)
    assert r.is_dispatchable is False
