"""
Fixture & Workholding Library API — beta.11 Part 2

GET /api/fixtures/              — list all fixture records
GET /api/fixtures/summary       — count and type breakdown
GET /api/fixtures/{fixture_id}  — single fixture record detail

FIXTURE_LIBRARY_UI_READY=YES
WORKHOLDING_LIBRARY_READY=PARTIAL (vise + clamps only)
FABRICATED_FIXTURE_DIMENSIONS=NO
SOURCE=LIBRARY_EVIDENCE
"""

from __future__ import annotations

import logging

from fastapi import APIRouter, HTTPException

from backend.manufacturing.fixture_seed import FixtureLibraryRecord, get_fixture_catalog

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/fixtures", tags=["fixture-library"])


def _record_to_dict(r: FixtureLibraryRecord) -> dict:
    return {
        "fixture_id": r.stable_id,
        "name": r.name,
        "fixture_type": r.fixture_type.value,
        "geometry": {
            "half_x_mm": r.half_x_mm,
            "half_y_mm": r.half_y_mm,
            "height_mm": r.height_mm,
            "bounding_box_x_mm": r.half_x_mm * 2,
            "bounding_box_y_mm": r.half_y_mm * 2,
            "bounding_box_z_mm": r.height_mm,
        },
        "geometry_status": "BOUNDING_BOX_CONSERVATIVE",
        "collision_geometry_status": "BOUNDING_BOX_ONLY",
        "source": r.source,
        "provenance": "LIBRARY_EVIDENCE",
        "clamping_method": _clamping_for_type(r.fixture_type.value),
        "workpiece_interface": "ENGINEER_DEFINED",
        "datum_strategy": "ENGINEER_DEFINED",
        "source_note": r.source_note,
        "limitations": [
            "Bounding-box geometry only — not a full 3D fixture model.",
            "Engineer must supply WCS coordinates during setup.",
        ],
    }


def _clamping_for_type(fixture_type: str) -> str:
    mapping = {
        "VISE_JAWS": "MECHANICAL_VISE",
        "CLAMPS": "STEP_CLAMP",
        "CHUCK": "MECHANICAL_CHUCK",
        "COLLET": "COLLET_CHUCK",
        "PALLET": "PALLET_SYSTEM",
    }
    return mapping.get(fixture_type, "ENGINEER_DEFINED")


@router.get("/")
def list_fixtures() -> dict:
    """List all canonical fixture library records."""
    catalog = get_fixture_catalog()
    return {
        "version": "1.0.0-beta.11",
        "total": len(catalog),
        "geometry_status": "BOUNDING_BOX_CONSERVATIVE",
        "provenance": "LIBRARY_EVIDENCE",
        "fixtures": [_record_to_dict(r) for r in catalog],
    }


@router.get("/summary")
def fixture_summary() -> dict:
    """Aggregate counts by fixture type."""
    catalog = get_fixture_catalog()
    by_type: dict[str, int] = {}
    for r in catalog:
        t = r.fixture_type.value
        by_type[t] = by_type.get(t, 0) + 1
    return {
        "version": "1.0.0-beta.11",
        "total": len(catalog),
        "by_type": by_type,
        "workholding_categories": sorted(by_type.keys()),
        "geometry_status": "BOUNDING_BOX_CONSERVATIVE",
        "limitations": [
            "Library contains bounding-box primitives only.",
            "Full 3D workholding models not yet implemented.",
        ],
    }


@router.get("/{fixture_id}")
def get_fixture(fixture_id: str) -> dict:
    """Single fixture record by ID."""
    catalog = get_fixture_catalog()
    for r in catalog:
        if r.stable_id == fixture_id:
            return _record_to_dict(r)
    ids = [r.stable_id for r in catalog]
    raise HTTPException(
        status_code=404,
        detail=f"Fixture '{fixture_id}' not found. Valid IDs: {ids}",
    )
