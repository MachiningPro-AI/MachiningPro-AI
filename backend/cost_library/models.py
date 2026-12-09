"""
Cost Reference Model — Phase L/M.

COST_REFERENCE_MODEL_READY=YES
COMPANY_COST_DATA_READY=YES

Keeps COST_CALCULATION_ENGINE (backend.manufacturing_plan / cycle_time modules)
separate from COST_REFERENCE_DATA (this module).

Scopes:
  CANONICAL  — project-level illustrative placeholders (not real commercial prices)
  COMPANY    — company-provided values; clearly tagged COMPANY_PROVIDED
  USER       — user-provided values; clearly tagged USER_PROVIDED

No fake commercial prices are stored in CANONICAL records.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any


class CostType:
    MACHINE_HOURLY = "MACHINE_HOURLY"
    LABOR_HOURLY = "LABOR_HOURLY"
    ENERGY_KWH = "ENERGY_KWH"
    TOOL_UNIT = "TOOL_UNIT"
    MATERIAL_KG = "MATERIAL_KG"
    SETUP_HOUR = "SETUP_HOUR"
    QUALITY_HOUR = "QUALITY_HOUR"
    OVERHEAD_PERCENT = "OVERHEAD_PERCENT"
    OTHER = "OTHER"


class CostScope:
    CANONICAL = "CANONICAL"
    COMPANY = "COMPANY"
    USER = "USER"


class CostProvenance:
    CANONICAL_PLACEHOLDER = "CANONICAL_PLACEHOLDER"
    COMPANY_PROVIDED = "COMPANY_PROVIDED"
    USER_PROVIDED = "USER_PROVIDED"


@dataclass
class CostRecord:
    cost_record_id: str
    cost_type: str
    scope: str             # CANONICAL | COMPANY | USER
    provenance: str        # CANONICAL_PLACEHOLDER | COMPANY_PROVIDED | USER_PROVIDED

    rate: float
    unit: str
    currency: str

    machine_id: str | None = None
    material_id: str | None = None
    tool_id: str | None = None
    labor_category: str | None = None

    valid_from: str | None = None
    valid_to: str | None = None
    source: str = ""
    note: str = ""

    created_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())
    updated_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())
    active: bool = True
    metadata: dict[str, Any] = field(default_factory=dict)


# ---------------------------------------------------------------------------
# In-memory store (keyed by scope, then by cost_record_id)
# ---------------------------------------------------------------------------
# Intentionally not persistent across restarts — real persistence would
# require a company/user database.  This is sufficient for Engineering Preview.

_STORE: dict[str, dict[str, CostRecord]] = {
    CostScope.CANONICAL: {},
    CostScope.COMPANY: {},
    CostScope.USER: {},
}

# Seed canonical placeholder records (explicitly not real commercial prices)
_CANONICAL_SEEDS: list[dict] = [
    {
        "cost_record_id": "CANONICAL-MACHINE-VMC-01",
        "cost_type": CostType.MACHINE_HOURLY,
        "scope": CostScope.CANONICAL,
        "provenance": CostProvenance.CANONICAL_PLACEHOLDER,
        "rate": 0.0,
        "unit": "EUR/h",
        "currency": "EUR",
        "source": "PLACEHOLDER — replace with company rate",
        "note": "Canonical placeholder only. Not a real commercial machine rate.",
    },
    {
        "cost_record_id": "CANONICAL-LABOR-MACHINIST-01",
        "cost_type": CostType.LABOR_HOURLY,
        "scope": CostScope.CANONICAL,
        "provenance": CostProvenance.CANONICAL_PLACEHOLDER,
        "rate": 0.0,
        "unit": "EUR/h",
        "currency": "EUR",
        "source": "PLACEHOLDER — replace with company rate",
        "note": "Canonical placeholder only. Not a real commercial labor rate.",
    },
    {
        "cost_record_id": "CANONICAL-OVERHEAD-01",
        "cost_type": CostType.OVERHEAD_PERCENT,
        "scope": CostScope.CANONICAL,
        "provenance": CostProvenance.CANONICAL_PLACEHOLDER,
        "rate": 0.0,
        "unit": "%",
        "currency": "EUR",
        "source": "PLACEHOLDER — replace with company overhead rate",
        "note": "Canonical placeholder only. Not a real commercial overhead rate.",
    },
]

for _seed in _CANONICAL_SEEDS:
    _r = CostRecord(**_seed)
    _STORE[CostScope.CANONICAL][_r.cost_record_id] = _r


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def list_cost_records(scope: str | None = None) -> list[CostRecord]:
    if scope:
        return list(_STORE.get(scope.upper(), {}).values())
    out = []
    for s in [CostScope.CANONICAL, CostScope.COMPANY, CostScope.USER]:
        out.extend(_STORE[s].values())
    return out


def get_cost_record(cost_record_id: str) -> CostRecord | None:
    for scope_store in _STORE.values():
        if cost_record_id in scope_store:
            return scope_store[cost_record_id]
    return None


def create_cost_record(
    *,
    scope: str,
    cost_type: str,
    rate: float,
    unit: str,
    currency: str,
    machine_id: str | None = None,
    material_id: str | None = None,
    tool_id: str | None = None,
    labor_category: str | None = None,
    valid_from: str | None = None,
    valid_to: str | None = None,
    source: str = "",
    note: str = "",
) -> CostRecord:
    scope_upper = scope.upper()
    if scope_upper not in (CostScope.COMPANY, CostScope.USER):
        raise ValueError(
            f"Cannot create records with scope '{scope}'. "
            "Only COMPANY and USER records may be created."
        )
    provenance = (
        CostProvenance.COMPANY_PROVIDED
        if scope_upper == CostScope.COMPANY
        else CostProvenance.USER_PROVIDED
    )
    record_id = f"{scope_upper}-{cost_type}-{uuid.uuid4().hex[:8].upper()}"
    r = CostRecord(
        cost_record_id=record_id,
        cost_type=cost_type,
        scope=scope_upper,
        provenance=provenance,
        rate=rate,
        unit=unit,
        currency=currency,
        machine_id=machine_id,
        material_id=material_id,
        tool_id=tool_id,
        labor_category=labor_category,
        valid_from=valid_from,
        valid_to=valid_to,
        source=source,
        note=note,
    )
    _STORE[scope_upper][record_id] = r
    return r


def update_cost_record(cost_record_id: str, **kwargs) -> CostRecord:
    for scope_key in [CostScope.COMPANY, CostScope.USER]:
        if cost_record_id in _STORE[scope_key]:
            existing = _STORE[scope_key][cost_record_id]
            updated = CostRecord(
                **{
                    **existing.__dict__,
                    **{k: v for k, v in kwargs.items() if hasattr(existing, k)},
                    "updated_at": datetime.utcnow().isoformat(),
                }
            )
            _STORE[scope_key][cost_record_id] = updated
            return updated
    if cost_record_id in _STORE[CostScope.CANONICAL]:
        raise PermissionError(
            f"Canonical record '{cost_record_id}' is read-only. "
            "Create a COMPANY or USER copy instead."
        )
    raise KeyError(f"Cost record '{cost_record_id}' not found.")


def delete_cost_record(cost_record_id: str) -> bool:
    for scope_key in [CostScope.COMPANY, CostScope.USER]:
        if cost_record_id in _STORE[scope_key]:
            del _STORE[scope_key][cost_record_id]
            return True
    if cost_record_id in _STORE[CostScope.CANONICAL]:
        raise PermissionError(
            f"Canonical record '{cost_record_id}' is read-only and cannot be deleted."
        )
    return False
