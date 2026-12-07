"""
Multi-Axis Machining Verification Orchestrator

Full workflow:
  PART + STOCK + FIXTURE + TOOL + HOLDER + MACHINE
  → KINEMATICS
  → MACHINE MOTION
  → COMPONENT COLLISION
  → AXIS LIMITS
  → SINGULARITY
  → CONTINUITY
  → MACHINE ENVELOPE
  → ENGINEERING REPORT SUMMARY

Safety constants:
  PRODUCTION_READY=NO
  MACHINE_DIGITAL_TWIN_CAN_APPROVE_PRODUCTION=NO
  FULL_AUTO_ANALYSIS_CAN_APPROVE_PRODUCTION=NO
  NC_PROGRAM_CAN_DISPATCH_CNC=NO
  REAL_MACHINE_WRITE_FOUND=NO
  FULL_5AXIS_PRODUCTION_VERIFICATION=NO

FABRICATED_RESULTS=NO
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .machine_digital_twin import MachineDigitalTwin
from .machine_motion import (
    MachineEnvelopeResult,
    MachineMotionResult,
    MachineMotionSegment,
    check_machine_envelope,
    verify_machine_motion,
)
from .multi_axis_collision import (
    CollisionPairMatrix,
    MultiAxisCollisionInput,
    build_collision_pair_matrix,
)
from .stock import FixtureGeometry, StockModel
from .tool_assembly import ToolAssemblyGeometry

__all__ = [
    "MultiAxisVerificationInput",
    "MultiAxisVerificationResult",
    "MultiAxisVerificationSummary",
    "run_multi_axis_verification",
    "MULTI_AXIS_CAN_APPROVE_PRODUCTION",
    "FULL_5AXIS_PRODUCTION_VERIFICATION",
]

# ---------------------------------------------------------------------------
# Safety constants
# ---------------------------------------------------------------------------
MULTI_AXIS_CAN_APPROVE_PRODUCTION: bool = False
FULL_5AXIS_PRODUCTION_VERIFICATION: bool = False
REAL_MACHINE_WRITE_ENABLED: bool = False
NC_PROGRAM_CAN_DISPATCH_CNC: bool = False


# ---------------------------------------------------------------------------
# Input
# ---------------------------------------------------------------------------

@dataclass
class MultiAxisVerificationInput:
    """Unified input for the full multi-axis verification workflow.

    All fields are optional — missing geometry yields NOT_PERFORMED /
    NOT_VERIFIABLE per hard rules.
    """
    # Machine
    machine_twin: MachineDigitalTwin | None = None

    # Tool assembly (from tool_assembly.py)
    tool_assembly: ToolAssemblyGeometry | None = None

    # Workholding
    stock: StockModel | None = None
    fixtures: list[FixtureGeometry] = field(default_factory=list)
    part_bbox_mm: tuple[float, float, float, float, float, float] | None = None

    # Motion sequence
    motion_segments: list[MachineMotionSegment] = field(default_factory=list)

    # Toolpath AABB (for collision pair matrix)
    toolpath_bbox_mm: tuple[float, float, float, float, float, float] | None = None

    # Optional legacy kinematic model for linear limit check
    kinematic_model: object | None = None  # MachineKinematicModel

    provenance: str = "CATALOG_PARAMETRIC"


# ---------------------------------------------------------------------------
# Engineering report summary
# ---------------------------------------------------------------------------

@dataclass
class MultiAxisVerificationSummary:
    """Human-readable engineering report summary."""

    machine_id: str = ""
    topology: str = "UNKNOWN"
    machine_geometry_fidelity: str = "NOT_AVAILABLE"
    tool_geometry_fidelity: str = "NOT_AVAILABLE"
    holder_geometry_fidelity: str = "NOT_AVAILABLE"
    assembly_fidelity: str = "NOT_AVAILABLE"

    # Motion
    segments_checked: int = 0
    limit_violations: int = 0
    singularity_events: int = 0
    near_singularity_events: int = 0
    kinematic_continuity_status: str = "NOT_PERFORMED"
    rotary_jump_count: int = 0
    max_rotary_jump_deg: float = 0.0
    ik_branch_change_count: int = 0

    # Envelope
    envelope_status: str = "NOT_PERFORMED"
    envelope_violation_count: int = 0

    # Collision
    collision_pair_count: int = 0
    collision_detected_count: int = 0
    not_performed_count: int = 0
    not_verifiable_count: int = 0
    fixture_collision_status: str = "NOT_PERFORMED"
    machine_component_collision_status: str = "NOT_VERIFIABLE"

    # Overall
    overall_status: str = "NOT_VERIFIABLE"
    production_authority: str = "NONE"
    warnings: list[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Full result
# ---------------------------------------------------------------------------

@dataclass
class MultiAxisVerificationResult:
    """Full result of multi-axis verification workflow."""

    # Component results
    motion_result: MachineMotionResult | None = None
    envelope_result: MachineEnvelopeResult | None = None
    collision_matrix: CollisionPairMatrix | None = None

    # Safety constants (always False — never override)
    multi_axis_can_approve_production: bool = False
    full_5axis_production_verification: bool = False
    real_machine_write_enabled: bool = False
    nc_program_can_dispatch_cnc: bool = False

    # Engineering summary
    summary: MultiAxisVerificationSummary | None = None

    provenance: str = "CATALOG_PARAMETRIC"
    warnings: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        if any([
            self.multi_axis_can_approve_production,
            self.full_5axis_production_verification,
            self.real_machine_write_enabled,
            self.nc_program_can_dispatch_cnc,
        ]):
            raise ValueError(
                "MultiAxisVerificationResult: all production flags must be False"
            )


# ---------------------------------------------------------------------------
# Orchestrator
# ---------------------------------------------------------------------------

def run_multi_axis_verification(inp: MultiAxisVerificationInput) -> MultiAxisVerificationResult:
    """Run the full multi-axis machining verification workflow.

    Steps:
      1. Machine motion (FK + limits + singularity + continuity)
      2. Machine envelope (linear travel bounds)
      3. Collision pair matrix (all 15+ pairs)
      4. Engineering report summary

    Parameters
    ----------
    inp:
        MultiAxisVerificationInput with optional fields.
        Missing geometry fields yield NOT_PERFORMED / NOT_VERIFIABLE.
    """
    warnings: list[str] = []
    twin = inp.machine_twin

    # -----------------------------------------------------------------------
    # Step 1 — Machine motion verification
    # -----------------------------------------------------------------------
    motion_result: MachineMotionResult | None = None
    if twin and twin.kinematic_chain and inp.motion_segments:
        motion_result = verify_machine_motion(
            segments=inp.motion_segments,
            chain=twin.kinematic_chain,
            kinematic_model=inp.kinematic_model,
            tool_pivot_to_tcp_mm=(
                twin.kinematic_chain.tool_pivot_to_tcp_mm
                if twin.kinematic_chain else 0.0
            ),
        )
    else:
        if not inp.motion_segments:
            warnings.append("no motion segments provided; motion verification skipped")
        if not twin or not twin.kinematic_chain:
            warnings.append(
                "machine twin or kinematic chain not provided; motion verification skipped"
            )
        motion_result = MachineMotionResult(
            topology=str(twin.kinematic_topology) if twin else "UNKNOWN",
            status="NOT_PERFORMED",
        )
        motion_result.warnings.append("motion verification not performed")

    # -----------------------------------------------------------------------
    # Step 2 — Machine envelope
    # -----------------------------------------------------------------------
    envelope_result: MachineEnvelopeResult | None = None
    if twin and twin.kinematic_chain and inp.motion_segments:
        envelope_result = check_machine_envelope(
            segments=inp.motion_segments,
            chain=twin.kinematic_chain,
            machine_id=twin.machine_id,
        )
    else:
        envelope_result = MachineEnvelopeResult(
            machine_id=twin.machine_id if twin else "",
            topology=str(twin.kinematic_topology) if twin else "UNKNOWN",
            status="NOT_PERFORMED",
        )
        envelope_result.warnings.append("envelope check not performed")

    # -----------------------------------------------------------------------
    # Step 3 — Collision pair matrix
    # -----------------------------------------------------------------------
    # Build tool/holder geometry inputs from tool assembly
    ta = inp.tool_assembly
    cutter_radius: float | None = None
    cutter_length: float | None = None
    cutter_fidelity = "NOT_AVAILABLE"
    holder_gauge: float | None = None
    holder_max_diam: float | None = None
    holder_fidelity = "NOT_AVAILABLE"
    tool_stickout: float | None = None

    if ta:
        if ta.cutter:
            cutter_radius = (
                (ta.cutter.cutting_diameter_mm / 2.0)
                if ta.cutter.cutting_diameter_mm is not None else None
            )
            cutter_length = ta.cutter.overall_length_mm
            cutter_fidelity = ta.cutter.geometry_fidelity.value
        if ta.holder:
            holder_gauge = ta.holder.gauge_length_mm
            holder_max_diam = ta.holder.body_diameter_mm
            holder_fidelity = ta.holder.geometry_fidelity.value
        tool_stickout = ta.gauge_length_mm  # from assembly

    # Machine component geometry
    spindle_geom = None
    table_geom = None
    extra_mc = []
    if twin and twin.kinematic_chain:
        pass  # Machine component geometry comes from MachineComponentGeometry models
        # (not yet stored in MachineDigitalTwin; callers pass them separately via
        # extra_machine_components if needed)

    coll_inp = MultiAxisCollisionInput(
        cutter_radius_mm=cutter_radius,
        cutter_length_mm=cutter_length,
        cutter_geometry_fidelity=cutter_fidelity,
        holder_gauge_length_mm=holder_gauge,
        holder_max_diameter_mm=holder_max_diam,
        holder_geometry_fidelity=holder_fidelity,
        tool_stickout_mm=tool_stickout,
        stock=inp.stock,
        fixtures=inp.fixtures,
        part_bbox_mm=inp.part_bbox_mm,
        toolpath_bbox_mm=inp.toolpath_bbox_mm,
        spindle_head_geom=spindle_geom,
        table_geom=table_geom,
        extra_machine_components=extra_mc,
        provenance=inp.provenance,
    )
    collision_matrix = build_collision_pair_matrix(coll_inp)

    # -----------------------------------------------------------------------
    # Step 4 — Engineering report summary
    # -----------------------------------------------------------------------
    summary = _build_summary(inp, twin, motion_result, envelope_result, collision_matrix)

    return MultiAxisVerificationResult(
        motion_result=motion_result,
        envelope_result=envelope_result,
        collision_matrix=collision_matrix,
        summary=summary,
        provenance=inp.provenance,
        warnings=warnings,
    )


def _build_summary(
    inp: MultiAxisVerificationInput,
    twin: MachineDigitalTwin | None,
    motion: MachineMotionResult,
    envelope: MachineEnvelopeResult,
    matrix: CollisionPairMatrix,
) -> MultiAxisVerificationSummary:
    ta = inp.tool_assembly
    s = MultiAxisVerificationSummary(
        machine_id=twin.machine_id if twin else "",
        topology=str(twin.kinematic_topology) if twin else "UNKNOWN",
        machine_geometry_fidelity=(
            twin.machine_geometry_fidelity.value if twin else "NOT_AVAILABLE"
        ),
        tool_geometry_fidelity=(
            ta.cutter.geometry_fidelity.value
            if ta and ta.cutter else "NOT_AVAILABLE"
        ),
        holder_geometry_fidelity=(
            ta.holder.geometry_fidelity.value
            if ta and ta.holder else "NOT_AVAILABLE"
        ),
        assembly_fidelity=(
            ta.assembly_fidelity.value if ta else "NOT_AVAILABLE"
        ),
    )

    # Motion
    s.segments_checked = motion.segment_count
    s.limit_violations = motion.limit_violation_count
    s.singularity_events = motion.singularity_count
    s.near_singularity_events = motion.near_singularity_count
    if motion.continuity:
        s.kinematic_continuity_status = motion.continuity.status
        s.rotary_jump_count = motion.continuity.rotary_jump_count
        s.max_rotary_jump_deg = motion.continuity.max_rotary_jump_deg
        s.ik_branch_change_count = motion.continuity.ik_branch_change_count

    # Envelope
    s.envelope_status = envelope.status
    s.envelope_violation_count = envelope.violation_count

    # Collision
    s.collision_pair_count = len(matrix.pairs)
    s.collision_detected_count = matrix.collision_count
    s.not_performed_count = matrix.not_performed_count
    s.not_verifiable_count = matrix.not_verifiable_count
    s.fixture_collision_status = matrix.fixture_collision_status
    s.machine_component_collision_status = matrix.machine_component_collision_status

    # Warnings
    s.warnings = list(inp.motion_segments and [] or ["no motion segments"])

    # Overall status (fail-closed)
    critical_fail = (
        motion.status in ("FAIL", "NOT_VERIFIABLE")
        or envelope.status == "FAIL"
        or matrix.has_collision
    )
    s.overall_status = "FAIL" if critical_fail else _aggregate_status(
        motion.status, envelope.status, matrix
    )

    # Safety authority — always NONE
    s.production_authority = "NONE"

    return s


def _aggregate_status(
    motion_status: str,
    envelope_status: str,
    matrix: CollisionPairMatrix,
) -> str:
    not_verifiable = (
        motion_status == "NOT_VERIFIABLE"
        or envelope_status == "NOT_VERIFIABLE"
        or matrix.not_verifiable_count > 0
    )
    not_performed = (
        motion_status == "NOT_PERFORMED"
        or envelope_status == "NOT_PERFORMED"
    )
    if motion_status == "PASS" and envelope_status == "PASS" and not matrix.has_collision:
        if not_verifiable:
            return "PASS_WITH_NOT_VERIFIABLE"
        if not_performed:
            return "PASS_WITH_NOT_PERFORMED"
        return "PASS"
    if not_verifiable:
        return "NOT_VERIFIABLE"
    if not_performed:
        return "NOT_PERFORMED"
    return "PARTIAL"
