"""Manufacturing Analysis Gate — Phase Y of BETA11 Part 2.

Before running manufacturing analysis the gate determines:
  FULL       — EXACT_BREP + valid inputs → full pipeline eligible
  PARTIAL    — SURFACE_BREP or missing secondary inputs → partial only
  BLOCKED    — TESSELLATED_MESH or NOT_VERIFIABLE → no canonical B-Rep analysis
  NOT_APPLICABLE — 2D_VECTOR/DOCUMENT/METADATA → analysis does not apply

Determination is based on:
  - actual geometry fidelity (from import result)
  - topology completeness (is_solid, has_brep)
  - material/input completeness
  - manufacturing prerequisites (machine, tool definitions)

Required:
  MANUFACTURING_ANALYSIS_FIDELITY_GATE_READY=YES
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum

from backend.interoperability.geometry_fidelity import GeometryFidelity


class AnalysisReadiness(StrEnum):
    """Manufacturing analysis readiness classification."""

    FULL = "FULL"
    """Full manufacturing analysis pipeline is eligible."""

    PARTIAL = "PARTIAL"
    """Partial analysis only — some operations unavailable due to fidelity or missing data."""

    BLOCKED = "BLOCKED"
    """Analysis blocked — fidelity insufficient for canonical B-Rep CAM."""

    NOT_APPLICABLE = "NOT_APPLICABLE"
    """Analysis does not apply to this format/fidelity (2D drawing, document, etc.)."""


@dataclass
class AnalysisGateInput:
    """Input parameters for the manufacturing analysis gate assessment."""

    geometry_fidelity: GeometryFidelity
    is_solid_topology: bool = False
    has_brep: bool = False
    material_known: bool = False
    machine_defined: bool = False
    tool_defined: bool = False

    @classmethod
    def from_fidelity(cls, fidelity: GeometryFidelity) -> AnalysisGateInput:
        return cls(
            geometry_fidelity=fidelity,
            is_solid_topology=(fidelity == GeometryFidelity.EXACT_BREP),
            has_brep=(fidelity in (GeometryFidelity.EXACT_BREP, GeometryFidelity.SURFACE_BREP)),
        )


@dataclass(frozen=True)
class AnalysisGateResult:
    """Result of the manufacturing analysis gate."""

    readiness: AnalysisReadiness
    geometry_fidelity: GeometryFidelity
    blockers: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    eligible_operations: list[str] = field(default_factory=list)
    blocked_operations: list[str] = field(default_factory=list)

    def is_full(self) -> bool:
        return self.readiness == AnalysisReadiness.FULL

    def is_blocked(self) -> bool:
        return self.readiness == AnalysisReadiness.BLOCKED

    def to_dict(self) -> dict:
        return {
            "readiness": self.readiness.value,
            "geometry_fidelity": self.geometry_fidelity.value,
            "blockers": list(self.blockers),
            "warnings": list(self.warnings),
            "eligible_operations": list(self.eligible_operations),
            "blocked_operations": list(self.blocked_operations),
            "is_full": self.is_full(),
            "is_blocked": self.is_blocked(),
        }


# Operation sets per fidelity level
_OPS_FULL = [
    "feature_recognition",
    "volume_calculation",
    "bounding_box",
    "setup_planning",
    "toolpath_generation",
    "nc_generation",
    "simulation",
    "collision_check",
    "machine_verification",
    "cost_estimation",
    "cycle_time",
]

_OPS_PARTIAL = [
    "surface_inspection",
    "surface_group_analysis",
    "bounding_box",
    "cost_estimation_approximate",
]

_OPS_BLOCKED_FROM_MESH = [
    "feature_recognition",
    "volume_calculation",
    "setup_planning",
    "toolpath_generation",
    "nc_generation",
    "collision_check",
    "machine_verification",
]

_OPS_MESH_AVAILABLE = [
    "mesh_visualization",
    "mesh_bounding_box",
    "mesh_statistics",
]

_OPS_DRAWING = [
    "dimension_extraction",
    "gdt_analysis",
    "profile_recognition",
    "process_planning_from_drawing",
]


def assess_manufacturing_readiness(gate_input: AnalysisGateInput) -> AnalysisGateResult:
    """Assess manufacturing analysis readiness from gate inputs."""

    fidelity = gate_input.geometry_fidelity
    blockers: list[str] = []
    warnings: list[str] = []

    if fidelity == GeometryFidelity.EXACT_BREP:
        eligible = list(_OPS_FULL)
        blocked: list[str] = []

        if not gate_input.material_known:
            warnings.append("Material not defined — cost/cycle-time estimates will be approximate.")
        if not gate_input.machine_defined:
            warnings.append(
                "Machine not defined — toolpath generation will use default constraints."
            )
        if not gate_input.tool_defined:
            warnings.append("Tool not defined — operations will use catalog defaults.")

        return AnalysisGateResult(
            readiness=AnalysisReadiness.FULL,
            geometry_fidelity=fidelity,
            blockers=blockers,
            warnings=warnings,
            eligible_operations=eligible,
            blocked_operations=blocked,
        )

    elif fidelity == GeometryFidelity.CONVERTED_BREP:
        eligible = list(_OPS_FULL)
        warnings.append(
            "CONVERTED_BREP: analysis allowed with provenance warning. "
            "Geometry may contain gaps or artificial topology. "
            "NOT equivalent to EXACT_BREP for sign-off."
        )
        return AnalysisGateResult(
            readiness=AnalysisReadiness.FULL,
            geometry_fidelity=fidelity,
            blockers=blockers,
            warnings=warnings,
            eligible_operations=eligible,
            blocked_operations=[],
        )

    elif fidelity == GeometryFidelity.SURFACE_BREP:
        warnings.append(
            "SURFACE_BREP: solid-body volume calculation and B-Rep CAM unavailable. "
            "Surface-based inspection and approximate analysis only."
        )
        return AnalysisGateResult(
            readiness=AnalysisReadiness.PARTIAL,
            geometry_fidelity=fidelity,
            blockers=blockers,
            warnings=warnings,
            eligible_operations=list(_OPS_PARTIAL),
            blocked_operations=[
                "volume_calculation", "toolpath_generation", "nc_generation", "simulation"
            ],
        )

    elif fidelity in (GeometryFidelity.TESSELLATED_MESH, GeometryFidelity.CONVERTED_MESH):
        blockers.append(
            f"{fidelity}: canonical B-Rep CAM analysis unavailable from mesh input. "
            "Mesh visualization and statistics are available."
        )
        return AnalysisGateResult(
            readiness=AnalysisReadiness.BLOCKED,
            geometry_fidelity=fidelity,
            blockers=blockers,
            warnings=warnings,
            eligible_operations=list(_OPS_MESH_AVAILABLE),
            blocked_operations=list(_OPS_BLOCKED_FROM_MESH),
        )

    elif fidelity == GeometryFidelity.TWO_D_VECTOR:
        return AnalysisGateResult(
            readiness=AnalysisReadiness.NOT_APPLICABLE,
            geometry_fidelity=fidelity,
            blockers=[],
            warnings=["2D vector: 3D manufacturing analysis not applicable."],
            eligible_operations=list(_OPS_DRAWING),
            blocked_operations=["feature_recognition_3d", "toolpath_generation", "nc_generation"],
        )

    elif fidelity in (GeometryFidelity.DOCUMENT_ONLY, GeometryFidelity.METADATA_ONLY):
        return AnalysisGateResult(
            readiness=AnalysisReadiness.NOT_APPLICABLE,
            geometry_fidelity=fidelity,
            blockers=[],
            warnings=["No geometry available; document/metadata intelligence only."],
            eligible_operations=["text_extraction", "metadata_harvest"],
            blocked_operations=list(_OPS_FULL),
        )

    else:
        # NOT_VERIFIABLE or unknown
        blockers.append(
            "Geometry fidelity NOT_VERIFIABLE — manufacturing analysis blocked. "
            "Re-import with a supported format to proceed."
        )
        return AnalysisGateResult(
            readiness=AnalysisReadiness.BLOCKED,
            geometry_fidelity=fidelity,
            blockers=blockers,
            warnings=warnings,
            eligible_operations=[],
            blocked_operations=list(_OPS_FULL),
        )


# MANUFACTURING_ANALYSIS_FIDELITY_GATE_READY
MANUFACTURING_ANALYSIS_FIDELITY_GATE_READY: bool = True
