"""
Controller & Postprocessor Library API — beta.11 Part 2

GET /api/controllers/                      — list all controller records
GET /api/controllers/summary               — count and status breakdown
GET /api/controllers/{controller_id}       — single controller detail
GET /api/controllers/{controller_id}/postprocessor
                                           — postprocessor relation

GET /api/postprocessors/                   — list all postprocessor profiles
GET /api/postprocessors/{profile_id}       — single profile detail
GET /api/postprocessors/select             — select for machine (Phase I)

CONTROLLER_LIBRARY_READY=YES
POSTPROCESSOR_LIBRARY_UI_READY=YES
CONTROLLER_POSTPROCESSOR_RELATION_READY=YES
POSTPROCESSOR_CERTIFIED_FOR_REAL_MACHINE=NO
"""

from __future__ import annotations

import logging

from fastapi import APIRouter, HTTPException, Query

from backend.controller_library.catalog import (
    ControllerRecord,
    get_controller_by_id,
    get_controller_catalog,
    select_postprocessor_for_machine,
)

logger = logging.getLogger(__name__)
router = APIRouter(tags=["controller-library"])


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _controller_to_dict(c: ControllerRecord) -> dict:
    return {
        "controller_id": c.controller_id,
        "manufacturer": c.manufacturer,
        "family": c.family,
        "nc_dialect": c.nc_dialect,
        "axis_support": c.axis_support,
        "coordinate_systems": c.coordinate_systems,
        "supported_motion_codes": c.supported_motion_codes,
        "unit_commands": c.unit_commands,
        "spindle_commands": c.spindle_commands,
        "coolant_commands": c.coolant_commands,
        "work_offset_commands": c.work_offset_commands,
        "macro_support": c.macro_support,
        "postprocessor_relation": c.postprocessor_relation,
        "validation_status": c.validation_status,
        "source": c.source,
        "limitations": c.limitations,
    }


def _pp_to_dict(profile_id: str) -> dict:
    from backend.nc.postprocessor import (
        FANUC_STYLE_3AXIS,
        GENERIC_ISO_TEST,
        HAAS_STYLE_3AXIS,
    )
    _PP_MAP = {
        GENERIC_ISO_TEST.profile_id: GENERIC_ISO_TEST,
        FANUC_STYLE_3AXIS.profile_id: FANUC_STYLE_3AXIS,
        HAAS_STYLE_3AXIS.profile_id: HAAS_STYLE_3AXIS,
    }
    p = _PP_MAP.get(profile_id)
    if p is None:
        return {}
    return {
        "profile_id": p.profile_id,
        "profile_name": p.profile_name,
        "dialect": p.dialect,
        "certification_status": p.certification_status.value,
        "not_machine_certified": p.not_machine_certified,
        "not_dispatchable": p.not_dispatchable,
        "supported_motion_codes": p.supported_motion_codes,
        "unit_commands": p.unit_commands,
        "spindle_commands": p.spindle_commands,
        "coolant_commands": p.coolant_commands,
        "work_offset_commands": p.work_offset_commands,
        "tool_change_pattern": p.tool_change_pattern,
        "default_coordinate_mode": p.default_coordinate_mode.value
            if hasattr(p.default_coordinate_mode, "value") else str(p.default_coordinate_mode),
        "default_unit_mode": p.default_unit_mode.value
            if hasattr(p.default_unit_mode, "value") else str(p.default_unit_mode),
        "safety_banner_lines": p.safety_banner_lines,
        "provenance": p.provenance,
        "limitations": [
            "TEST_ONLY certification — not for real machine dispatch.",
            "Engineering preview only.",
        ],
    }


def _all_postprocessors() -> list[dict]:
    from backend.nc.postprocessor import (
        FANUC_STYLE_3AXIS,
        GENERIC_ISO_TEST,
        HAAS_STYLE_3AXIS,
    )
    return [
        _pp_to_dict(p.profile_id)
        for p in [GENERIC_ISO_TEST, FANUC_STYLE_3AXIS, HAAS_STYLE_3AXIS]
    ]


# ---------------------------------------------------------------------------
# Controller routes — prefix /api/controllers
# ---------------------------------------------------------------------------

controllers_router = APIRouter(prefix="/api/controllers", tags=["controller-library"])


@controllers_router.get("/")
def list_controllers() -> dict:
    """List all canonical controller records."""
    catalog = get_controller_catalog()
    return {
        "version": "1.0.0-beta.11",
        "total": len(catalog),
        "validation_status": "ENGINEERING_PREVIEW",
        "certified_for_real_machine": False,
        "controllers": [_controller_to_dict(c) for c in catalog],
    }


@controllers_router.get("/summary")
def controller_summary() -> dict:
    """Aggregate counts and status."""
    catalog = get_controller_catalog()
    families = {c.family for c in catalog}
    return {
        "version": "1.0.0-beta.11",
        "total": len(catalog),
        "controller_families": sorted(families),
        "validation_status": "ENGINEERING_PREVIEW",
        "certified_for_real_machine": False,
        "limitations": [
            "All controllers are engineering-preview approximations.",
            "No real CNC controller has been certified.",
        ],
    }


@controllers_router.get("/{controller_id}")
def get_controller(controller_id: str) -> dict:
    """Single controller record detail."""
    c = get_controller_by_id(controller_id)
    if c is None:
        ids = [x.controller_id for x in get_controller_catalog()]
        raise HTTPException(
            status_code=404,
            detail=f"Controller '{controller_id}' not found. Valid IDs: {ids}",
        )
    return _controller_to_dict(c)


@controllers_router.get("/{controller_id}/postprocessor")
def get_controller_postprocessor(controller_id: str) -> dict:
    """
    Controller → Postprocessor relation.

    Returns the postprocessor profile linked to this controller.
    CONTROLLER_POSTPROCESSOR_RELATION_READY=YES
    """
    c = get_controller_by_id(controller_id)
    if c is None:
        ids = [x.controller_id for x in get_controller_catalog()]
        raise HTTPException(
            status_code=404,
            detail=f"Controller '{controller_id}' not found. Valid IDs: {ids}",
        )
    pp = _pp_to_dict(c.postprocessor_relation)
    if not pp:
        raise HTTPException(
            status_code=404,
            detail=f"No postprocessor found for controller '{controller_id}'",
        )
    return {
        "controller_id": c.controller_id,
        "postprocessor_relation": c.postprocessor_relation,
        "postprocessor": pp,
    }


# ---------------------------------------------------------------------------
# Postprocessor routes — prefix /api/postprocessors
# ---------------------------------------------------------------------------

postprocessors_router = APIRouter(
    prefix="/api/postprocessors",
    tags=["controller-library"],
)


@postprocessors_router.get("/")
def list_postprocessors() -> dict:
    """List all canonical postprocessor profiles."""
    all_pp = _all_postprocessors()
    return {
        "version": "1.0.0-beta.11",
        "total": len(all_pp),
        "certified_for_real_machine": False,
        "postprocessors": all_pp,
    }


@postprocessors_router.get("/select")
def select_postprocessor(
    axis_count: int = Query(default=3, ge=1, le=6),
    preferred_dialect: str | None = Query(default=None),
) -> dict:
    """
    Phase I — Postprocessor selection for NC generation.

    Selects the appropriate postprocessor profile_id for the given
    machine axis count and optional preferred dialect.

    POSTPROCESSOR_CERTIFIED_FOR_REAL_MACHINE=NO
    """
    profile_id = select_postprocessor_for_machine(
        axis_count=axis_count,
        preferred_dialect=preferred_dialect,
    )
    pp = _pp_to_dict(profile_id)
    ctrl = next(
        (c for c in get_controller_catalog() if c.postprocessor_relation == profile_id),
        None,
    )
    return {
        "selected_postprocessor": profile_id,
        "selection_basis": {
            "axis_count": axis_count,
            "preferred_dialect": preferred_dialect,
        },
        "postprocessor": pp,
        "controller_family": ctrl.family if ctrl else None,
        "certified_for_real_machine": False,
        "engineering_note": (
            "All postprocessors are TEST_ONLY engineering previews. "
            "Machine dispatch requires real certified postprocessors."
        ),
    }


@postprocessors_router.get("/{profile_id}")
def get_postprocessor(profile_id: str) -> dict:
    """Single postprocessor profile detail."""
    pp = _pp_to_dict(profile_id)
    if not pp:
        from backend.nc.postprocessor import (
            FANUC_STYLE_3AXIS,
            GENERIC_ISO_TEST,
            HAAS_STYLE_3AXIS,
        )
        valid = [p.profile_id for p in [
            GENERIC_ISO_TEST, FANUC_STYLE_3AXIS, HAAS_STYLE_3AXIS
        ]]
        raise HTTPException(
            status_code=404,
            detail=f"Postprocessor '{profile_id}' not found. Valid IDs: {valid}",
        )
    return pp


# Re-export combined router for app.py
router = APIRouter(tags=["controller-library"])
