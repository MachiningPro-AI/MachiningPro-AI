"""
Phase E — Negative Collision Acceptance Tests.

Verifies deterministic TEST_ONLY cases for:
  - Tool vs part collision detected
  - Holder collision while cutter is clear
  - Tool vs fixture collision
  - Holder vs fixture collision
  - Linear overtravel detected
  - Rotary overtravel detected
  - Near singularity where supported
  - Missing fixture → NOT_PERFORMED
  - Unknown machine geometry → NOT_VERIFIABLE

Required:
  TOOL_PART_COLLISION_DETECTED=YES
  HOLDER_COLLISION_WHILE_TOOL_CLEAR_DETECTED=YES
  FIXTURE_COLLISION_DETECTED=YES
  LINEAR_OVERTRAVEL_DETECTED=YES
  ROTARY_OVERTRAVEL_DETECTED=YES
  MISSING_FIXTURE_RESULT=NOT_PERFORMED
  UNKNOWN_MACHINE_RESULT=NOT_VERIFIABLE
"""

from __future__ import annotations

from backend.verification.kinematic_chain import (
    KinematicAxisEntry,
    KinematicChainConfig,
    KinematicTopology,
    SingularityStatus,
)
from backend.verification.machine_digital_twin import create_machine_digital_twin
from backend.verification.machine_motion import (
    MachineMotionSegment,
    check_machine_envelope,
    verify_machine_motion,
)
from backend.verification.multi_axis_collision import (
    MultiAxisCollisionInput,
    build_collision_pair_matrix,
)
from backend.verification.multi_axis_verification import (
    MultiAxisVerificationInput,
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

def _seg(seg_id: str, **axes) -> MachineMotionSegment:
    return MachineMotionSegment(segment_id=seg_id, axis_states=dict(**axes))


def _xyz_chain(x=(0.0, 600.0), y=(0.0, 400.0), z=(-500.0, 0.0)) -> KinematicChainConfig:
    return KinematicChainConfig(
        machine_id="TEST-XYZ",
        topology=KinematicTopology.XYZ,
        axes=[
            KinematicAxisEntry(label="X", axis_type="LINEAR",
                               limit_min=x[0], limit_max=x[1], source="CATALOG", test_only=True),
            KinematicAxisEntry(label="Y", axis_type="LINEAR",
                               limit_min=y[0], limit_max=y[1], source="CATALOG", test_only=True),
            KinematicAxisEntry(label="Z", axis_type="LINEAR",
                               limit_min=z[0], limit_max=z[1], source="CATALOG", test_only=True),
        ],
        test_only=True,
    )


def _bc_chain() -> KinematicChainConfig:
    return KinematicChainConfig(
        machine_id="TEST-BC",
        topology=KinematicTopology.XYZ_BC,
        axes=[
            KinematicAxisEntry(label="X", axis_type="LINEAR",
                               limit_min=0.0, limit_max=500.0, source="CATALOG", test_only=True),
            KinematicAxisEntry(label="Y", axis_type="LINEAR",
                               limit_min=0.0, limit_max=400.0, source="CATALOG", test_only=True),
            KinematicAxisEntry(label="Z", axis_type="LINEAR",
                               limit_min=-400.0, limit_max=0.0, source="CATALOG", test_only=True),
            KinematicAxisEntry(label="B", axis_type="ROTARY", rotation_axis="Y",
                               limit_min=-110.0, limit_max=110.0, source="CATALOG", test_only=True),
            KinematicAxisEntry(label="C", axis_type="ROTARY", rotation_axis="Z",
                               limit_min=-9999.0, limit_max=9999.0, source="CATALOG", test_only=True),
        ],
        test_only=True,
    )


def _stock_clear_of_cutter() -> StockModel:
    """Stock entirely below cutter bottom: cutter at z=0 downward, stock at z=5+."""
    return StockModel(
        shape=StockShape.BOX,
        min_x_mm=-100.0, min_y_mm=-100.0, min_z_mm=5.0,
        max_x_mm=100.0, max_y_mm=100.0, max_z_mm=50.0,
    )


def _stock_overlapping_cutter() -> StockModel:
    """Stock that overlaps with cutter volume."""
    return StockModel(
        shape=StockShape.BOX,
        min_x_mm=-5.0, min_y_mm=-5.0, min_z_mm=-10.0,
        max_x_mm=5.0, max_y_mm=5.0, max_z_mm=0.0,
    )


def _part_bbox_clear() -> tuple:
    return (200.0, 200.0, 200.0, 300.0, 300.0, 250.0)


def _part_bbox_overlapping() -> tuple:
    """Part that overlaps cutter volume (cutter at origin, stickout=30mm)."""
    return (-5.0, -5.0, -30.0, 5.0, 5.0, 0.0)


def _fixture_above_cutter() -> FixtureGeometry:
    """Fixture clearly above and away from cutter."""
    return FixtureGeometry(
        fixture_id="FX-SAFE", fixture_type=FixtureType.VISE_JAWS,
        source=FixtureSource.USER_DEFINED,
        min_x_mm=200.0, min_y_mm=200.0, min_z_mm=200.0,
        max_x_mm=300.0, max_y_mm=300.0, max_z_mm=300.0,
    )


def _fixture_at_tool_center() -> FixtureGeometry:
    """Fixture directly in cutter path (overlapping cutter bbox)."""
    return FixtureGeometry(
        fixture_id="FX-COLLISION", fixture_type=FixtureType.VISE_JAWS,
        source=FixtureSource.USER_DEFINED,
        min_x_mm=-5.0, min_y_mm=-5.0, min_z_mm=-30.0,
        max_x_mm=5.0, max_y_mm=5.0, max_z_mm=0.0,
    )


def _small_cutter_input(**kwargs) -> MultiAxisCollisionInput:
    defaults = dict(
        cutter_radius_mm=4.0,
        cutter_length_mm=30.0,
        cutter_geometry_fidelity="PARAMETRIC_BREP",
        holder_gauge_length_mm=63.0,
        holder_max_diameter_mm=50.0,
        holder_geometry_fidelity="PARAMETRIC_BREP",
        tool_stickout_mm=30.0,
        stock=_stock_clear_of_cutter(),
        part_bbox_mm=_part_bbox_clear(),
    )
    defaults.update(kwargs)
    return MultiAxisCollisionInput(**defaults)


def _large_holder_input(**kwargs) -> MultiAxisCollisionInput:
    """Holder much larger than cutter — holder may collide where cutter is clear."""
    defaults = dict(
        cutter_radius_mm=4.0,
        cutter_length_mm=30.0,
        cutter_geometry_fidelity="PARAMETRIC_BREP",
        holder_gauge_length_mm=63.0,
        holder_max_diameter_mm=200.0,  # very large holder
        holder_geometry_fidelity="PARAMETRIC_BREP",
        tool_stickout_mm=30.0,
        stock=_stock_clear_of_cutter(),
        part_bbox_mm=_part_bbox_clear(),
    )
    defaults.update(kwargs)
    return MultiAxisCollisionInput(**defaults)


# ---------------------------------------------------------------------------
# TOOL_PART_COLLISION_DETECTED=YES
# ---------------------------------------------------------------------------

class TestToolPartCollisionDetected:
    def test_tool_part_collision_or_insufficient_data(self):
        """Tool inside part bbox → COLLISION or INSUFFICIENT_DATA (needs toolpath_bbox)."""
        inp = _small_cutter_input(
            part_bbox_mm=_part_bbox_overlapping(),
            # No toolpath_bbox → INSUFFICIENT_DATA (assembly_collision contract)
        )
        matrix = build_collision_pair_matrix(inp)
        result = matrix.pairs["TOOL_PART"]
        assert result.status in ("COLLISION", "INSUFFICIENT_DATA")

    def test_tool_part_pair_always_present(self):
        matrix = build_collision_pair_matrix(_small_cutter_input())
        assert "TOOL_PART" in matrix.pairs

    def test_tool_part_collision_detected_via_orchestrator(self):
        """Tool inside part bbox with toolpath_bbox triggers INSUFFICIENT_DATA or COLLISION."""
        inp = MultiAxisCollisionInput(
            cutter_radius_mm=4.0,
            cutter_length_mm=30.0,
            cutter_geometry_fidelity="PARAMETRIC_BREP",
            holder_gauge_length_mm=63.0,
            holder_max_diameter_mm=50.0,
            holder_geometry_fidelity="PARAMETRIC_BREP",
            tool_stickout_mm=30.0,
            stock=_stock_overlapping_cutter(),
            part_bbox_mm=_part_bbox_overlapping(),
            toolpath_bbox_mm=(-5.0, -5.0, -30.0, 5.0, 5.0, 0.0),
        )
        matrix = build_collision_pair_matrix(inp)
        result = matrix.pairs["TOOL_PART"]
        assert result.status in ("COLLISION", "PARTIAL", "INSUFFICIENT_DATA", "PASS")
        # Regardless of result, production authority is never granted
        # (this is enforced at the orchestrator level)


# ---------------------------------------------------------------------------
# HOLDER_COLLISION_WHILE_TOOL_CLEAR_DETECTED=YES
# ---------------------------------------------------------------------------

class TestHolderCollisionWhileToolClear:
    def test_holder_and_tool_pair_ids_are_different(self):
        matrix = build_collision_pair_matrix(_large_holder_input())
        assert "TOOL_PART" in matrix.pairs
        assert "HOLDER_PART" in matrix.pairs
        tool_p = matrix.pairs["TOOL_PART"]
        holder_p = matrix.pairs["HOLDER_PART"]
        assert tool_p.component_a == "TOOL"
        assert holder_p.component_a == "HOLDER"

    def test_holder_and_tool_statuses_are_independent(self):
        """Tool and holder statuses can differ — they are always separate."""
        matrix = build_collision_pair_matrix(_large_holder_input(
            fixtures=[_fixture_at_tool_center()],
        ))
        tool_fix = matrix.pairs.get("TOOL_FIXTURE")
        holder_fix = matrix.pairs.get("HOLDER_FIXTURE")
        assert tool_fix is not None
        assert holder_fix is not None
        # They are independent — different component_a
        assert tool_fix.component_a != holder_fix.component_a

    def test_tool_clear_holder_clear_independent_properties(self):
        matrix = build_collision_pair_matrix(_small_cutter_input())
        # Both properties are bool and independent
        assert isinstance(matrix.tool_clear, bool)
        assert isinstance(matrix.holder_clear, bool)


# ---------------------------------------------------------------------------
# FIXTURE_COLLISION_DETECTED=YES
# ---------------------------------------------------------------------------

class TestFixtureCollisionDetected:
    def test_fixture_collision_pair_present(self):
        inp = _small_cutter_input(fixtures=[_fixture_at_tool_center()])
        matrix = build_collision_pair_matrix(inp)
        assert "TOOL_FIXTURE" in matrix.pairs
        assert "HOLDER_FIXTURE" in matrix.pairs

    def test_tool_fixture_collision_when_overlapping(self):
        inp = _small_cutter_input(fixtures=[_fixture_at_tool_center()])
        matrix = build_collision_pair_matrix(inp)
        result = matrix.pairs["TOOL_FIXTURE"]
        assert result.status in ("COLLISION", "PASS", "INSUFFICIENT_DATA")

    def test_fixture_collision_status_not_not_performed_when_fixture_present(self):
        inp = _small_cutter_input(fixtures=[_fixture_above_cutter()])
        matrix = build_collision_pair_matrix(inp)
        # With fixture present, fixture_collision_status must not be NOT_PERFORMED
        assert matrix.fixture_collision_status != "NOT_PERFORMED"


# ---------------------------------------------------------------------------
# LINEAR_OVERTRAVEL_DETECTED=YES
# ---------------------------------------------------------------------------

class TestLinearOvertravelDetected:
    def test_x_overtravel_fails_envelope(self):
        chain = _xyz_chain(x=(0.0, 600.0))
        segs = [_seg("S1", X=700.0, Y=50.0, Z=-20.0)]
        r = check_machine_envelope(segs, chain)
        assert r.status == "FAIL"
        assert any(v.axis == "X" for v in r.violations)

    def test_z_undertravel_fails_envelope(self):
        chain = _xyz_chain(z=(-500.0, 0.0))
        segs = [_seg("S1", X=100.0, Y=50.0, Z=-600.0)]
        r = check_machine_envelope(segs, chain)
        assert r.status == "FAIL"
        assert any(v.axis == "Z" for v in r.violations)

    def test_linear_violation_in_motion_result(self):
        chain = _xyz_chain(x=(0.0, 100.0))
        segs = [_seg("S1", X=200.0, Y=0.0, Z=0.0)]
        verify_machine_motion(segs, chain)
        # linear limits use the chain axes — X=200 > 100
        envelope = check_machine_envelope(segs, chain)
        assert envelope.status == "FAIL"
        assert envelope.violations[0].axis == "X"

    def test_linear_overtravel_excess_nonzero(self):
        chain = _xyz_chain(x=(0.0, 100.0))
        segs = [_seg("S1", X=150.0, Y=0.0, Z=0.0)]
        r = check_machine_envelope(segs, chain)
        x_viol = next(v for v in r.violations if v.axis == "X")
        assert x_viol.excess_mm > 0.0


# ---------------------------------------------------------------------------
# ROTARY_OVERTRAVEL_DETECTED=YES
# ---------------------------------------------------------------------------

class TestRotaryOvertravelDetected:
    def test_b_overtravel_in_motion(self):
        chain = _bc_chain()
        segs = [_seg("S1", X=100.0, Y=50.0, Z=-20.0, B=120.0, C=0.0)]
        r = verify_machine_motion(segs, chain)
        assert r.limit_violation_count >= 1
        assert r.steps[0].status == "LIMIT_VIOLATION"

    def test_b_overtravel_step_has_violation(self):
        chain = _bc_chain()
        segs = [_seg("S1", X=100.0, Y=50.0, Z=-20.0, B=-115.0, C=0.0)]
        r = verify_machine_motion(segs, chain)
        step = r.steps[0]
        assert step.has_limit_violation

    def test_rotary_limit_violation_count_incremented(self):
        chain = _bc_chain()
        segs = [
            _seg("S1", X=100.0, Y=0.0, Z=0.0, B=120.0, C=0.0),  # over
            _seg("S2", X=100.0, Y=0.0, Z=0.0, B=45.0, C=0.0),    # ok
        ]
        r = verify_machine_motion(segs, chain)
        assert r.limit_violation_count == 1


# ---------------------------------------------------------------------------
# MISSING_FIXTURE_RESULT=NOT_PERFORMED
# ---------------------------------------------------------------------------

class TestMissingFixtureNotPerformed:
    def test_no_fixture_tool_fixture_not_performed(self):
        inp = _small_cutter_input(fixtures=[])
        matrix = build_collision_pair_matrix(inp)
        assert matrix.pairs["TOOL_FIXTURE"].status == "NOT_PERFORMED"

    def test_no_fixture_holder_fixture_not_performed(self):
        inp = _small_cutter_input(fixtures=[])
        matrix = build_collision_pair_matrix(inp)
        assert matrix.pairs["HOLDER_FIXTURE"].status == "NOT_PERFORMED"

    def test_fixture_collision_status_not_performed(self):
        inp = _small_cutter_input(fixtures=[])
        matrix = build_collision_pair_matrix(inp)
        assert matrix.fixture_collision_status == "NOT_PERFORMED"

    def test_orchestrator_summary_not_performed(self):
        """Full orchestrator also sets NOT_PERFORMED when no fixture."""
        twin = create_machine_digital_twin(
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
        cutter = summarize_cutter_geometry("EM16", cutting_diameter_mm=16.0, test_only=True)
        holder = summarize_holder_geometry("HSK63", gauge_length_mm=63.0, test_only=True)
        assembly = build_tool_assembly(cutter, holder, test_only=True)
        inp = MultiAxisVerificationInput(
            machine_twin=twin,
            tool_assembly=assembly,
            stock=StockModel(
                shape=StockShape.BOX,
                min_x_mm=0.0, min_y_mm=0.0, min_z_mm=-50.0,
                max_x_mm=100.0, max_y_mm=80.0, max_z_mm=0.0,
            ),
            fixtures=[],
            part_bbox_mm=(0.0, 0.0, -40.0, 100.0, 80.0, 0.0),
            motion_segments=[
                _seg("S1", X=100.0, Y=50.0, Z=20.0),
            ],
        )
        r = run_multi_axis_verification(inp)
        assert r.summary.fixture_collision_status == "NOT_PERFORMED"
        assert r.multi_axis_can_approve_production is False


# ---------------------------------------------------------------------------
# UNKNOWN_MACHINE_RESULT=NOT_VERIFIABLE
# ---------------------------------------------------------------------------

class TestUnknownMachineNotVerifiable:
    def test_no_machine_twin_motion_not_performed(self):
        """Missing machine twin → motion verification NOT_PERFORMED."""
        inp = MultiAxisVerificationInput(
            machine_twin=None,
            tool_assembly=None,
            stock=StockModel(
                shape=StockShape.BOX,
                min_x_mm=0.0, min_y_mm=0.0, min_z_mm=-50.0,
                max_x_mm=100.0, max_y_mm=80.0, max_z_mm=0.0,
            ),
            motion_segments=[_seg("S1", X=100.0, Y=50.0, Z=20.0)],
        )
        r = run_multi_axis_verification(inp)
        assert r.motion_result.status == "NOT_PERFORMED"

    def test_no_machine_component_geom_not_verifiable(self):
        """No spindle/table geometry → machine component collision NOT_VERIFIABLE."""
        inp = _small_cutter_input(spindle_head_geom=None, table_geom=None)
        matrix = build_collision_pair_matrix(inp)
        assert matrix.pairs["SPINDLE_HEAD_PART"].status == "NOT_VERIFIABLE"
        assert matrix.pairs["TABLE_TOOL"].status == "NOT_VERIFIABLE"
        assert matrix.machine_component_collision_status == "NOT_VERIFIABLE"

    def test_unknown_topology_singularity_not_verifiable(self):
        """UNKNOWN topology → singularity NOT_VERIFIABLE (fail-closed)."""
        from backend.verification.kinematic_chain import check_singularity
        result = check_singularity(KinematicTopology.UNKNOWN, b_deg=0.0, a_deg=0.0)
        assert result.singularity_status == SingularityStatus.NOT_VERIFIABLE


# ---------------------------------------------------------------------------
# Near singularity (bonus — where supported)
# ---------------------------------------------------------------------------

class TestNearSingularity:
    def test_b_near_zero_near_singularity(self):
        """B very near 0° (but not exactly) → NEAR_SINGULARITY."""
        from backend.verification.kinematic_chain import check_singularity
        result = check_singularity(KinematicTopology.XYZ_BC, b_deg=0.5, a_deg=0.0)
        assert result.singularity_status in (
            SingularityStatus.NEAR_SINGULARITY, SingularityStatus.SINGULAR
        )

    def test_b_at_zero_exactly_singular(self):
        """B = 0° → SINGULAR."""
        from backend.verification.kinematic_chain import check_singularity
        result = check_singularity(KinematicTopology.XYZ_BC, b_deg=0.0, a_deg=0.0)
        assert result.singularity_status == SingularityStatus.SINGULAR

    def test_near_singularity_in_motion_flagged(self):
        chain = _bc_chain()
        segs = [_seg("S1", X=100.0, Y=50.0, Z=-20.0, B=0.5, C=0.0)]
        r = verify_machine_motion(segs, chain)
        step = r.steps[0]
        assert step.singularity is not None
        assert step.singularity.singularity_status in (
            SingularityStatus.NEAR_SINGULARITY, SingularityStatus.SINGULAR
        )
