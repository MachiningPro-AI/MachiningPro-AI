"""Canonical geometry fidelity model — Phase C of BETA11 Part 1.

Fidelity describes what a successfully imported file actually provides,
not what was requested. Fidelity is set by the import pipeline, never by
filename extension alone.

HARD RULES
----------
- Never represent converted geometry as native exact geometry.
- CONVERTED_BREP is not equivalent to EXACT_BREP for manufacturing analysis.
- NOT_VERIFIABLE is used only when the pipeline cannot determine fidelity.
"""
from __future__ import annotations

from enum import StrEnum, unique


@unique
class GeometryFidelity(StrEnum):
    """Fidelity of geometry available after import."""

    EXACT_BREP = "EXACT_BREP"
    """Native B-Rep with exact topology — full surfaces, edges, vertices.
    Feature recognition, volume calculation, and AutoCAM are eligible."""

    SURFACE_BREP = "SURFACE_BREP"
    """B-Rep surfaces without guaranteed watertight solid.
    Open shells, untrimmed surfaces, or CATIA/IGES surface exports.
    Feature recognition is PARTIAL (no volume features)."""

    TESSELLATED_MESH = "TESSELLATED_MESH"
    """Polygon mesh — STL, PLY, faceted STEP/IGES, etc.
    Volume approximation only; feature recognition NOT eligible."""

    TWO_D_VECTOR = "2D_VECTOR"
    """2D vector geometry — DXF/DWG drawing entities (arcs, lines, splines).
    Drawing analysis eligible; 3D manufacturing analysis NOT eligible."""

    DOCUMENT_ONLY = "DOCUMENT_ONLY"
    """Document without extractable geometry — PDF, DOCX, etc.
    Text/annotation extraction only."""

    METADATA_ONLY = "METADATA_ONLY"
    """Only metadata/properties extracted — no geometry present."""

    CONVERTED_BREP = "CONVERTED_BREP"
    """B-Rep produced by conversion from mesh or surface model.
    May contain gaps, non-manifold edges, or artificial topology.
    NOT equivalent to EXACT_BREP for manufacturing sign-off."""

    CONVERTED_MESH = "CONVERTED_MESH"
    """Mesh produced by conversion from another format."""

    NOT_VERIFIABLE = "NOT_VERIFIABLE"
    """Import succeeded but fidelity cannot be determined from available data."""

    # --- helpers ---

    def is_manufacturing_eligible(self) -> bool:
        """True when geometry is sufficient for AutoCAM/manufacturing analysis."""
        return self in (GeometryFidelity.EXACT_BREP, GeometryFidelity.CONVERTED_BREP)

    def is_feature_recognition_eligible(self) -> bool:
        """True when feature recognition may proceed (may be PARTIAL)."""
        return self in (
            GeometryFidelity.EXACT_BREP,
            GeometryFidelity.SURFACE_BREP,
            GeometryFidelity.CONVERTED_BREP,
        )

    def is_drawing_eligible(self) -> bool:
        """True when drawing analysis may proceed."""
        return self in (GeometryFidelity.TWO_D_VECTOR, GeometryFidelity.DOCUMENT_ONLY)
