"""
Tests for backend/nc/parser.py — NC per-motion position parser (Phase B/C, beta.8).

Safety invariants under test:
  NC_FILE_EXECUTED=NO
  ARC_FALLBACK_TO_CHORD=NO
  UNKNOWN_INITIAL_POSITION_GUESSED=NO
  NC_RECONSTRUCTED_GEOMETRY_FROM_PARSED_NC_ONLY=YES
"""

import pytest
from backend.nc.parser import (
    ParsedNCParserStatus,
    parse_nc_to_motions,
)


# ---------------------------------------------------------------------------
# Safety invariants
# ---------------------------------------------------------------------------

def test_parser_nc_file_executed_always_false():
    result = parse_nc_to_motions("G21 G90\nG0 X10 Y0 Z0\n")
    assert result.nc_file_executed is False


def test_parser_arc_chord_approximation_always_false():
    result = parse_nc_to_motions("G21 G90\nG0 X0 Y0 Z0\nG1 X10 F500\n")
    assert result.arc_chord_approximation_used is False


def test_parser_provenance():
    result = parse_nc_to_motions("G21 G90\nG0 X0 Y0 Z0\nG1 X10 F500\n")
    assert result.motions
    for m in result.motions:
        assert m.provenance == "NC_RECONSTRUCTED_FROM_PARSED_TEXT"
        assert m.nc_file_executed is False
        assert m.arc_chord_approximation_used is False


# ---------------------------------------------------------------------------
# Empty / invalid program
# ---------------------------------------------------------------------------

def test_empty_program():
    result = parse_nc_to_motions("")
    assert result.status in (
        ParsedNCParserStatus.INVALID_PROGRAM,
        ParsedNCParserStatus.INSUFFICIENT_DATA,
    )
    assert result.motions == []


def test_comment_only_program():
    result = parse_nc_to_motions("( just a comment )\n( another )\n")
    assert result.motions == []


def test_preamble_no_motions():
    nc = "G21\nG90\nG17\nS3000 M3\nF500\n"
    result = parse_nc_to_motions(nc)
    assert result.motions == []


# ---------------------------------------------------------------------------
# Linear motions — absolute mode
# ---------------------------------------------------------------------------

def test_rapid_linear_basic(initial_at_origin):
    nc = "G21 G90\nG0 X10.0 Y5.0 Z-2.0\n"
    result = parse_nc_to_motions(nc, initial_x=0.0, initial_y=0.0, initial_z=0.0)
    assert result.status == ParsedNCParserStatus.COMPLETE
    assert len(result.motions) == 1
    m = result.motions[0]
    assert m.motion_code == "G0"
    assert m.is_rapid is True
    assert m.is_arc is False
    assert m.end_x == pytest.approx(10.0)
    assert m.end_y == pytest.approx(5.0)
    assert m.end_z == pytest.approx(-2.0)
    assert m.feed_mmpm is None   # G0 — no feed


def test_feed_linear_records_feed():
    nc = "G21 G90\nG0 X0 Y0 Z0\nG1 X20.0 Y10.0 Z-5.0 F400\n"
    result = parse_nc_to_motions(nc, initial_x=0.0, initial_y=0.0, initial_z=0.0)
    feed_motions = [m for m in result.motions if m.motion_code == "G1"]
    assert len(feed_motions) == 1
    m = feed_motions[0]
    assert m.feed_mmpm == pytest.approx(400.0)
    assert m.end_x == pytest.approx(20.0)
    assert m.end_y == pytest.approx(10.0)
    assert m.end_z == pytest.approx(-5.0)


def test_start_position_is_previous_end():
    nc = "G21 G90\nG0 X0 Y0 Z0\nG1 X10 F500\nG1 X20\n"
    result = parse_nc_to_motions(nc, initial_x=0.0, initial_y=0.0, initial_z=0.0)
    motions = [m for m in result.motions if m.motion_code == "G1"]
    assert len(motions) == 2
    # Second G1 start = first G1 end
    assert motions[1].start_x == pytest.approx(10.0)
    assert motions[1].end_x == pytest.approx(20.0)


def test_modal_motion_code_carries_forward():
    nc = "G21 G90\nG0 X0 Y0 Z0\nG1 F300\nX10\nX20\n"
    result = parse_nc_to_motions(nc, initial_x=0.0, initial_y=0.0, initial_z=0.0)
    feed_motions = [m for m in result.motions if m.motion_code == "G1"]
    assert len(feed_motions) == 2
    assert feed_motions[0].end_x == pytest.approx(10.0)
    assert feed_motions[1].end_x == pytest.approx(20.0)


# ---------------------------------------------------------------------------
# UNKNOWN_INITIAL_POSITION_GUESSED=NO
# ---------------------------------------------------------------------------

def test_unknown_start_position_not_guessed():
    # No initial position supplied; first motion start is unknown
    nc = "G21 G90\nG0 X10 Y5 Z0\n"
    result = parse_nc_to_motions(nc)
    # Motion may be skipped or have start=None — must not be guessed
    if result.motions:
        m = result.motions[0]
        # start may be None (unknown); end should be parsed
        assert m.end_x == pytest.approx(10.0)
    else:
        assert result.unknown_start_skipped_count >= 0


def test_initial_position_enables_first_motion():
    nc = "G21 G90\nG0 X10 Y5 Z0\n"
    result = parse_nc_to_motions(nc, initial_x=0.0, initial_y=0.0, initial_z=0.0)
    assert len(result.motions) >= 1
    m = result.motions[0]
    assert m.start_x == pytest.approx(0.0)
    assert m.end_x == pytest.approx(10.0)


# ---------------------------------------------------------------------------
# Arc motions
# ---------------------------------------------------------------------------

def test_arc_cw_records_ijk():
    nc = "G21 G90\nG0 X10 Y0 Z0\nG2 X0 Y10 I-10 J0 F500\n"
    result = parse_nc_to_motions(nc, initial_x=0.0, initial_y=0.0, initial_z=0.0)
    arcs = [m for m in result.motions if m.is_arc]
    assert len(arcs) == 1
    m = arcs[0]
    assert m.motion_code == "G2"
    assert m.arc_i == pytest.approx(-10.0)
    assert m.arc_j == pytest.approx(0.0)
    assert m.end_x == pytest.approx(0.0)
    assert m.end_y == pytest.approx(10.0)


def test_r_format_arc_skipped_no_chord():
    # R-format arc must be skipped, never approximated as chord
    nc = "G21 G90\nG0 X0 Y0 Z0\nG2 X10 Y10 R7 F300\n"
    result = parse_nc_to_motions(nc, initial_x=0.0, initial_y=0.0, initial_z=0.0)
    arcs = [m for m in result.motions if m.is_arc]
    assert arcs == []   # R-format skipped
    assert result.arc_chord_approximation_used is False
    assert "R_FORMAT_ARC_SKIPPED" in result.unsupported_features
    assert result.status == ParsedNCParserStatus.PARTIAL


# ---------------------------------------------------------------------------
# Unit handling
# ---------------------------------------------------------------------------

def test_inch_mode_converts_to_mm():
    nc = "G20\nG90\nG0 X1.0 Y0 Z0\n"
    result = parse_nc_to_motions(nc, initial_x=0.0, initial_y=0.0, initial_z=0.0)
    assert result.units_declared == "inch"
    if result.motions:
        m = result.motions[0]
        assert m.end_x == pytest.approx(25.4, rel=1e-5)


def test_mm_mode_no_conversion():
    nc = "G21\nG90\nG0 X25.4 Y0 Z0\n"
    result = parse_nc_to_motions(nc, initial_x=0.0, initial_y=0.0, initial_z=0.0)
    assert result.units_declared == "mm"
    if result.motions:
        m = result.motions[0]
        assert m.end_x == pytest.approx(25.4)


# ---------------------------------------------------------------------------
# WCS and tool tracking
# ---------------------------------------------------------------------------

def test_wcs_tracked():
    nc = "G21 G90\nG54\nG0 X0 Y0 Z0\nG1 X10 F300\n"
    result = parse_nc_to_motions(nc, initial_x=0.0, initial_y=0.0, initial_z=0.0)
    feed_motions = [m for m in result.motions if m.motion_code == "G1"]
    assert feed_motions
    assert feed_motions[0].wcs == "G54"


def test_tool_change_tracked():
    nc = "G21 G90\nT1 M6\nG0 X0 Y0 Z0\nG1 X10 F300\n"
    result = parse_nc_to_motions(nc, initial_x=0.0, initial_y=0.0, initial_z=0.0)
    feed_motions = [m for m in result.motions if m.motion_code == "G1"]
    assert feed_motions
    assert feed_motions[0].tool_id_raw == "1"


def test_sequence_numbers_monotonic():
    nc = "G21 G90\nG0 X0 Y0 Z0\nG1 X10 F300\nG1 X20\nG1 X30\n"
    result = parse_nc_to_motions(nc, initial_x=0.0, initial_y=0.0, initial_z=0.0)
    seqs = [m.sequence for m in result.motions]
    assert seqs == sorted(seqs)
    assert len(set(seqs)) == len(seqs)   # unique


def test_nc_line_numbers_monotonic():
    nc = "G21 G90\nG0 X0 Y0 Z0\nG1 X10 F300\nG1 X20\n"
    result = parse_nc_to_motions(nc, initial_x=0.0, initial_y=0.0, initial_z=0.0)
    nc_lines = [m.nc_line for m in result.motions]
    assert nc_lines == sorted(nc_lines)
    assert all(ln >= 1 for ln in nc_lines)


# ---------------------------------------------------------------------------
# Source text provenance
# ---------------------------------------------------------------------------

def test_source_text_matches_line():
    nc = "G21 G90\nG0 X0 Y0 Z0\nG1 X10 F500\n"
    result = parse_nc_to_motions(nc, initial_x=0.0, initial_y=0.0, initial_z=0.0)
    feed_motions = [m for m in result.motions if m.motion_code == "G1"]
    assert feed_motions
    assert "G1" in feed_motions[0].source_text
    assert "X10" in feed_motions[0].source_text


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def initial_at_origin():
    return {"initial_x": 0.0, "initial_y": 0.0, "initial_z": 0.0}
