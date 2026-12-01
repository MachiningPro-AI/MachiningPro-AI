"""
Tests for backend/nc/reconstruct.py — NC 3D path reconstruction (Phase D, beta.8).

Safety invariants under test:
  NC_RECONSTRUCTED_GEOMETRY_FROM_PARSED_NC_ONLY=YES
  ARC_FALLBACK_TO_CHORD=NO
  NC_FILE_EXECUTED=NO
"""

import math
import pytest
from backend.nc.parser import parse_nc_to_motions
from backend.nc.reconstruct import reconstruct_nc_path


# ---------------------------------------------------------------------------
# Safety invariants
# ---------------------------------------------------------------------------

def test_reconstruction_provenance():
    result = parse_nc_to_motions(
        "G21 G90\nG0 X0 Y0 Z0\nG1 X10 F500\n",
        initial_x=0.0, initial_y=0.0, initial_z=0.0,
    )
    path = reconstruct_nc_path(result.motions)
    for seg in path.segments:
        assert seg.provenance == "NC_RECONSTRUCTED_FROM_PARSED_TEXT"
        assert seg.nc_file_executed is False
        assert seg.arc_chord_approximation_used is False


def test_nc_reconstructed_from_parsed_nc_only():
    result = parse_nc_to_motions(
        "G21 G90\nG0 X0 Y0 Z0\nG1 X10 F500\n",
        initial_x=0.0, initial_y=0.0, initial_z=0.0,
    )
    path = reconstruct_nc_path(result.motions)
    assert path.nc_file_executed is False
    assert path.arc_chord_approximation_used is False
    assert path.provenance == "NC_RECONSTRUCTED_FROM_PARSED_TEXT"


# ---------------------------------------------------------------------------
# Linear segment reconstruction
# ---------------------------------------------------------------------------

def test_linear_segment_start_end():
    result = parse_nc_to_motions(
        "G21 G90\nG0 X0 Y0 Z0\nG1 X10 Y5 Z-2 F400\n",
        initial_x=0.0, initial_y=0.0, initial_z=0.0,
    )
    path = reconstruct_nc_path(result.motions)
    feed_segs = [s for s in path.segments if s.motion_code == "G1"]
    assert feed_segs
    s = feed_segs[0]
    assert s.start == pytest.approx((0.0, 0.0, 0.0))
    assert s.end == pytest.approx((10.0, 5.0, -2.0))
    assert s.arc_center is None
    assert s.arc_radius is None
    assert s.arc_fidelity is None


def test_rapid_segment_no_arc_fields():
    result = parse_nc_to_motions(
        "G21 G90\nG0 X5 Y5 Z5\n",
        initial_x=0.0, initial_y=0.0, initial_z=0.0,
    )
    path = reconstruct_nc_path(result.motions)
    rapids = [s for s in path.segments if s.is_rapid]
    assert rapids
    s = rapids[0]
    assert s.arc_center is None
    assert s.arc_plane is None


# ---------------------------------------------------------------------------
# Arc segment reconstruction
# ---------------------------------------------------------------------------

def test_arc_center_computed_from_ijk():
    # G2 quarter circle in XY plane: start(10,0,0), end(0,10,0), I=-10 J=0
    # center = start + (I,J,K) = (10+(-10), 0+0, 0+0) = (0,0,0)
    nc = "G21 G90\nG0 X10 Y0 Z0\nG2 X0 Y10 I-10 J0 F500\n"
    result = parse_nc_to_motions(nc, initial_x=0.0, initial_y=0.0, initial_z=0.0)
    path = reconstruct_nc_path(result.motions)
    arcs = [s for s in path.segments if s.is_arc]
    assert arcs
    s = arcs[0]
    assert s.arc_center is not None
    assert s.arc_center == pytest.approx((0.0, 0.0, 0.0), abs=1e-6)
    assert s.arc_radius == pytest.approx(10.0, rel=1e-5)
    assert s.arc_fidelity == "EXACT"
    assert s.arc_plane == "G17"


def test_arc_radius_computed_correctly():
    # 90-degree arc of radius 5: start(5,0,0) → end(0,5,0), I=-5 J=0
    nc = "G21 G90\nG0 X5 Y0 Z0\nG2 X0 Y5 I-5 J0 F300\n"
    result = parse_nc_to_motions(nc, initial_x=0.0, initial_y=0.0, initial_z=0.0)
    path = reconstruct_nc_path(result.motions)
    arcs = [s for s in path.segments if s.is_arc]
    assert arcs
    assert arcs[0].arc_radius == pytest.approx(5.0, rel=1e-4)


def test_arc_missing_ijk_skipped_not_approximated():
    # Arc with no IJK — center indeterminate, skip (ARC_FALLBACK_TO_CHORD=NO)
    nc = "G21 G90\nG0 X0 Y0 Z0\nG2 X10 Y10 F500\n"
    result = parse_nc_to_motions(nc, initial_x=0.0, initial_y=0.0, initial_z=0.0)
    path = reconstruct_nc_path(result.motions)
    arcs = [s for s in path.segments if s.is_arc]
    if arcs:
        # If segment was recorded (parser didn't skip entirely), center must be None
        for a in arcs:
            assert a.arc_center is None
            assert a.arc_fidelity is None
    # Path must report skip, not approximation
    assert path.arc_chord_approximation_used is False


# ---------------------------------------------------------------------------
# Segment sequence integrity
# ---------------------------------------------------------------------------

def test_segment_count_matches_motions():
    nc = "G21 G90\nG0 X0 Y0 Z0\nG1 X10 F400\nG1 X20\nG1 X30\n"
    result = parse_nc_to_motions(nc, initial_x=0.0, initial_y=0.0, initial_z=0.0)
    path = reconstruct_nc_path(result.motions)
    assert len(path.segments) == len(result.motions)


def test_segment_sequence_numbers_match_motions():
    nc = "G21 G90\nG0 X0 Y0 Z0\nG1 X10 F400\nG1 X20\n"
    result = parse_nc_to_motions(nc, initial_x=0.0, initial_y=0.0, initial_z=0.0)
    path = reconstruct_nc_path(result.motions)
    for m, s in zip(result.motions, path.segments):
        assert m.sequence == s.sequence
        assert m.nc_line == s.nc_line
