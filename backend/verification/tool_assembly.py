"""
Phase L — Tool Geometry
Phase M — Holder Geometry
Phase N — Tool Assembly

Builds canonical ToolAssemblyGeometry from:
  CuttingToolCatalogRecord  (cutter)
  ToolHolderCatalogRecord   (holder)
  HolderBRepResult          (holder geometry)
  Optional extension length

Fidelity levels:
  CATALOG_BREP      — full vendor-supplied BREP geometry
  PARAMETRIC_BREP   — parametrically constructed BREP
  SIMPLIFIED        — gauge_length only or partial dims
  NOT_AVAILABLE     — no geometry

Fail-closed contract:
  Missing geometry → fidelity=NOT_AVAILABLE (never PASS on absent data)
  Missing gauge_length → total assembly length NOT_AVAILABLE
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum

__all__ = [
    "ToolGeometryFidelity",
    "CutterGeometrySummary",
    "HolderGeometrySummary",
    "ToolAssemblyGeometry",
    "build_tool_assembly",
]


class ToolGeometryFidelity(StrEnum):
    CATALOG_BREP    = "CATALOG_BREP"
    PARAMETRIC_BREP = "PARAMETRIC_BREP"
    SIMPLIFIED      = "SIMPLIFIED"
    NOT_AVAILABLE   = "NOT_AVAILABLE"


# ---------------------------------------------------------------------------
# Phase L — Cutter geometry summary
# ---------------------------------------------------------------------------

@dataclass
class CutterGeometrySummary:
    """Phase L — Audited cutter geometry derived from CuttingToolCatalogRecord.

    All dimensions in mm.  None means not available in catalog record.
    """
    tool_id: str = ""
    tool_type: str = ""
    cutting_diameter_mm: float | None = None   # CUTTER diameter
    shank_diameter_mm: float | None = None     # SHANK diameter
    neck_diameter_mm: float | None = None      # NECK (optional)
    overall_length_mm: float | None = None     # full tool OAL
    flute_length_mm: float | None = None       # usable cutting depth
    shoulder_length_mm: float | None = None    # shoulder / reach
    number_of_flutes: int | None = None
    geometry_fidelity: ToolGeometryFidelity = ToolGeometryFidelity.NOT_AVAILABLE
    provenance: str = "CATALOG_PARAMETRIC"
    test_only: bool = False


def _classify_cutter_fidelity(
    has_diameter: bool,
    has_shank: bool,
    has_oal: bool,
    has_flute: bool,
) -> ToolGeometryFidelity:
    """Phase L — Cutter geometry fidelity from catalog completeness."""
    if has_diameter and has_shank and has_oal and has_flute:
        return ToolGeometryFidelity.PARAMETRIC_BREP
    if has_diameter and has_oal:
        return ToolGeometryFidelity.SIMPLIFIED
    if has_diameter:
        return ToolGeometryFidelity.SIMPLIFIED
    return ToolGeometryFidelity.NOT_AVAILABLE


def summarize_cutter_geometry(
    tool_id: str,
    tool_type: str = "",
    cutting_diameter_mm: float | None = None,
    shank_diameter_mm: float | None = None,
    neck_diameter_mm: float | None = None,
    overall_length_mm: float | None = None,
    flute_length_mm: float | None = None,
    shoulder_length_mm: float | None = None,
    number_of_flutes: int | None = None,
    provenance: str = "CATALOG_PARAMETRIC",
    test_only: bool = False,
) -> CutterGeometrySummary:
    fidelity = _classify_cutter_fidelity(
        has_diameter=cutting_diameter_mm is not None,
        has_shank=shank_diameter_mm is not None,
        has_oal=overall_length_mm is not None,
        has_flute=flute_length_mm is not None,
    )
    return CutterGeometrySummary(
        tool_id=tool_id,
        tool_type=tool_type,
        cutting_diameter_mm=cutting_diameter_mm,
        shank_diameter_mm=shank_diameter_mm,
        neck_diameter_mm=neck_diameter_mm,
        overall_length_mm=overall_length_mm,
        flute_length_mm=flute_length_mm,
        shoulder_length_mm=shoulder_length_mm,
        number_of_flutes=number_of_flutes,
        geometry_fidelity=fidelity,
        provenance=provenance,
        test_only=test_only,
    )


# ---------------------------------------------------------------------------
# Phase M — Holder geometry summary
# ---------------------------------------------------------------------------

@dataclass
class HolderGeometrySummary:
    """Phase M — Holder geometry derived from ToolHolderCatalogRecord.

    Holder is modeled separately from cutter (Phase M requirement).
    All dimensions in mm.  None means not available in catalog record.
    """
    holder_id: str = ""
    holder_type: str = ""
    # Body (interface / taper side)
    body_diameter_mm: float | None = None
    # Nose (cutter-clamping side)
    nose_diameter_mm: float | None = None
    # Lengths
    gauge_length_mm: float | None = None     # from spindle face to tool nose
    projection_mm: float | None = None       # tool stick-out from holder
    overall_length_mm: float | None = None
    # Extensions / reducers (None → not modeled)
    extension_body_mm: float | None = None
    geometry_fidelity: ToolGeometryFidelity = ToolGeometryFidelity.NOT_AVAILABLE
    provenance: str = "CATALOG_PARAMETRIC"
    test_only: bool = False


def _classify_holder_fidelity(
    has_gauge: bool,
    has_nose: bool,
    has_body: bool,
) -> ToolGeometryFidelity:
    """Phase M — Holder geometry fidelity.

    Full profile requires gauge_length + nose_diameter + body_diameter.
    gauge_length alone → SIMPLIFIED.
    Nothing → NOT_AVAILABLE.
    """
    if has_gauge and has_nose and has_body:
        return ToolGeometryFidelity.PARAMETRIC_BREP
    if has_gauge:
        return ToolGeometryFidelity.SIMPLIFIED
    return ToolGeometryFidelity.NOT_AVAILABLE


def summarize_holder_geometry(
    holder_id: str,
    holder_type: str = "",
    body_diameter_mm: float | None = None,
    nose_diameter_mm: float | None = None,
    gauge_length_mm: float | None = None,
    projection_mm: float | None = None,
    overall_length_mm: float | None = None,
    extension_body_mm: float | None = None,
    provenance: str = "CATALOG_PARAMETRIC",
    test_only: bool = False,
) -> HolderGeometrySummary:
    fidelity = _classify_holder_fidelity(
        has_gauge=gauge_length_mm is not None,
        has_nose=nose_diameter_mm is not None,
        has_body=body_diameter_mm is not None,
    )
    return HolderGeometrySummary(
        holder_id=holder_id,
        holder_type=holder_type,
        body_diameter_mm=body_diameter_mm,
        nose_diameter_mm=nose_diameter_mm,
        gauge_length_mm=gauge_length_mm,
        projection_mm=projection_mm,
        overall_length_mm=overall_length_mm,
        extension_body_mm=extension_body_mm,
        geometry_fidelity=fidelity,
        provenance=provenance,
        test_only=test_only,
    )


# ---------------------------------------------------------------------------
# Phase N — Tool assembly
# ---------------------------------------------------------------------------

@dataclass
class ToolAssemblyGeometry:
    """Phase N — Combined CUTTER + HOLDER + EXTENSION + GAUGE_LENGTH assembly.

    All dimensions in mm.  None means not computable from available data.

    total_assembly_length_mm:
        gauge_length (holder) + cutter OAL - holder_nose_to_cutter_overlap.
        Computed only when both gauge_length and cutter OAL are available.
        Simplified formula: gauge_length + cutter_oal (conservative: assumes
        no overlap).  Caller should provide explicit projection when available.

    max_assembly_diameter_mm:
        Max of body_diameter, nose_diameter, cutting_diameter.

    gauge_length_mm:
        Spindle-face to tool-nose distance (from holder, NOT inferred).
    """
    # Component summaries
    cutter: CutterGeometrySummary | None = None
    holder: HolderGeometrySummary | None = None

    # Extension
    extension_length_mm: float | None = None

    # Derived assembly dimensions (Phase N requirement)
    gauge_length_mm: float | None = None          # from holder catalog
    total_assembly_length_mm: float | None = None # gauge + cutter OAL + extension
    max_assembly_diameter_mm: float | None = None # max width in assembly

    # Overall fidelity (minimum of cutter and holder fidelity)
    assembly_fidelity: ToolGeometryFidelity = ToolGeometryFidelity.NOT_AVAILABLE

    provenance: str = "CATALOG_PARAMETRIC"
    test_only: bool = False
    warnings: list[str] = field(default_factory=list)


_FIDELITY_RANK: dict[ToolGeometryFidelity, int] = {
    ToolGeometryFidelity.CATALOG_BREP:    4,
    ToolGeometryFidelity.PARAMETRIC_BREP: 3,
    ToolGeometryFidelity.SIMPLIFIED:      2,
    ToolGeometryFidelity.NOT_AVAILABLE:   1,
}


def _min_fidelity(a: ToolGeometryFidelity, b: ToolGeometryFidelity) -> ToolGeometryFidelity:
    """Assembly fidelity = minimum of cutter and holder fidelity."""
    return a if _FIDELITY_RANK[a] <= _FIDELITY_RANK[b] else b


def build_tool_assembly(
    cutter: CutterGeometrySummary | None,
    holder: HolderGeometrySummary | None,
    extension_length_mm: float | None = None,
    provenance: str = "CATALOG_PARAMETRIC",
    test_only: bool = False,
) -> ToolAssemblyGeometry:
    """Phase N — Build ToolAssemblyGeometry from cutter + holder summaries.

    Parameters
    ----------
    cutter:
        CutterGeometrySummary from summarize_cutter_geometry().
    holder:
        HolderGeometrySummary from summarize_holder_geometry().
    extension_length_mm:
        Any extension between holder and cutter (mm).  None → no extension.

    Returns
    -------
    ToolAssemblyGeometry
        total_assembly_length_mm: conservative sum (no overlap assumed).
        max_assembly_diameter_mm: max of all available diameters.
        gauge_length_mm: from holder catalog record (NOT inferred).
    """
    warnings: list[str] = []

    # --- gauge_length from holder (Phase N: must come from holder catalog) ---
    gauge_length: float | None = None
    if holder and holder.gauge_length_mm is not None:
        gauge_length = holder.gauge_length_mm
    else:
        warnings.append("gauge_length_mm not available; total assembly length NOT computable")

    # --- total assembly length (Phase N) ---
    total_length: float | None = None
    cutter_oal = cutter.overall_length_mm if cutter else None
    if gauge_length is not None and cutter_oal is not None:
        total_length = gauge_length + cutter_oal
        if extension_length_mm is not None:
            total_length += extension_length_mm
    else:
        parts = []
        if gauge_length is None:
            parts.append("gauge_length")
        if cutter_oal is None:
            parts.append("cutter_oal")
        warnings.append(
            f"total_assembly_length NOT computable: missing {'+'.join(parts)}"
        )

    # --- max assembly diameter (Phase N) ---
    candidate_diameters: list[float] = []
    if cutter:
        if cutter.cutting_diameter_mm is not None:
            candidate_diameters.append(cutter.cutting_diameter_mm)
        if cutter.shank_diameter_mm is not None:
            candidate_diameters.append(cutter.shank_diameter_mm)
    if holder:
        if holder.body_diameter_mm is not None:
            candidate_diameters.append(holder.body_diameter_mm)
        if holder.nose_diameter_mm is not None:
            candidate_diameters.append(holder.nose_diameter_mm)
    max_diameter: float | None = max(candidate_diameters) if candidate_diameters else None
    if max_diameter is None:
        warnings.append("max_assembly_diameter NOT computable: no diameter data available")

    # --- assembly fidelity ---
    cutter_fid = cutter.geometry_fidelity if cutter else ToolGeometryFidelity.NOT_AVAILABLE
    holder_fid = holder.geometry_fidelity if holder else ToolGeometryFidelity.NOT_AVAILABLE
    assembly_fid = _min_fidelity(cutter_fid, holder_fid)

    return ToolAssemblyGeometry(
        cutter=cutter,
        holder=holder,
        extension_length_mm=extension_length_mm,
        gauge_length_mm=gauge_length,
        total_assembly_length_mm=total_length,
        max_assembly_diameter_mm=max_diameter,
        assembly_fidelity=assembly_fid,
        provenance=provenance,
        test_only=test_only,
        warnings=warnings,
    )
