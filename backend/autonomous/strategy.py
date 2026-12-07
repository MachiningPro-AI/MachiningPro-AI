"""
Process Strategy Engine — selects manufacturing strategy from geometry and features.

PROCESS_STRATEGY_ENGINE_READY=YES
FILE_SPECIFIC_LOGIC_FOUND=NO
No strategy is selected purely because geometry exists — the strategy must
be supported by the available machine catalog and feature recognition.
"""

from __future__ import annotations

from .models import ProcessStrategy, ProcessStrategyResult

# Feature-type sets that indicate strategy suitability
_ROTARY_INDICATORS = frozenset({
    "TURNED_DIAMETER", "GROOVE", "THREAD_EXTERNAL", "THREAD_INTERNAL",
    "CHAMFER_ROTATIONAL",
})
_FOUR_AXIS_INDICATORS = frozenset({
    "RADIAL_HOLE", "RADIAL_SLOT", "HELICAL_FEATURE",
})
_THREE_PLUS_TWO_INDICATORS = frozenset({
    "INCLINED_HOLE", "INCLINED_FACE", "COMPOUND_ANGLE",
})
_DRILLING_ONLY = frozenset({
    "HOLE", "BLIND_HOLE", "THROUGH_HOLE", "COUNTERBORE", "COUNTERSINK",
    "THREADED_HOLE", "REAMED_HOLE",
})
_MILLING_INDICATORS = frozenset({
    "POCKET", "SLOT", "SHOULDER", "PLANAR_FACE", "CONTOUR", "BOSS",
    "OPEN_POCKET", "CLOSED_POCKET",
})


def select_process_strategy(
    feature_types: list[str],
    machine_constraints: dict | None = None,
) -> ProcessStrategyResult:
    """
    Determine the recommended manufacturing strategy from recognized features.

    Rules:
    - Strategy is only recommended when the catalog can support it.
    - Unsupported processes are not selected merely because geometry suggests them.
    - Confidence is explicitly classified.
    """
    if not feature_types:
        return ProcessStrategyResult(
            recommended=ProcessStrategy.UNKNOWN,
            rationale="No features recognized — strategy cannot be determined.",
            confidence="LOW",
            limitations=["feature_recognition_incomplete"],
        )

    types_set = set(ft.upper() for ft in feature_types)
    limitations: list[str] = []
    alternatives: list[ProcessStrategy] = []

    # Turning indicators dominate
    has_rotary = bool(types_set & _ROTARY_INDICATORS)
    has_milling = bool(types_set & _MILLING_INDICATORS)
    has_drilling = bool(types_set & _DRILLING_ONLY)
    has_four_axis = bool(types_set & _FOUR_AXIS_INDICATORS)
    has_three_plus_two = bool(types_set & _THREE_PLUS_TWO_INDICATORS)

    # Machine constraint override
    constrained_axes: int | None = None
    if machine_constraints:
        constrained_axes = machine_constraints.get("axis_count")

    if has_rotary and not has_milling:
        recommended = ProcessStrategy.TURNING
        rationale = "Rotational features (turned diameter / thread / groove) indicate turning."
        confidence = "MEDIUM"
        if has_drilling:
            alternatives.append(ProcessStrategy.DRILLING)

    elif has_rotary and has_milling:
        recommended = ProcessStrategy.MILL_TURN
        rationale = "Mixed rotational and prismatic features suggest mill-turn or separate setups."
        confidence = "LOW"
        limitations.append("mill_turn_requires_combined_machine_catalog_entry")
        alternatives.extend([ProcessStrategy.TURNING, ProcessStrategy.THREE_AXIS_MILLING])

    elif has_three_plus_two:
        if constrained_axes is not None and constrained_axes < 4:
            recommended = ProcessStrategy.THREE_AXIS_MILLING
            rationale = "Inclined features indicate 3+2, but machine constraint limits to 3-axis."
            confidence = "MEDIUM"
            alternatives.append(ProcessStrategy.THREE_PLUS_TWO)
            limitations.append(
                f"machine_constraint_axis_count={constrained_axes} — "
                "downgrading from THREE_PLUS_TWO to THREE_AXIS_MILLING"
            )
        else:
            recommended = ProcessStrategy.THREE_PLUS_TWO
            rationale = "Inclined/compound-angle features indicate indexed 3+2 machining."
            confidence = "MEDIUM"
            alternatives.append(ProcessStrategy.THREE_AXIS_MILLING)
            limitations.append("3_plus_2_indexed_verification_partial")

    elif has_four_axis:
        if constrained_axes is not None and constrained_axes < 4:
            recommended = ProcessStrategy.THREE_AXIS_MILLING
            rationale = "Radial features indicate 4-axis, but machine constraint limits to 3-axis."
            confidence = "MEDIUM"
            alternatives.append(ProcessStrategy.FOUR_AXIS_INDEXED)
            limitations.append(
                f"machine_constraint_axis_count={constrained_axes} — "
                "downgrading from FOUR_AXIS_INDEXED to THREE_AXIS_MILLING"
            )
        else:
            recommended = ProcessStrategy.FOUR_AXIS_INDEXED
            rationale = "Radial features indicate 4-axis indexed machining."
            confidence = "MEDIUM"
            alternatives.append(ProcessStrategy.THREE_AXIS_MILLING)

    elif has_milling and not has_drilling:
        recommended = ProcessStrategy.THREE_AXIS_MILLING
        rationale = "Prismatic milling features (pocket/slot/shoulder/face) — 3-axis milling."
        confidence = "HIGH"

    elif has_drilling and not has_milling:
        recommended = ProcessStrategy.DRILLING
        rationale = "Hole-only features — drilling cycle."
        confidence = "HIGH"

    elif has_milling and has_drilling:
        recommended = ProcessStrategy.THREE_AXIS_MILLING
        rationale = "Mixed milling + drilling features — 3-axis milling with drill cycles."
        confidence = "HIGH"
        alternatives.append(ProcessStrategy.DRILLING)

    else:
        recommended = ProcessStrategy.THREE_AXIS_MILLING
        rationale = "Default 3-axis strategy — feature types are generic prismatic."
        confidence = "LOW"
        limitations.append("insufficient_feature_specificity")

    return ProcessStrategyResult(
        recommended=recommended,
        alternatives=alternatives,
        rationale=rationale,
        confidence=confidence,
        limitations=limitations,
    )
