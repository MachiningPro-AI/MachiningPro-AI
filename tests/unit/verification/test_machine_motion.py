"""
Machine motion verification tests.

Covers:
  verify_machine_motion — FK + limits + singularity + continuity per segment
  check_machine_envelope — TCP within machine travel bounds
  Safety invariants
"""

import pytest

from backend.verification.kinematic_chain import (
    KinematicAxisEntry,
    KinematicChainConfig,
    KinematicTopology,
    SingularityStatus,
)
from backend.verification.machine_motion import (
    MachineMotionSegment,
    check_machine_envelope,
    verify_machine_motion,
)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _xyz_chain(
    x_range: tuple = (0.0, 600.0),
    y_range: tuple = (0.0, 400.0),
    z_range: tuple = (-500.0, 0.0),
    test_only: bool = True,
) -> KinematicChainConfig:
    return KinematicChainConfig(
        machine_id="TEST-XYZ",
        topology=KinematicTopology.XYZ,
        axes=[
            KinematicAxisEntry(
                label="X", axis_type="LINEAR",
                limit_min=x_range[0], limit_max=x_range[1],
                source="CATALOG", test_only=test_only,
            ),
            KinematicAxisEntry(
                label="Y", axis_type="LINEAR",
                limit_min=y_range[0], limit_max=y_range[1],
                source="CATALOG", test_only=test_only,
            ),
            KinematicAxisEntry(
                label="Z", axis_type="LINEAR",
                limit_min=z_range[0], limit_max=z_range[1],
                source="CATALOG", test_only=test_only,
            ),
        ],
        test_only=test_only,
    )


def _bc_chain(test_only: bool = True) -> KinematicChainConfig:
    return KinematicChainConfig(
        machine_id="TEST-BC",
        topology=KinematicTopology.XYZ_BC,
        axes=[
            KinematicAxisEntry(label="X", axis_type="LINEAR",
                               limit_min=0.0, limit_max=500.0,
                               source="CATALOG", test_only=test_only),
            KinematicAxisEntry(label="Y", axis_type="LINEAR",
                               limit_min=0.0, limit_max=400.0,
                               source="CATALOG", test_only=test_only),
            KinematicAxisEntry(label="Z", axis_type="LINEAR",
                               limit_min=-400.0, limit_max=0.0,
                               source="CATALOG", test_only=test_only),
            KinematicAxisEntry(label="B", axis_type="ROTARY", rotation_axis="Y",
                               limit_min=-110.0, limit_max=110.0,
                               source="CATALOG", test_only=test_only),
            KinematicAxisEntry(label="C", axis_type="ROTARY", rotation_axis="Z",
                               limit_min=-9999.0, limit_max=9999.0,
                               source="CATALOG", test_only=test_only),
        ],
        test_only=test_only,
    )


def _seg(seg_id: str, **axes) -> MachineMotionSegment:
    return MachineMotionSegment(segment_id=seg_id, axis_states=dict(**axes))


# ---------------------------------------------------------------------------
# verify_machine_motion — basic
# ---------------------------------------------------------------------------

class TestVerifyMachineMotionBasic:
    def test_returns_motion_result(self):
        chain = _xyz_chain()
        segs = [_seg("S1", X=100.0, Y=50.0, Z=-20.0)]
        r = verify_machine_motion(segs, chain)
        assert r is not None

    def test_empty_segments_not_performed(self):
        chain = _xyz_chain()
        r = verify_machine_motion([], chain)
        assert r.status == "NOT_PERFORMED"

    def test_segment_count_stored(self):
        chain = _xyz_chain()
        segs = [_seg("S1", X=100.0, Y=50.0, Z=-20.0),
                _seg("S2", X=200.0, Y=50.0, Z=-20.0)]
        r = verify_machine_motion(segs, chain)
        assert r.segment_count == 2

    def test_step_count_matches_segments(self):
        chain = _xyz_chain()
        segs = [_seg(f"S{i}", X=float(i*10), Y=50.0, Z=-20.0) for i in range(5)]
        r = verify_machine_motion(segs, chain)
        assert len(r.steps) == 5

    def test_all_pass_for_valid_xyz(self):
        chain = _xyz_chain()
        segs = [_seg("S1", X=100.0, Y=50.0, Z=-20.0),
                _seg("S2", X=150.0, Y=60.0, Z=-30.0)]
        r = verify_machine_motion(segs, chain)
        assert r.status == "PASS"

    def test_fk_computed_for_each_step(self):
        chain = _xyz_chain()
        segs = [_seg("S1", X=100.0, Y=50.0, Z=-20.0)]
        r = verify_machine_motion(segs, chain)
        assert r.steps[0].fk is not None
        assert r.steps[0].fk.status == "PASS"

    def test_fk_tcp_matches_axes_for_xyz(self):
        chain = _xyz_chain()
        segs = [_seg("S1", X=100.0, Y=50.0, Z=-20.0)]
        r = verify_machine_motion(segs, chain)
        fk = r.steps[0].fk
        assert fk.tcp_x_mm == pytest.approx(100.0)
        assert fk.tcp_y_mm == pytest.approx(50.0)
        assert fk.tcp_z_mm == pytest.approx(-20.0)


# ---------------------------------------------------------------------------
# Rotary limits in motion
# ---------------------------------------------------------------------------

class TestMotionRotaryLimits:
    def test_rotary_limit_violated_gives_limit_violation_step(self):
        chain = _bc_chain()
        # B=120° exceeds limit of 110°
        segs = [_seg("S1", X=100.0, Y=50.0, Z=-20.0, B=120.0, C=0.0)]
        r = verify_machine_motion(segs, chain)
        assert r.limit_violation_count >= 1
        assert r.steps[0].status == "LIMIT_VIOLATION"

    def test_no_rotary_violation_when_within_limits(self):
        chain = _bc_chain()
        segs = [_seg("S1", X=100.0, Y=50.0, Z=-20.0, B=45.0, C=0.0)]
        r = verify_machine_motion(segs, chain)
        step = r.steps[0]
        assert step.rotary_limit_result is not None
        assert step.rotary_limit_result.status == "PASS"


# ---------------------------------------------------------------------------
# Singularity in motion
# ---------------------------------------------------------------------------

class TestMotionSingularity:
    def test_b0_flagged_as_singular(self):
        chain = _bc_chain()
        segs = [_seg("S1", X=100.0, Y=50.0, Z=-20.0, B=0.0, C=0.0)]
        r = verify_machine_motion(segs, chain)
        step = r.steps[0]
        assert step.singularity is not None
        assert step.singularity.singularity_status == SingularityStatus.SINGULAR
        assert step.has_singularity

    def test_b90_not_singular(self):
        chain = _bc_chain()
        segs = [_seg("S1", X=100.0, Y=50.0, Z=-20.0, B=90.0, C=0.0)]
        r = verify_machine_motion(segs, chain)
        step = r.steps[0]
        assert step.singularity.singularity_status == SingularityStatus.CLEAR
        assert not step.has_singularity

    def test_singularity_count_incremented(self):
        chain = _bc_chain()
        segs = [
            _seg("S1", X=100.0, Y=50.0, Z=-20.0, B=0.0, C=0.0),  # singular
            _seg("S2", X=100.0, Y=50.0, Z=-20.0, B=90.0, C=0.0),  # clear
        ]
        r = verify_machine_motion(segs, chain)
        assert r.singularity_count == 1


# ---------------------------------------------------------------------------
# Continuity check in motion
# ---------------------------------------------------------------------------

class TestMotionContinuity:
    def test_continuity_result_present(self):
        chain = _bc_chain()
        segs = [
            _seg("S1", X=100.0, Y=50.0, Z=-20.0, B=10.0, C=0.0),
            _seg("S2", X=110.0, Y=50.0, Z=-20.0, B=15.0, C=5.0),
        ]
        r = verify_machine_motion(segs, chain)
        assert r.continuity is not None

    def test_smooth_path_continuity_pass(self):
        chain = _bc_chain()
        segs = [_seg(f"S{i}", X=float(i*10), Y=50.0, Z=-20.0, B=float(i*2), C=0.0)
                for i in range(5)]
        r = verify_machine_motion(segs, chain)
        assert r.continuity.status == "PASS"

    def test_large_b_jump_flagged(self):
        chain = _bc_chain()
        segs = [
            _seg("S1", X=100.0, Y=50.0, Z=-20.0, B=10.0, C=0.0),
            _seg("S2", X=100.0, Y=50.0, Z=-20.0, B=90.0, C=0.0),  # 80° jump
        ]
        r = verify_machine_motion(segs, chain)
        assert r.continuity.rotary_jump_count >= 1


# ---------------------------------------------------------------------------
# check_machine_envelope
# ---------------------------------------------------------------------------

class TestMachineEnvelope:
    def test_pass_when_all_within_limits(self):
        chain = _xyz_chain(x_range=(0.0, 600.0), y_range=(0.0, 400.0), z_range=(-500.0, 0.0))
        segs = [_seg("S1", X=100.0, Y=50.0, Z=-20.0),
                _seg("S2", X=300.0, Y=200.0, Z=-100.0)]
        r = check_machine_envelope(segs, chain)
        assert r.status == "PASS"
        assert r.violation_count == 0

    def test_fail_when_x_exceeds_travel(self):
        chain = _xyz_chain(x_range=(0.0, 600.0))
        segs = [_seg("S1", X=700.0, Y=50.0, Z=-20.0)]  # X=700 > 600
        r = check_machine_envelope(segs, chain)
        assert r.status == "FAIL"
        assert any(v.axis == "X" for v in r.violations)

    def test_violation_excess_correct(self):
        chain = _xyz_chain(x_range=(0.0, 600.0))
        segs = [_seg("S1", X=650.0, Y=50.0, Z=-20.0)]  # 50mm over
        r = check_machine_envelope(segs, chain)
        x_viol = next(v for v in r.violations if v.axis == "X")
        assert x_viol.excess_mm == pytest.approx(50.0)

    def test_violation_stores_segment_id(self):
        chain = _xyz_chain(x_range=(0.0, 600.0))
        segs = [_seg("OVERTRAVEL_1", X=700.0, Y=50.0, Z=-20.0)]
        r = check_machine_envelope(segs, chain)
        assert r.violations[0].segment_id == "OVERTRAVEL_1"

    def test_no_limits_gives_not_performed(self):
        chain = KinematicChainConfig(
            machine_id="NO-LIMITS",
            topology=KinematicTopology.XYZ,
            axes=[KinematicAxisEntry(label="X", axis_type="LINEAR", test_only=True)],
            test_only=True,
        )
        segs = [_seg("S1", X=100.0)]
        r = check_machine_envelope(segs, chain)
        assert r.status == "NOT_PERFORMED"

    def test_empty_segments_not_performed(self):
        chain = _xyz_chain()
        r = check_machine_envelope([], chain)
        assert r.status == "NOT_PERFORMED"

    def test_segment_count_stored(self):
        chain = _xyz_chain()
        segs = [_seg(f"S{i}", X=float(i*10), Y=0.0, Z=0.0) for i in range(4)]
        r = check_machine_envelope(segs, chain)
        assert r.segment_count == 4
