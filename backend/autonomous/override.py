"""
Engineering Override Engine — Autonomous Manufacturing Orchestrator.

Records, validates, and applies engineer overrides.
Marks dependent stages STALE via transitive dependency closure.

ENGINEERING_OVERRIDE_CAN_APPROVE_PRODUCTION=NO
NC_PROGRAM_CAN_DISPATCH_CNC=NO
OVERRIDE_INVALIDATES_DEPENDENCIES=YES
NO_SILENT_PASS_PROMOTION=YES
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from .dependency import STAGE_DEPENDENCY_GRAPH, stages_stale_after_change
from .models import AutonomousStage, AutonomousStageStatus

# ---------------------------------------------------------------------------
# Override field → upstream data fields that change
# ---------------------------------------------------------------------------
_OVERRIDE_CHANGED_FIELDS: dict[str, tuple[str, ...]] = {
    "machine_id":         ("machine_selection", "machine_constraints"),
    "tool_id":            ("tool_assignments",),
    "holder_id":          ("tool_assignments",),
    "cutting_parameters": ("cutting_parameters",),
    "material_id":        ("material_record", "material_id"),
    "post_profile_id":    ("post_profile_id",),
    "quality_mode":       ("quality_mode",),
    "fixture_ref":        ("fixture_ref",),
    "commercial_rates":   ("commercial_rates",),
    "quantity":           ("quantity",),
}

OVERRIDABLE_FIELDS: frozenset[str] = frozenset(_OVERRIDE_CHANGED_FIELDS.keys())

# Cutting parameter sub-fields (each may appear as the value key when
# field="cutting_parameters" and value is {"param_field": "rpm", "value": 3000})
PARAM_FIELDS: frozenset[str] = frozenset({"vc", "rpm", "fz", "feed", "ap", "ae"})

# Conservative default machine limits used when real catalog is unavailable
_DEFAULT_MAX_RPM: int = 12_000
_DEFAULT_MAX_FEED_MMPM: float = 10_000.0

# Safety invariants — never modified by override, re-enforced unconditionally
_SAFETY_INVARIANTS: dict[str, object] = {
    "autonomous_workflow_can_approve_production": False,
    "nc_program_can_dispatch_cnc": False,
    "real_machine_write_enabled": False,
    "production_ready": False,
    "engineering_override_can_approve_production": False,
}

# Canonical stale_reason labels
STALE_REASON: dict[str, str] = {
    "machine_id":         "STALE_BECAUSE_MACHINE_CHANGED",
    "tool_id":            "STALE_BECAUSE_TOOL_CHANGED",
    "holder_id":          "STALE_BECAUSE_HOLDER_CHANGED",
    "cutting_parameters": "STALE_BECAUSE_PARAMETER_CHANGED",
    "material_id":        "STALE_BECAUSE_MATERIAL_CHANGED",
    "post_profile_id":    "STALE_BECAUSE_POST_PROFILE_CHANGED",
    "quality_mode":       "STALE_BECAUSE_QUALITY_MODE_CHANGED",
    "fixture_ref":        "STALE_BECAUSE_FIXTURE_CHANGED",
    "commercial_rates":   "STALE_BECAUSE_COMMERCIAL_RATES_CHANGED",
    "quantity":           "STALE_BECAUSE_QUANTITY_CHANGED",
}


# ---------------------------------------------------------------------------
# Transitive closure
# ---------------------------------------------------------------------------

def transitive_stale_closure(
    direct_stale: list[AutonomousStage],
) -> list[AutonomousStage]:
    """Expand directly-stale stages to include all downstream dependents.

    Iterates the dependency graph until no new stages are added.
    Returns list ordered by stage declaration order.
    """
    all_stale: set[AutonomousStage] = set(direct_stale)
    changed = True
    while changed:
        changed = False
        for stage, spec in STAGE_DEPENDENCY_GRAPH.items():
            if stage not in all_stale and any(d in all_stale for d in spec.depends_on):
                all_stale.add(stage)
                changed = True
    # Preserve graph declaration order
    declared_order = list(STAGE_DEPENDENCY_GRAPH.keys())
    return [s for s in declared_order if s in all_stale]


def stale_stages_for_override(field: str) -> list[AutonomousStage]:
    """Return all stages (direct + transitive) stale when *field* is overridden."""
    changed_fields = _OVERRIDE_CHANGED_FIELDS.get(field, (field,))
    direct: set[AutonomousStage] = set()
    for cf in changed_fields:
        direct.update(stages_stale_after_change(cf))
    return transitive_stale_closure(list(direct))


# ---------------------------------------------------------------------------
# Parameter validation
# ---------------------------------------------------------------------------

@dataclass
class ParameterValidationResult:
    valid: bool
    error: str = ""
    clamped: bool = False
    clamped_value: float | None = None
    provenance: str = "ENGINEER_OVERRIDE"


def validate_parameter_override(
    param_field: str,
    value: Any,
    max_rpm: int | None = None,
    max_feed: float | None = None,
) -> ParameterValidationResult:
    """Validate a cutting parameter override value.

    Returns ParameterValidationResult with valid=True when acceptable.
    RPM above machine limit: valid=False, clamped=True, clamped_value set.
    Non-numeric or non-positive: valid=False.
    """
    if param_field not in PARAM_FIELDS:
        return ParameterValidationResult(
            valid=False, error=f"Unknown parameter field {param_field!r}; "
                               f"allowed: {sorted(PARAM_FIELDS)}"
        )
    if not isinstance(value, int | float):
        return ParameterValidationResult(
            valid=False, error=f"Parameter must be numeric; got {type(value).__name__}"
        )
    if value <= 0:
        return ParameterValidationResult(
            valid=False, error=f"Parameter must be positive; got {value}"
        )

    _max_rpm = max_rpm if max_rpm is not None else _DEFAULT_MAX_RPM
    _max_feed = max_feed if max_feed is not None else _DEFAULT_MAX_FEED_MMPM

    if param_field == "rpm" and float(value) > _max_rpm:
        return ParameterValidationResult(
            valid=False,
            error=f"RPM {value} exceeds machine spindle limit {_max_rpm}",
            clamped=True,
            clamped_value=float(_max_rpm),
            provenance="CLAMPED_TO_MACHINE_LIMIT",
        )
    if param_field == "feed" and float(value) > _max_feed:
        return ParameterValidationResult(
            valid=False,
            error=f"Feed {value} mm/min exceeds maximum {_max_feed}",
        )

    return ParameterValidationResult(valid=True)


# ---------------------------------------------------------------------------
# Apply override
# ---------------------------------------------------------------------------

def apply_override_to_result(
    result: dict,
    field: str,
    value: Any,
    reason: str,
    *,
    actor: str = "engineer",
) -> tuple[dict, list[str]]:
    """Apply an engineer override to a stored result dict.

    Returns (updated_result, stale_stage_names).

    Guarantees:
    - Every override is logged with original_value, override_value, reason, timestamp.
    - All dependent stages (transitive) are marked STALE with stale_reason.
    - Safety invariants are re-enforced unconditionally.
    - No stage is promoted to PASS by an override.
    - ENGINEERING_OVERRIDE_CAN_APPROVE_PRODUCTION=NO is embedded in every entry.
    """
    stale = stale_stages_for_override(field)
    stale_names = [str(s) for s in stale]
    stale_reason = STALE_REASON.get(field, f"STALE_BECAUSE_{field.upper()}_CHANGED")

    # Read original value from stored request
    old_value: Any = None
    req = result.get("request")
    if isinstance(req, dict):
        old_value = req.get(field)

    entry: dict[str, Any] = {
        "field": field,
        "original_value": old_value,
        "override_value": value,
        "reason": reason,
        "actor": actor,
        "timestamp": datetime.now(UTC).isoformat(),
        "stale_stages": stale_names,
        "stale_reason": stale_reason,
        "action_required": "re-run workflow to apply changes",
        # Safety invariants in every audit entry
        "engineering_override_can_approve_production": False,
        "nc_program_can_dispatch_cnc": False,
        "autonomous_workflow_can_approve_production": False,
    }

    if "override_log" not in result:
        result["override_log"] = []
    result["override_log"].append(entry)

    # Mark dependent stages STALE — never promote to PASS
    for sr in result.get("stages", []):
        if sr.get("stage") in stale_names:
            sr["status"] = str(AutonomousStageStatus.STALE)
            sr["stale_reason"] = stale_reason

    # Re-enforce safety invariants unconditionally
    for k, v in _SAFETY_INVARIANTS.items():
        result[k] = v

    return result, stale_names


def build_recompute_request(result: dict) -> dict:
    """Merge override_log into the original request to build a recompute request.

    Latest override for each field wins.
    Safety invariants are never merged — they are always re-enforced by the
    workflow runner independently.
    """
    req: dict = dict(result.get("request") or {})
    for entry in result.get("override_log", []):
        field = entry.get("field", "")
        if field and field in OVERRIDABLE_FIELDS:
            req[field] = entry["override_value"]
    return req
