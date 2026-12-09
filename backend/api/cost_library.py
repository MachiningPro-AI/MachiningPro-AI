"""
Cost Library API — Phases L/M/N/O.

GET/POST /api/cost-data/           — cost records (COMPANY + USER)
GET/POST /api/cost-data/{id}       — detail / update
DELETE   /api/cost-data/{id}       — delete (non-canonical only)

POST /api/rfq/                     — create RFQ
GET  /api/rfq/                     — list RFQs
GET  /api/rfq/{rfq_id}             — RFQ detail

COST_REFERENCE_MODEL_READY=YES
COMPANY_COST_DATA_READY=YES
RFQ_DATA_MODEL_READY=YES
RFQ_GENERATION_READY=YES
"""

from __future__ import annotations

import logging
from dataclasses import asdict
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from backend.cost_library.models import (
    create_cost_record,
    delete_cost_record,
    get_cost_record,
    list_cost_records,
    update_cost_record,
)
from backend.cost_library.rfq import (
    RfqRecord,
    create_rfq,
    delete_rfq,
    get_rfq,
    list_rfqs,
)

logger = logging.getLogger(__name__)
cost_router = APIRouter(prefix="/api/cost-data", tags=["cost-library"])
rfq_router = APIRouter(prefix="/api/rfq", tags=["rfq"])

_NOT_PROVIDED = "NOT_PROVIDED"


# ---------------------------------------------------------------------------
# Cost records
# ---------------------------------------------------------------------------

class CostCreateBody(BaseModel):
    scope: str
    cost_type: str
    rate: float
    unit: str
    currency: str = "EUR"
    machine_id: str | None = None
    material_id: str | None = None
    tool_id: str | None = None
    labor_category: str | None = None
    valid_from: str | None = None
    valid_to: str | None = None
    source: str = ""
    note: str = ""


class CostUpdateBody(BaseModel):
    rate: float | None = None
    unit: str | None = None
    currency: str | None = None
    source: str | None = None
    note: str | None = None
    active: bool | None = None


@cost_router.get("/")
def list_cost_data(scope: str | None = None) -> dict:
    records = list_cost_records(scope=scope)
    return {
        "total": len(records),
        "scope_filter": scope,
        "records": [asdict(r) for r in records],
        "note": (
            "Canonical records (CANONICAL scope) are read-only placeholders. "
            "COMPANY and USER records carry explicit provenance."
        ),
    }


@cost_router.get("/summary")
def cost_summary() -> dict:
    all_records = list_cost_records()
    by_scope: dict[str, int] = {}
    by_type: dict[str, int] = {}
    for r in all_records:
        by_scope[r.scope] = by_scope.get(r.scope, 0) + 1
        by_type[r.cost_type] = by_type.get(r.cost_type, 0) + 1
    return {
        "total": len(all_records),
        "by_scope": by_scope,
        "by_cost_type": by_type,
        "canonical_records_read_only": True,
    }


@cost_router.post("/")
def create_cost(body: CostCreateBody) -> dict:
    try:
        r = create_cost_record(
            scope=body.scope,
            cost_type=body.cost_type,
            rate=body.rate,
            unit=body.unit,
            currency=body.currency,
            machine_id=body.machine_id,
            material_id=body.material_id,
            tool_id=body.tool_id,
            labor_category=body.labor_category,
            valid_from=body.valid_from,
            valid_to=body.valid_to,
            source=body.source,
            note=body.note,
        )
        return asdict(r)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@cost_router.get("/{cost_record_id}")
def get_cost(cost_record_id: str) -> dict:
    r = get_cost_record(cost_record_id)
    if r is None:
        raise HTTPException(status_code=404, detail=f"Cost record '{cost_record_id}' not found.")
    return asdict(r)


@cost_router.put("/{cost_record_id}")
def update_cost(cost_record_id: str, body: CostUpdateBody) -> dict:
    updates = {k: v for k, v in body.model_dump().items() if v is not None}
    try:
        r = update_cost_record(cost_record_id, **updates)
        return asdict(r)
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@cost_router.delete("/{cost_record_id}")
def delete_cost(cost_record_id: str) -> dict:
    try:
        ok = delete_cost_record(cost_record_id)
        if not ok:
            raise HTTPException(status_code=404, detail=f"Record '{cost_record_id}' not found.")
        return {"deleted": True, "cost_record_id": cost_record_id}
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc


# ---------------------------------------------------------------------------
# RFQ
# ---------------------------------------------------------------------------

class RfqCreateBody(BaseModel):
    part_id: str | None = None
    drawing_id: str | None = None
    quantity: int | None = None
    material: str | None = None
    process: str | None = None
    machine: str | None = None
    tooling: str | None = None
    setup_time_h: Any = Field(default=_NOT_PROVIDED)
    cycle_time_min: Any = Field(default=_NOT_PROVIDED)
    material_cost: Any = Field(default=_NOT_PROVIDED)
    machine_cost: Any = Field(default=_NOT_PROVIDED)
    labor_cost: Any = Field(default=_NOT_PROVIDED)
    tooling_cost: Any = Field(default=_NOT_PROVIDED)
    quality_cost: Any = Field(default=_NOT_PROVIDED)
    other_cost: Any = Field(default=_NOT_PROVIDED)
    overhead_pct: Any = Field(default=_NOT_PROVIDED)
    margin_pct: Any = Field(default=_NOT_PROVIDED)
    currency: str = "EUR"
    assumptions: list[str] = Field(default_factory=list)
    validity_days: int | None = None


def _rfq_to_dict(r: RfqRecord) -> dict:
    return {
        "rfq_id": r.rfq_id,
        "part_id": r.part_id,
        "drawing_id": r.drawing_id,
        "quantity": r.quantity,
        "material": r.material,
        "process": r.process,
        "machine": r.machine,
        "tooling": r.tooling,
        "setup_time_h": r.setup_time_h,
        "cycle_time_min": r.cycle_time_min,
        "material_cost": r.material_cost,
        "machine_cost": r.machine_cost,
        "labor_cost": r.labor_cost,
        "tooling_cost": r.tooling_cost,
        "quality_cost": r.quality_cost,
        "other_cost": r.other_cost,
        "overhead_pct": r.overhead_pct,
        "margin_pct": r.margin_pct,
        "total_cost": r.total_cost,
        "quote_price": r.quote_price,
        "currency": r.currency,
        "assumptions": r.assumptions,
        "validity_days": r.validity_days,
        "created_at": r.created_at,
        "updated_at": r.updated_at,
        "note": "Missing values are shown as NOT_PROVIDED. No commercial prices are fabricated.",
    }


@rfq_router.post("/")
def create_rfq_endpoint(body: RfqCreateBody) -> dict:
    r = create_rfq(**body.model_dump())
    return _rfq_to_dict(r)


@rfq_router.get("/")
def list_rfqs_endpoint() -> dict:
    rfqs = list_rfqs()
    return {"total": len(rfqs), "rfqs": [_rfq_to_dict(r) for r in rfqs]}


@rfq_router.get("/{rfq_id}")
def get_rfq_endpoint(rfq_id: str) -> dict:
    r = get_rfq(rfq_id)
    if r is None:
        raise HTTPException(status_code=404, detail=f"RFQ '{rfq_id}' not found.")
    return _rfq_to_dict(r)


@rfq_router.delete("/{rfq_id}")
def delete_rfq_endpoint(rfq_id: str) -> dict:
    ok = delete_rfq(rfq_id)
    if not ok:
        raise HTTPException(status_code=404, detail=f"RFQ '{rfq_id}' not found.")
    return {"deleted": True, "rfq_id": rfq_id}
