"""
RFQ Data Model — Phase N/O.

RFQ_DATA_MODEL_READY=YES
RFQ_GENERATION_READY=YES

Values are only populated from actual workflow/cost inputs.
Missing values remain NOT_PROVIDED.
No automatic commercial-value fabrication.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

_NOT_PROVIDED = "NOT_PROVIDED"


@dataclass
class RfqRecord:
    rfq_id: str
    part_id: str | None = None
    drawing_id: str | None = None

    quantity: int | None = None
    material: str | None = None
    process: str | None = None
    machine: str | None = None
    tooling: str | None = None

    setup_time_h: float | str = _NOT_PROVIDED
    cycle_time_min: float | str = _NOT_PROVIDED

    material_cost: float | str = _NOT_PROVIDED
    machine_cost: float | str = _NOT_PROVIDED
    labor_cost: float | str = _NOT_PROVIDED
    tooling_cost: float | str = _NOT_PROVIDED
    quality_cost: float | str = _NOT_PROVIDED
    other_cost: float | str = _NOT_PROVIDED

    overhead_pct: float | str = _NOT_PROVIDED
    margin_pct: float | str = _NOT_PROVIDED

    total_cost: float | str = _NOT_PROVIDED
    quote_price: float | str = _NOT_PROVIDED

    currency: str = "EUR"

    assumptions: list[str] = field(default_factory=list)
    validity_days: int | None = None

    created_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())
    updated_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())
    metadata: dict[str, Any] = field(default_factory=dict)


# ---------------------------------------------------------------------------
# In-memory RFQ store
# ---------------------------------------------------------------------------

_RFQ_STORE: dict[str, RfqRecord] = {}


def create_rfq(
    *,
    part_id: str | None = None,
    drawing_id: str | None = None,
    quantity: int | None = None,
    material: str | None = None,
    process: str | None = None,
    machine: str | None = None,
    tooling: str | None = None,
    setup_time_h: float | str = _NOT_PROVIDED,
    cycle_time_min: float | str = _NOT_PROVIDED,
    material_cost: float | str = _NOT_PROVIDED,
    machine_cost: float | str = _NOT_PROVIDED,
    labor_cost: float | str = _NOT_PROVIDED,
    tooling_cost: float | str = _NOT_PROVIDED,
    quality_cost: float | str = _NOT_PROVIDED,
    other_cost: float | str = _NOT_PROVIDED,
    overhead_pct: float | str = _NOT_PROVIDED,
    margin_pct: float | str = _NOT_PROVIDED,
    currency: str = "EUR",
    assumptions: list[str] | None = None,
    validity_days: int | None = None,
) -> RfqRecord:
    rfq_id = f"RFQ-{uuid.uuid4().hex[:10].upper()}"

    # Compute totals only when all cost components are provided numbers
    def _sum_costs(*values):
        nums = [v for v in values if isinstance(v, int | float)]
        if len(nums) == len(values):
            return sum(nums)
        return _NOT_PROVIDED

    computed_total = _sum_costs(
        material_cost, machine_cost, labor_cost,
        tooling_cost, quality_cost, other_cost,
    )
    if isinstance(computed_total, float) and isinstance(overhead_pct, int | float):
        computed_total = round(computed_total * (1 + overhead_pct / 100), 4)

    computed_quote = _NOT_PROVIDED
    if isinstance(computed_total, float) and isinstance(margin_pct, int | float):
        computed_quote = round(computed_total * (1 + margin_pct / 100), 4)

    r = RfqRecord(
        rfq_id=rfq_id,
        part_id=part_id,
        drawing_id=drawing_id,
        quantity=quantity,
        material=material,
        process=process,
        machine=machine,
        tooling=tooling,
        setup_time_h=setup_time_h,
        cycle_time_min=cycle_time_min,
        material_cost=material_cost,
        machine_cost=machine_cost,
        labor_cost=labor_cost,
        tooling_cost=tooling_cost,
        quality_cost=quality_cost,
        other_cost=other_cost,
        overhead_pct=overhead_pct,
        margin_pct=margin_pct,
        total_cost=computed_total,
        quote_price=computed_quote,
        currency=currency,
        assumptions=assumptions or [],
        validity_days=validity_days,
    )
    _RFQ_STORE[rfq_id] = r
    return r


def get_rfq(rfq_id: str) -> RfqRecord | None:
    return _RFQ_STORE.get(rfq_id)


def list_rfqs() -> list[RfqRecord]:
    return list(_RFQ_STORE.values())


def delete_rfq(rfq_id: str) -> bool:
    if rfq_id in _RFQ_STORE:
        del _RFQ_STORE[rfq_id]
        return True
    return False
