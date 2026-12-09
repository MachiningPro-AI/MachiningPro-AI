"""
Standards Library API — metadata only, no copyrighted text.

GET /api/standards/              — full catalog
GET /api/standards/summary       — counts by domain and validation_status
GET /api/standards/relationships — canonical domain→standard links
GET /api/standards/{standard_id} — record detail
GET /api/standards/domain/{domain} — by domain

STANDARDS_LIBRARY_READY=YES
STANDARDS_RELATIONSHIPS_READY=YES
"""

from __future__ import annotations

import logging
from dataclasses import asdict

from fastapi import APIRouter, HTTPException

from backend.standards_library.catalog import (
    StandardRecord,
    get_relationships,
    get_standard_by_id,
    get_standards_by_domain,
    get_standards_catalog,
    get_standards_for_relationship,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/standards", tags=["standards-library"])


def _record_to_dict(r: StandardRecord) -> dict:
    d = asdict(r)
    d["note"] = "Standard metadata only. No standard body text is stored or reproduced."
    return d


@router.get("/")
def list_standards() -> dict:
    catalog = get_standards_catalog()
    return {
        "total": len(catalog),
        "note": "Metadata only — no standard body text is stored or reproduced.",
        "standards": [_record_to_dict(r) for r in catalog],
    }


@router.get("/summary")
def standards_summary() -> dict:
    catalog = get_standards_catalog()
    by_domain: dict[str, int] = {}
    by_status: dict[str, int] = {}
    for s in catalog:
        by_domain[s.domain] = by_domain.get(s.domain, 0) + 1
        by_status[s.validation_status] = by_status.get(s.validation_status, 0) + 1
    return {
        "total": len(catalog),
        "by_domain": by_domain,
        "by_validation_status": by_status,
        "domains": sorted(by_domain.keys()),
        "note": "Metadata only — no standard body text is stored or reproduced.",
    }


@router.get("/relationships")
def list_relationships() -> dict:
    rels = get_relationships()
    expanded: dict[str, list[dict]] = {}
    for key in rels:
        expanded[key] = [_record_to_dict(r) for r in get_standards_for_relationship(key)]
    return {
        "relationship_count": len(rels),
        "relationships": expanded,
        "note": (
            "Relationships are only declared where project modules directly reference"
            " a specific standard."
        ),
    }


@router.get("/domain/{domain}")
def standards_by_domain(domain: str) -> dict:
    records = get_standards_by_domain(domain)
    return {
        "domain": domain.upper(),
        "total": len(records),
        "standards": [_record_to_dict(r) for r in records],
    }


@router.get("/{standard_id}")
def get_standard(standard_id: str) -> dict:
    r = get_standard_by_id(standard_id.upper())
    if r is None:
        raise HTTPException(status_code=404, detail=f"Standard '{standard_id}' not found.")
    return _record_to_dict(r)
