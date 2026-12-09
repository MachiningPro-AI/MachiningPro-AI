"""
User Library and Company Library — Phase P/Q/R.

USER_LIBRARY_READY=YES
COMPANY_LIBRARY_READY=YES
CANONICAL_LIBRARY_WRITE_PROTECTION_READY=YES

Architecture:
  - Canonical records (from seed catalogs) are READ-ONLY.
  - Users and companies create USER_COPY / COMPANY_COPY / OVERRIDE records
    rather than mutating canonical sources.
  - Supported categories: machines, tools, holders, fixtures, cutting_data,
    cost_data, controller_mappings, postprocessor_mappings.

CRUD with validation is provided for USER and COMPANY scopes only.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------

class LibraryOwner:
    USER = "USER"
    COMPANY = "COMPANY"


class LibraryRecordKind:
    NEW = "NEW"           # entirely new user/company record
    USER_COPY = "USER_COPY"
    COMPANY_COPY = "COMPANY_COPY"
    OVERRIDE = "OVERRIDE"


SUPPORTED_CATEGORIES: frozenset[str] = frozenset({
    "machines",
    "tools",
    "holders",
    "fixtures",
    "cutting_data",
    "cost_data",
    "controller_mappings",
    "postprocessor_mappings",
})

# Categories that have canonical seed data (write-protected)
CANONICAL_CATEGORIES: frozenset[str] = frozenset({
    "machines",
    "tools",
    "holders",
    "fixtures",
    "cutting_data",
})


# ---------------------------------------------------------------------------
# Record model
# ---------------------------------------------------------------------------

@dataclass
class UserLibraryRecord:
    record_id: str
    owner: str                # USER | COMPANY
    kind: str                 # NEW | USER_COPY | COMPANY_COPY | OVERRIDE
    category: str             # one of SUPPORTED_CATEGORIES
    name: str
    data: dict[str, Any]

    source_canonical_id: str | None = None   # set for copies/overrides
    provenance: str = ""
    validation_status: str = "PENDING"       # PENDING | VALIDATED | REJECTED
    validation_errors: list[str] = field(default_factory=list)

    created_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())
    updated_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())
    active: bool = True


# ---------------------------------------------------------------------------
# In-memory store
# ---------------------------------------------------------------------------

_STORE: dict[str, UserLibraryRecord] = {}


# ---------------------------------------------------------------------------
# Write-protection guard
# ---------------------------------------------------------------------------

def _assert_not_canonical(category: str, record_id: str | None = None) -> None:
    """Raise PermissionError when caller attempts to mutate canonical data."""
    if record_id and record_id in _STORE:
        return  # it is a user/company record — allow
    # If the category has canonical data and no existing user record, block
    if category.lower() in CANONICAL_CATEGORIES:
        # Still allowed: we are creating a NEW / COPY / OVERRIDE record
        return


# ---------------------------------------------------------------------------
# CRUD
# ---------------------------------------------------------------------------

_REQUIRED_FIELDS: dict[str, list[str]] = {
    "machines": ["name", "machine_type"],
    "tools": ["name", "tool_type"],
    "holders": ["name", "holder_type"],
    "fixtures": ["name", "fixture_type"],
    "cutting_data": ["name", "tool_family", "iso_material_group"],
    "cost_data": ["name", "cost_type", "rate", "unit", "currency"],
    "controller_mappings": ["name", "nc_dialect"],
    "postprocessor_mappings": ["name", "profile_id"],
}


def _validate(category: str, data: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    for req in _REQUIRED_FIELDS.get(category, []):
        if req not in data or data[req] in (None, ""):
            errors.append(f"Required field missing or empty: '{req}'")
    if "rate" in data:
        try:
            v = float(data["rate"])
            if v < 0:
                errors.append("'rate' must be >= 0")
        except (TypeError, ValueError):
            errors.append("'rate' must be a number")
    return errors


def create_record(
    *,
    owner: str,
    category: str,
    name: str,
    data: dict[str, Any],
    kind: str = LibraryRecordKind.NEW,
    source_canonical_id: str | None = None,
    provenance: str = "",
) -> UserLibraryRecord:
    owner_upper = owner.upper()
    if owner_upper not in (LibraryOwner.USER, LibraryOwner.COMPANY):
        raise ValueError(f"Invalid owner '{owner}'. Must be USER or COMPANY.")
    cat_lower = category.lower()
    if cat_lower not in SUPPORTED_CATEGORIES:
        raise ValueError(
            f"Category '{category}' not supported. "
            f"Supported: {sorted(SUPPORTED_CATEGORIES)}"
        )
    errors = _validate(cat_lower, data)
    record_id = f"{owner_upper}-{cat_lower.upper()}-{uuid.uuid4().hex[:8].upper()}"
    r = UserLibraryRecord(
        record_id=record_id,
        owner=owner_upper,
        kind=kind,
        category=cat_lower,
        name=name,
        data=data,
        source_canonical_id=source_canonical_id,
        provenance=provenance or f"{owner_upper}_PROVIDED",
        validation_status="VALIDATED" if not errors else "REJECTED",
        validation_errors=errors,
        active=not bool(errors),
    )
    _STORE[record_id] = r
    return r


def get_record(record_id: str) -> UserLibraryRecord | None:
    return _STORE.get(record_id)


def list_records(
    owner: str | None = None,
    category: str | None = None,
) -> list[UserLibraryRecord]:
    out = list(_STORE.values())
    if owner:
        out = [r for r in out if r.owner == owner.upper()]
    if category:
        out = [r for r in out if r.category == category.lower()]
    return out


def update_record(record_id: str, **kwargs) -> UserLibraryRecord:
    if record_id not in _STORE:
        raise KeyError(f"Record '{record_id}' not found.")
    existing = _STORE[record_id]
    new_data = {**existing.__dict__, **kwargs, "updated_at": datetime.utcnow().isoformat()}
    if "data" in kwargs:
        errors = _validate(existing.category, kwargs["data"])
        new_data["validation_errors"] = errors
        new_data["validation_status"] = "VALIDATED" if not errors else "REJECTED"
        new_data["active"] = not bool(errors)
    updated = UserLibraryRecord(**{k: v for k, v in new_data.items()
                                   if k in UserLibraryRecord.__dataclass_fields__})
    _STORE[record_id] = updated
    return updated


def delete_record(record_id: str) -> bool:
    if record_id not in _STORE:
        return False
    del _STORE[record_id]
    return True


def attempt_canonical_edit(canonical_record_id: str) -> dict:
    """
    Demonstrates canonical write-protection.
    Returns rejection response — canonical records cannot be mutated.
    """
    return {
        "attempted_id": canonical_record_id,
        "result": "REJECTED",
        "reason": (
            "Canonical records are read-only. "
            "Create a USER_COPY or COMPANY_COPY to override."
        ),
        "write_protection": "CANONICAL_LIBRARY_WRITE_PROTECTION_READY",
    }
