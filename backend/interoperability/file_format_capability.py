"""File format capability registry — single canonical source for format support.

Phase AW/AX: Backend capability API + import error UX.
Phase B (BETA11): Extended with FORMAT_CLASS, IMPORT_MODE, GEOMETRY_FIDELITY,
  ASSEMBLY_CAPABLE, PMI_CAPABLE, MANUFACTURING_ANALYSIS_ELIGIBLE,
  DEPENDENCY_STATUS, LICENSE_REQUIREMENT per canonical model spec.

HARD RULES:
  - PARTIAL is not shown as SUPPORTED.
  - UNSUPPORTED is never silently skipped — always reported to the user.
  - No raw Python exception as the primary user message.
  - Safety invariants unchanged by format support state.
  - Never represent converted geometry as native exact geometry.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

# ---------------------------------------------------------------------------
# Status constants
# ---------------------------------------------------------------------------

SUPPORTED = "SUPPORTED"
PARTIAL = "PARTIAL"
UNSUPPORTED = "UNSUPPORTED"
NOT_APPLICABLE = "NOT_APPLICABLE"
NOT_VERIFIABLE = "NOT_VERIFIABLE"
OPTIONAL_DEPENDENCY = "OPTIONAL_DEPENDENCY"

# ---------------------------------------------------------------------------
# Format class constants (Phase B)
# ---------------------------------------------------------------------------

FORMAT_CLASS_SOLID_MODEL = "SOLID_MODEL"
FORMAT_CLASS_SURFACE_MODEL = "SURFACE_MODEL"
FORMAT_CLASS_MESH = "MESH"
FORMAT_CLASS_2D_DRAWING = "2D_DRAWING"
FORMAT_CLASS_DOCUMENT = "DOCUMENT"
FORMAT_CLASS_NC = "NC_PROGRAM"
FORMAT_CLASS_DATA = "DATA"
FORMAT_CLASS_ARCHIVE = "ARCHIVE"

# ---------------------------------------------------------------------------
# Data model
# ---------------------------------------------------------------------------


@dataclass
class FormatCapability:
    """Capability record for one file format — canonical Phase B model."""

    format_id: str
    display_name: str
    extensions: list[str]

    # Phase B: format class and modes
    format_class: str = FORMAT_CLASS_SOLID_MODEL
    import_mode: str = SUPPORTED
    view_mode: str = SUPPORTED
    geometry_fidelity: str = "EXACT_BREP"

    # Core support
    import_status: str = SUPPORTED
    parse_status: str = SUPPORTED
    view_status: str = SUPPORTED

    # Phase B: capability flags
    brep_capable: str = SUPPORTED
    mesh_capable: str = NOT_APPLICABLE
    drawing_capable: str = NOT_APPLICABLE
    assembly_capable: str = PARTIAL
    pmi_capable: str = NOT_APPLICABLE
    feature_recognition_capable: str = SUPPORTED
    manufacturing_analysis_eligible: str = SUPPORTED

    # Legacy geometry fields (kept for backward compat)
    brep_status: str = SUPPORTED
    mesh_status: str = NOT_APPLICABLE
    drawing_status: str = NOT_APPLICABLE

    # Analysis
    feature_recognition: str = SUPPORTED
    dimension_extraction: str = PARTIAL
    gdt_status: str = NOT_APPLICABLE

    # Manufacturing pipeline
    cam_eligible: str = SUPPORTED
    simulation_eligible: str = SUPPORTED
    digital_twin_eligible: str = SUPPORTED
    nc_eligible: str = SUPPORTED
    roundtrip_status: str = SUPPORTED

    # Phase B: dependency and license
    dependency_status: str = SUPPORTED
    license_requirement: str = "NONE"

    # Metadata
    dependencies: list[str] = field(default_factory=list)
    deployment_status: str = SUPPORTED
    limitations: list[str] = field(default_factory=list)
    current_limitations: list[str] = field(default_factory=list)
    upgrade_path: str = ""

    def is_any_import_capable(self) -> bool:
        return self.import_status in (SUPPORTED, PARTIAL)

    def is_manufacturing_eligible(self) -> bool:
        return self.cam_eligible in (SUPPORTED, PARTIAL)

    def to_api_dict(self) -> dict[str, Any]:
        return {
            "format_id": self.format_id,
            "display_name": self.display_name,
            "extensions": self.extensions,
            "format_class": self.format_class,
            "import_mode": self.import_mode,
            "view_mode": self.view_mode,
            "geometry_fidelity": self.geometry_fidelity,
            "import": self.import_status,
            "parse": self.parse_status,
            "view": self.view_status,
            "brep_capable": self.brep_capable,
            "mesh_capable": self.mesh_capable,
            "drawing_capable": self.drawing_capable,
            "assembly_capable": self.assembly_capable,
            "pmi_capable": self.pmi_capable,
            "feature_recognition_capable": self.feature_recognition_capable,
            "manufacturing_analysis_eligible": self.manufacturing_analysis_eligible,
            "brep": self.brep_status,
            "mesh": self.mesh_status,
            "drawing": self.drawing_status,
            "feature_recognition": self.feature_recognition,
            "dimension_extraction": self.dimension_extraction,
            "gdt": self.gdt_status,
            "cam_eligible": self.cam_eligible,
            "simulation_eligible": self.simulation_eligible,
            "digital_twin_eligible": self.digital_twin_eligible,
            "nc_eligible": self.nc_eligible,
            "roundtrip": self.roundtrip_status,
            "dependency_status": self.dependency_status,
            "license_requirement": self.license_requirement,
            "dependencies": self.dependencies,
            "deployment_status": self.deployment_status,
            "limitations": self.limitations or self.current_limitations,
            "upgrade_path": self.upgrade_path,
            "is_import_capable": self.is_any_import_capable(),
            "is_manufacturing_eligible": self.is_manufacturing_eligible(),
        }


# ---------------------------------------------------------------------------
# Registry
# ---------------------------------------------------------------------------

_REGISTRY: list[FormatCapability] = [
    FormatCapability(
        format_id="STEP-GENERIC",
        display_name="STEP (ISO 10303 AP203/AP214/AP242)",
        extensions=[".step", ".stp"],
        format_class=FORMAT_CLASS_SOLID_MODEL,
        import_mode=SUPPORTED,
        view_mode=SUPPORTED,
        geometry_fidelity="EXACT_BREP",
        import_status=SUPPORTED,
        parse_status=SUPPORTED,
        view_status=SUPPORTED,
        brep_capable=SUPPORTED,
        mesh_capable=SUPPORTED,
        drawing_capable=NOT_APPLICABLE,
        assembly_capable=SUPPORTED,
        pmi_capable=NOT_APPLICABLE,
        feature_recognition_capable=SUPPORTED,
        manufacturing_analysis_eligible=SUPPORTED,
        brep_status=SUPPORTED,
        mesh_status=SUPPORTED,
        drawing_status=NOT_APPLICABLE,
        feature_recognition=SUPPORTED,
        dimension_extraction=PARTIAL,
        gdt_status=NOT_APPLICABLE,
        cam_eligible=SUPPORTED,
        simulation_eligible=SUPPORTED,
        digital_twin_eligible=SUPPORTED,
        nc_eligible=SUPPORTED,
        roundtrip_status=SUPPORTED,
        dependency_status=SUPPORTED,
        license_requirement="NONE",
        dependencies=["gmsh>=4.15.2"],
        limitations=[
            "PMI/GD&T annotations not extracted",
            "5-axis simultaneous production verification PARTIAL",
        ],
    ),
    FormatCapability(
        format_id="IGES",
        display_name="IGES (ASME Y14.26)",
        extensions=[".iges", ".igs"],
        format_class=FORMAT_CLASS_SURFACE_MODEL,
        import_mode=SUPPORTED,
        view_mode=PARTIAL,
        geometry_fidelity="SURFACE_BREP",
        import_status=SUPPORTED,
        parse_status=SUPPORTED,
        view_status=PARTIAL,
        brep_capable=PARTIAL,
        mesh_capable=PARTIAL,
        drawing_capable=NOT_APPLICABLE,
        assembly_capable=NOT_APPLICABLE,
        pmi_capable=NOT_APPLICABLE,
        feature_recognition_capable=PARTIAL,
        manufacturing_analysis_eligible=PARTIAL,
        brep_status=PARTIAL,
        mesh_status=PARTIAL,
        drawing_status=NOT_APPLICABLE,
        feature_recognition=PARTIAL,
        dimension_extraction=NOT_APPLICABLE,
        gdt_status=NOT_APPLICABLE,
        cam_eligible=PARTIAL,
        simulation_eligible=PARTIAL,
        digital_twin_eligible=PARTIAL,
        nc_eligible=PARTIAL,
        roundtrip_status=PARTIAL,
        dependency_status=SUPPORTED,
        license_requirement="NONE",
        limitations=[
            "Open IGES surfaces not converted to artificial solids (HARD RULE 13)",
            "CATIA V5 IGES export is surface-model, not B-Rep — closed-body volume NOT_VERIFIABLE",
            "Large files may hit entity limit (entity limit exceeded → PARTIAL)",
            "KL-57 RESOLVED: implicit delimiter (OCC/gmsh) now accepted",
        ],
        upgrade_path="For manufacturing analysis, prefer STEP export from your CAD application",
    ),
    FormatCapability(
        format_id="DXF",
        display_name="DXF (AutoCAD Drawing Exchange Format)",
        extensions=[".dxf"],
        format_class=FORMAT_CLASS_2D_DRAWING,
        import_mode=SUPPORTED,
        view_mode=SUPPORTED,
        geometry_fidelity="2D_VECTOR",
        import_status=SUPPORTED,
        parse_status=SUPPORTED,
        view_status=SUPPORTED,
        brep_capable=NOT_APPLICABLE,
        mesh_capable=NOT_APPLICABLE,
        drawing_capable=SUPPORTED,
        assembly_capable=NOT_APPLICABLE,
        pmi_capable=NOT_APPLICABLE,
        feature_recognition_capable=PARTIAL,
        manufacturing_analysis_eligible=PARTIAL,
        brep_status=NOT_APPLICABLE,
        mesh_status=NOT_APPLICABLE,
        drawing_status=SUPPORTED,
        feature_recognition=PARTIAL,
        dimension_extraction=SUPPORTED,
        gdt_status=PARTIAL,
        cam_eligible=PARTIAL,
        simulation_eligible=NOT_APPLICABLE,
        digital_twin_eligible=NOT_APPLICABLE,
        nc_eligible=PARTIAL,
        roundtrip_status=PARTIAL,
        dependency_status=SUPPORTED,
        license_requirement="NONE",
        dependencies=["ezdxf"],
        limitations=[
            "2D profile operations only; no 3D feature extraction",
            "3D ACIS data embedded in DXF not extracted",
        ],
    ),
    FormatCapability(
        format_id="DWG",
        display_name="DWG (AutoCAD Binary)",
        extensions=[".dwg"],
        format_class=FORMAT_CLASS_2D_DRAWING,
        import_mode=OPTIONAL_DEPENDENCY,
        view_mode=OPTIONAL_DEPENDENCY,
        geometry_fidelity="NOT_VERIFIABLE",
        import_status=OPTIONAL_DEPENDENCY,
        parse_status=OPTIONAL_DEPENDENCY,
        view_status=OPTIONAL_DEPENDENCY,
        brep_capable=NOT_APPLICABLE,
        mesh_capable=NOT_APPLICABLE,
        drawing_capable=OPTIONAL_DEPENDENCY,
        assembly_capable=NOT_APPLICABLE,
        pmi_capable=NOT_APPLICABLE,
        feature_recognition_capable=OPTIONAL_DEPENDENCY,
        manufacturing_analysis_eligible=OPTIONAL_DEPENDENCY,
        brep_status=UNSUPPORTED,
        mesh_status=UNSUPPORTED,
        drawing_status=OPTIONAL_DEPENDENCY,
        feature_recognition=UNSUPPORTED,
        dimension_extraction=OPTIONAL_DEPENDENCY,
        gdt_status=UNSUPPORTED,
        cam_eligible=OPTIONAL_DEPENDENCY,
        simulation_eligible=NOT_APPLICABLE,
        digital_twin_eligible=NOT_APPLICABLE,
        nc_eligible=NOT_APPLICABLE,
        roundtrip_status=UNSUPPORTED,
        dependency_status=OPTIONAL_DEPENDENCY,
        license_requirement="ODA File Converter (free) or LibreDWG (GPL)",
        deployment_status=OPTIONAL_DEPENDENCY,
        limitations=[
            "Binary AutoCAD format; no open-source Python DWG parser bundled",
            "Requires ODA File Converter or LibreDWG for conversion to DXF",
        ],
        upgrade_path="Convert to DXF using ODA File Converter (free) or export from AutoCAD",
    ),
    FormatCapability(
        format_id="STL",
        display_name="STL (Stereolithography Mesh)",
        extensions=[".stl"],
        import_status=SUPPORTED,
        parse_status=SUPPORTED,
        view_status=SUPPORTED,
        brep_status=NOT_APPLICABLE,
        mesh_status=SUPPORTED,
        drawing_status=NOT_APPLICABLE,
        feature_recognition=NOT_APPLICABLE,
        dimension_extraction=PARTIAL,
        gdt_status=NOT_APPLICABLE,
        cam_eligible=NOT_APPLICABLE,
        simulation_eligible=NOT_APPLICABLE,
        digital_twin_eligible=NOT_APPLICABLE,
        nc_eligible=NOT_APPLICABLE,
        roundtrip_status=PARTIAL,
        limitations=[
            "Mesh only — no B-Rep; feature recognition not supported",
            "No manufacturing pipeline from mesh without reconstruction",
        ],
        upgrade_path="For manufacturing, export to STEP from originating CAD application",
    ),
    FormatCapability(
        format_id="PARASOLID-XT",
        display_name="Parasolid (X_T / X_B)",
        extensions=[".x_t", ".x_b"],
        import_status=UNSUPPORTED,
        parse_status=UNSUPPORTED,
        view_status=UNSUPPORTED,
        brep_status=UNSUPPORTED,
        mesh_status=UNSUPPORTED,
        drawing_status=NOT_APPLICABLE,
        feature_recognition=UNSUPPORTED,
        dimension_extraction=UNSUPPORTED,
        gdt_status=UNSUPPORTED,
        cam_eligible=UNSUPPORTED,
        simulation_eligible=NOT_APPLICABLE,
        digital_twin_eligible=NOT_APPLICABLE,
        nc_eligible=NOT_APPLICABLE,
        roundtrip_status=UNSUPPORTED,
        deployment_status=UNSUPPORTED,
        dependencies=["Parasolid kernel license (Siemens — commercial)"],
        upgrade_path="Export to STEP from NX, Solid Edge, or any Parasolid-based CAD",
    ),
    FormatCapability(
        format_id="ACIS-SAT",
        display_name="ACIS (SAT / SAB)",
        extensions=[".sat", ".sab"],
        import_status=UNSUPPORTED,
        parse_status=UNSUPPORTED,
        view_status=UNSUPPORTED,
        brep_status=UNSUPPORTED,
        mesh_status=UNSUPPORTED,
        drawing_status=NOT_APPLICABLE,
        feature_recognition=UNSUPPORTED,
        dimension_extraction=UNSUPPORTED,
        gdt_status=UNSUPPORTED,
        cam_eligible=UNSUPPORTED,
        simulation_eligible=NOT_APPLICABLE,
        digital_twin_eligible=NOT_APPLICABLE,
        nc_eligible=NOT_APPLICABLE,
        roundtrip_status=UNSUPPORTED,
        deployment_status=UNSUPPORTED,
        dependencies=["ACIS kernel license (Spatial — commercial)"],
        upgrade_path="Export to STEP from CATIA, Inventor, or any ACIS-based CAD",
    ),
    FormatCapability(
        format_id="JT",
        display_name="JT (Jupiter Tessellation)",
        extensions=[".jt"],
        import_status=UNSUPPORTED,
        parse_status=UNSUPPORTED,
        view_status=UNSUPPORTED,
        brep_status=NOT_VERIFIABLE,
        mesh_status=UNSUPPORTED,
        drawing_status=NOT_APPLICABLE,
        feature_recognition=UNSUPPORTED,
        dimension_extraction=UNSUPPORTED,
        gdt_status=UNSUPPORTED,
        cam_eligible=UNSUPPORTED,
        simulation_eligible=NOT_APPLICABLE,
        digital_twin_eligible=NOT_APPLICABLE,
        nc_eligible=NOT_APPLICABLE,
        roundtrip_status=UNSUPPORTED,
        deployment_status=UNSUPPORTED,
        limitations=[
            "JT B-Rep (XTB) extraction requires Parasolid kernel",
            "JT visualization mesh possible with open-jt library (not integrated)",
        ],
        upgrade_path="Export to STEP from NX or CAD Exchanger; or export JT LOD3 mesh",
    ),
    FormatCapability(
        format_id="SOLIDWORKS",
        display_name="SolidWorks Part (SLDPRT)",
        extensions=[".sldprt"],
        import_status=UNSUPPORTED,
        parse_status=UNSUPPORTED,
        view_status=UNSUPPORTED,
        brep_status=UNSUPPORTED,
        mesh_status=UNSUPPORTED,
        drawing_status=NOT_APPLICABLE,
        feature_recognition=UNSUPPORTED,
        dimension_extraction=UNSUPPORTED,
        gdt_status=UNSUPPORTED,
        cam_eligible=UNSUPPORTED,
        simulation_eligible=NOT_APPLICABLE,
        digital_twin_eligible=NOT_APPLICABLE,
        nc_eligible=NOT_APPLICABLE,
        roundtrip_status=UNSUPPORTED,
        deployment_status=UNSUPPORTED,
        dependencies=["SolidWorks API (commercial) or eDrawings"],
        upgrade_path="File → Save As → STEP/IGES from SolidWorks",
    ),
    FormatCapability(
        format_id="CATIA_V4",
        display_name="CATIA V4 (.model)",
        extensions=[".model"],
        import_status=UNSUPPORTED,
        parse_status=UNSUPPORTED,
        view_status=UNSUPPORTED,
        brep_status=UNSUPPORTED,
        mesh_status=UNSUPPORTED,
        drawing_status=NOT_APPLICABLE,
        feature_recognition=UNSUPPORTED,
        dimension_extraction=UNSUPPORTED,
        gdt_status=UNSUPPORTED,
        cam_eligible=UNSUPPORTED,
        simulation_eligible=NOT_APPLICABLE,
        digital_twin_eligible=NOT_APPLICABLE,
        nc_eligible=NOT_APPLICABLE,
        roundtrip_status=UNSUPPORTED,
        deployment_status=UNSUPPORTED,
        dependencies=["CATIA V4/V5 or CAD Exchanger (commercial)"],
        upgrade_path="Open in CATIA and export to STEP/IGES",
    ),
    FormatCapability(
        format_id="SKETCHUP",
        display_name="SketchUp (SKP)",
        extensions=[".skp"],
        import_status=UNSUPPORTED,
        parse_status=UNSUPPORTED,
        view_status=UNSUPPORTED,
        brep_status=UNSUPPORTED,
        mesh_status=UNSUPPORTED,
        drawing_status=NOT_APPLICABLE,
        feature_recognition=UNSUPPORTED,
        dimension_extraction=UNSUPPORTED,
        gdt_status=UNSUPPORTED,
        cam_eligible=UNSUPPORTED,
        simulation_eligible=NOT_APPLICABLE,
        digital_twin_eligible=NOT_APPLICABLE,
        nc_eligible=NOT_APPLICABLE,
        roundtrip_status=UNSUPPORTED,
        deployment_status=UNSUPPORTED,
        upgrade_path="File → Export → 3D Model → OBJ/STL from SketchUp",
    ),
    FormatCapability(
        format_id="PLY",
        display_name="PLY (Polygon File Format)",
        extensions=[".ply"],
        import_status=UNSUPPORTED,
        parse_status=UNSUPPORTED,
        view_status=UNSUPPORTED,
        brep_status=NOT_APPLICABLE,
        mesh_status=UNSUPPORTED,
        drawing_status=NOT_APPLICABLE,
        feature_recognition=NOT_APPLICABLE,
        dimension_extraction=NOT_APPLICABLE,
        gdt_status=NOT_APPLICABLE,
        cam_eligible=NOT_APPLICABLE,
        simulation_eligible=NOT_APPLICABLE,
        digital_twin_eligible=NOT_APPLICABLE,
        nc_eligible=NOT_APPLICABLE,
        roundtrip_status=UNSUPPORTED,
        deployment_status=UNSUPPORTED,
        upgrade_path="Convert to STL with meshlab or similar",
    ),
    FormatCapability(
        format_id="PDF",
        display_name="PDF (Engineering Drawing)",
        extensions=[".pdf"],
        import_status=SUPPORTED,
        parse_status=PARTIAL,
        view_status=SUPPORTED,
        brep_status=NOT_APPLICABLE,
        mesh_status=NOT_APPLICABLE,
        drawing_status=PARTIAL,
        feature_recognition=NOT_APPLICABLE,
        dimension_extraction=PARTIAL,
        gdt_status=PARTIAL,
        cam_eligible=NOT_APPLICABLE,
        simulation_eligible=NOT_APPLICABLE,
        digital_twin_eligible=NOT_APPLICABLE,
        nc_eligible=NOT_APPLICABLE,
        roundtrip_status=NOT_APPLICABLE,
        limitations=[
            "No vector-to-geometry conversion",
            "Raster PDFs not OCR'd unless explicitly enabled",
            "PDF to 3D CAD conversion not supported",
        ],
        upgrade_path="For manufacturing, provide native CAD file (STEP/IGES) alongside PDF",
    ),
    FormatCapability(
        format_id="NC-GCODE",
        display_name="G-Code / NC Program",
        extensions=[".nc", ".gcode"],
        import_status=SUPPORTED,
        parse_status=SUPPORTED,
        view_status=SUPPORTED,
        brep_status=NOT_APPLICABLE,
        mesh_status=NOT_APPLICABLE,
        drawing_status=NOT_APPLICABLE,
        feature_recognition=NOT_APPLICABLE,
        dimension_extraction=NOT_APPLICABLE,
        gdt_status=NOT_APPLICABLE,
        cam_eligible=NOT_APPLICABLE,
        simulation_eligible=PARTIAL,
        digital_twin_eligible=PARTIAL,
        nc_eligible=SUPPORTED,
        roundtrip_status=SUPPORTED,
        limitations=[
            "R-format arcs not supported; IJK required",
            "NC programs are ENGINEERING PREVIEW only",
            "NC_PROGRAM_CAN_DISPATCH_CNC=NO",
        ],
    ),
]

# Build lookup maps
_BY_FORMAT_ID: dict[str, FormatCapability] = {f.format_id: f for f in _REGISTRY}
_BY_EXTENSION: dict[str, FormatCapability] = {}
for fc in _REGISTRY:
    for ext in fc.extensions:
        _BY_EXTENSION[ext.lower()] = fc


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def get_format_by_extension(ext: str) -> FormatCapability | None:
    """Return capability record for a file extension (e.g. '.step')."""
    return _BY_EXTENSION.get(ext.lower())


def get_format_by_id(format_id: str) -> FormatCapability | None:
    """Return capability record by format ID."""
    return _BY_FORMAT_ID.get(format_id)


def get_all_formats() -> list[FormatCapability]:
    """Return all registered format capabilities."""
    return list(_REGISTRY)


def get_supported_formats() -> list[FormatCapability]:
    """Return formats with import_status=SUPPORTED."""
    return [f for f in _REGISTRY if f.import_status == SUPPORTED]


def get_partial_formats() -> list[FormatCapability]:
    """Return formats with import_status=PARTIAL."""
    return [f for f in _REGISTRY if f.import_status == PARTIAL]


def get_unsupported_formats() -> list[FormatCapability]:
    """Return formats with import_status=UNSUPPORTED."""
    return [f for f in _REGISTRY if f.import_status == UNSUPPORTED]


def get_capability_api_response() -> dict:
    """Return full capability registry as API-ready dict (Phase AW)."""
    return {
        "supported": [f.to_api_dict() for f in get_supported_formats()],
        "partial": [f.to_api_dict() for f in get_partial_formats()],
        "unsupported": [f.to_api_dict() for f in get_unsupported_formats()],
        "all_extensions": sorted(_BY_EXTENSION.keys()),
        "PRODUCTION_READY": "NO",
        "FILE_SUPPORT_CAPABILITY_API_READY": True,
    }


# ---------------------------------------------------------------------------
# Phase AX — Import error UX messages
# ---------------------------------------------------------------------------

_UX_MESSAGES: dict[str, dict[str, str]] = {
    "DWG": {
        "what_read": "File extension detected as DWG (AutoCAD binary drawing).",
        "what_not_read": "Drawing content, geometry, dimensions, and annotations were not read.",
        "why": "DWG is a proprietary binary format. MachiningPro AI requires a free or optional conversion step.",
        "capabilities_available": "No capabilities available for DWG files in this release.",
        "suggestion": "Convert to DXF using ODA File Converter (free download) or export from AutoCAD, then re-import.",
    },
    "PARASOLID-XT": {
        "what_read": "File extension detected as Parasolid X_T.",
        "what_not_read": "B-Rep geometry, topology, and feature data were not read.",
        "why": "Parasolid requires a commercial kernel license not included in MachiningPro AI.",
        "capabilities_available": "No capabilities available for Parasolid files in this release.",
        "suggestion": "Export to STEP from NX, Solid Edge, or any Parasolid-based CAD application.",
    },
    "ACIS-SAT": {
        "what_read": "File extension detected as ACIS SAT.",
        "what_not_read": "B-Rep geometry and topology were not read.",
        "why": "ACIS requires a commercial kernel license not included in MachiningPro AI.",
        "capabilities_available": "No capabilities available for ACIS files in this release.",
        "suggestion": "Export to STEP from CATIA, Inventor, or any ACIS-based CAD application.",
    },
    "JT": {
        "what_read": "File extension detected as JT (Jupiter Tessellation).",
        "what_not_read": "Visualization mesh, B-Rep, PMI, and assembly data were not read.",
        "why": "JT import is not yet integrated. Tessellation is possible with open-jt (not installed). JT B-Rep requires Parasolid.",
        "capabilities_available": "No capabilities available for JT files in this release.",
        "suggestion": "Export to STEP from NX, or use CAD Exchanger to convert to STEP.",
    },
    "SOLIDWORKS": {
        "what_read": "File extension detected as SolidWorks SLDPRT.",
        "what_not_read": "Part geometry, features, and design intent were not read.",
        "why": "SolidWorks native format requires the SolidWorks API or eDrawings, neither of which is integrated.",
        "capabilities_available": "No capabilities available for SLDPRT files in this release.",
        "suggestion": "In SolidWorks: File → Save As → STEP (*.step). Then re-import the STEP file.",
    },
    "CATIA_V4": {
        "what_read": "File extension detected as CATIA V4 .model.",
        "what_not_read": "Part geometry and topology were not read.",
        "why": "CATIA V4 binary format has no open-source adapter. CATIA V4/V5 or CAD Exchanger required.",
        "capabilities_available": "No capabilities available for CATIA V4 files in this release.",
        "suggestion": "Open in CATIA and export to STEP or IGES. Then re-import.",
    },
    "SKETCHUP": {
        "what_read": "File extension detected as SketchUp SKP.",
        "what_not_read": "Model geometry and mesh data were not read.",
        "why": "SketchUp native format requires the SketchUp API, which is not integrated.",
        "capabilities_available": "No capabilities available for SKP files in this release.",
        "suggestion": "In SketchUp: File → Export → 3D Model → OBJ or STL. Then re-import the mesh file.",
    },
    "PLY": {
        "what_read": "File extension detected as PLY (Polygon File Format).",
        "what_not_read": "Mesh data was not read.",
        "why": "PLY import is not yet implemented in MachiningPro AI.",
        "capabilities_available": "No capabilities available for PLY files in this release.",
        "suggestion": "Convert to STL using meshlab, then re-import the STL file.",
    },
    "IGES_OPEN_SHELL": {
        "what_read": "IGES file opened. Surface entities ({surface_count} surfaces in {group_count} groups) were parsed.",
        "what_not_read": (
            "Closed solid body not available. Manufacturing analysis requiring a solid body cannot proceed. "
            "Feature recognition is surface-group based only."
        ),
        "why": (
            "This IGES file contains an open surface model (common in CATIA V5 IGES export). "
            "Open surfaces cannot be converted to artificial solids without fabricating topology (HARD RULE 13)."
        ),
        "capabilities_available": (
            "Available: surface visualization, surface group inspection, surface count. "
            "Not available: volume calculation, solid feature recognition, CAM toolpath generation."
        ),
        "suggestion": "For full manufacturing analysis, export a STEP file (AP214/AP242) with closed B-Rep from your CAD application.",
    },
    "IGES_ENTITY_LIMIT": {
        "what_read": "IGES file partially parsed. {entity_count} entities read before parser limit was reached.",
        "what_not_read": "Remaining entities beyond the parser limit were not processed.",
        "why": "This file is very large and exceeds the current IGES parser's entity limit.",
        "capabilities_available": "Partial results only. Manufacturing analysis not available.",
        "suggestion": "For large assemblies, export individual parts as STEP files.",
    },
    "IGES_MALFORMED": {
        "what_read": "IGES file header was identified.",
        "what_not_read": "File content could not be parsed. No geometry was read.",
        "why": "The IGES global section is malformed or uses a format variant not supported by this parser.",
        "capabilities_available": "No capabilities available for this file.",
        "suggestion": "Re-export the IGES file from your CAD application, or use STEP format instead.",
    },
}


def get_import_error_ux(format_id: str, error_subtype: str = "",
                        context: dict | None = None) -> dict[str, str]:
    """Return user-facing import error message (Phase AX).

    Args:
        format_id:     Format ID from the registry.
        error_subtype: Optional subtype for IGES (OPEN_SHELL, ENTITY_LIMIT, MALFORMED).
        context:       Optional dict with values to interpolate into the message.

    Returns:
        Dict with what_read, what_not_read, why, capabilities_available, suggestion.
    """
    if format_id == "IGES" and error_subtype:
        key = f"IGES_{error_subtype}"
    else:
        key = format_id

    msg = dict(_UX_MESSAGES.get(key, {
        "what_read": f"File detected as {format_id}.",
        "what_not_read": "Content could not be read.",
        "why": f"Format {format_id} is not supported or could not be parsed.",
        "capabilities_available": "No capabilities available.",
        "suggestion": "Check file format requirements in the documentation.",
    }))

    # Interpolate context values
    if context:
        for k, v in msg.items():
            try:
                msg[k] = v.format(**context)
            except (KeyError, ValueError):
                pass

    return msg


def get_format_ux_summary(ext: str) -> dict[str, Any]:
    """One-call UX summary for a file extension (for API endpoints).

    Returns format name, support status, and import error message if unsupported.
    """
    fc = get_format_by_extension(ext)
    if fc is None:
        return {
            "extension": ext,
            "format": "UNKNOWN",
            "import_status": "UNSUPPORTED",
            "is_supported": False,
            "message": f"File format for extension '{ext}' is not recognised by MachiningPro AI.",
            "suggestion": "Supported 3D formats: STEP, IGES. Supported 2D formats: DXF.",
        }

    result: dict[str, Any] = {
        "extension": ext,
        "format": fc.display_name,
        "format_id": fc.format_id,
        "import_status": fc.import_status,
        "is_supported": fc.is_any_import_capable(),
        "is_manufacturing_eligible": fc.is_manufacturing_eligible(),
        "limitations": fc.limitations,
        "upgrade_path": fc.upgrade_path,
    }

    if not fc.is_any_import_capable():
        ux = get_import_error_ux(fc.format_id)
        result["import_error_message"] = ux

    return result
