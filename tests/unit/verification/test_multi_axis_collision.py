"""
Phase B/C — Multi-axis collision pair matrix tests.

Covers:
  Phase B  — Collision pair matrix: all pairs independently
  PASS/COLLISION/NOT_PERFORMED/NOT_VERIFIABLE
  Phase C  — Tool and holder pairs are always separate (never merged)
  Hard rules: fixture missing → NOT_PERFORMED, machine component missing → NOT_VERIFIABLE
"""


from backend.verification.machine_collision import MachineComponentGeometry
from backend.verification.multi_axis_collision import (
    CollisionPairMatrix,
    MultiAxisCollisionInput,
    build_collision_pair_matrix,
)
from backend.verification.stock import (
    FixtureGeometry,
    FixtureSource,
    FixtureType,
    StockModel,
    StockShape,
)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_stock() -> StockModel:
    return StockModel(
        shape=StockShape.BOX,
        min_x_mm=0.0, min_y_mm=0.0, min_z_mm=-50.0,
        max_x_mm=100.0, max_y_mm=80.0, max_z_mm=0.0,
    )


def _make_fixture(offset_z: float = 10.0) -> FixtureGeometry:
    return FixtureGeometry(
        fixture_id="FX-01",
        fixture_type=FixtureType.VISE_JAWS,
        source=FixtureSource.USER_DEFINED,
        min_x_mm=-10.0, min_y_mm=-10.0, min_z_mm=-60.0 + offset_z,
        max_x_mm=110.0, max_y_mm=90.0, max_z_mm=-50.0 + offset_z,
    )


def _make_spindle_geom(z_low: float = 50.0) -> MachineComponentGeometry:
    return MachineComponentGeometry(
        component_id="SPINDLE",
        min_x_mm=-40.0, min_y_mm=-40.0, min_z_mm=z_low,
        max_x_mm=40.0, max_y_mm=40.0, max_z_mm=200.0,
        geometry_fidelity="SIMPLIFIED",
        source="CATALOG",
    )


def _make_table_geom() -> MachineComponentGeometry:
    return MachineComponentGeometry(
        component_id="TABLE",
        min_x_mm=-300.0, min_y_mm=-250.0, min_z_mm=-100.0,
        max_x_mm=300.0, max_y_mm=250.0, max_z_mm=-50.0,
        geometry_fidelity="SIMPLIFIED",
        source="CATALOG",
    )


def _base_inp(**kwargs) -> MultiAxisCollisionInput:
    defaults = dict(
        cutter_radius_mm=8.0,
        cutter_length_mm=80.0,
        cutter_geometry_fidelity="PARAMETRIC_BREP",
        holder_gauge_length_mm=63.0,
        holder_max_diameter_mm=50.0,
        holder_geometry_fidelity="PARAMETRIC_BREP",
        tool_stickout_mm=30.0,
        stock=_make_stock(),
        part_bbox_mm=(0.0, 0.0, -40.0, 100.0, 80.0, 0.0),
    )
    defaults.update(kwargs)
    return MultiAxisCollisionInput(**defaults)


# ---------------------------------------------------------------------------
# Phase B — Collision pair matrix completeness
# ---------------------------------------------------------------------------

class TestCollisionPairMatrixCompleteness:
    def test_returns_collision_pair_matrix(self):
        matrix = build_collision_pair_matrix(_base_inp())
        assert isinstance(matrix, CollisionPairMatrix)

    def test_assembly_pairs_present(self):
        matrix = build_collision_pair_matrix(_base_inp())
        for key in ["TOOL_PART", "TOOL_STOCK", "TOOL_FIXTURE",
                    "HOLDER_PART", "HOLDER_STOCK", "HOLDER_FIXTURE"]:
            assert key in matrix.pairs, f"missing pair {key}"

    def test_machine_component_pairs_present(self):
        matrix = build_collision_pair_matrix(_base_inp(
            spindle_head_geom=_make_spindle_geom(),
            table_geom=_make_table_geom(),
        ))
        for key in ["SPINDLE_HEAD_PART", "SPINDLE_HEAD_STOCK",
                    "TABLE_TOOL", "TABLE_HOLDER", "TABLE_SPINDLE_HEAD"]:
            assert key in matrix.pairs, f"missing pair {key}"

    def test_each_pair_has_valid_status(self):
        matrix = build_collision_pair_matrix(_base_inp())
        valid = {"PASS", "COLLISION", "NOT_PERFORMED", "NOT_VERIFIABLE", "INSUFFICIENT_DATA"}
        for pid, pr in matrix.pairs.items():
            assert pr.status in valid, f"pair {pid} has invalid status {pr.status!r}"


# ---------------------------------------------------------------------------
# Phase C — Tool and holder always independent
# ---------------------------------------------------------------------------

class TestToolHolderSeparation:
    def test_tool_fixture_independent_from_holder_fixture(self):
        # Tool fits (small radius), holder collides (large diameter)
        inp = _base_inp(
            cutter_radius_mm=5.0,
            cutter_length_mm=30.0,
            cutter_geometry_fidelity="PARAMETRIC_BREP",
            holder_gauge_length_mm=70.0,
            holder_max_diameter_mm=120.0,  # very large → will collide with stock/fixture
            holder_geometry_fidelity="PARAMETRIC_BREP",
            tool_stickout_mm=30.0,
            fixtures=[_make_fixture()],
        )
        matrix = build_collision_pair_matrix(inp)
        # Tool_FIXTURE and HOLDER_FIXTURE should be evaluated independently
        tool_fix = matrix.pairs.get("TOOL_FIXTURE")
        holder_fix = matrix.pairs.get("HOLDER_FIXTURE")
        assert tool_fix is not None
        assert holder_fix is not None
        # They may differ (one PASS, one COLLISION)
        # but they must both be present and independently evaluated
        assert tool_fix.pair_id == "TOOL_FIXTURE"
        assert holder_fix.pair_id == "HOLDER_FIXTURE"
        assert tool_fix.component_a == "TOOL"
        assert holder_fix.component_a == "HOLDER"

    def test_tool_clear_property_checks_only_tool_pairs(self):
        matrix = build_collision_pair_matrix(_base_inp())
        # tool_clear is True only when ALL tool pairs are PASS (strict)
        # just verify the property doesn't throw and returns a bool
        assert isinstance(matrix.tool_clear, bool)

    def test_holder_clear_property_checks_only_holder_pairs(self):
        matrix = build_collision_pair_matrix(_base_inp())
        assert isinstance(matrix.holder_clear, bool)


# ---------------------------------------------------------------------------
# Hard Rule 2 — Fixture missing → NOT_PERFORMED (never PASS)
# ---------------------------------------------------------------------------

class TestHardRule2FixtureMissing:
    def test_no_fixture_tool_fixture_not_performed(self):
        inp = _base_inp(fixtures=[])
        matrix = build_collision_pair_matrix(inp)
        assert matrix.pairs["TOOL_FIXTURE"].status == "NOT_PERFORMED"

    def test_no_fixture_holder_fixture_not_performed(self):
        inp = _base_inp(fixtures=[])
        matrix = build_collision_pair_matrix(inp)
        assert matrix.pairs["HOLDER_FIXTURE"].status == "NOT_PERFORMED"

    def test_fixture_collision_status_not_performed_when_no_fixtures(self):
        inp = _base_inp(fixtures=[])
        matrix = build_collision_pair_matrix(inp)
        assert matrix.fixture_collision_status == "NOT_PERFORMED"

    def test_no_fixture_spindle_fixture_not_performed(self):
        inp = _base_inp(fixtures=[], spindle_head_geom=_make_spindle_geom())
        matrix = build_collision_pair_matrix(inp)
        assert matrix.pairs["SPINDLE_HEAD_FIXTURE"].status == "NOT_PERFORMED"


# ---------------------------------------------------------------------------
# Hard Rule 3 — Machine component missing → NOT_VERIFIABLE (never PASS)
# ---------------------------------------------------------------------------

class TestHardRule3MachineMissing:
    def test_no_spindle_head_spindle_part_not_verifiable(self):
        inp = _base_inp(spindle_head_geom=None)
        matrix = build_collision_pair_matrix(inp)
        assert matrix.pairs["SPINDLE_HEAD_PART"].status == "NOT_VERIFIABLE"

    def test_no_table_table_tool_not_verifiable(self):
        inp = _base_inp(table_geom=None)
        matrix = build_collision_pair_matrix(inp)
        assert matrix.pairs["TABLE_TOOL"].status == "NOT_VERIFIABLE"

    def test_no_table_no_spindle_table_spindle_head_not_verifiable(self):
        inp = _base_inp(spindle_head_geom=None, table_geom=None)
        matrix = build_collision_pair_matrix(inp)
        assert matrix.pairs["TABLE_SPINDLE_HEAD"].status == "NOT_VERIFIABLE"

    def test_machine_component_collision_status_not_verifiable_when_no_components(self):
        inp = _base_inp(spindle_head_geom=None, table_geom=None)
        matrix = build_collision_pair_matrix(inp)
        assert matrix.machine_component_collision_status == "NOT_VERIFIABLE"


# ---------------------------------------------------------------------------
# Collision detection
# ---------------------------------------------------------------------------

class TestCollisionDetection:
    def test_tool_vs_stock_no_collision_when_above_stock(self):
        # Cutter stickout 10mm, stock from -50 to 0 → cutter bottom at z=0 (no overlap)
        inp = _base_inp(
            cutter_radius_mm=8.0,
            cutter_length_mm=10.0,
            tool_stickout_mm=10.0,
            stock=StockModel(
                shape=StockShape.BOX,
                min_x_mm=0.0, min_y_mm=0.0, min_z_mm=-50.0,
                max_x_mm=100.0, max_y_mm=80.0, max_z_mm=0.0,
            ),
        )
        matrix = build_collision_pair_matrix(inp)
        # When cutter just touches stock top the overlap check is strict (<, not <=)
        # so "touching" is not collision
        assert matrix.pairs["TOOL_STOCK"].status in ("PASS", "NOT_PERFORMED", "INSUFFICIENT_DATA")

    def test_mc_vs_mc_collision_when_overlapping(self):
        geom_a = MachineComponentGeometry(
            component_id="COMP_A",
            min_x_mm=0.0, min_y_mm=0.0, min_z_mm=0.0,
            max_x_mm=100.0, max_y_mm=100.0, max_z_mm=100.0,
            geometry_fidelity="SIMPLIFIED",
        )
        geom_b = MachineComponentGeometry(
            component_id="COMP_B",
            min_x_mm=50.0, min_y_mm=50.0, min_z_mm=50.0,
            max_x_mm=150.0, max_y_mm=150.0, max_z_mm=150.0,
            geometry_fidelity="SIMPLIFIED",
        )
        inp = _base_inp(extra_machine_components=[geom_a, geom_b])
        matrix = build_collision_pair_matrix(inp)
        mc_pair = next(
            (v for k, v in matrix.pairs.items() if "MC_VS_MC" in k), None
        )
        assert mc_pair is not None
        assert mc_pair.status == "COLLISION"

    def test_mc_vs_mc_pass_when_separated(self):
        geom_a = MachineComponentGeometry(
            component_id="COMP_A",
            min_x_mm=0.0, min_y_mm=0.0, min_z_mm=0.0,
            max_x_mm=100.0, max_y_mm=100.0, max_z_mm=100.0,
            geometry_fidelity="SIMPLIFIED",
        )
        geom_b = MachineComponentGeometry(
            component_id="COMP_B",
            min_x_mm=200.0, min_y_mm=0.0, min_z_mm=0.0,
            max_x_mm=300.0, max_y_mm=100.0, max_z_mm=100.0,
            geometry_fidelity="SIMPLIFIED",
        )
        inp = _base_inp(extra_machine_components=[geom_a, geom_b])
        matrix = build_collision_pair_matrix(inp)
        mc_pair = next(
            (v for k, v in matrix.pairs.items() if "MC_VS_MC" in k), None
        )
        assert mc_pair is not None
        assert mc_pair.status == "PASS"

    def test_has_collision_property(self):
        matrix = build_collision_pair_matrix(_base_inp())
        assert isinstance(matrix.has_collision, bool)

    def test_collision_count_property(self):
        matrix = build_collision_pair_matrix(_base_inp())
        assert isinstance(matrix.collision_count, int)
        assert matrix.collision_count >= 0
