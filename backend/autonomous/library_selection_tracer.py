"""
Library Selection Tracer — Phase W/X.

AUTONOMOUS_LIBRARY_SELECTION_READY=YES
AUTO_SELECTION_LIBRARY_TRACEABILITY_READY=YES

Bridges the autonomous orchestrator's selection results to the canonical
LibraryUsageTrace system (backend.user_library.traceability).

No duplicate catalog is created.  Every selection uses the canonical
backend.machine_library / backend.cutting_tools / etc. records directly.
"""

from __future__ import annotations

from typing import Any

from backend.user_library.traceability import record_usage


def trace_machine_selection(
    workflow_id: str,
    machine_id: str,
    selection_reason: str,
    alternatives: list[dict] | None = None,
    rejection_reasons: list[str] | None = None,
    key_constraints: dict[str, Any] | None = None,
) -> None:
    record_usage(
        workflow_id=workflow_id,
        step="MACHINE_SELECTION",
        library_type="MACHINES",
        record_id=machine_id,
        revision="CATALOG_CURRENT",
        source="backend.machine_library.seed_catalog",
        provenance="LIBRARY_EVIDENCE",
        value_used={
            "selection_reason": selection_reason,
            "alternatives": alternatives or [],
            "rejection_reasons": rejection_reasons or [],
        },
        metadata={
            "key_constraints": key_constraints or {},
        },
    )


def trace_tool_assignment(
    workflow_id: str,
    tool_id: str,
    operation: str,
    selection_reason: str,
    holder_id: str | None = None,
    alternatives: list[dict] | None = None,
) -> None:
    record_usage(
        workflow_id=workflow_id,
        step=f"TOOL_ASSIGNMENT_{operation.upper()}",
        library_type="CUTTING_TOOLS",
        record_id=tool_id,
        revision="CATALOG_CURRENT",
        source="backend.cutting_tools.seed_catalog",
        provenance="LIBRARY_EVIDENCE",
        value_used={
            "operation": operation,
            "holder_id": holder_id,
            "selection_reason": selection_reason,
            "alternatives": alternatives or [],
        },
    )


def trace_cutting_data(
    workflow_id: str,
    record_id: str,
    material_id: str,
    operation: str,
    rpm: float | None,
    feed_rate: float | None,
    machine_limit_status: str,
    provenance: str = "MANUFACTURER_STARTING_VALUE",
) -> None:
    record_usage(
        workflow_id=workflow_id,
        step=f"CUTTING_DATA_{operation.upper()}",
        library_type="CUTTING_DATA",
        record_id=record_id,
        revision="CATALOG_CURRENT",
        source="backend.cutting_tools.cutting_parameters",
        provenance=provenance,
        value_used={
            "material_id": material_id,
            "operation": operation,
            "rpm": rpm,
            "feed_rate_mm_min": feed_rate,
            "machine_limit_status": machine_limit_status,
        },
    )


def trace_postprocessor_selection(
    workflow_id: str,
    profile_id: str,
    selection_reason: str,
    axis_count: int,
    machine_id: str | None = None,
) -> None:
    record_usage(
        workflow_id=workflow_id,
        step="POSTPROCESSOR_SELECTION",
        library_type="POST_PROCESSORS",
        record_id=profile_id,
        revision="CATALOG_CURRENT",
        source="backend.nc.postprocessor",
        provenance="ENGINEERING_PREVIEW",
        value_used={
            "axis_count": axis_count,
            "machine_id": machine_id,
            "selection_reason": selection_reason,
        },
    )


def trace_override(
    workflow_id: str,
    field: str,
    original_value: Any,
    override_value: Any,
    reason: str,
    actor: str = "ENGINEER",
    stale_stages: list[str] | None = None,
) -> None:
    library_type_map = {
        "machine_id": "MACHINES",
        "tool_id": "CUTTING_TOOLS",
        "holder_id": "TOOL_HOLDERS",
        "cutting_parameters": "CUTTING_DATA",
        "post_profile_id": "POST_PROCESSORS",
        "fixture_ref": "FIXTURES",
        "material_id": "MATERIALS",
    }
    record_usage(
        workflow_id=workflow_id,
        step=f"ENGINEER_OVERRIDE_{field.upper()}",
        library_type=library_type_map.get(field, "USER_LIBRARY"),
        record_id=str(override_value),
        revision="OVERRIDE",
        source="ENGINEER",
        provenance="ENGINEER_OVERRIDE",
        value_used={
            "field": field,
            "original_value": original_value,
            "override_value": override_value,
            "reason": reason,
            "actor": actor,
        },
        metadata={
            "stale_stages": stale_stages or [],
            "override_does_not_promote_to_pass": True,
        },
    )
