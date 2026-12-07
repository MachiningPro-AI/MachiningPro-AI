"""
Phase D/E/F/G/H/J/K — Kinematic chain tests.

Covers:
  Phase D  — KinematicChainConfig construction
  Phase E  — Forward kinematics (all 7 topologies)
  Phase F/G — Inverse kinematics (3-axis SOLVED, 4-axis, 5-axis PARTIAL)
  Phase H  — Rotary axis limit verification
  Phase J  — Singularity detection
  Phase K  — Kinematic continuity
"""

import math

import pytest

from backend.verification.kinematic_chain import (
    FULL_5AXIS_PRODUCTION_VERIFICATION,
    IkStatus,
    KinematicAxisEntry,
    KinematicChainConfig,
    KinematicTopology,
    SingularityStatus,
    check_kinematic_continuity,
    check_rotary_limits,
    check_singularity,
    compute_forward_kinematics,
    solve_inverse_kinematics,
)

# ---------------------------------------------------------------------------
# Safety invariant
# ---------------------------------------------------------------------------

class TestSafetyInvariant:
    def test_full_5axis_production_verification_is_false(self):
        assert FULL_5AXIS_PRODUCTION_VERIFICATION is False


# ---------------------------------------------------------------------------
# Phase D — KinematicChainConfig
# ---------------------------------------------------------------------------

class TestKinematicChainConfig:
    def _make_xyz_chain(self) -> KinematicChainConfig:
        return KinematicChainConfig(
            machine_id="TEST-XYZ",
            topology=KinematicTopology.XYZ,
            axes=[
                KinematicAxisEntry(
                    label="X", axis_type="LINEAR",
                    limit_min=0.0, limit_max=600.0, source="CATALOG", test_only=True),
                KinematicAxisEntry(
                    label="Y", axis_type="LINEAR",
                    limit_min=0.0, limit_max=400.0, source="CATALOG", test_only=True),
                KinematicAxisEntry(
                    label="Z", axis_type="LINEAR",
                    limit_min=-400.0, limit_max=0.0, source="CATALOG", test_only=True),
            ],
            test_only=True,
        )

    def test_topology_stored(self):
        c = self._make_xyz_chain()
        assert c.topology == KinematicTopology.XYZ

    def test_has_no_rotary_axes(self):
        c = self._make_xyz_chain()
        assert not c.has_rotary_axes

    def test_linear_axes_count(self):
        c = self._make_xyz_chain()
        assert len(c.linear_axes) == 3

    def test_rotary_axes_empty_for_xyz(self):
        c = self._make_xyz_chain()
        assert c.rotary_axes == []

    def test_4axis_has_rotary(self):
        c = KinematicChainConfig(
            machine_id="TEST-4A",
            topology=KinematicTopology.XYZ_A,
            axes=[
                KinematicAxisEntry(label="X", axis_type="LINEAR", test_only=True),
                KinematicAxisEntry(label="A", axis_type="ROTARY",
                                   limit_min=-110.0, limit_max=110.0, test_only=True),
            ],
            test_only=True,
        )
        assert c.has_rotary_axes
        assert len(c.rotary_axes) == 1


# ---------------------------------------------------------------------------
# Phase E — Forward kinematics
# ---------------------------------------------------------------------------

class TestForwardKinematics3Axis:
    def test_pass_status(self):
        r = compute_forward_kinematics(KinematicTopology.XYZ, 100.0, 50.0, -30.0)
        assert r.status == "PASS"

    def test_tcp_matches_input(self):
        r = compute_forward_kinematics(KinematicTopology.XYZ, 100.0, 50.0, -30.0)
        assert r.tcp_x_mm == pytest.approx(100.0)
        assert r.tcp_y_mm == pytest.approx(50.0)
        assert r.tcp_z_mm == pytest.approx(-30.0)

    def test_tool_points_down(self):
        r = compute_forward_kinematics(KinematicTopology.XYZ, 0.0, 0.0, 0.0)
        assert r.tool_dir_i == pytest.approx(0.0)
        assert r.tool_dir_j == pytest.approx(0.0)
        assert r.tool_dir_k == pytest.approx(-1.0)

    def test_no_part_orientation_for_3axis(self):
        r = compute_forward_kinematics(KinematicTopology.XYZ, 0.0, 0.0, 0.0)
        assert r.part_orientation_matrix is None

    def test_method_is_direct_xyz(self):
        r = compute_forward_kinematics(KinematicTopology.XYZ, 0.0, 0.0, 0.0)
        assert r.method == "DIRECT_XYZ"


class TestForwardKinematics4AxisA:
    def test_pass_status(self):
        r = compute_forward_kinematics(KinematicTopology.XYZ_A, 0.0, 0.0, 0.0, a_deg=45.0)
        assert r.status == "PASS"

    def test_tcp_unchanged_for_table_tilt(self):
        # Table-tilt: TCP = (x,y,z) direct
        r = compute_forward_kinematics(KinematicTopology.XYZ_A, 100.0, 50.0, -30.0, a_deg=45.0)
        assert r.tcp_x_mm == pytest.approx(100.0)
        assert r.tcp_y_mm == pytest.approx(50.0)
        assert r.tcp_z_mm == pytest.approx(-30.0)

    def test_part_orientation_matrix_present(self):
        r = compute_forward_kinematics(KinematicTopology.XYZ_A, 0.0, 0.0, 0.0, a_deg=90.0)
        assert r.part_orientation_matrix is not None
        assert len(r.part_orientation_matrix) == 9

    def test_zero_a_gives_identity(self):
        r = compute_forward_kinematics(KinematicTopology.XYZ_A, 0.0, 0.0, 0.0, a_deg=0.0)
        m = r.part_orientation_matrix
        assert m[0] == pytest.approx(1.0)   # [0,0]
        assert m[4] == pytest.approx(1.0)   # [1,1]
        assert m[8] == pytest.approx(1.0)   # [2,2]


class TestForwardKinematics4AxisB:
    def test_pass_status(self):
        r = compute_forward_kinematics(KinematicTopology.XYZ_B, 0.0, 0.0, 0.0, b_deg=30.0)
        assert r.status == "PASS"

    def test_b0_tool_points_down(self):
        r = compute_forward_kinematics(KinematicTopology.XYZ_B, 0.0, 0.0, 0.0, b_deg=0.0)
        assert r.tool_dir_k == pytest.approx(-1.0)
        assert abs(r.tool_dir_i) < 1e-9

    def test_b90_tool_points_negative_x(self):
        # R_y(90°) * (0,0,-1) = (-sin90, 0, -cos90) = (-1, 0, 0)
        r = compute_forward_kinematics(KinematicTopology.XYZ_B, 0.0, 0.0, 0.0, b_deg=90.0)
        assert r.tool_dir_i == pytest.approx(-1.0, abs=1e-9)
        assert abs(r.tool_dir_j) < 1e-9
        assert abs(r.tool_dir_k) < 1e-9

    def test_pivot_offset_applied(self):
        # pivot at (0,0,0), B=90°, L=100mm → TCP at (-100, 0, 0)
        r = compute_forward_kinematics(
            KinematicTopology.XYZ_B, 0.0, 0.0, 0.0, b_deg=90.0, tool_pivot_to_tcp_mm=100.0
        )
        assert r.tcp_x_mm == pytest.approx(-100.0, abs=1e-6)
        assert abs(r.tcp_y_mm) < 1e-6
        assert abs(r.tcp_z_mm) < 1e-6


class TestForwardKinematics5AxisBC:
    def test_pass_status(self):
        r = compute_forward_kinematics(
            KinematicTopology.XYZ_BC, 0.0, 0.0, 0.0, b_deg=0.0, c_deg=45.0)
        assert r.status == "PASS"

    def test_b0_tool_points_down(self):
        r = compute_forward_kinematics(
            KinematicTopology.XYZ_BC, 0.0, 0.0, 0.0, b_deg=0.0, c_deg=0.0)
        assert r.tool_dir_k == pytest.approx(-1.0)

    def test_part_orientation_set_by_c(self):
        r = compute_forward_kinematics(
            KinematicTopology.XYZ_BC, 0.0, 0.0, 0.0, b_deg=0.0, c_deg=90.0)
        assert r.part_orientation_matrix is not None

    def test_method_head_table_bc(self):
        r = compute_forward_kinematics(KinematicTopology.XYZ_BC, 0.0, 0.0, 0.0)
        assert r.method == "HEAD_TABLE_BC"


class TestForwardKinematicsUnknown:
    def test_status_not_verifiable(self):
        r = compute_forward_kinematics(KinematicTopology.UNKNOWN, 0.0, 0.0, 0.0)
        assert r.status == "NOT_VERIFIABLE"

    def test_has_warning(self):
        r = compute_forward_kinematics(KinematicTopology.UNKNOWN, 0.0, 0.0, 0.0)
        assert len(r.warnings) > 0


# ---------------------------------------------------------------------------
# Phase F/G — Inverse kinematics
# ---------------------------------------------------------------------------

class TestIK3Axis:
    def test_status_solved(self):
        r = solve_inverse_kinematics(KinematicTopology.XYZ, (100.0, 50.0, -30.0), (0.0, 0.0, -1.0))
        assert r.status == IkStatus.SOLVED

    def test_single_solution(self):
        r = solve_inverse_kinematics(KinematicTopology.XYZ, (100.0, 50.0, -30.0), (0.0, 0.0, -1.0))
        assert r.solution_count == 1
        assert len(r.solutions) == 1

    def test_solution_matches_tcp(self):
        r = solve_inverse_kinematics(KinematicTopology.XYZ, (100.0, 50.0, -30.0), (0.0, 0.0, -1.0))
        s = r.solutions[0]
        assert s.x_mm == pytest.approx(100.0)
        assert s.y_mm == pytest.approx(50.0)
        assert s.z_mm == pytest.approx(-30.0)

    def test_method_direct_xyz(self):
        r = solve_inverse_kinematics(KinematicTopology.XYZ, (0.0, 0.0, 0.0), (0.0, 0.0, -1.0))
        assert r.method == "DIRECT_XYZ"


class TestIK4AxisB:
    def test_status_solved(self):
        r = solve_inverse_kinematics(
            KinematicTopology.XYZ_B,
            (0.0, 0.0, 0.0),
            (-1.0, 0.0, 0.0),   # tool pointing -X → B=90°
            tool_pivot_to_tcp_mm=0.0,
        )
        assert r.status == IkStatus.SOLVED

    def test_b_recovered_from_tool_dir(self):
        # tool_dir = (-sin90, 0, -cos90) = (-1, 0, 0) → B=90°
        r = solve_inverse_kinematics(
            KinematicTopology.XYZ_B,
            (0.0, 0.0, 0.0),
            (-1.0, 0.0, 0.0),
            tool_pivot_to_tcp_mm=0.0,
        )
        assert r.solutions[0].b_deg == pytest.approx(90.0, abs=1e-6)

    def test_pivot_position_recovered(self):
        # TCP at (-100, 0, 0), B=90°, L=100 → pivot at (0, 0, 0)
        r = solve_inverse_kinematics(
            KinematicTopology.XYZ_B,
            (-100.0, 0.0, 0.0),
            (-1.0, 0.0, 0.0),
            tool_pivot_to_tcp_mm=100.0,
        )
        s = r.solutions[0]
        assert s.x_mm == pytest.approx(0.0, abs=1e-6)
        assert s.y_mm == pytest.approx(0.0, abs=1e-6)
        assert s.z_mm == pytest.approx(0.0, abs=1e-6)


class TestIK5AxisBC:
    def test_status_partial(self):
        r = solve_inverse_kinematics(
            KinematicTopology.XYZ_BC,
            (0.0, 0.0, 0.0),
            (0.0, 0.0, -1.0),
        )
        assert r.status == IkStatus.PARTIAL

    def test_has_solution(self):
        r = solve_inverse_kinematics(KinematicTopology.XYZ_BC, (0.0, 0.0, 0.0), (0.0, 0.0, -1.0))
        assert r.solution_count >= 1

    def test_has_warning_about_c(self):
        r = solve_inverse_kinematics(KinematicTopology.XYZ_BC, (0.0, 0.0, 0.0), (0.0, 0.0, -1.0))
        assert any("C-axis" in w for w in r.warnings)


class TestIKUnknown:
    def test_status_not_verifiable(self):
        r = solve_inverse_kinematics(KinematicTopology.UNKNOWN, (0.0, 0.0, 0.0), (0.0, 0.0, -1.0))
        assert r.status == IkStatus.NOT_VERIFIABLE


# ---------------------------------------------------------------------------
# Phase H — Rotary axis limit verification
# ---------------------------------------------------------------------------

def _make_bc_chain() -> KinematicChainConfig:
    return KinematicChainConfig(
        machine_id="TEST-BC",
        topology=KinematicTopology.XYZ_BC,
        axes=[
            KinematicAxisEntry(label="X", axis_type="LINEAR", test_only=True),
            KinematicAxisEntry(label="Y", axis_type="LINEAR", test_only=True),
            KinematicAxisEntry(label="Z", axis_type="LINEAR", test_only=True),
            KinematicAxisEntry(label="B", axis_type="ROTARY", rotation_axis="Y",
                               limit_min=-110.0, limit_max=110.0,
                               source="CATALOG", test_only=True),
            KinematicAxisEntry(label="C", axis_type="ROTARY", rotation_axis="Z",
                               limit_min=-9999.0, limit_max=9999.0,
                               source="CATALOG", test_only=True),
        ],
        test_only=True,
    )


class TestRotaryLimits:
    def test_pass_when_within_limits(self):
        chain = _make_bc_chain()
        r = check_rotary_limits(chain, {"B": 45.0, "C": 180.0})
        assert r.status == "PASS"
        assert len(r.violations) == 0

    def test_fail_when_b_exceeds_limit(self):
        chain = _make_bc_chain()
        r = check_rotary_limits(chain, {"B": 120.0, "C": 0.0})
        assert r.status == "FAIL"
        assert any(v.axis == "B" for v in r.violations)

    def test_violation_excess_correct(self):
        chain = _make_bc_chain()
        r = check_rotary_limits(chain, {"B": 120.0, "C": 0.0})
        b_viol = next(v for v in r.violations if v.axis == "B")
        assert b_viol.excess_deg == pytest.approx(10.0)

    def test_no_axes_gives_not_performed(self):
        chain = KinematicChainConfig(
            machine_id="TEST-XYZ",
            topology=KinematicTopology.XYZ,
            axes=[KinematicAxisEntry(label="X", axis_type="LINEAR", test_only=True)],
            test_only=True,
        )
        r = check_rotary_limits(chain, {})
        assert r.status == "NOT_PERFORMED"

    def test_axes_checked_list(self):
        chain = _make_bc_chain()
        r = check_rotary_limits(chain, {"B": 45.0, "C": 180.0})
        assert "B" in r.axes_checked
        assert "C" in r.axes_checked

    def test_no_silent_wrap_by_default(self):
        # B=200° violates limit=110°; wrap_around=False → FAIL
        chain = _make_bc_chain()
        r = check_rotary_limits(chain, {"B": 200.0}, allow_wrap=False)
        assert r.status == "FAIL"
        assert not r.wrap_around_applied

    def test_wrap_applied_when_enabled(self):
        chain = _make_bc_chain()
        # B=200° with wrap_around → wraps to within -110..110 (200-220=-20°)
        r = check_rotary_limits(chain, {"B": 200.0}, allow_wrap=True)
        assert r.wrap_around_applied


# ---------------------------------------------------------------------------
# Phase J — Singularity detection
# ---------------------------------------------------------------------------

class TestSingularityDetection:
    def test_xyz_always_clear(self):
        r = check_singularity(KinematicTopology.XYZ, b_deg=0.0)
        assert r.singularity_status == SingularityStatus.CLEAR

    def test_xyzbc_b0_is_singular(self):
        # B=0°: tool straight down → singularity (|sin(0°)|=0)
        r = check_singularity(KinematicTopology.XYZ_BC, b_deg=0.0)
        assert r.singularity_status == SingularityStatus.SINGULAR

    def test_xyzbc_b90_is_clear(self):
        # B=90°: |sin(90°)|=1.0 → well-conditioned
        r = check_singularity(KinematicTopology.XYZ_BC, b_deg=90.0)
        assert r.singularity_status == SingularityStatus.CLEAR

    def test_xyzbc_b_near_zero_near_singularity(self):
        # B=5°: |sin(5°)|≈0.087 < 0.1 → NEAR_SINGULARITY
        r = check_singularity(KinematicTopology.XYZ_BC, b_deg=5.0)
        assert r.singularity_status == SingularityStatus.NEAR_SINGULARITY

    def test_metric_is_sin_b(self):
        r = check_singularity(KinematicTopology.XYZ_BC, b_deg=30.0)
        assert r.singularity_metric == pytest.approx(abs(math.sin(math.radians(30.0))))

    def test_unknown_topology_not_verifiable(self):
        r = check_singularity(KinematicTopology.UNKNOWN)
        assert r.singularity_status == SingularityStatus.NOT_VERIFIABLE

    def test_xyzac_a0_is_singular(self):
        # A=0°: table horizontal → singularity
        r = check_singularity(KinematicTopology.XYZ_AC, a_deg=0.0)
        assert r.singularity_status == SingularityStatus.SINGULAR

    def test_xyzac_a90_is_clear(self):
        r = check_singularity(KinematicTopology.XYZ_AC, a_deg=90.0)
        assert r.singularity_status == SingularityStatus.CLEAR

    def test_b_axis_in_affected_axes_for_bc(self):
        r = check_singularity(KinematicTopology.XYZ_BC, b_deg=0.0)
        assert "B" in r.affected_axes

    def test_singularity_provenance_analytic(self):
        r = check_singularity(KinematicTopology.XYZ_BC, b_deg=30.0)
        assert r.singularity_provenance == "ANALYTIC_GEOMETRIC"


# ---------------------------------------------------------------------------
# Phase K — Kinematic continuity
# ---------------------------------------------------------------------------

class TestKinematicContinuity:
    def test_smooth_path_pass(self):
        poses = [{"b": 10.0, "c": 0.0}, {"b": 15.0, "c": 5.0}, {"b": 20.0, "c": 10.0}]
        r = check_kinematic_continuity(KinematicTopology.XYZ_BC, poses)
        assert r.status == "PASS"
        assert r.rotary_jump_count == 0

    def test_large_jump_detected(self):
        poses = [{"b": 10.0, "c": 0.0}, {"b": 90.0, "c": 0.0}]  # 80° jump
        r = check_kinematic_continuity(KinematicTopology.XYZ_BC, poses)
        assert r.status == "FAIL"
        assert r.rotary_jump_count >= 1
        assert r.max_rotary_jump_deg == pytest.approx(80.0)

    def test_jump_records_axis_and_index(self):
        poses = [{"b": 0.0}, {"b": 100.0}]  # 100° jump
        r = check_kinematic_continuity(KinematicTopology.XYZ_BC, poses)
        assert len(r.rotary_jumps) >= 1
        jump = r.rotary_jumps[0]
        assert jump.axis == "B"
        assert jump.pose_index == 1

    def test_too_few_poses_not_performed(self):
        r = check_kinematic_continuity(KinematicTopology.XYZ_BC, [{"b": 0.0}])
        assert r.status == "NOT_PERFORMED"

    def test_xyz_has_no_rotary_checks(self):
        # XYZ topology — no rotary axes to check
        poses = [{"b": 10.0}, {"b": 90.0}]
        r = check_kinematic_continuity(KinematicTopology.XYZ, poses)
        assert r.rotary_jump_count == 0

    def test_unknown_topology_not_performed(self):
        poses = [{"b": 0.0}, {"b": 10.0}]
        r = check_kinematic_continuity(KinematicTopology.UNKNOWN, poses)
        assert r.status == "NOT_PERFORMED"

    def test_pose_count_stored(self):
        poses = [{"b": 0.0, "c": 0.0}, {"b": 5.0, "c": 2.0}, {"b": 10.0, "c": 4.0}]
        r = check_kinematic_continuity(KinematicTopology.XYZ_BC, poses)
        assert r.pose_count == 3

    def test_branch_change_detected(self):
        # B sign flip from +50 to -100 (> 90° jump + sign change)
        poses = [{"b": 50.0}, {"b": -100.0}]
        r = check_kinematic_continuity(KinematicTopology.XYZ_BC, poses)
        assert r.ik_branch_change_count >= 1
