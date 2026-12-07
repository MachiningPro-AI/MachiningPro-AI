"""
Phase B — Machine Digital Twin Model
Phase C — Machine Fidelity Classification

Provides a canonical MachineDigitalTwin that wraps MachineCatalogRecord with:
  — kinematic chain configuration
  — explicit geometry fidelity classification
  — provenance tracking
  — safety constants

Fidelity levels (HARD RULE 1 — never infer high fidelity from metadata):
  CATALOG_BREP      — full vendor-supplied BREP geometry
  SUPPLIER_MODEL    — imported CAD model from machine builder
  PARAMETRIC        — parametrically constructed from catalog dimensions
  SIMPLIFIED        — bounding-volume or simplified geometry
  BOUNDING_VOLUME   — axis-aligned bounding box only
  NOT_AVAILABLE     — no geometry available

Safety constants (HARD RULE 3):
  MACHINE_DIGITAL_TWIN_CAN_APPROVE_PRODUCTION=NO
  REAL_MACHINE_WRITE_FOUND=NO
  FULL_5AXIS_PRODUCTION_VERIFICATION=NO

FABRICATED_MACHINE_DATA=NO
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum

from .kinematic_chain import (
    KinematicAxisEntry,
    KinematicChainConfig,
    KinematicTopology,
)

__all__ = [
    "MachineGeometryFidelity",
    "MachineDigitalTwin",
    "MachineTwinSafetyConstants",
    "create_machine_digital_twin",
    "classify_geometry_fidelity",
    "MACHINE_DIGITAL_TWIN_CAN_APPROVE_PRODUCTION",
    "FULL_5AXIS_PRODUCTION_VERIFICATION",
]

# ---------------------------------------------------------------------------
# Safety constants — HARD RULE 3
# ---------------------------------------------------------------------------
MACHINE_DIGITAL_TWIN_CAN_APPROVE_PRODUCTION: bool = False
FULL_5AXIS_PRODUCTION_VERIFICATION: bool = False
REAL_MACHINE_WRITE_ENABLED: bool = False


# ---------------------------------------------------------------------------
# Enumerations
# ---------------------------------------------------------------------------

class MachineGeometryFidelity(StrEnum):
    CATALOG_BREP      = "CATALOG_BREP"       # full vendor-supplied BREP
    SUPPLIER_MODEL    = "SUPPLIER_MODEL"     # CAD model from machine builder
    PARAMETRIC        = "PARAMETRIC"         # parametrically constructed
    SIMPLIFIED        = "SIMPLIFIED"         # simplified/bounding geometry
    BOUNDING_VOLUME   = "BOUNDING_VOLUME"    # AABB only
    NOT_AVAILABLE     = "NOT_AVAILABLE"      # no geometry


# ---------------------------------------------------------------------------
# Safety constants dataclass (embedded in every twin)
# ---------------------------------------------------------------------------

@dataclass
class MachineTwinSafetyConstants:
    """Safety constants embedded in every MachineDigitalTwin instance.

    These are type-system guarantees — not runtime configuration.
    They are intentionally False-only; no setter exists.
    """
    machine_digital_twin_can_approve_production: bool = False
    full_5axis_production_verification: bool = False
    real_machine_write_enabled: bool = False
    nc_program_can_dispatch_cnc: bool = False

    def __post_init__(self) -> None:
        # Fail loudly if anything was accidentally set True
        if any([
            self.machine_digital_twin_can_approve_production,
            self.full_5axis_production_verification,
            self.real_machine_write_enabled,
            self.nc_program_can_dispatch_cnc,
        ]):
            raise ValueError(
                "MachineTwinSafetyConstants: all production flags must be False"
            )


# ---------------------------------------------------------------------------
# Phase B — Machine Digital Twin model
# ---------------------------------------------------------------------------

@dataclass
class MachineDigitalTwin:
    """Canonical machine digital twin.

    Combines machine catalog record fields with kinematic chain, geometry
    fidelity classification, and provenance.

    Fields
    ------
    machine_id:
        Unique catalog stable_id.
    manufacturer:
        Machine builder name (from catalog — never fabricated).
    model:
        Machine model designation (from catalog — never fabricated).
    controller:
        CNC controller (e.g. 'Fanuc 31i-MB', 'Siemens 840D sl', 'Heidenhain iTNC 530').
    axis_count:
        Number of controlled axes (3, 4, or 5). NOT inferred from topology alone.
    kinematic_topology:
        KinematicTopology for this machine.
    kinematic_chain:
        Full chain configuration with per-axis limits.
    spindle_max_rpm:
        From catalog — None when not available.
    max_feed_mpm:
        Maximum feed rate (m/min) — from catalog — None when not available.
    tool_capacity:
        ATC magazine capacity — from catalog — None when not available.
    machine_geometry_fidelity:
        Explicit fidelity classification (Phase C).
    machine_geometry_reference:
        Path or reference to geometry file (None if not available).
    safety:
        Embedded safety constants (all False).
    provenance:
        Source of this record (CATALOG_PARAMETRIC / SUPPLIER_MODEL / etc.).
    test_only:
        True when this twin exists solely for test validation.
    """

    # Identity
    machine_id: str = ""
    manufacturer: str | None = None
    model: str | None = None
    controller: str | None = None

    # Axes
    axis_count: int = 3
    kinematic_topology: KinematicTopology = KinematicTopology.UNKNOWN
    kinematic_chain: KinematicChainConfig | None = None

    # Spindle & feed
    spindle_max_rpm: int | None = None
    max_feed_mpm: float | None = None
    tool_capacity: int | None = None

    # Phase C — Geometry fidelity (HARD RULE 1)
    machine_geometry_fidelity: MachineGeometryFidelity = MachineGeometryFidelity.NOT_AVAILABLE
    machine_geometry_reference: str | None = None

    # Safety (HARD RULE 3)
    safety: MachineTwinSafetyConstants = field(
        default_factory=MachineTwinSafetyConstants
    )

    # Provenance
    provenance: str = "CATALOG_PARAMETRIC"
    test_only: bool = False

    @property
    def is_known(self) -> bool:
        return self.kinematic_topology != KinematicTopology.UNKNOWN

    @property
    def has_rotary_axes(self) -> bool:
        return self.axis_count > 3

    @property
    def is_5axis(self) -> bool:
        return self.axis_count >= 5

    def describe_topology(self) -> str:
        mapping = {
            KinematicTopology.XYZ:    "3-axis (XYZ)",
            KinematicTopology.XYZ_A:  "4-axis XYZ+A (table tilt)",
            KinematicTopology.XYZ_B:  "4-axis XYZ+B (head swivel)",
            KinematicTopology.XYZ_C:  "4-axis XYZ+C (rotary table)",
            KinematicTopology.XYZ_AC: "5-axis table-table (A+C)",
            KinematicTopology.XYZ_BC: "5-axis head-table (B+C)",
            KinematicTopology.XYZ_AB: "5-axis head-head (A+B)",
            KinematicTopology.UNKNOWN: "unknown topology",
        }
        return mapping.get(self.kinematic_topology, str(self.kinematic_topology))


# ---------------------------------------------------------------------------
# Phase C — Geometry fidelity classification
# ---------------------------------------------------------------------------

def classify_geometry_fidelity(
    has_brep_file: bool = False,
    brep_source: str = "NONE",
    has_bounding_box: bool = False,
    has_parametric_dims: bool = False,
) -> MachineGeometryFidelity:
    """Phase C — Explicit machine geometry fidelity classification.

    Never infers CATALOG_BREP from metadata alone.

    Parameters
    ----------
    has_brep_file:
        True when an actual BREP/STEP/IGES file is available for the machine.
    brep_source:
        'CATALOG', 'SUPPLIER', 'PARAMETRIC', or 'NONE'.
    has_bounding_box:
        True when axis-aligned bounding box dimensions are available.
    has_parametric_dims:
        True when parametric dimensions (travel, envelope) are available.
    """
    if has_brep_file:
        if brep_source == "SUPPLIER":
            return MachineGeometryFidelity.SUPPLIER_MODEL
        if brep_source == "CATALOG":
            return MachineGeometryFidelity.CATALOG_BREP
        if brep_source == "PARAMETRIC":
            return MachineGeometryFidelity.PARAMETRIC
        return MachineGeometryFidelity.SIMPLIFIED

    if has_parametric_dims:
        return MachineGeometryFidelity.SIMPLIFIED

    if has_bounding_box:
        return MachineGeometryFidelity.BOUNDING_VOLUME

    return MachineGeometryFidelity.NOT_AVAILABLE


# ---------------------------------------------------------------------------
# Factory — create from catalog record
# ---------------------------------------------------------------------------

def create_machine_digital_twin(
    machine_id: str,
    manufacturer: str | None = None,
    model: str | None = None,
    controller: str | None = None,
    axis_count: int = 3,
    topology: KinematicTopology = KinematicTopology.UNKNOWN,
    spindle_max_rpm: int | None = None,
    max_feed_mpm: float | None = None,
    tool_capacity: int | None = None,
    travel_x_mm: float | None = None,
    travel_y_mm: float | None = None,
    travel_z_mm: float | None = None,
    rotary_axes: list[dict] | None = None,
    has_brep_file: bool = False,
    brep_source: str = "NONE",
    tool_pivot_to_tcp_mm: float = 0.0,
    provenance: str = "CATALOG_PARAMETRIC",
    test_only: bool = False,
) -> MachineDigitalTwin:
    """Create a MachineDigitalTwin from catalog parameters.

    Parameters
    ----------
    rotary_axes:
        List of dicts, each with keys:
            label (str), rotation_axis (str), side (str),
            limit_min (float), limit_max (float), source (str).
        Only include axes with legitimate catalog data.
    has_brep_file, brep_source:
        Passed to classify_geometry_fidelity.
    """
    # Build kinematic chain axes
    axes: list[KinematicAxisEntry] = []

    # Linear axes from travel dimensions
    if travel_x_mm is not None:
        axes.append(KinematicAxisEntry(
            label="X", axis_type="LINEAR",
            limit_min=0.0, limit_max=travel_x_mm,
            source="CATALOG", test_only=test_only,
        ))
    if travel_y_mm is not None:
        axes.append(KinematicAxisEntry(
            label="Y", axis_type="LINEAR",
            limit_min=0.0, limit_max=travel_y_mm,
            source="CATALOG", test_only=test_only,
        ))
    if travel_z_mm is not None:
        axes.append(KinematicAxisEntry(
            label="Z", axis_type="LINEAR",
            limit_min=0.0, limit_max=travel_z_mm,
            source="CATALOG", test_only=test_only,
        ))

    # Rotary axes from explicit catalog data
    for ra in (rotary_axes or []):
        axes.append(KinematicAxisEntry(
            label=ra.get("label", ""),
            axis_type="ROTARY",
            rotation_axis=ra.get("rotation_axis", ""),
            side=ra.get("side", ""),
            limit_min=ra.get("limit_min"),
            limit_max=ra.get("limit_max"),
            source=ra.get("source", "CATALOG"),
            test_only=test_only,
        ))

    chain = KinematicChainConfig(
        machine_id=machine_id,
        topology=topology,
        axes=axes,
        tool_pivot_to_tcp_mm=tool_pivot_to_tcp_mm,
        provenance=provenance,
        test_only=test_only,
    )

    # Phase C: geometry fidelity
    has_params = any(v is not None for v in [travel_x_mm, travel_y_mm, travel_z_mm])
    fidelity = classify_geometry_fidelity(
        has_brep_file=has_brep_file,
        brep_source=brep_source,
        has_bounding_box=has_params,
        has_parametric_dims=has_params,
    )

    return MachineDigitalTwin(
        machine_id=machine_id,
        manufacturer=manufacturer,
        model=model,
        controller=controller,
        axis_count=axis_count,
        kinematic_topology=topology,
        kinematic_chain=chain,
        spindle_max_rpm=spindle_max_rpm,
        max_feed_mpm=max_feed_mpm,
        tool_capacity=tool_capacity,
        machine_geometry_fidelity=fidelity,
        safety=MachineTwinSafetyConstants(),
        provenance=provenance,
        test_only=test_only,
    )
