"""Tests for backend/nc/renderer.py — deterministic NC text rendering."""
import pytest
from backend.nc.enums import NCMotionType, NCUnitMode, NCCoordinateMode, NCPlane
from backend.nc.ir import NCBlock, NCProgram
from backend.nc.postprocessor import GENERIC_ISO_TEST
from backend.nc.renderer import render_nc_program, RenderResult


def _program_with_blocks(blocks: list[NCBlock]) -> NCProgram:
    return NCProgram(
        program_number="TEST_001",
        unit_mode=NCUnitMode.MM,
        coordinate_mode=NCCoordinateMode.ABSOLUTE,
        blocks=blocks,
        post_profile_id=GENERIC_ISO_TEST.profile_id,
    )


def _motion_block(motion_type: str, x=0.0, y=0.0, z=0.0, feed=None) -> NCBlock:
    data = {"motion_type": motion_type, "x": x, "y": y, "z": z}
    if feed is not None:
        data["feed_rate"] = feed
    return NCBlock(elements=[{"kind": "motion", "data": data}])


# ============================================================================
# Safety invariants
# ============================================================================

def test_render_result_is_dispatchable_always_false():
    prog = _program_with_blocks([])
    r = render_nc_program(prog, GENERIC_ISO_TEST)
    assert r.is_dispatchable is False


def test_render_result_is_engineering_preview_always_true():
    prog = _program_with_blocks([])
    r = render_nc_program(prog, GENERIC_ISO_TEST)
    assert r.is_engineering_preview is True


def test_render_result_production_released_always_false():
    prog = _program_with_blocks([])
    r = render_nc_program(prog, GENERIC_ISO_TEST)
    assert r.production_released is False


# ============================================================================
# Motion rendering
# ============================================================================

def test_rapid_motion_renders_g0():
    block = _motion_block(NCMotionType.RAPID_LINEAR, x=10.0, y=20.0, z=5.0)
    prog = _program_with_blocks([block])
    r = render_nc_program(prog, GENERIC_ISO_TEST)
    assert "G0" in r.text
    assert "X10.000" in r.text
    assert "Y20.000" in r.text
    assert "Z5.000" in r.text


def test_feed_linear_renders_g1():
    block = _motion_block(NCMotionType.FEED_LINEAR, x=5.0, y=10.0, z=-3.0, feed=200.0)
    prog = _program_with_blocks([block])
    r = render_nc_program(prog, GENERIC_ISO_TEST)
    assert "G1" in r.text
    assert "F200.000" in r.text


def test_arc_cw_renders_g2_with_ijk():
    block = NCBlock(elements=[{"kind": "motion", "data": {
        "motion_type": NCMotionType.ARC_CW,
        "x": 10.0, "y": 0.0, "z": 0.0,
        "i": -5.0, "j": 0.0, "arc_mode": "CENTER_OFFSET",
        "feed_rate": 150.0,
    }}])
    prog = _program_with_blocks([block])
    r = render_nc_program(prog, GENERIC_ISO_TEST)
    assert "G2" in r.text
    assert "I-5.000" in r.text


def test_rapid_no_feed_in_output():
    block = _motion_block(NCMotionType.RAPID_LINEAR, x=0.0, y=0.0, z=10.0)
    prog = _program_with_blocks([block])
    r = render_nc_program(prog, GENERIC_ISO_TEST)
    # Rapid moves should not have feed rate
    assert "F" not in r.text.split("Z10.000")[-1].split("\n")[0]


def test_multiple_motion_blocks():
    blocks = [
        _motion_block(NCMotionType.RAPID_LINEAR, x=0.0, y=0.0, z=10.0),
        _motion_block(NCMotionType.FEED_LINEAR, x=5.0, y=5.0, z=0.0, feed=100.0),
        _motion_block(NCMotionType.RAPID_LINEAR, x=0.0, y=0.0, z=10.0),
    ]
    prog = _program_with_blocks(blocks)
    r = render_nc_program(prog, GENERIC_ISO_TEST)
    assert r.line_count >= 3


# ============================================================================
# Non-motion elements
# ============================================================================

def test_spindle_command_renders_s_and_m3():
    block = NCBlock(elements=[{"kind": "spindle_command", "data": {"direction": "CW", "rpm": 3000.0}}])
    prog = _program_with_blocks([block])
    r = render_nc_program(prog, GENERIC_ISO_TEST)
    assert "S3000" in r.text
    assert "M3" in r.text


def test_tool_change_renders_t1m6():
    block = NCBlock(elements=[{"kind": "tool_change", "data": {"tool_number": 1}}])
    prog = _program_with_blocks([block])
    r = render_nc_program(prog, GENERIC_ISO_TEST)
    assert "T1M6" in r.text


def test_coolant_flood_renders_m8():
    block = NCBlock(elements=[{"kind": "coolant_command", "data": {"mode": "FLOOD"}}])
    prog = _program_with_blocks([block])
    r = render_nc_program(prog, GENERIC_ISO_TEST)
    assert "M8" in r.text


def test_coolant_off_renders_m9():
    block = NCBlock(elements=[{"kind": "coolant_command", "data": {"mode": "OFF"}}])
    prog = _program_with_blocks([block])
    r = render_nc_program(prog, GENERIC_ISO_TEST)
    assert "M9" in r.text


def test_unit_declaration_mm_renders_g21():
    block = NCBlock(elements=[{"kind": "unit_declaration", "data": {"unit": "MM"}}])
    prog = _program_with_blocks([block])
    r = render_nc_program(prog, GENERIC_ISO_TEST)
    assert "G21" in r.text


def test_plane_declaration_renders_g17():
    block = NCBlock(elements=[{"kind": "plane_declaration", "data": {"plane": "XY"}}])
    prog = _program_with_blocks([block])
    r = render_nc_program(prog, GENERIC_ISO_TEST)
    assert "G17" in r.text


def test_coordinate_mode_absolute_renders_g90():
    block = NCBlock(elements=[{"kind": "coordinate_mode_declaration", "data": {"mode": "ABSOLUTE"}}])
    prog = _program_with_blocks([block])
    r = render_nc_program(prog, GENERIC_ISO_TEST)
    assert "G90" in r.text


def test_program_end_renders_m30():
    block = NCBlock(elements=[{"kind": "program_end", "data": {}}])
    prog = _program_with_blocks([block])
    r = render_nc_program(prog, GENERIC_ISO_TEST)
    assert "M30" in r.text


# ============================================================================
# Safety warnings in output
# ============================================================================

def test_safety_warnings_appear_as_comments():
    prog = _program_with_blocks([])
    r = render_nc_program(prog, GENERIC_ISO_TEST)
    assert "OFFLINE VALIDATION REQUIRED" in r.text


def test_line_count_matches_actual_lines():
    block = _motion_block(NCMotionType.FEED_LINEAR, x=1.0, y=2.0, z=3.0, feed=50.0)
    prog = _program_with_blocks([block])
    r = render_nc_program(prog, GENERIC_ISO_TEST)
    assert r.line_count == len(r.text.splitlines())
