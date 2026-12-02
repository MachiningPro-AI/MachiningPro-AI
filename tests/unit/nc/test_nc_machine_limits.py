"""
NC Machine Limit Verification tests — Phase L of beta.8 Part 3.

PHASE_L_REACHABLE=PASS
PHASE_L_OVERTRAVEL=FAIL_WITH_VIOLATION_DETAILS
SAFETY_INVARIANTS_PRESERVED=YES
FABRICATED_LIMIT_DATA=NO
"""

from __future__ import annotations

import pytest

from backend.nc.machine_limits import (
    NcMachineLimitResult,
    check_nc_machine_limits,
)
from backend.nc.reconstruct import ReconstructedNCSegment
from backend.verification.machine_kinematics import AxisLimit


# ---------------------------------------------------------------------------
# Shared fixtures
# ---------------------------------------------------------------------------

def _seg(seq: int, start: tuple, end: tuple, nc_line: int = 1) -> ReconstructedNCSegment:
    return ReconstructedNCSegment(
        sequence=seq,
        nc_line=nc_line,
        source_text=f"G1 X{end[0]} Y{end[1]} Z{end[2]}",
        motion_code="G1",
        is_rapid=False,
        is_arc=False,
        start=start,
        end=end,
    )


_STANDARD_LIMITS = [
    AxisLimit("X", -300.0, 300.0, source="CATALOG"),
    AxisLimit("Y", -200.0, 200.0, source="CATALOG"),
    AxisLimit("Z", -400.0, 0.0, source="CATALOG"),
]


# ---------------------------------------------------------------------------
# Phase L — Reachable case: PASS
# ---------------------------------------------------------------------------

class TestReachableCase:
    def test_all_within_limits_returns_pass(self):
        segs = [
            _seg(1, (0.0, 0.0, 0.0), (100.0, 50.0, -10.0)),
            _seg(2, (100.0, 50.0, -10.0), (-50.0, -80.0, -150.0)),
            _seg(3, (-50.0, -80.0, -150.0), (0.0, 0.0, 0.0)),
        ]
        result = check_nc_machine_limits(segs, _STANDARD_LIMITS, "TEST_MACHINE_01")
        assert result.status == "PASS"
        assert len(result.violations) == 0
        assert result.segments_checked == 3
        assert result.machine_id == "TEST_MACHINE_01"

    def test_on_boundary_is_pass(self):
        segs = [
            _seg(1, (0.0, 0.0, 0.0), (300.0, 200.0, 0.0)),
            _seg(2, (300.0, 200.0, 0.0), (-300.0, -200.0, -400.0)),
        ]
        result = check_nc_machine_limits(segs, _STANDARD_LIMITS)
        assert result.status == "PASS"
        assert len(result.violations) == 0

    def test_safety_invariants_always_set(self):
        segs = [_seg(1, (0.0, 0.0, 0.0), (10.0, 10.0, -10.0))]
        result = check_nc_machine_limits(segs, _STANDARD_LIMITS)
        assert result.is_dispatchable is False
        assert result.nc_file_executed is False
        assert result.nc_machine_limit_verification_can_approve_production is False

    def test_z_max_zero_boundary(self):
        segs = [_seg(1, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0))]
        result = check_nc_machine_limits(segs, _STANDARD_LIMITS)
        assert result.status == "PASS"


# ---------------------------------------------------------------------------
# Phase L — Overtravel case: FAIL with violation details
# ---------------------------------------------------------------------------

class TestOvertravelCase:
    def test_x_overtravel_returns_fail(self):
        segs = [
            _seg(1, (0.0, 0.0, 0.0), (350.0, 0.0, -10.0), nc_line=5),
        ]
        result = check_nc_machine_limits(segs, _STANDARD_LIMITS, "TEST_OVERTRAVEL_01")
        assert result.status == "FAIL"
        assert len(result.violations) >= 1
        v = next(v for v in result.violations if v.axis == "X")
        assert v.command_value == pytest.approx(350.0)
        assert v.limit_max == pytest.approx(300.0)
        assert v.excess == pytest.approx(50.0)
        assert v.nc_line == 5
        assert v.sequence == 1

    def test_y_negative_overtravel(self):
        segs = [
            _seg(1, (0.0, 0.0, 0.0), (0.0, -250.0, -10.0), nc_line=10),
        ]
        result = check_nc_machine_limits(segs, _STANDARD_LIMITS)
        assert result.status == "FAIL"
        v = next(v for v in result.violations if v.axis == "Y")
        assert v.command_value == pytest.approx(-250.0)
        assert v.limit_min == pytest.approx(-200.0)
        assert v.excess == pytest.approx(50.0)

    def test_z_positive_overtravel(self):
        segs = [
            _seg(1, (0.0, 0.0, 0.0), (0.0, 0.0, 10.0), nc_line=3),
        ]
        result = check_nc_machine_limits(segs, _STANDARD_LIMITS)
        assert result.status == "FAIL"
        v = next(v for v in result.violations if v.axis == "Z")
        assert v.command_value == pytest.approx(10.0)
        assert v.limit_max == pytest.approx(0.0)
        assert v.excess == pytest.approx(10.0)

    def test_violation_includes_required_fields(self):
        segs = [_seg(2, (0.0, 0.0, 0.0), (500.0, 300.0, -10.0), nc_line=7)]
        result = check_nc_machine_limits(segs, _STANDARD_LIMITS)
        assert result.status == "FAIL"
        for v in result.violations:
            assert v.axis in ("X", "Y", "Z")
            assert isinstance(v.command_value, float)
            assert isinstance(v.limit_min, float)
            assert isinstance(v.limit_max, float)
            assert v.excess > 0.0
            assert isinstance(v.nc_line, int)
            assert isinstance(v.sequence, int)

    def test_overtravel_safety_invariants_still_set(self):
        segs = [_seg(1, (0.0, 0.0, 0.0), (1000.0, 0.0, 0.0))]
        result = check_nc_machine_limits(segs, _STANDARD_LIMITS)
        assert result.status == "FAIL"
        assert result.is_dispatchable is False
        assert result.nc_file_executed is False
        assert result.nc_machine_limit_verification_can_approve_production is False


# ---------------------------------------------------------------------------
# Fail-closed: missing data
# ---------------------------------------------------------------------------

class TestFailClosed:
    def test_no_axis_limits_returns_not_performed(self):
        segs = [_seg(1, (0.0, 0.0, 0.0), (10.0, 0.0, 0.0))]
        result = check_nc_machine_limits(segs, [])
        assert result.status == "NOT_PERFORMED"
        assert len(result.violations) == 0
        assert any("NO_AXIS_LIMITS" in lim for lim in result.limitations)

    def test_no_segments_returns_not_performed(self):
        result = check_nc_machine_limits([], _STANDARD_LIMITS)
        assert result.status == "NOT_PERFORMED"
        assert any("NO_NC_SEGMENTS" in lim for lim in result.limitations)

    def test_no_xyz_limits_returns_not_performed(self):
        rotary_only = [AxisLimit("A", -90.0, 90.0, source="CATALOG")]
        segs = [_seg(1, (0.0, 0.0, 0.0), (10.0, 0.0, 0.0))]
        result = check_nc_machine_limits(segs, rotary_only)
        assert result.status == "NOT_PERFORMED"
        assert any("NO_XYZ_AXIS_LIMITS" in lim for lim in result.limitations)

    def test_axes_checked_reported(self):
        segs = [_seg(1, (0.0, 0.0, 0.0), (10.0, 0.0, -5.0))]
        result = check_nc_machine_limits(segs, _STANDARD_LIMITS)
        assert set(result.axes_checked) == {"X", "Y", "Z"}

    def test_partial_limits_checks_available_axes(self):
        x_only = [AxisLimit("X", -100.0, 100.0, source="CATALOG")]
        segs = [_seg(1, (0.0, 0.0, 0.0), (200.0, 500.0, -1000.0))]
        result = check_nc_machine_limits(segs, x_only)
        assert result.status == "FAIL"
        v = next(v for v in result.violations if v.axis == "X")
        assert v.excess > 0
        # Y and Z violations not reported since no limits defined for them
        assert all(v.axis == "X" for v in result.violations)
