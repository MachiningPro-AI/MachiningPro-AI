"""
Multi-axis verification orchestrator tests.

Covers:
  run_multi_axis_verification — full workflow integration
  Safety invariants — HARD RULE 5
  Engineering report summary
"""

import pytest

from backend.verification.kinematic_chain import (
    KinematicTopology,
)
from backend.verification.machine_digital_twin import create_machine_digital_twin
from backend.verification.machine_motion import MachineMotionSegment
from backend.verification.multi_axis_verification import (
    FULL_5AXIS_PRODUCTION_VERIFICATION,
    MULTI_AXIS_CAN_APPROVE_PRODUCTION,
    MultiAxisVerificationInput,
    MultiAxisVerificationResult,
    run_multi_axis_verification,
)
from backend.verification.stock import (
    FixtureGeometry,
    FixtureSource,
    FixtureType,
    StockModel,
    StockShape,
)
from backend.verification.tool_assembly import (
    build_tool_assembly,
    summarize_cutter_geometry,
    summarize_holder_geometry,
)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _xyz_twin() -> object:
    return create_machine_digital_twin(
        machine_id="TEST-XYZ",
        manufacturer="Test",
        model="TestVMC",
        axis_count=3,
        topology=KinematicTopology.XYZ,
        travel_x_mm=600.0,
        travel_y_mm=400.0,
        travel_z_mm=500.0,
        test_only=True,
    )


def _full_assembly():
    cutter = summarize_cutter_geometry(
        "EM16-4F",
        cutting_diameter_mm=16.0,
        shank_diameter_mm=16.0,
        overall_length_mm=92.0,
        flute_length_mm=32.0,
        test_only=True,
    )
    holder = summarize_holder_geometry(
        "HSK-A63",
        gauge_length_mm=63.0,
        nose_diameter_mm=32.0,
        body_diameter_mm=63.0,
        test_only=True,
    )
    return build_tool_assembly(cutter, holder, test_only=True)


def _make_stock() -> StockModel:
    return StockModel(
        shape=StockShape.BOX,
        min_x_mm=0.0, min_y_mm=0.0, min_z_mm=-50.0,
        max_x_mm=100.0, max_y_mm=80.0, max_z_mm=0.0,
    )


def _make_fixture() -> FixtureGeometry:
    return FixtureGeometry(
        fixture_id="FX-01",
        fixture_type=FixtureType.VISE_JAWS,
        source=FixtureSource.USER_DEFINED,
        min_x_mm=-10.0, min_y_mm=-10.0, min_z_mm=-70.0,
        max_x_mm=110.0, max_y_mm=90.0, max_z_mm=-50.0,
    )


def _seg(seg_id: str, **axes) -> MachineMotionSegment:
    return MachineMotionSegment(segment_id=seg_id, axis_states=dict(**axes))


def _base_inp(**kwargs) -> MultiAxisVerificationInput:
    defaults = dict(
        machine_twin=_xyz_twin(),
        tool_assembly=_full_assembly(),
        stock=_make_stock(),
        part_bbox_mm=(0.0, 0.0, -40.0, 100.0, 80.0, 0.0),
        motion_segments=[
            _seg("S1", X=100.0, Y=50.0, Z=20.0),
            _seg("S2", X=150.0, Y=60.0, Z=30.0),
        ],
    )
    defaults.update(kwargs)
    return MultiAxisVerificationInput(**defaults)


# ---------------------------------------------------------------------------
# Safety invariants — HARD RULE 5
# ---------------------------------------------------------------------------

class TestSafetyInvariants:
    def test_multi_axis_cannot_approve_production(self):
        assert MULTI_AXIS_CAN_APPROVE_PRODUCTION is False

    def test_full_5axis_production_verification_is_false(self):
        assert FULL_5AXIS_PRODUCTION_VERIFICATION is False

    def test_result_production_flags_all_false(self):
        r = run_multi_axis_verification(_base_inp())
        assert r.multi_axis_can_approve_production is False
        assert r.full_5axis_production_verification is False
        assert r.real_machine_write_enabled is False
        assert r.nc_program_can_dispatch_cnc is False

    def test_result_raises_on_true_flag(self):
        with pytest.raises(ValueError):
            MultiAxisVerificationResult(multi_axis_can_approve_production=True)

    def test_summary_production_authority_none(self):
        r = run_multi_axis_verification(_base_inp())
        assert r.summary is not None
        assert r.summary.production_authority == "NONE"


# ---------------------------------------------------------------------------
# Full workflow integration
# ---------------------------------------------------------------------------

class TestRunMultiAxisVerification:
    def test_returns_result(self):
        r = run_multi_axis_verification(_base_inp())
        assert isinstance(r, MultiAxisVerificationResult)

    def test_motion_result_present(self):
        r = run_multi_axis_verification(_base_inp())
        assert r.motion_result is not None

    def test_envelope_result_present(self):
        r = run_multi_axis_verification(_base_inp())
        assert r.envelope_result is not None

    def test_collision_matrix_present(self):
        r = run_multi_axis_verification(_base_inp())
        assert r.collision_matrix is not None

    def test_summary_present(self):
        r = run_multi_axis_verification(_base_inp())
        assert r.summary is not None

    def test_valid_xyz_motion_pass(self):
        r = run_multi_axis_verification(_base_inp())
        assert r.motion_result.status == "PASS"

    def test_envelope_pass_for_in_bounds_motion(self):
        r = run_multi_axis_verification(_base_inp())
        assert r.envelope_result.status == "PASS"

    def test_no_motion_gives_not_performed(self):
        r = run_multi_axis_verification(_base_inp(motion_segments=[]))
        assert r.motion_result.status == "NOT_PERFORMED"

    def test_no_twin_gives_not_performed(self):
        r = run_multi_axis_verification(_base_inp(machine_twin=None))
        assert r.motion_result.status == "NOT_PERFORMED"

    def test_collision_pairs_populated(self):
        r = run_multi_axis_verification(_base_inp())
        assert len(r.collision_matrix.pairs) > 0


# ---------------------------------------------------------------------------
# Engineering report summary
# ---------------------------------------------------------------------------

class TestVerificationSummary:
    def test_machine_id_in_summary(self):
        r = run_multi_axis_verification(_base_inp())
        assert r.summary.machine_id == "TEST-XYZ"

    def test_topology_in_summary(self):
        r = run_multi_axis_verification(_base_inp())
        assert r.summary.topology == "XYZ"

    def test_assembly_fidelity_in_summary(self):
        r = run_multi_axis_verification(_base_inp())
        assert r.summary.assembly_fidelity != "NOT_AVAILABLE"

    def test_segments_checked_in_summary(self):
        r = run_multi_axis_verification(_base_inp())
        assert r.summary.segments_checked == 2

    def test_fixture_collision_status_not_performed_when_no_fixture(self):
        r = run_multi_axis_verification(_base_inp(fixtures=[]))
        assert r.summary.fixture_collision_status == "NOT_PERFORMED"

    def test_collision_pair_count_in_summary(self):
        r = run_multi_axis_verification(_base_inp())
        assert r.summary.collision_pair_count > 0

    def test_overall_status_set(self):
        r = run_multi_axis_verification(_base_inp())
        assert r.summary.overall_status != ""

    def test_no_motion_summary_has_zero_segments(self):
        r = run_multi_axis_verification(_base_inp(motion_segments=[]))
        assert r.summary.segments_checked == 0
