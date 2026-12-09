"""
Cutting Data Library API — beta.11 Part 2

Wraps the existing cutting parameter infrastructure with a library-oriented
endpoint that supports the full query model (Phase A-C):

GET /api/cutting-data/           — library summary
GET /api/cutting-data/records    — paginated record listing
GET /api/cutting-data/query      — query by material + tool + operation + diameter
                                   + optional machine capability (Phase C)
GET /api/cutting-data/schema     — supported materials, tools, operations

CUTTING_DATA_LIBRARY_READY=YES
CUTTING_DATA_QUERY_READY=YES
CUTTING_DATA_MACHINE_CONSTRAINT_READY=YES

Constraints:
  FABRICATED_VALUES=NO
  SOURCE=MANUFACTURER_STARTING_VALUE (Sandvik Coromant CoroDrill 860 Guide)
  MISSING_VALUE_AS_ZERO=NO
"""

from __future__ import annotations

import logging

from fastapi import APIRouter, Query

from backend.cutting_tools.cutting_parameters import (
    _GRADE_TO_ISO_GROUP,
    _TABLE,
    CuttingDataReadiness,
    MachineLimitStatus,
    get_cutting_data,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/cutting-data", tags=["cutting-data-library"])


def _record_to_dict(r) -> dict:
    return {
        "cutting_data_id": (
            f"{r.tool_family.lower().replace(' ', '-')}"
            f"-iso{r.iso_material_group.lower()}"
            f"-d{r.diameter_min_mm}-{r.diameter_max_mm}mm"
        ),
        "tool_family": r.tool_family,
        "iso_material_group": r.iso_material_group,
        "material_grade": r.material_grade,
        "operation": r.operation,
        "diameter_range": {
            "min_mm": r.diameter_min_mm,
            "max_mm": r.diameter_max_mm,
        },
        "cutting_speed": {
            "vc_min_mpm": r.vc_min_mpm,
            "vc_max_mpm": r.vc_max_mpm,
            "unit": "m/min",
        },
        "feed_per_revolution": {
            "fn_min_mm": r.fn_min_mm,
            "fn_max_mm": r.fn_max_mm,
            "unit": "mm/rev",
        },
        "source": r.source,
        "source_url": r.source_url,
        "provenance_status": r.status.value,
        "notes": r.notes,
    }


def _result_to_dict(result) -> dict:
    out: dict = {
        "readiness": result.readiness.value,
        "tool_family": result.tool_family,
        "iso_material_group": result.iso_material_group,
        "material_grade": result.material_grade,
        "operation": result.operation,
        "diameter_mm": result.diameter_mm,
    }
    if result.readiness == CuttingDataReadiness.READY:
        out["cutting_speed"] = {
            "vc_min_mpm": result.vc_min_mpm,
            "vc_max_mpm": result.vc_max_mpm,
            "unit": "m/min",
        }
        out["feed_per_revolution"] = {
            "fn_min_mm": result.fn_min_mm,
            "fn_max_mm": result.fn_max_mm,
            "unit": "mm/rev",
        }
        out["rpm"] = {
            "rpm_min": result.rpm_min,
            "rpm_max": result.rpm_max,
        }
        out["feed_rate_mm_min"] = {
            "min": result.feed_rate_min_mm_min,
            "max": result.feed_rate_max_mm_min,
        }
        out["machine_constraint"] = {
            "machine_limit_status": result.machine_limit_status.value,
            "machine_max_rpm": result.machine_max_rpm,
            "rpm_clamped": result.rpm_clamped,
            "feed_rate_clamped_mm_min": result.feed_rate_clamped_mm_min,
            "engineering_note": _constraint_note(result.machine_limit_status),
        }
        out["provenance"] = {
            "status": result.status.value,
            "source": result.source,
            "source_url": result.source_url,
            "notes": result.notes,
        }
    else:
        out["message"] = result.notes

    return out


def _constraint_note(status: MachineLimitStatus) -> str:
    return {
        MachineLimitStatus.WITHIN_LIMITS: (
            "Catalog recommendation is within machine limits."
        ),
        MachineLimitStatus.PROPOSED_CONSTRAINED: (
            "Catalog RPM exceeds machine maximum. "
            "RPM clamped to machine limit; feed rate adjusted accordingly."
        ),
        MachineLimitStatus.REVIEW_REQUIRED: (
            "Machine capability data incomplete. Engineer review required."
        ),
        MachineLimitStatus.NO_MACHINE: (
            "No machine capability supplied. "
            "Recommendation is based on catalog data only."
        ),
    }[status]


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@router.get("/")
def cutting_data_library_summary() -> dict:
    """Cutting data library summary."""
    operations = {r.operation for r in _TABLE}
    iso_groups = {r.iso_material_group for r in _TABLE}
    tool_families = {r.tool_family for r in _TABLE}
    return {
        "version": "1.0.0-beta.11",
        "total_records": len(_TABLE),
        "library_status": "ENGINEERING_PREVIEW",
        "data_status": "MANUFACTURER_STARTING_VALUE",
        "tool_families": sorted(tool_families),
        "iso_material_groups": sorted(iso_groups),
        "operations": sorted(operations),
        "diameter_range_mm": {
            "min": min(r.diameter_min_mm for r in _TABLE),
            "max": max(r.diameter_max_mm for r in _TABLE),
        },
        "source": "Sandvik Coromant CoroDrill 860-1 Application Guide",
        "limitations": [
            "MANUFACTURER_STARTING_VALUE only — not validated against machining trials.",
            "Only drilling operation for CoroDrill 860 family available.",
            "ISO P group only; M/K/N/S/H groups planned.",
        ],
    }


@router.get("/records")
def list_cutting_data_records() -> dict:
    """List all canonical cutting data records."""
    return {
        "version": "1.0.0-beta.11",
        "total": len(_TABLE),
        "records": [_record_to_dict(r) for r in _TABLE],
    }


@router.get("/schema")
def cutting_data_schema() -> dict:
    """Supported materials, tools, operations for query selectors."""
    return {
        "supported_iso_material_groups": ["P"],
        "supported_tool_families": ["CoroDrill 860"],
        "supported_operations": ["drilling"],
        "supported_diameter_range_mm": {
            "min": 2.5,
            "max": 13.5,
        },
        "supported_material_grades": sorted(_GRADE_TO_ISO_GROUP.keys()),
        "data_status": "MANUFACTURER_STARTING_VALUE",
        "note": (
            "Only ISO P group drilling data is currently available. "
            "Coverage will expand in future releases."
        ),
    }


@router.get("/query")
def query_cutting_data(
    tool_family: str = Query(..., description="Tool family, e.g. 'CoroDrill 860'"),
    material_grade: str = Query(..., description="Material grade, e.g. 'C45'"),
    diameter_mm: float = Query(..., gt=0, description="Nominal tool diameter in mm"),
    operation: str = Query(default="drilling"),
    machine_max_rpm: float | None = Query(
        default=None,
        gt=0,
        description="Machine spindle max RPM for constraint intersection (Phase C)",
    ),
) -> dict:
    """
    Phase A/B/C — Query cutting data with material + tool + operation + diameter.

    When machine_max_rpm is provided, the response includes machine-constrained
    RPM and feed rate (Phase C — CUTTING_DATA_MACHINE_CONSTRAINT_READY=YES).
    """
    result = get_cutting_data(
        tool_family=tool_family,
        material_grade=material_grade,
        diameter_mm=diameter_mm,
        operation=operation,
        machine_max_rpm=machine_max_rpm,
    )
    return _result_to_dict(result)
