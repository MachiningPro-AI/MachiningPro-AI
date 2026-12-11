"""Workflow-context → Level-5 MachineToolIntelligenceResult bridge.

Builds a MachineToolIntelligenceResult from real workflow context data
(selected tools, selected machine, process steps) so that the Level-6
CuttingDataEngine can operate without an empty stub.

HARD RULES (inherited from Level-6 engine):
- Do NOT fabricate cutting speeds, feeds, depths of cut.
- Unknown/missing values remain UNKNOWN — not converted to 0 or a default.
- Generic reference ranges retain GENERIC_REFERENCE_RANGE provenance.
- This module only assembles *structural* input; numerical values come
  from the catalog records as-is.
"""
from __future__ import annotations

import uuid

# ---------------------------------------------------------------------------
# ISO group letter → reference-table material_group string
# ---------------------------------------------------------------------------

_ISO_GROUP_TO_MATERIAL: dict[str, str] = {
    "P": "P_STEEL",
    "M": "M_STAINLESS",
    "K": "K_CAST_IRON",
    "N": "N_NON_FERROUS",
    "S": "S_SUPERALLOY",
    "H": "H_HARDENED",
}


def _iso_group_to_material_group(iso_group: str | None) -> str:
    if iso_group is None:
        return "UNKNOWN"
    return _ISO_GROUP_TO_MATERIAL.get(iso_group.upper(), "UNKNOWN")


# ---------------------------------------------------------------------------
# CuttingToolCatalogRecord.tool_type_code → ToolFamilyV5
# ---------------------------------------------------------------------------

def _catalog_record_to_family_v5(record) -> object:
    """Derive ToolFamilyV5 from a CuttingToolCatalogRecord.

    Priority: tool_type_code → tool_category → supported_operations.
    Returns ToolFamilyV5.UNKNOWN when no confident match is found.
    """
    from backend.interoperability.machine_tool_intelligence import ToolFamilyV5

    _TYPE_CODE_MAP: dict[str, str] = {
        "DRILL": ToolFamilyV5.DRILL,
        "CENTER_DRILL": ToolFamilyV5.CENTER_DRILL,
        "SPOT_DRILL": ToolFamilyV5.SPOT_DRILL,
        "END_MILL": ToolFamilyV5.END_MILL,
        "ROUGHING_END_MILL": ToolFamilyV5.ROUGHING_END_MILL,
        "FINISH_END_MILL": ToolFamilyV5.FINISH_END_MILL,
        "BALL_END_MILL": ToolFamilyV5.BALL_END_MILL,
        "FACE_MILL": ToolFamilyV5.FACE_MILL,
        "SLOT_MILL": ToolFamilyV5.SLOT_MILL,
        "CHAMFER_MILL": ToolFamilyV5.CHAMFER_MILL,
        "REAMER": ToolFamilyV5.REAMER,
        "TAP": ToolFamilyV5.TAP,
        "THREAD_MILL": ToolFamilyV5.THREAD_MILL,
        "TURNING_INSERT": ToolFamilyV5.TURNING_INSERT,
        "BORING_BAR": ToolFamilyV5.BORING_BAR,
        "GROOVING_TOOL": ToolFamilyV5.GROOVING_TOOL,
        "PARTING_TOOL": ToolFamilyV5.PARTING_TOOL,
    }

    # 1. Try tool_type_code
    if record.tool_type_code:
        code = record.tool_type_code.upper().replace(" ", "_").replace("-", "_")
        mapped = _TYPE_CODE_MAP.get(code)
        if mapped:
            return mapped

    # 2. Fall back to tool_category (free-text, use substring matching)
    cat = (record.tool_category or "").lower()
    if "drill" in cat and "reamer" not in cat:
        return ToolFamilyV5.DRILL
    if "reamer" in cat:
        return ToolFamilyV5.REAMER
    if "boring bar" in cat or "boring_bar" in cat:
        return ToolFamilyV5.BORING_BAR
    if "tap" in cat and "thread mill" not in cat:
        return ToolFamilyV5.TAP
    if "thread mill" in cat:
        return ToolFamilyV5.THREAD_MILL
    if "ball" in cat and "mill" in cat:
        return ToolFamilyV5.BALL_END_MILL
    if "slot mill" in cat:
        return ToolFamilyV5.SLOT_MILL
    if "face mill" in cat:
        return ToolFamilyV5.FACE_MILL
    if "chamfer mill" in cat:
        return ToolFamilyV5.CHAMFER_MILL
    if "end mill" in cat or "endmill" in cat:
        return ToolFamilyV5.END_MILL
    if "turning insert" in cat or "turning_insert" in cat:
        return ToolFamilyV5.TURNING_INSERT
    if "grooving" in cat:
        return ToolFamilyV5.GROOVING_TOOL

    # 3. Fall back to first supported_operations entry
    ops = [o.lower() for o in (record.supported_operations or [])]
    if "drilling" in ops:
        return ToolFamilyV5.DRILL
    if "milling" in ops:
        return ToolFamilyV5.END_MILL
    if "turning" in ops:
        return ToolFamilyV5.TURNING_INSERT
    if "reaming" in ops:
        return ToolFamilyV5.REAMER
    if "boring" in ops:
        return ToolFamilyV5.BORING_BAR
    if "tapping" in ops:
        return ToolFamilyV5.TAP

    return ToolFamilyV5.UNKNOWN


# ---------------------------------------------------------------------------
# MachineClass (catalog) → MachineClassV5 (intelligence)
# ---------------------------------------------------------------------------

def _machine_class_to_v5(machine_class_str: str | None):
    from backend.interoperability.machine_tool_intelligence import MachineClassV5

    if not machine_class_str:
        return MachineClassV5.UNKNOWN

    _MAP: dict[str, str] = {
        "3_AXIS_VMC": MachineClassV5.THREE_AXIS_VMC,
        "4_AXIS_VMC": MachineClassV5.FOUR_AXIS_VMC,
        "5_AXIS_VMC": MachineClassV5.FIVE_AXIS_VMC,
        "CNC_LATHE": MachineClassV5.CNC_LATHE,
        "SWISS_LATHE": MachineClassV5.SWISS_LATHE,
        "HMC": MachineClassV5.HMC,
        # Tolerant fallbacks for variant spellings
        "THREE_AXIS_VMC": MachineClassV5.THREE_AXIS_VMC,
        "FOUR_AXIS_VMC": MachineClassV5.FOUR_AXIS_VMC,
        "FIVE_AXIS_VMC": MachineClassV5.FIVE_AXIS_VMC,
    }
    return _MAP.get(str(machine_class_str), MachineClassV5.UNKNOWN)


# ---------------------------------------------------------------------------
# Public builder
# ---------------------------------------------------------------------------

def build_mti_from_workflow_context(ctx) -> object:
    """Build a MachineToolIntelligenceResult from real workflow context data.

    Uses ctx.selected_tool_ids and ctx.selected_machine_id.
    Returns INSUFFICIENT_DATA result when no tool candidates are available.
    Never fabricates values — missing data stays UNKNOWN/None.
    """
    from backend.interoperability.machine_tool_intelligence import (
        MachineCandidate,
        MachineClassV5,
        MachineToolIntelligenceResult,
        MatchStatus,
        SelectionPlanStatus,
        ToolCandidate,
        ToolFamilyV5,
    )

    plan_id = str(uuid.uuid4())
    tool_ids: list[str] = list(ctx.selected_tool_ids or [])
    machine_id: str | None = ctx.selected_machine_id

    # -- Tool candidates --------------------------------------------------
    tool_candidates: list[ToolCandidate] = []
    if tool_ids:
        try:
            from backend.cutting_tools.library import ToolLibrary

            lib = ToolLibrary()

            for tid in tool_ids:
                record = lib.find_by_id(tid)
                if record is None:
                    # Tool not in catalog — build UNKNOWN candidate (no fabrication)
                    tool_candidates.append(
                        ToolCandidate(
                            candidate_id=f"TC-{tid[:8]}",
                            tool_family=ToolFamilyV5.UNKNOWN,
                            operation_ref=f"OP_{tid}",
                            match_status=MatchStatus.PARTIALLY_COMPATIBLE,
                            unknown_requirements=("tool_catalog_record_not_found",),
                            evidence_notes=f"Tool stable_id={tid!r} not found in catalog",
                        )
                    )
                    continue

                family = _catalog_record_to_family_v5(record)
                tool_candidates.append(
                    ToolCandidate(
                        candidate_id=f"TC-{tid[:8]}",
                        tool_family=family,
                        operation_ref=f"OP_{tid}",
                        match_status=MatchStatus.COMPATIBLE,
                        evidence_notes=(
                            f"Catalog record: {record.stable_id} "
                            f"({record.product_name}), "
                            f"tool_type_code={record.tool_type_code!r}, "
                            f"ø={record.cutting_diameter_mm} mm"
                        ),
                    )
                )
        except Exception as exc:  # noqa: BLE001
            # Non-fatal: propagate as unknown_requirements note
            tool_candidates = [
                ToolCandidate(
                    candidate_id="TC-LOAD-ERROR",
                    tool_family=ToolFamilyV5.UNKNOWN,
                    operation_ref="OP_LOAD_ERROR",
                    match_status=MatchStatus.PARTIALLY_COMPATIBLE,
                    unknown_requirements=(f"tool_library_load_error: {exc}",),
                    evidence_notes=str(exc),
                )
            ]

    # -- Machine candidates -----------------------------------------------
    machine_candidates: list[MachineCandidate] = []
    if machine_id:
        try:
            from backend.integration.machine_adapter import MachinePipelineAdapter

            adapter = MachinePipelineAdapter()
            lookup = adapter.lookup(machine_id)
            rec = getattr(lookup, "record", None)

            m_class_v5 = MachineClassV5.UNKNOWN
            if rec:
                m_class_str = str(getattr(rec, "machine_class", "") or "")
                m_class_v5 = _machine_class_to_v5(m_class_str)

            machine_candidates.append(
                MachineCandidate(
                    machine_id=machine_id,
                    machine_name=str(getattr(rec, "product_name", machine_id) or machine_id),
                    machine_class=m_class_v5,
                    match_status=(
                        MatchStatus.COMPATIBLE if rec else MatchStatus.PARTIALLY_COMPATIBLE
                    ),
                    evidence_notes=(
                        f"Catalog record for machine_id={machine_id!r}, "
                        f"class={m_class_v5}"
                    ),
                )
            )
        except Exception as exc:  # noqa: BLE001
            machine_candidates.append(
                MachineCandidate(
                    machine_id=machine_id,
                    machine_name=machine_id,
                    machine_class=MachineClassV5.UNKNOWN,
                    match_status=MatchStatus.PARTIALLY_COMPATIBLE,
                    unknown_requirements=(f"machine_lookup_error: {exc}",),
                    evidence_notes=str(exc),
                )
            )

    # -- Determine status -------------------------------------------------
    if not tool_candidates:
        return MachineToolIntelligenceResult(
            plan_id=plan_id,
            recognition_basis="WORKFLOW_CONTEXT_NO_TOOLS",
            status=SelectionPlanStatus.INSUFFICIENT_DATA,
            machine_candidates=tuple(machine_candidates),
            tool_candidates=(),
            missing_inputs=("selected_tool_ids: no tools selected upstream",),
        )

    has_compatible_tool = any(
        tc.match_status == MatchStatus.COMPATIBLE for tc in tool_candidates
    )
    status = (
        SelectionPlanStatus.CANDIDATE_PLAN
        if has_compatible_tool
        else SelectionPlanStatus.PARTIAL
    )

    return MachineToolIntelligenceResult(
        plan_id=plan_id,
        recognition_basis="WORKFLOW_CONTEXT",
        status=status,
        machine_candidates=tuple(machine_candidates),
        tool_candidates=tuple(tool_candidates),
    )


def build_material_record(ctx) -> object:
    """Build a MaterialRecord from workflow context (material_ref + material_iso_group).

    Never fabricates material data — unknown group stays UNKNOWN.
    """
    from backend.interoperability.cutting_data_intelligence import MaterialRecord

    iso_group = getattr(ctx, "material_iso_group", None)
    material_group = _iso_group_to_material_group(iso_group)

    return MaterialRecord(
        material_group=material_group,
        evidence_notes=(
            f"material_ref={ctx.material_ref!r}, iso_group={iso_group!r} "
            f"→ material_group={material_group!r}"
        ),
    )
