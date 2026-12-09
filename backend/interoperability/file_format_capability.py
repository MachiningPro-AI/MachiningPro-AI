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
        format_class=FORMAT_CLASS_SOLID_MODEL,
        import_mode=OPTIONAL_DEPENDENCY,
        view_mode=OPTIONAL_DEPENDENCY,
        geometry_fidelity="NOT_VERIFIABLE",
        import_status=OPTIONAL_DEPENDENCY,
        parse_status=OPTIONAL_DEPENDENCY,
        view_status=OPTIONAL_DEPENDENCY,
        brep_capable=OPTIONAL_DEPENDENCY,
        mesh_capable=NOT_APPLICABLE,
        drawing_capable=NOT_APPLICABLE,
        assembly_capable=OPTIONAL_DEPENDENCY,
        pmi_capable=NOT_APPLICABLE,
        feature_recognition_capable=OPTIONAL_DEPENDENCY,
        manufacturing_analysis_eligible=OPTIONAL_DEPENDENCY,
        brep_status=OPTIONAL_DEPENDENCY,
        mesh_status=UNSUPPORTED,
        drawing_status=NOT_APPLICABLE,
        feature_recognition=OPTIONAL_DEPENDENCY,
        dimension_extraction=OPTIONAL_DEPENDENCY,
        gdt_status=UNSUPPORTED,
        cam_eligible=OPTIONAL_DEPENDENCY,
        simulation_eligible=OPTIONAL_DEPENDENCY,
        digital_twin_eligible=OPTIONAL_DEPENDENCY,
        nc_eligible=NOT_APPLICABLE,
        roundtrip_status=UNSUPPORTED,
        dependency_status=OPTIONAL_DEPENDENCY,
        license_requirement="Siemens Parasolid kernel SDK (commercial)",
        deployment_status=OPTIONAL_DEPENDENCY,
        dependencies=["Parasolid kernel license (Siemens — commercial)"],
        limitations=[
            "Full B-Rep geometry requires Siemens Parasolid SDK",
            "X_T text header metadata parseable without SDK",
            "IMPORT_MODE=OPTIONAL_DEPENDENCY: "
            "recognition and header parse succeed; geometry blocked",
        ],
        upgrade_path="Export to STEP from NX, Solid Edge, or any Parasolid-based CAD",
    ),
    FormatCapability(
        format_id="ACIS-SAT",
        display_name="ACIS (SAT / SAB)",
        extensions=[".sat", ".sab"],
        format_class=FORMAT_CLASS_SOLID_MODEL,
        import_mode=OPTIONAL_DEPENDENCY,
        view_mode=OPTIONAL_DEPENDENCY,
        geometry_fidelity="NOT_VERIFIABLE",
        import_status=OPTIONAL_DEPENDENCY,
        parse_status=OPTIONAL_DEPENDENCY,
        view_status=OPTIONAL_DEPENDENCY,
        brep_capable=OPTIONAL_DEPENDENCY,
        mesh_capable=NOT_APPLICABLE,
        drawing_capable=NOT_APPLICABLE,
        assembly_capable=OPTIONAL_DEPENDENCY,
        pmi_capable=NOT_APPLICABLE,
        feature_recognition_capable=OPTIONAL_DEPENDENCY,
        manufacturing_analysis_eligible=OPTIONAL_DEPENDENCY,
        brep_status=OPTIONAL_DEPENDENCY,
        mesh_status=UNSUPPORTED,
        drawing_status=NOT_APPLICABLE,
        feature_recognition=OPTIONAL_DEPENDENCY,
        dimension_extraction=OPTIONAL_DEPENDENCY,
        gdt_status=UNSUPPORTED,
        cam_eligible=OPTIONAL_DEPENDENCY,
        simulation_eligible=OPTIONAL_DEPENDENCY,
        digital_twin_eligible=OPTIONAL_DEPENDENCY,
        nc_eligible=NOT_APPLICABLE,
        roundtrip_status=UNSUPPORTED,
        dependency_status=OPTIONAL_DEPENDENCY,
        license_requirement="Spatial 3D ACIS Modeler SDK or Autodesk Platform SDK (commercial)",
        deployment_status=OPTIONAL_DEPENDENCY,
        dependencies=["ACIS kernel license (Spatial — commercial)"],
        limitations=[
            "Full B-Rep geometry requires Spatial 3D ACIS SDK",
            "SAT ASCII header metadata parseable without SDK",
            "Do not classify header recognition as geometry import",
            "IMPORT_MODE=OPTIONAL_DEPENDENCY: "
            "recognition and header parse succeed; geometry blocked",
        ],
        upgrade_path="Export to STEP from CATIA, Inventor, or any ACIS-based CAD",
    ),
    FormatCapability(
        format_id="JT",
        display_name="JT (Jupiter Tessellation / ISO 14306:2012)",
        extensions=[".jt"],
        format_class=FORMAT_CLASS_SOLID_MODEL,
        import_mode=OPTIONAL_DEPENDENCY,
        view_mode=OPTIONAL_DEPENDENCY,
        geometry_fidelity="NOT_VERIFIABLE",
        import_status=OPTIONAL_DEPENDENCY,
        parse_status=OPTIONAL_DEPENDENCY,
        view_status=OPTIONAL_DEPENDENCY,
        brep_capable=OPTIONAL_DEPENDENCY,
        mesh_capable=OPTIONAL_DEPENDENCY,
        drawing_capable=NOT_APPLICABLE,
        assembly_capable=OPTIONAL_DEPENDENCY,
        pmi_capable=OPTIONAL_DEPENDENCY,
        feature_recognition_capable=OPTIONAL_DEPENDENCY,
        manufacturing_analysis_eligible=OPTIONAL_DEPENDENCY,
        brep_status=NOT_VERIFIABLE,
        mesh_status=OPTIONAL_DEPENDENCY,
        drawing_status=NOT_APPLICABLE,
        feature_recognition=OPTIONAL_DEPENDENCY,
        dimension_extraction=OPTIONAL_DEPENDENCY,
        gdt_status=OPTIONAL_DEPENDENCY,
        cam_eligible=OPTIONAL_DEPENDENCY,
        simulation_eligible=NOT_APPLICABLE,
        digital_twin_eligible=NOT_APPLICABLE,
        nc_eligible=NOT_APPLICABLE,
        roundtrip_status=UNSUPPORTED,
        dependency_status=OPTIONAL_DEPENDENCY,
        license_requirement="Siemens JT Open Toolkit or Datakit CrossManager (commercial)",
        deployment_status=OPTIONAL_DEPENDENCY,
        limitations=[
            "JT B-Rep (XTB) extraction requires Parasolid kernel — JT_BREP_STATUS=UNSUPPORTED",
            "JT tessellation mesh requires Siemens JT Open Toolkit (not integrated)",
            "JT assembly and PMI require JT Open Toolkit — "
            "JT_ASSEMBLY_STATUS=UNSUPPORTED, JT_PMI_STATUS=UNSUPPORTED",
            "Version header recognisable from ASCII magic bytes",
            "GEOMETRY_FIDELITY=NOT_VERIFIABLE until toolkit is installed",
        ],
        upgrade_path="Export to STEP from NX or CAD Exchanger; or export JT LOD3 mesh",
    ),
    FormatCapability(
        format_id="SOLIDWORKS",
        display_name="SolidWorks Part (SLDPRT)",
        extensions=[".sldprt"],
        format_class=FORMAT_CLASS_SOLID_MODEL,
        import_mode=UNSUPPORTED,
        view_mode=UNSUPPORTED,
        geometry_fidelity="NOT_VERIFIABLE",
        import_status=UNSUPPORTED,
        parse_status=UNSUPPORTED,
        view_status=UNSUPPORTED,
        brep_capable=UNSUPPORTED,
        mesh_capable=NOT_APPLICABLE,
        drawing_capable=NOT_APPLICABLE,
        assembly_capable=UNSUPPORTED,
        pmi_capable=NOT_APPLICABLE,
        feature_recognition_capable=UNSUPPORTED,
        manufacturing_analysis_eligible=UNSUPPORTED,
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
        dependency_status=UNSUPPORTED,
        license_requirement="SolidWorks API (SolidWorks installed, commercial) or eDrawings SDK",
        deployment_status=UNSUPPORTED,
        dependencies=["SolidWorks API (commercial) or eDrawings"],
        limitations=[
            "OLE/COM compound document binary format; no open-source parser available",
            "Native SolidWorks import is unavailable without SolidWorks installed",
            "SLDPRT_IMPORT_MODE=UNSUPPORTED",
        ],
        upgrade_path="In SolidWorks: File → Save As → STEP (*.step) or IGES (*.iges)",
    ),
    FormatCapability(
        format_id="CATIA_V4",
        display_name="CATIA V4 (.model)",
        extensions=[".model"],
        format_class=FORMAT_CLASS_SOLID_MODEL,
        import_mode=UNSUPPORTED,
        view_mode=UNSUPPORTED,
        geometry_fidelity="NOT_VERIFIABLE",
        import_status=UNSUPPORTED,
        parse_status=UNSUPPORTED,
        view_status=UNSUPPORTED,
        brep_capable=UNSUPPORTED,
        mesh_capable=NOT_APPLICABLE,
        drawing_capable=NOT_APPLICABLE,
        assembly_capable=UNSUPPORTED,
        pmi_capable=NOT_APPLICABLE,
        feature_recognition_capable=UNSUPPORTED,
        manufacturing_analysis_eligible=UNSUPPORTED,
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
        dependency_status=UNSUPPORTED,
        license_requirement="CATIA V4/V5 or CAD Exchanger (commercial)",
        deployment_status=UNSUPPORTED,
        dependencies=["CATIA V4/V5 or CAD Exchanger (commercial)"],
        limitations=[
            "EBCDIC-encoded binary format; no open-source CATIA V4 adapter available",
            "File identification is NOT geometry import (do not confuse the two)",
            "CATIA_MODEL_IMPORT_MODE=UNSUPPORTED",
        ],
        upgrade_path="Open in CATIA V4/V5 and export to STEP (AP214/AP242) or IGES",
    ),
    FormatCapability(
        format_id="SKETCHUP",
        display_name="SketchUp (SKP)",
        extensions=[".skp"],
        format_class=FORMAT_CLASS_MESH,
        import_mode=UNSUPPORTED,
        view_mode=UNSUPPORTED,
        geometry_fidelity="NOT_VERIFIABLE",
        import_status=UNSUPPORTED,
        parse_status=UNSUPPORTED,
        view_status=UNSUPPORTED,
        brep_capable=UNSUPPORTED,
        mesh_capable=UNSUPPORTED,
        drawing_capable=NOT_APPLICABLE,
        assembly_capable=UNSUPPORTED,
        pmi_capable=NOT_APPLICABLE,
        feature_recognition_capable=UNSUPPORTED,
        manufacturing_analysis_eligible=UNSUPPORTED,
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
        dependency_status=UNSUPPORTED,
        license_requirement="SketchUp API (Ruby SDK) or SketchUp C API (Trimble — commercial)",
        deployment_status=UNSUPPORTED,
        limitations=[
            "Proprietary binary format (UTF-16 header + Ruby data store)",
            "Mesh extraction requires SketchUp API — not integrated",
            "SKP_IMPORT_MODE=UNSUPPORTED",
            "B-Rep is NOT available even with mesh extraction",
        ],
        upgrade_path="In SketchUp: File → Export → 3D Model → OBJ or STL, then re-import",
    ),
    FormatCapability(
        format_id="PLY",
        display_name="PLY (Polygon File Format / Stanford PLY)",
        extensions=[".ply"],
        format_class=FORMAT_CLASS_MESH,
        import_mode=PARTIAL,
        view_mode=PARTIAL,
        geometry_fidelity="TESSELLATED_MESH",
        import_status=PARTIAL,
        parse_status=PARTIAL,
        view_status=PARTIAL,
        brep_capable=UNSUPPORTED,
        mesh_capable=PARTIAL,
        drawing_capable=NOT_APPLICABLE,
        assembly_capable=NOT_APPLICABLE,
        pmi_capable=NOT_APPLICABLE,
        feature_recognition_capable=UNSUPPORTED,
        manufacturing_analysis_eligible=UNSUPPORTED,
        brep_status=NOT_APPLICABLE,
        mesh_status=PARTIAL,
        drawing_status=NOT_APPLICABLE,
        feature_recognition=NOT_APPLICABLE,
        dimension_extraction=NOT_APPLICABLE,
        gdt_status=NOT_APPLICABLE,
        cam_eligible=NOT_APPLICABLE,
        simulation_eligible=NOT_APPLICABLE,
        digital_twin_eligible=NOT_APPLICABLE,
        nc_eligible=NOT_APPLICABLE,
        roundtrip_status=UNSUPPORTED,
        dependency_status=SUPPORTED,
        license_requirement="NONE",
        deployment_status=PARTIAL,
        limitations=[
            "PLY_VIEW_READY=YES (header parse + mesh statistics)",
            "PLY_BREP_READY=NO (HARD RULE: mesh ≠ B-Rep)",
            "FEATURE_RECOGNITION_STATUS=NOT_VERIFIABLE",
            "Manufacturing B-Rep analysis unavailable from PLY mesh",
            "ASCII, binary little-endian, and binary big-endian variants supported",
        ],
        upgrade_path="For manufacturing analysis, export to STEP from originating CAD application",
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
        "why": (
            "DWG is a proprietary binary format. "
            "MachiningPro AI requires a free or optional conversion step."
        ),
        "capabilities_available": "No capabilities available for DWG files in this release.",
        "suggestion": (
            "Convert to DXF using ODA File Converter (free download) "
            "or export from AutoCAD, then re-import."
        ),
    },
    "PARASOLID-XT": {
        "what_read": (
            "Parasolid X_T file recognised. "
            "Text header metadata (application, file name, date, schema) parsed where present."
        ),
        "what_not_read": "B-Rep geometry, topology, and feature data were not read.",
        "why": (
            "Parasolid B-Rep requires the Siemens Parasolid kernel SDK, "
            "a commercial license not included in MachiningPro AI. "
            "IMPORT_MODE=OPTIONAL_DEPENDENCY."
        ),
        "capabilities_available": (
            "Header metadata extraction available. "
            "Geometry import, feature recognition, and CAM are unavailable "
            "without the Parasolid SDK."
        ),
        "suggestion": (
            "Export to STEP from NX, Solid Edge, or any Parasolid-based CAD application. "
            "STEP provides full B-Rep geometry without a commercial runtime dependency."
        ),
    },
    "ACIS-SAT": {
        "what_read": (
            "ACIS SAT file recognised. "
            "ASCII header metadata (entity count, ACIS version, product ID) parsed where present."
        ),
        "what_not_read": "B-Rep geometry and topology were not read.",
        "why": (
            "ACIS B-Rep requires the Spatial 3D ACIS Modeler SDK, "
            "a commercial license not included in MachiningPro AI. "
            "IMPORT_MODE=OPTIONAL_DEPENDENCY. "
            "Header recognition is NOT geometry import."
        ),
        "capabilities_available": (
            "Header metadata extraction available. "
            "Geometry import, feature recognition, and CAM are unavailable without the ACIS SDK."
        ),
        "suggestion": (
            "Export to STEP from CATIA, Autodesk Inventor, or any ACIS-based CAD application."
        ),
    },
    "JT": {
        "what_read": (
            "JT file recognised. "
            "Version header (e.g. 'Version 8.0') identified."
        ),
        "what_not_read": (
            "Visualization mesh, B-Rep, PMI, and assembly data were not read. "
            "JT_VIEW_STATUS=UNSUPPORTED. JT_BREP_STATUS=UNSUPPORTED. "
            "JT_ASSEMBLY_STATUS=UNSUPPORTED. JT_PMI_STATUS=UNSUPPORTED."
        ),
        "why": (
            "JT tessellation requires the Siemens JT Open Toolkit (not installed). "
            "JT B-Rep (XTB) extraction requires the Parasolid kernel. "
            "IMPORT_MODE=OPTIONAL_DEPENDENCY."
        ),
        "capabilities_available": (
            "Version recognition only. "
            "Loaded as tessellated mesh would be available with JT Open Toolkit. "
            "B-Rep feature recognition is unavailable without Parasolid."
        ),
        "suggestion": "Export to STEP from NX or use CAD Exchanger to convert to STEP.",
    },
    "SOLIDWORKS": {
        "what_read": "SolidWorks SLDPRT file detected (OLE/COM compound document header).",
        "what_not_read": "Part geometry, features, and design intent were not read.",
        "why": (
            "Native SolidWorks import is unavailable. "
            "SolidWorks native format requires SolidWorks installed and licensed on this host, "
            "or the eDrawings SDK — neither is integrated. "
            "SLDPRT_IMPORT_MODE=UNSUPPORTED."
        ),
        "capabilities_available": "No capabilities available for SLDPRT files in this release.",
        "suggestion": (
            "In SolidWorks: File → Save As → STEP (*.step) for full B-Rep analysis, "
            "or IGES (*.iges) as an alternative. "
            "Re-import the STEP file for manufacturing analysis."
        ),
    },
    "CATIA_V4": {
        "what_read": "CATIA V4 .model file detected (EBCDIC binary header recognised).",
        "what_not_read": "Part geometry and topology were not read.",
        "why": (
            "CATIA V4 binary format uses EBCDIC encoding and has no open-source adapter. "
            "CATIA V4/V5 or a commercial converter (e.g. CAD Exchanger) is required. "
            "CATIA_MODEL_IMPORT_MODE=UNSUPPORTED. "
            "File identification is NOT geometry import."
        ),
        "capabilities_available": (
            "No capabilities available for CATIA V4 .model files in this release."
        ),
        "suggestion": "Open in CATIA V4 or V5 and export to STEP (AP214/AP242). Then re-import.",
    },
    "SKETCHUP": {
        "what_read": "SketchUp SKP file detected (binary format header recognised).",
        "what_not_read": "Model geometry and mesh data were not read.",
        "why": (
            "SketchUp native format requires the SketchUp API (Ruby SDK) or SketchUp C API, "
            "which are not integrated. "
            "SKP_IMPORT_MODE=UNSUPPORTED."
        ),
        "capabilities_available": "No capabilities available for SKP files in this release.",
        "suggestion": (
            "In SketchUp: File → Export → 3D Model → OBJ or STL. "
            "Re-import the OBJ or STL mesh file for visualization. "
            "Note: exported mesh is TESSELLATED_MESH — B-Rep analysis unavailable."
        ),
    },
    "PLY": {
        "what_read": (
            "PLY mesh file loaded. "
            "Header parsed: vertex count, face count, format variant (ASCII/binary), "
            "element properties, and embedded comments extracted."
        ),
        "what_not_read": (
            "Manufacturing B-Rep analysis is unavailable. "
            "PLY_BREP_READY=NO. FEATURE_RECOGNITION_STATUS=NOT_VERIFIABLE."
        ),
        "why": (
            "PLY is a tessellated polygon mesh format. "
            "Mesh ≠ B-Rep. No mesh-to-B-Rep reconstruction engine is present in this release."
        ),
        "capabilities_available": (
            "Mesh loaded for visualization. "
            "Vertex/face count, bounding box estimation, and mesh statistics available."
        ),
        "suggestion": (
            "For manufacturing analysis, export to STEP from the originating CAD application. "
            "PLY is suitable for visualization and mesh-based inspection only."
        ),
    },
    "IGES_OPEN_SHELL": {
        "what_read": (
            "IGES file opened. Surface entities "
            "({surface_count} surfaces in {group_count} groups) were parsed."
        ),
        "what_not_read": (
            "Closed solid body not available. Manufacturing analysis requiring a solid body "
            "cannot proceed. Feature recognition is surface-group based only."
        ),
        "why": (
            "This IGES file contains an open surface model (common in CATIA V5 IGES export). "
            "Open surfaces cannot be converted to artificial solids without "
            "fabricating topology (HARD RULE 13)."
        ),
        "capabilities_available": (
            "Available: surface visualization, surface group inspection, surface count. "
            "Not available: volume calculation, solid feature recognition, "
            "CAM toolpath generation."
        ),
        "suggestion": (
            "For full manufacturing analysis, export a STEP file (AP214/AP242) "
            "with closed B-Rep from your CAD application."
        ),
    },
    "IGES_ENTITY_LIMIT": {
        "what_read": (
            "IGES file partially parsed. "
            "{entity_count} entities read before parser limit was reached."
        ),
        "what_not_read": "Remaining entities beyond the parser limit were not processed.",
        "why": "This file is very large and exceeds the current IGES parser's entity limit.",
        "capabilities_available": "Partial results only. Manufacturing analysis not available.",
        "suggestion": "For large assemblies, export individual parts as STEP files.",
    },
    "IGES_MALFORMED": {
        "what_read": "IGES file header was identified.",
        "what_not_read": "File content could not be parsed. No geometry was read.",
        "why": (
            "The IGES global section is malformed or uses a format variant "
            "not supported by this parser."
        ),
        "capabilities_available": "No capabilities available for this file.",
        "suggestion": (
            "Re-export the IGES file from your CAD application, or use STEP format instead."
        ),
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
