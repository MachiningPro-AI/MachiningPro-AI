"""File format support capability API — Phases AW/AX/AB/AC/AD.

Phases:
  AW — full capability registry endpoint (supported/partial/unsupported groups)
  AX — per-extension import-error UX messages
  AB — professional format capability display (Phase AB: FILE_SUPPORT_UI_READY)
  AC — eligible extensions for open-file dialogs (Phase AC: FILE_DIALOG_CAPABILITY_SYNC_READY)
  AD — viewer routing by extension (Phase AD: FORMAT_ERROR_UX_READY)

The backend registry is the single source of truth.
The frontend must NOT duplicate the extension list or format table.
"""

from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel

from backend.interoperability.fidelity_gate import (
    FEATURE_RECOGNITION_FIDELITY_GATE_READY,
    assess_fidelity,
    get_all_gate_policies,
)
from backend.interoperability.file_format_capability import (
    get_all_formats,
    get_capability_api_response,
    get_format_ux_summary,
)
from backend.interoperability.geometry_fidelity import GeometryFidelity
from backend.interoperability.manufacturing_analysis_gate import (
    MANUFACTURING_ANALYSIS_FIDELITY_GATE_READY,
    AnalysisGateInput,
    assess_manufacturing_readiness,
)
from backend.interoperability.viewer_routing import (
    UNIVERSAL_VIEWER_ROUTING_READY,
    VIEWER_CORE_COMMANDS_READY,
    ViewerType,
    get_all_viewer_routes,
    route_viewer,
)

router = APIRouter(prefix="/api/file-support", tags=["file-support"])


class FormatUxRequest(BaseModel):
    extension: str


# ---------------------------------------------------------------------------
# Phase AW — Full capability registry (grouped)
# ---------------------------------------------------------------------------

@router.get("/capabilities")
def file_support_capabilities() -> dict:
    """Return the full format capability registry (AW).

    Groups:
      supported   — import_status=SUPPORTED
      partial     — import_status=PARTIAL (not shown as SUPPORTED)
      unsupported — explicit reasons + upgrade paths
    """
    return get_capability_api_response()


# ---------------------------------------------------------------------------
# Phase AX — Per-extension UX summary
# ---------------------------------------------------------------------------

@router.get("/format/{extension}")
def format_ux_summary(extension: str) -> dict:
    """Return UX summary for a file extension (AX).

    extension: without the dot, e.g. 'step', 'dxf', 'dwg', 'ply'
    """
    ext = f".{extension.lower().lstrip('.')}"
    return get_format_ux_summary(ext)


# ---------------------------------------------------------------------------
# Phase AB — Professional capability display (FILE_SUPPORT_UI_READY)
# ---------------------------------------------------------------------------

@router.get("/all")
def file_support_all_formats() -> dict:
    """Return all format capabilities with full Phase B model (AB).

    Returns every registered format with:
      FORMAT, EXTENSIONS, SUPPORT_STATUS, IMPORT_MODE, GEOMETRY_FIDELITY,
      VIEW_STATUS, FEATURE_STATUS, CAM_STATUS, DEPENDENCY, LICENSE_REQUIREMENT,
      LIMITATION.

    The frontend capability table must derive from this endpoint.
    FILE_SUPPORT_UI_READY=YES.
    """
    all_formats = [f.to_api_dict() for f in get_all_formats()]
    return {
        "formats": all_formats,
        "total": len(all_formats),
        "FILE_SUPPORT_UI_READY": True,
        "FEATURE_RECOGNITION_FIDELITY_GATE_READY": FEATURE_RECOGNITION_FIDELITY_GATE_READY,
        "MANUFACTURING_ANALYSIS_FIDELITY_GATE_READY": MANUFACTURING_ANALYSIS_FIDELITY_GATE_READY,
        "UNIVERSAL_VIEWER_ROUTING_READY": UNIVERSAL_VIEWER_ROUTING_READY,
        "VIEWER_CORE_COMMANDS_READY": VIEWER_CORE_COMMANDS_READY,
    }


# ---------------------------------------------------------------------------
# Phase AC — Eligible extensions for open-file dialogs (FILE_DIALOG_CAPABILITY_SYNC_READY)
# ---------------------------------------------------------------------------

@router.get("/eligible-extensions")
def file_support_eligible_extensions() -> dict:
    """Return extensions eligible for the open-file dialog (AC).

    Only formats with import_status in {SUPPORTED, PARTIAL} are included.
    Open-file dialogs MUST derive their accept string from this endpoint,
    not from a hardcoded frontend list.

    FILE_DIALOG_CAPABILITY_SYNC_READY=YES.
    """
    all_formats = get_all_formats()
    eligible = [
        ext
        for f in all_formats
        if f.import_status in ("SUPPORTED", "PARTIAL")
        for ext in f.extensions
    ]
    # Sort for determinism
    eligible_sorted = sorted(set(eligible))
    accept_string = ",".join(eligible_sorted)
    return {
        "eligible_extensions": eligible_sorted,
        "accept_string": accept_string,
        "FILE_DIALOG_CAPABILITY_SYNC_READY": True,
    }


# ---------------------------------------------------------------------------
# Phase AD — Viewer routing by extension + fidelity gate
# ---------------------------------------------------------------------------

@router.get("/viewer-route/{extension}")
def file_support_viewer_route(extension: str) -> dict:
    """Return viewer routing and fidelity gate info for a file extension (AD).

    extension: without the dot, e.g. 'step', 'ply', 'dxf'
    FORMAT_ERROR_UX_READY=YES.
    """
    from backend.interoperability.file_format_capability import (
        get_format_by_extension,  # noqa: PLC0415
    )
    ext = f".{extension.lower().lstrip('.')}"
    fc = get_format_by_extension(ext)

    if fc is None:
        return {
            "extension": ext,
            "viewer_type": ViewerType.VIEWER_UNSUPPORTED.value,
            "geometry_fidelity": "NOT_VERIFIABLE",
            "commands": [],
            "user_message": f"File format for extension '{ext}' is not recognised.",
            "FORMAT_ERROR_UX_READY": True,
        }

    # Map format registry fidelity string to enum
    try:
        fidelity = GeometryFidelity(fc.geometry_fidelity)
    except ValueError:
        fidelity = GeometryFidelity.NOT_VERIFIABLE

    viewer_route = route_viewer(fidelity)
    gate_result = assess_fidelity(fidelity)
    mfg_gate = assess_manufacturing_readiness(AnalysisGateInput.from_fidelity(fidelity))
    ux = get_format_ux_summary(ext)

    return {
        "extension": ext,
        "format_id": fc.format_id,
        "display_name": fc.display_name,
        "geometry_fidelity": fidelity.value,
        "viewer_type": viewer_route.viewer_type.value,
        "commands": viewer_route.command_set.available_commands(),
        "is_viewable": viewer_route.is_viewable,
        "user_message": viewer_route.user_message,
        "fidelity_behavior": gate_result.behavior.value,
        "manufacturing_readiness": mfg_gate.readiness.value,
        "manufacturing_blockers": list(mfg_gate.blockers),
        "manufacturing_warnings": list(mfg_gate.warnings),
        "provenance_warning": gate_result.provenance_warning,
        "import_error_ux": ux.get("import_error_message", {}),
        "FORMAT_ERROR_UX_READY": True,
    }


# ---------------------------------------------------------------------------
# Phase X/Y — Fidelity and manufacturing gate policies (API)
# ---------------------------------------------------------------------------

@router.get("/fidelity-gate-policies")
def fidelity_gate_policies() -> dict:
    """Return all fidelity gate policies (Phase X).

    FEATURE_RECOGNITION_FIDELITY_GATE_READY=YES.
    """
    return {
        "policies": get_all_gate_policies(),
        "FEATURE_RECOGNITION_FIDELITY_GATE_READY": FEATURE_RECOGNITION_FIDELITY_GATE_READY,
    }


@router.get("/viewer-routes")
def all_viewer_routes() -> dict:
    """Return all viewer routing policies (Phase Z/AA).

    UNIVERSAL_VIEWER_ROUTING_READY=YES.
    VIEWER_CORE_COMMANDS_READY=YES.
    """
    return {
        "routes": get_all_viewer_routes(),
        "UNIVERSAL_VIEWER_ROUTING_READY": UNIVERSAL_VIEWER_ROUTING_READY,
        "VIEWER_CORE_COMMANDS_READY": VIEWER_CORE_COMMANDS_READY,
    }
