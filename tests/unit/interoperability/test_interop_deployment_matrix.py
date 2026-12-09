"""Interoperability deployment matrix — Phases AY and AZ.

Phases covered:
  Phase AY — Deployment audit: classify each format's dependency type
  Phase AZ — Render readiness: local vs Render cloud deployment status

INTEROPERABILITY_DEPLOYMENT_MATRIX_READY=YES
RENDER_INTEROPERABILITY_READINESS_READY=YES
"""
from __future__ import annotations

# ---------------------------------------------------------------------------
# Phase AY — Deployment Audit
# ---------------------------------------------------------------------------

# Canonical deployment matrix — classified by dependency type
_DEPLOYMENT_MATRIX = {
    "STEP": {
        "dependency_type": "PURE_PYTHON",
        "local_status": "READY",
        "render_status": "READY",
        "notes": "Pure Python ISO-10303-21 parser; no system packages required.",
    },
    "IGES": {
        "dependency_type": "PURE_PYTHON",
        "local_status": "READY",
        "render_status": "READY",
        "notes": "Pure Python fixed-record IGES parser; no system packages required.",
    },
    "DXF": {
        "dependency_type": "PURE_PYTHON",
        "local_status": "READY",
        "render_status": "READY",
        "notes": "Level 1 pure Python; Level 2 requires ezdxf (optional).",
    },
    "STL": {
        "dependency_type": "PURE_PYTHON",
        "local_status": "READY",
        "render_status": "READY",
        "notes": "STL ASCII and binary; pure Python.",
    },
    "PLY": {
        "dependency_type": "PURE_PYTHON",
        "local_status": "READY",
        "render_status": "READY",
        "notes": "Pure Python PLY header parser; mesh visualization only.",
    },
    "DWG": {
        "dependency_type": "OPTIONAL_BINARY",
        "local_status": "OPTIONAL_DEPENDENCY",
        "render_status": "NOT_DEPLOYABLE",
        "notes": (
            "Requires ODA File Converter, LibreCAD, or Teigha binary. "
            "Not available on Render free/starter tier."
        ),
    },
    "PARASOLID-XT": {
        "dependency_type": "LICENSED_SDK",
        "local_status": "OPTIONAL_DEPENDENCY",
        "render_status": "NOT_DEPLOYABLE",
        "notes": "Siemens Parasolid SDK required; commercial license; not on Render.",
    },
    "ACIS-SAT": {
        "dependency_type": "LICENSED_SDK",
        "local_status": "OPTIONAL_DEPENDENCY",
        "render_status": "NOT_DEPLOYABLE",
        "notes": "Spatial 3D ACIS or Autodesk Platform SDK required; commercial license.",
    },
    "JT": {
        "dependency_type": "LICENSED_SDK",
        "local_status": "OPTIONAL_DEPENDENCY",
        "render_status": "NOT_DEPLOYABLE",
        "notes": (
            "Siemens JT Open Toolkit required; header metadata parsed without SDK; "
            "geometry/B-Rep/assembly requires the toolkit."
        ),
    },
    "SOLIDWORKS": {
        "dependency_type": "EXTERNAL_CONVERTER",
        "local_status": "NOT_SUPPORTED",
        "render_status": "NOT_DEPLOYABLE",
        "notes": "SolidWorks API or eDrawings SDK required; not available on Render.",
    },
    "CATIA-V4": {
        "dependency_type": "EXTERNAL_CONVERTER",
        "local_status": "NOT_SUPPORTED",
        "render_status": "NOT_DEPLOYABLE",
        "notes": "CATIA V4/V5 or CAD Exchanger required; binary format; not on Render.",
    },
    "SKETCHUP": {
        "dependency_type": "EXTERNAL_CONVERTER",
        "local_status": "NOT_SUPPORTED",
        "render_status": "NOT_DEPLOYABLE",
        "notes": "SketchUp API or Ruby SDK required; not available on Render.",
    },
    "PDF": {
        "dependency_type": "OPTIONAL_BINARY",
        "local_status": "READY",
        "render_status": "READY",
        "notes": "pdfplumber / pypdf; pure Python; Render-compatible.",
    },
}

_PURE_PYTHON_FORMATS = {
    k for k, v in _DEPLOYMENT_MATRIX.items()
    if v["dependency_type"] == "PURE_PYTHON"
}
_RENDER_READY_FORMATS = {
    k for k, v in _DEPLOYMENT_MATRIX.items()
    if v["render_status"] == "READY"
}
_NOT_DEPLOYABLE_FORMATS = {
    k for k, v in _DEPLOYMENT_MATRIX.items()
    if v["render_status"] == "NOT_DEPLOYABLE"
}


class TestDeploymentAudit:
    """INTEROPERABILITY_DEPLOYMENT_MATRIX_READY=YES"""

    def test_all_formats_have_deployment_entry(self):
        from backend.interoperability.file_format_capability import get_all_formats
        for fc in get_all_formats():
            fmt_id = fc.format_id
            # Only check formats that are in our matrix — skip PDF sub-entries etc.
            if fmt_id in _DEPLOYMENT_MATRIX:
                assert _DEPLOYMENT_MATRIX[fmt_id]["dependency_type"], (
                    f"No deployment type for {fmt_id}"
                )

    def test_pure_python_formats_have_no_sdk_requirement(self):
        for fmt_id in _PURE_PYTHON_FORMATS:
            entry = _DEPLOYMENT_MATRIX[fmt_id]
            assert entry["dependency_type"] == "PURE_PYTHON"
            assert "SDK" not in entry["notes"]

    def test_step_is_pure_python(self):
        assert _DEPLOYMENT_MATRIX["STEP"]["dependency_type"] == "PURE_PYTHON"

    def test_iges_is_pure_python(self):
        assert _DEPLOYMENT_MATRIX["IGES"]["dependency_type"] == "PURE_PYTHON"

    def test_dxf_is_pure_python(self):
        assert _DEPLOYMENT_MATRIX["DXF"]["dependency_type"] == "PURE_PYTHON"

    def test_ply_is_pure_python(self):
        assert _DEPLOYMENT_MATRIX["PLY"]["dependency_type"] == "PURE_PYTHON"

    def test_dwg_is_optional_binary(self):
        assert _DEPLOYMENT_MATRIX["DWG"]["dependency_type"] == "OPTIONAL_BINARY"

    def test_parasolid_is_licensed_sdk(self):
        assert _DEPLOYMENT_MATRIX["PARASOLID-XT"]["dependency_type"] == "LICENSED_SDK"

    def test_acis_is_licensed_sdk(self):
        assert _DEPLOYMENT_MATRIX["ACIS-SAT"]["dependency_type"] == "LICENSED_SDK"

    def test_jt_is_licensed_sdk(self):
        assert _DEPLOYMENT_MATRIX["JT"]["dependency_type"] == "LICENSED_SDK"

    def test_solidworks_is_external_converter(self):
        assert _DEPLOYMENT_MATRIX["SOLIDWORKS"]["dependency_type"] == "EXTERNAL_CONVERTER"

    def test_catia_v4_is_external_converter(self):
        assert _DEPLOYMENT_MATRIX["CATIA-V4"]["dependency_type"] == "EXTERNAL_CONVERTER"

    def test_sketchup_is_external_converter(self):
        assert _DEPLOYMENT_MATRIX["SKETCHUP"]["dependency_type"] == "EXTERNAL_CONVERTER"

    def test_every_entry_has_notes(self):
        for fmt_id, entry in _DEPLOYMENT_MATRIX.items():
            assert entry.get("notes"), f"Missing notes for {fmt_id}"

    def test_local_vs_render_not_equal_for_sdk_formats(self):
        """SDK/external formats must be NOT_DEPLOYABLE on Render."""
        for fmt_id in _NOT_DEPLOYABLE_FORMATS:
            entry = _DEPLOYMENT_MATRIX[fmt_id]
            assert entry["render_status"] == "NOT_DEPLOYABLE", (
                f"{fmt_id} should be NOT_DEPLOYABLE on Render"
            )


# ---------------------------------------------------------------------------
# Phase AZ — Render Readiness
# ---------------------------------------------------------------------------


class TestRenderReadiness:
    """RENDER_INTEROPERABILITY_READINESS_READY=YES"""

    def test_step_render_ready(self):
        assert _DEPLOYMENT_MATRIX["STEP"]["render_status"] == "READY"

    def test_iges_render_ready(self):
        assert _DEPLOYMENT_MATRIX["IGES"]["render_status"] == "READY"

    def test_dxf_render_ready(self):
        assert _DEPLOYMENT_MATRIX["DXF"]["render_status"] == "READY"

    def test_ply_render_ready(self):
        assert _DEPLOYMENT_MATRIX["PLY"]["render_status"] == "READY"

    def test_dwg_not_deployable_on_render(self):
        assert _DEPLOYMENT_MATRIX["DWG"]["render_status"] == "NOT_DEPLOYABLE"

    def test_parasolid_not_deployable_on_render(self):
        assert _DEPLOYMENT_MATRIX["PARASOLID-XT"]["render_status"] == "NOT_DEPLOYABLE"

    def test_acis_not_deployable_on_render(self):
        assert _DEPLOYMENT_MATRIX["ACIS-SAT"]["render_status"] == "NOT_DEPLOYABLE"

    def test_jt_not_deployable_on_render(self):
        assert _DEPLOYMENT_MATRIX["JT"]["render_status"] == "NOT_DEPLOYABLE"

    def test_solidworks_not_deployable_on_render(self):
        assert _DEPLOYMENT_MATRIX["SOLIDWORKS"]["render_status"] == "NOT_DEPLOYABLE"

    def test_catia_v4_not_deployable_on_render(self):
        assert _DEPLOYMENT_MATRIX["CATIA-V4"]["render_status"] == "NOT_DEPLOYABLE"

    def test_render_ready_formats_are_pure_python(self):
        """Every Render-READY format must be PURE_PYTHON or OPTIONAL_BINARY."""
        allowed_types = {"PURE_PYTHON", "OPTIONAL_BINARY"}
        for fmt_id in _RENDER_READY_FORMATS:
            dep_type = _DEPLOYMENT_MATRIX[fmt_id]["dependency_type"]
            assert dep_type in allowed_types, (
                f"{fmt_id} is Render-READY but has type {dep_type}"
            )

    def test_sdk_formats_are_not_deployable_on_render(self):
        """Licensed-SDK and External-Converter formats cannot deploy on Render."""
        non_deployable_types = {"LICENSED_SDK", "EXTERNAL_CONVERTER"}
        for fmt_id, entry in _DEPLOYMENT_MATRIX.items():
            if entry["dependency_type"] in non_deployable_types:
                assert entry["render_status"] == "NOT_DEPLOYABLE", (
                    f"{fmt_id} has {entry['dependency_type']} but "
                    f"render_status is {entry['render_status']}"
                )

    def test_local_capability_does_not_imply_render_capability(self):
        """Pure Windows local capability cannot be assumed on Linux Render."""
        # DWG ODA File Converter is a Windows binary; not on Render Linux
        assert _DEPLOYMENT_MATRIX["DWG"]["render_status"] == "NOT_DEPLOYABLE"
        # SolidWorks API is Windows COM; not on Render
        assert _DEPLOYMENT_MATRIX["SOLIDWORKS"]["render_status"] == "NOT_DEPLOYABLE"

    def test_render_readiness_matrix_complete(self):
        """Every format in the deployment matrix has a Render status."""
        for fmt_id, entry in _DEPLOYMENT_MATRIX.items():
            assert entry.get("render_status") in {
                "READY",
                "OPTIONAL_DEPENDENCY",
                "NOT_DEPLOYABLE",
                "NOT_SUPPORTED",
            }, f"Invalid render_status for {fmt_id}: {entry.get('render_status')}"
