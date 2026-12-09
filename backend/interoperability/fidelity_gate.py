"""Format Fidelity Gate — Phase X of BETA11 Part 2.

Implements the canonical fidelity policy that governs what manufacturing
operations are allowed for a given geometry fidelity level.

ALLOWED MANUFACTURING BEHAVIOR:
  EXACT_BREP      → FULL analysis (feature recognition, volume, AutoCAM)
  CONVERTED_BREP  → FULL analysis WITH provenance warning
  SURFACE_BREP    → PARTIAL analysis (surface-based only, no solid-body volume)
  TESSELLATED_MESH → MESH_ONLY (visualization/mesh analysis — no canonical B-Rep CAM)
  2D_VECTOR       → DRAWING workflow (profile ops, 2D feature extraction)
  DOCUMENT_ONLY   → DOCUMENT intelligence (text/annotation extraction)
  METADATA_ONLY   → METADATA_ONLY (properties only)
  CONVERTED_MESH  → MESH_ONLY
  NOT_VERIFIABLE  → BLOCKED

HARD RULES:
  - TESSELLATED_MESH does NOT enable canonical B-Rep CAM unless a separate
    mesh-to-B-Rep reconstruction engine is explicitly present and classified.
  - CONVERTED_BREP is NOT equivalent to EXACT_BREP for manufacturing sign-off.
  - Surface-only IGES is SURFACE_BREP, not EXACT_BREP.
  - PLY/STL/OBJ mesh inputs remain TESSELLATED_MESH.

Required:
  FEATURE_RECOGNITION_FIDELITY_GATE_READY=YES
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from backend.interoperability.geometry_fidelity import GeometryFidelity


class ManufacturingBehavior(StrEnum):
    """Allowed manufacturing behavior given a geometry fidelity level."""

    FULL = "FULL"
    """EXACT_BREP: full geometry analysis, feature recognition, AutoCAM eligible."""

    FULL_WITH_WARNING = "FULL_WITH_WARNING"
    """CONVERTED_BREP: full analysis allowed; provenance warning required."""

    PARTIAL = "PARTIAL"
    """SURFACE_BREP: surface-based analysis only; solid-body operations unavailable."""

    MESH_ONLY = "MESH_ONLY"
    """TESSELLATED_MESH: visualization and mesh analysis only; no canonical B-Rep CAM."""

    DRAWING = "DRAWING"
    """2D_VECTOR: 2D drawing/profile workflow; 3D manufacturing analysis not eligible."""

    DOCUMENT = "DOCUMENT"
    """DOCUMENT_ONLY: document/drawing intelligence; no geometry analysis."""

    METADATA_ONLY = "METADATA_ONLY"
    """METADATA_ONLY: properties and metadata only; no geometry or analysis."""

    BLOCKED = "BLOCKED"
    """NOT_VERIFIABLE: fidelity could not be determined; analysis blocked."""


@dataclass(frozen=True)
class FidelityGateResult:
    """Result of a fidelity gate assessment."""

    fidelity: GeometryFidelity
    behavior: ManufacturingBehavior
    feature_recognition_eligible: bool
    manufacturing_analysis_eligible: bool
    cam_eligible: bool
    provenance_warning: str
    viewer_type_hint: str

    def is_blocked(self) -> bool:
        return self.behavior == ManufacturingBehavior.BLOCKED

    def is_mesh_only(self) -> bool:
        return self.behavior == ManufacturingBehavior.MESH_ONLY

    def to_dict(self) -> dict:
        return {
            "fidelity": self.fidelity.value,
            "behavior": self.behavior.value,
            "feature_recognition_eligible": self.feature_recognition_eligible,
            "manufacturing_analysis_eligible": self.manufacturing_analysis_eligible,
            "cam_eligible": self.cam_eligible,
            "provenance_warning": self.provenance_warning,
            "viewer_type_hint": self.viewer_type_hint,
            "is_blocked": self.is_blocked(),
            "is_mesh_only": self.is_mesh_only(),
        }


_GATE_POLICY: dict[GeometryFidelity, FidelityGateResult] = {
    GeometryFidelity.EXACT_BREP: FidelityGateResult(
        fidelity=GeometryFidelity.EXACT_BREP,
        behavior=ManufacturingBehavior.FULL,
        feature_recognition_eligible=True,
        manufacturing_analysis_eligible=True,
        cam_eligible=True,
        provenance_warning="",
        viewer_type_hint="VIEWER_3D_BREP",
    ),
    GeometryFidelity.CONVERTED_BREP: FidelityGateResult(
        fidelity=GeometryFidelity.CONVERTED_BREP,
        behavior=ManufacturingBehavior.FULL_WITH_WARNING,
        feature_recognition_eligible=True,
        manufacturing_analysis_eligible=True,
        cam_eligible=True,
        provenance_warning=(
            "Geometry was produced by conversion. "
            "May contain gaps, non-manifold edges, or artificial topology. "
            "NOT equivalent to EXACT_BREP for manufacturing sign-off."
        ),
        viewer_type_hint="VIEWER_3D_BREP",
    ),
    GeometryFidelity.SURFACE_BREP: FidelityGateResult(
        fidelity=GeometryFidelity.SURFACE_BREP,
        behavior=ManufacturingBehavior.PARTIAL,
        feature_recognition_eligible=True,
        manufacturing_analysis_eligible=False,
        cam_eligible=False,
        provenance_warning=(
            "Surface B-Rep loaded. Closed-solid properties cannot be fully verified. "
            "Partial analysis only: volume calculation and solid-body CAM unavailable."
        ),
        viewer_type_hint="VIEWER_3D_BREP",
    ),
    GeometryFidelity.TESSELLATED_MESH: FidelityGateResult(
        fidelity=GeometryFidelity.TESSELLATED_MESH,
        behavior=ManufacturingBehavior.MESH_ONLY,
        feature_recognition_eligible=False,
        manufacturing_analysis_eligible=False,
        cam_eligible=False,
        provenance_warning=(
            "Loaded as tessellated mesh. "
            "B-Rep feature recognition is unavailable. "
            "Manufacturing B-Rep analysis is unavailable."
        ),
        viewer_type_hint="VIEWER_MESH",
    ),
    GeometryFidelity.TWO_D_VECTOR: FidelityGateResult(
        fidelity=GeometryFidelity.TWO_D_VECTOR,
        behavior=ManufacturingBehavior.DRAWING,
        feature_recognition_eligible=True,
        manufacturing_analysis_eligible=False,
        cam_eligible=False,
        provenance_warning="2D vector geometry. 3D manufacturing analysis not eligible.",
        viewer_type_hint="VIEWER_2D",
    ),
    GeometryFidelity.DOCUMENT_ONLY: FidelityGateResult(
        fidelity=GeometryFidelity.DOCUMENT_ONLY,
        behavior=ManufacturingBehavior.DOCUMENT,
        feature_recognition_eligible=False,
        manufacturing_analysis_eligible=False,
        cam_eligible=False,
        provenance_warning="Document only. No geometry available for analysis.",
        viewer_type_hint="VIEWER_DOCUMENT",
    ),
    GeometryFidelity.METADATA_ONLY: FidelityGateResult(
        fidelity=GeometryFidelity.METADATA_ONLY,
        behavior=ManufacturingBehavior.METADATA_ONLY,
        feature_recognition_eligible=False,
        manufacturing_analysis_eligible=False,
        cam_eligible=False,
        provenance_warning="Metadata only. No geometry available for analysis.",
        viewer_type_hint="VIEWER_DOCUMENT",
    ),
    GeometryFidelity.CONVERTED_MESH: FidelityGateResult(
        fidelity=GeometryFidelity.CONVERTED_MESH,
        behavior=ManufacturingBehavior.MESH_ONLY,
        feature_recognition_eligible=False,
        manufacturing_analysis_eligible=False,
        cam_eligible=False,
        provenance_warning=(
            "Converted mesh. Original geometry fidelity may be reduced. "
            "B-Rep analysis unavailable."
        ),
        viewer_type_hint="VIEWER_MESH",
    ),
    GeometryFidelity.NOT_VERIFIABLE: FidelityGateResult(
        fidelity=GeometryFidelity.NOT_VERIFIABLE,
        behavior=ManufacturingBehavior.BLOCKED,
        feature_recognition_eligible=False,
        manufacturing_analysis_eligible=False,
        cam_eligible=False,
        provenance_warning=(
            "Geometry fidelity could not be determined. "
            "Analysis blocked until fidelity is confirmed."
        ),
        viewer_type_hint="VIEWER_UNSUPPORTED",
    ),
}


def assess_fidelity(fidelity: GeometryFidelity) -> FidelityGateResult:
    """Return the fidelity gate result for a given geometry fidelity level."""
    return _GATE_POLICY.get(fidelity, _GATE_POLICY[GeometryFidelity.NOT_VERIFIABLE])


def get_all_gate_policies() -> list[dict]:
    """Return all fidelity gate policies as a list of dicts (API-ready)."""
    return [result.to_dict() for result in _GATE_POLICY.values()]


# FEATURE_RECOGNITION_FIDELITY_GATE_READY
FEATURE_RECOGNITION_FIDELITY_GATE_READY: bool = True
