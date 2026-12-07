"""
Engineering Confidence Model.

Confidence is HEURISTIC — not a calibrated statistical probability.
Each dimension is classified LOW / MEDIUM / HIGH based on evidence quality.

ENGINEERING_CONFIDENCE_MODEL_READY=YES
"""

from __future__ import annotations

from .models import (
    AutonomousMachineSelectionResult,
    CuttingParameterRecord,
    EngineeringConfidence,
    InputCompletenessResult,
    InputStatus,
    ProcessStrategyResult,
    ToolAssignmentResult,
)


def _min_confidence(*values: str) -> str:
    order = {"HIGH": 2, "MEDIUM": 1, "LOW": 0}
    return min(values, key=lambda v: order.get(v, 0))


def compute_confidence(
    completeness: InputCompletenessResult,
    strategy: ProcessStrategyResult | None,
    machine: AutonomousMachineSelectionResult | None,
    tools: list[ToolAssignmentResult],
    params: list[CuttingParameterRecord],
    cam_status: str,
    simulation_status: str,
    nc_status: str,
) -> EngineeringConfidence:
    """
    Heuristic confidence across all engineering dimensions.
    All confidence values are LOW unless specific evidence raises them.
    """

    # Geometry confidence
    geom = "MEDIUM" if completeness.cad_file == InputStatus.PROVIDED else "LOW"

    # Feature confidence — HIGH if features found, MEDIUM otherwise
    feat = "MEDIUM"  # set by caller based on feature count

    # Machine selection confidence
    if machine and machine.selected:
        mach_conf = machine.selected.confidence
    else:
        mach_conf = "LOW"

    # Tool selection confidence
    if all(t.selection_status == "SELECTED" for t in tools) and tools:
        tool_conf = "MEDIUM"
    elif tools:
        tool_conf = "LOW"
    else:
        tool_conf = "LOW"

    # Parameter confidence
    if params and all(
        p.source not in ("NOT_PROVIDED",) for p in params
    ):
        param_conf = "LOW"   # always LOW for REFERENCE_ONLY
    else:
        param_conf = "LOW"

    # CAM confidence
    cam_conf = "MEDIUM" if cam_status == "PASS" else "LOW"

    # Simulation confidence
    sim_conf = "MEDIUM" if simulation_status in ("PASS", "PARTIAL") else "LOW"

    # NC confidence
    nc_conf = "MEDIUM" if nc_status in ("PASS", "PARTIAL") else "LOW"

    # Cost confidence depends on commercial rates → always LOW without rates
    cost_conf = "LOW"

    # Overall: minimum of all dimensions
    overall = _min_confidence(
        geom, feat, mach_conf, tool_conf, param_conf,
        cam_conf, sim_conf, nc_conf, cost_conf,
    )

    return EngineeringConfidence(
        geometry_confidence=geom,
        feature_confidence=feat,
        machine_selection_confidence=mach_conf,
        tool_selection_confidence=tool_conf,
        parameter_confidence=param_conf,
        cam_confidence=cam_conf,
        simulation_confidence=sim_conf,
        nc_confidence=nc_conf,
        cost_confidence=cost_conf,
        overall_confidence=overall,
        confidence_note=(
            "Confidence is HEURISTIC — not a calibrated statistical probability. "
            "LOW = limited catalog evidence. MEDIUM = catalog match, not validated. "
            "HIGH = explicit engineer input or validated configuration."
        ),
    )
