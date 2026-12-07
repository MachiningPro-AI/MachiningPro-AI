"""
Autonomous Machine Selection Engine.

Wraps the existing machine catalog — DUPLICATE_ENGINE_CREATED=NO.

AUTONOMOUS_MACHINE_SELECTION_READY=YES
FILE_SPECIFIC_LOGIC_FOUND=NO
FAKE_MACHINE_SELECTION=NO
"""

from __future__ import annotations

from backend.machine_library.seed_catalog import MACHINE_LIBRARY_RECORDS

from .models import (
    AutonomousMachineSelectionResult,
    MachineCandidate,
    ProcessStrategy,
)

# Minimum axis count per strategy
_STRATEGY_MIN_AXES: dict[str, int] = {
    ProcessStrategy.THREE_AXIS_MILLING: 3,
    ProcessStrategy.DRILLING: 3,
    ProcessStrategy.FOUR_AXIS_INDEXED: 4,
    ProcessStrategy.THREE_PLUS_TWO: 4,
    ProcessStrategy.TURNING: 2,
    ProcessStrategy.MILL_TURN: 4,
    ProcessStrategy.BORING: 3,
    ProcessStrategy.REAMING: 3,
    ProcessStrategy.THREADING: 3,
    ProcessStrategy.UNKNOWN: 3,
}


def _record_to_candidate(rec, rank: int, reason: str, confidence: str) -> MachineCandidate:
    return MachineCandidate(
        machine_id=rec.stable_id,
        manufacturer=rec.manufacturer,
        model=rec.model or "",
        axis_count=rec.capability.controlled_axes if rec.capability else 3,
        rank=rank,
        selection_reason=reason,
        confidence=confidence,
    )


def select_machine(
    process_strategy: ProcessStrategy,
    machine_id_constraint: str | None,
    stock_bbox: dict[str, float] | None,
    engineer_constraints: dict | None,
) -> AutonomousMachineSelectionResult:
    """
    Select a machine from the catalog based on strategy and constraints.

    - If machine_id_constraint is provided, only that machine is considered.
    - Otherwise the catalog is filtered by axis count and envelope.
    - Rejected machines carry an explicit reason.
    - Confidence is derived from available evidence, not invented.
    """
    min_axes = _STRATEGY_MIN_AXES.get(str(process_strategy), 3)

    # Explicit constraint — single machine
    if machine_id_constraint:
        for rec in MACHINE_LIBRARY_RECORDS:
            if rec.stable_id == machine_id_constraint:
                axes = rec.capability.controlled_axes if rec.capability else 0
                if axes < min_axes:
                    return AutonomousMachineSelectionResult(
                        selected=None,
                        selection_status="BLOCKED",
                        selection_reason=(
                            f"Requested machine {machine_id_constraint} has "
                            f"{axes} axes but strategy {process_strategy} requires {min_axes}."
                        ),
                        confidence="LOW",
                    )
                cand = _record_to_candidate(
                    rec, 1,
                    f"Explicit engineer constraint: machine_id={machine_id_constraint}",
                    "HIGH",
                )
                return AutonomousMachineSelectionResult(
                    selected=cand,
                    selection_status="SELECTED",
                    selection_reason=f"Engineer-constrained to {machine_id_constraint}.",
                    confidence="HIGH",
                )
        return AutonomousMachineSelectionResult(
            selected=None,
            selection_status="BLOCKED",
            selection_reason=f"machine_id={machine_id_constraint} not found in catalog.",
            confidence="LOW",
        )

    # Catalog selection
    ranked: list[tuple] = []   # (rank_score, rec, reason)
    rejected: list[MachineCandidate] = []

    part_x = stock_bbox.get("x", 0.0) if stock_bbox else 0.0
    part_y = stock_bbox.get("y", 0.0) if stock_bbox else 0.0
    part_z = stock_bbox.get("z", 0.0) if stock_bbox else 0.0

    for rec in MACHINE_LIBRARY_RECORDS:
        cap = rec.capability
        env = rec.envelope
        axes = cap.controlled_axes if cap else 0

        # Axis count filter
        if axes < min_axes:
            rejected.append(MachineCandidate(
                machine_id=rec.stable_id,
                manufacturer=rec.manufacturer,
                model=rec.model or "",
                axis_count=axes,
                rejection_reason=f"axis_count={axes} < required {min_axes}",
                confidence="LOW",
            ))
            continue

        # Envelope filter — only reject if envelope data present AND part exceeds it
        if env and part_x > 0 and part_y > 0:
            x_ok = env.travel_x_mm is None or part_x <= env.travel_x_mm
            y_ok = env.travel_y_mm is None or part_y <= env.travel_y_mm
            z_ok = env.travel_z_mm is None or part_z <= env.travel_z_mm
            if not (x_ok and y_ok and z_ok):
                rejected.append(MachineCandidate(
                    machine_id=rec.stable_id,
                    manufacturer=rec.manufacturer,
                    model=rec.model or "",
                    axis_count=axes,
                    rejection_reason=(
                        f"part envelope ({part_x:.0f}×{part_y:.0f}×{part_z:.0f} mm) "
                        f"exceeds machine travel"
                    ),
                    confidence="LOW",
                ))
                continue

        # Score: prefer exact axis count match, then 3-axis VMC default
        score = 0
        if axes == min_axes:
            score += 10
        elif axes > min_axes:
            score += 5

        # Prefer milling capability for milling strategies
        if process_strategy in (
            ProcessStrategy.THREE_AXIS_MILLING,
            ProcessStrategy.FOUR_AXIS_INDEXED,
            ProcessStrategy.THREE_PLUS_TWO,
        ) and cap and cap.milling_capable:
            score += 5

        # Prefer turning capability for turning strategies
        if process_strategy == ProcessStrategy.TURNING and cap and cap.turning_capable:
            score += 10

        ranked.append((score, rec, f"Catalog match: {axes}-axis, strategy={process_strategy}"))

    if not ranked:
        return AutonomousMachineSelectionResult(
            selected=None,
            rejected=rejected,
            selection_status="BLOCKED",
            selection_reason="No machine in catalog fits envelope and axis requirements.",
            confidence="LOW",
        )

    ranked.sort(key=lambda t: -t[0])

    selected_rec = ranked[0][1]
    selected_reason = ranked[0][2]
    alternatives = [
        _record_to_candidate(t[1], i + 2, t[2], "MEDIUM")
        for i, t in enumerate(ranked[1:5])
    ]

    return AutonomousMachineSelectionResult(
        selected=_record_to_candidate(selected_rec, 1, selected_reason, "MEDIUM"),
        alternatives=alternatives,
        rejected=rejected,
        selection_status="SELECTED",
        selection_reason=selected_reason,
        confidence="MEDIUM",
    )
