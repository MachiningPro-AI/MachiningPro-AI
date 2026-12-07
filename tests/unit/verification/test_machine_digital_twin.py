"""
Phase B/C — Machine Digital Twin and geometry fidelity tests.

Covers:
  Phase B  — MachineDigitalTwin model construction
  Phase C  — Geometry fidelity classification
  Safety   — HARD RULE 3 safety constants
"""

import pytest

from backend.verification.kinematic_chain import KinematicTopology
from backend.verification.machine_digital_twin import (
    FULL_5AXIS_PRODUCTION_VERIFICATION,
    MACHINE_DIGITAL_TWIN_CAN_APPROVE_PRODUCTION,
    MachineDigitalTwin,
    MachineGeometryFidelity,
    MachineTwinSafetyConstants,
    classify_geometry_fidelity,
    create_machine_digital_twin,
)

# ---------------------------------------------------------------------------
# Safety invariants — HARD RULE 3
# ---------------------------------------------------------------------------

class TestSafetyInvariants:
    def test_twin_cannot_approve_production(self):
        assert MACHINE_DIGITAL_TWIN_CAN_APPROVE_PRODUCTION is False

    def test_full_5axis_production_verification_is_false(self):
        assert FULL_5AXIS_PRODUCTION_VERIFICATION is False

    def test_safety_constants_dataclass_defaults_false(self):
        s = MachineTwinSafetyConstants()
        assert s.machine_digital_twin_can_approve_production is False
        assert s.full_5axis_production_verification is False
        assert s.real_machine_write_enabled is False
        assert s.nc_program_can_dispatch_cnc is False

    def test_safety_constants_raise_on_true(self):
        with pytest.raises(ValueError, match="production flags must be False"):
            MachineTwinSafetyConstants(machine_digital_twin_can_approve_production=True)

    def test_safety_constants_raise_on_any_true(self):
        with pytest.raises(ValueError):
            MachineTwinSafetyConstants(real_machine_write_enabled=True)

    def test_twin_has_embedded_safety_constants(self):
        t = create_machine_digital_twin("TEST-01", test_only=True)
        assert t.safety.machine_digital_twin_can_approve_production is False
        assert t.safety.real_machine_write_enabled is False


# ---------------------------------------------------------------------------
# Phase C — Geometry fidelity classification
# ---------------------------------------------------------------------------

class TestClassifyGeometryFidelity:
    def test_no_data_gives_not_available(self):
        f = classify_geometry_fidelity()
        assert f == MachineGeometryFidelity.NOT_AVAILABLE

    def test_bounding_box_only_gives_bounding_volume(self):
        f = classify_geometry_fidelity(has_bounding_box=True, has_parametric_dims=False)
        assert f == MachineGeometryFidelity.BOUNDING_VOLUME

    def test_parametric_dims_gives_simplified(self):
        f = classify_geometry_fidelity(has_parametric_dims=True)
        assert f == MachineGeometryFidelity.SIMPLIFIED

    def test_brep_file_supplier_gives_supplier_model(self):
        f = classify_geometry_fidelity(has_brep_file=True, brep_source="SUPPLIER")
        assert f == MachineGeometryFidelity.SUPPLIER_MODEL

    def test_brep_file_catalog_gives_catalog_brep(self):
        f = classify_geometry_fidelity(has_brep_file=True, brep_source="CATALOG")
        assert f == MachineGeometryFidelity.CATALOG_BREP

    def test_brep_file_parametric_gives_parametric(self):
        f = classify_geometry_fidelity(has_brep_file=True, brep_source="PARAMETRIC")
        assert f == MachineGeometryFidelity.PARAMETRIC

    def test_brep_file_unknown_source_gives_simplified(self):
        # has BREP but unknown source — conservative: SIMPLIFIED, not CATALOG_BREP
        f = classify_geometry_fidelity(has_brep_file=True, brep_source="NONE")
        assert f == MachineGeometryFidelity.SIMPLIFIED

    def test_no_brep_metadata_alone_never_catalog_brep(self):
        # HARD RULE 1: cannot infer CATALOG_BREP from metadata
        f = classify_geometry_fidelity(
            has_brep_file=False,
            has_parametric_dims=True,
            has_bounding_box=True,
        )
        assert f != MachineGeometryFidelity.CATALOG_BREP
        assert f != MachineGeometryFidelity.SUPPLIER_MODEL


# ---------------------------------------------------------------------------
# Phase B — MachineDigitalTwin construction via factory
# ---------------------------------------------------------------------------

class TestCreateMachineDigitalTwin3Axis:
    def _make(self) -> MachineDigitalTwin:
        return create_machine_digital_twin(
            machine_id="DMG-CMX600V",
            manufacturer="DMG Mori",
            model="CMX 600 V",
            controller="Siemens 840D sl",
            axis_count=3,
            topology=KinematicTopology.XYZ,
            spindle_max_rpm=14000,
            max_feed_mpm=30.0,
            tool_capacity=24,
            travel_x_mm=600.0,
            travel_y_mm=560.0,
            travel_z_mm=500.0,
            test_only=True,
        )

    def test_machine_id_stored(self):
        t = self._make()
        assert t.machine_id == "DMG-CMX600V"

    def test_manufacturer_stored(self):
        t = self._make()
        assert t.manufacturer == "DMG Mori"

    def test_topology_stored(self):
        t = self._make()
        assert t.kinematic_topology == KinematicTopology.XYZ

    def test_spindle_rpm_stored(self):
        t = self._make()
        assert t.spindle_max_rpm == 14000

    def test_tool_capacity_stored(self):
        t = self._make()
        assert t.tool_capacity == 24

    def test_fidelity_simplified_from_travel_dims(self):
        t = self._make()
        assert t.machine_geometry_fidelity == MachineGeometryFidelity.SIMPLIFIED

    def test_is_known_true(self):
        t = self._make()
        assert t.is_known is True

    def test_is_5axis_false(self):
        t = self._make()
        assert t.is_5axis is False

    def test_has_rotary_axes_false(self):
        t = self._make()
        assert t.has_rotary_axes is False

    def test_kinematic_chain_has_linear_axes(self):
        t = self._make()
        assert t.kinematic_chain is not None
        labels = {a.label for a in t.kinematic_chain.linear_axes}
        assert "X" in labels
        assert "Y" in labels
        assert "Z" in labels

    def test_test_only_set(self):
        t = self._make()
        assert t.test_only is True

    def test_describe_topology_contains_3axis(self):
        t = self._make()
        desc = t.describe_topology()
        assert "3-axis" in desc


class TestCreateMachineDigitalTwin5Axis:
    def _make(self) -> MachineDigitalTwin:
        return create_machine_digital_twin(
            machine_id="DMU-50",
            manufacturer="DMG Mori",
            model="DMU 50",
            axis_count=5,
            topology=KinematicTopology.XYZ_BC,
            travel_x_mm=500.0,
            travel_y_mm=400.0,
            travel_z_mm=400.0,
            rotary_axes=[
                {
                    "label": "B",
                    "rotation_axis": "Y",
                    "side": "TOOL",
                    "limit_min": -110.0,
                    "limit_max": 110.0,
                    "source": "CATALOG",
                },
                {
                    "label": "C",
                    "rotation_axis": "Z",
                    "side": "PART",
                    "limit_min": -9999.0,
                    "limit_max": 9999.0,
                    "source": "CATALOG",
                },
            ],
            test_only=True,
        )

    def test_is_5axis_true(self):
        t = self._make()
        assert t.is_5axis is True

    def test_has_rotary_axes_true(self):
        t = self._make()
        assert t.has_rotary_axes is True

    def test_kinematic_chain_has_b_and_c(self):
        t = self._make()
        labels = {a.label for a in t.kinematic_chain.rotary_axes}
        assert "B" in labels
        assert "C" in labels

    def test_b_limit_stored(self):
        t = self._make()
        b_ax = next(a for a in t.kinematic_chain.rotary_axes if a.label == "B")
        assert b_ax.limit_min == pytest.approx(-110.0)
        assert b_ax.limit_max == pytest.approx(110.0)

    def test_describe_topology_head_table(self):
        t = self._make()
        desc = t.describe_topology()
        assert "head-table" in desc

    def test_safety_constants_embedded(self):
        t = self._make()
        assert t.safety.machine_digital_twin_can_approve_production is False


class TestCreateMachineDigitalTwinNoTravel:
    def test_no_travel_gives_not_available_fidelity(self):
        t = create_machine_digital_twin(
            machine_id="UNKNOWN-M",
            axis_count=3,
            topology=KinematicTopology.UNKNOWN,
            test_only=True,
        )
        assert t.machine_geometry_fidelity == MachineGeometryFidelity.NOT_AVAILABLE

    def test_is_known_false_for_unknown_topology(self):
        t = create_machine_digital_twin(
            machine_id="UNKNOWN-M",
            topology=KinematicTopology.UNKNOWN,
            test_only=True,
        )
        assert t.is_known is False
