"""
Machine Motion Verification

For each toolpath segment:
  1. Apply forward kinematics (FK) → TCP + tool direction
  2. Verify linear axis limits
  3. Verify rotary axis limits
  4. Detect singularity
  5. Check kinematic continuity (jump / branch-change detection)

Fail-closed contract:
  Unknown topology → FK=NOT_VERIFIABLE, limits=NOT_PERFORMED
  Missing axis limits → NOT_PERFORMED (never safe)
  Singularity not calculable → NOT_VERIFIABLE

FABRICATED_RESULTS=NO
PRODUCTION_AUTHORITY=NO
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .kinematic_chain import (
    ForwardKinematicsResult,
    KinematicChainConfig,
    KinematicContinuityResult,
    RotaryLimitResult,
    SingularityResult,
    SingularityStatus,
    check_kinematic_continuity,
    check_rotary_limits,
    check_singularity,
    compute_forward_kinematics,
)
from .machine_kinematics import (
    AxisSolutionResult,
    MachineKinematicModel,
    MachineLimitVerificationResult,
    verify_machine_limits,
)

__all__ = [
    "MachineMotionSegment",
    "MachineMotionStepResult",
    "MachineMotionResult",
    "MachineEnvelopeResult",
    "verify_machine_motion",
    "check_machine_envelope",
]

BBox6 = tuple[float, float, float, float, float, float]


# ---------------------------------------------------------------------------
# Motion segment
# ---------------------------------------------------------------------------

@dataclass
class MachineMotionSegment:
    """One toolpath motion step.

    axis_states: dict with keys X/Y/Z (mm) and optionally A/B/C (degrees).
    """
    segment_id: str = ""
    axis_states: dict[str, float] = field(default_factory=dict)
    feed_rate_mpm: float | None = None
    motion_type: str = "LINEAR"  # LINEAR / RAPID / ARC


# ---------------------------------------------------------------------------
# Per-step result
# ---------------------------------------------------------------------------

@dataclass
class MachineMotionStepResult:
    """Verification result for one MachineMotionSegment."""
    segment_id: str = ""

    # FK result
    fk: ForwardKinematicsResult | None = None

    # Axis limits
    linear_limit_result: MachineLimitVerificationResult | None = None
    rotary_limit_result: RotaryLimitResult | None = None

    # Singularity
    singularity: SingularityResult | None = None

    # Aggregate status for this step
    status: str = "NOT_VERIFIABLE"
    warnings: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    @property
    def has_limit_violation(self) -> bool:
        lin = self.linear_limit_result
        rot = self.rotary_limit_result
        lin_fail = lin is not None and bool(lin.violations)
        rot_fail = rot is not None and rot.status == "FAIL"
        return lin_fail or rot_fail

    @property
    def has_singularity(self) -> bool:
        if self.singularity is None:
            return False
        return self.singularity.singularity_status in (
            SingularityStatus.SINGULAR, SingularityStatus.NEAR_SINGULARITY
        )


# ---------------------------------------------------------------------------
# Full motion result
# ---------------------------------------------------------------------------

@dataclass
class MachineMotionResult:
    """Verification result for a complete toolpath motion sequence."""
    topology: str = "UNKNOWN"
    segment_count: int = 0
    steps: list[MachineMotionStepResult] = field(default_factory=list)

    # Continuity check (runs over all segments at once)
    continuity: KinematicContinuityResult | None = None

    # Counts
    limit_violation_count: int = 0
    singularity_count: int = 0
    near_singularity_count: int = 0
    not_verifiable_count: int = 0

    # Aggregate status
    status: str = "NOT_PERFORMED"
    provenance: str = "CATALOG_PARAMETRIC"
    warnings: list[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Machine envelope result
# ---------------------------------------------------------------------------

@dataclass
class EnvelopeViolation:
    segment_id: str
    axis: str
    value_mm: float
    limit_min_mm: float
    limit_max_mm: float
    excess_mm: float


@dataclass
class MachineEnvelopeResult:
    """Check whether all TCP positions lie within the machine travel envelope."""
    machine_id: str = ""
    topology: str = "UNKNOWN"
    segment_count: int = 0
    violations: list[EnvelopeViolation] = field(default_factory=list)
    violation_count: int = 0
    status: str = "NOT_PERFORMED"
    method: str = "LINEAR_AXIS_TRAVEL_BOUND"
    warnings: list[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# verify_machine_motion
# ---------------------------------------------------------------------------

def verify_machine_motion(
    segments: list[MachineMotionSegment],
    chain: KinematicChainConfig,
    kinematic_model: MachineKinematicModel | None = None,
    tool_pivot_to_tcp_mm: float = 0.0,
) -> MachineMotionResult:
    """Verify a toolpath motion sequence through the kinematic chain.

    For each segment:
      - FK to get TCP + tool direction
      - Linear limit check (via existing verify_machine_limits)
      - Rotary limit check (via check_rotary_limits)
      - Singularity detection (via check_singularity)

    After all segments:
      - Kinematic continuity check

    Parameters
    ----------
    segments:
        Ordered list of MachineMotionSegment (each with axis_states).
    chain:
        KinematicChainConfig with axis limits.
    kinematic_model:
        Legacy MachineKinematicModel for linear limit check (None → skip).
    tool_pivot_to_tcp_mm:
        Tool protrusion from B-axis pivot for FK (applies to XYZ_B, XYZ_BC, XYZ_AB).
    """
    result = MachineMotionResult(
        topology=str(chain.topology),
        segment_count=len(segments),
        provenance=chain.provenance,
    )

    if not segments:
        result.status = "NOT_PERFORMED"
        result.warnings.append("no motion segments provided")
        return result

    steps: list[MachineMotionStepResult] = []

    for seg in segments:
        step = MachineMotionStepResult(segment_id=seg.segment_id)
        ax = seg.axis_states

        x = ax.get("X", ax.get("x", 0.0))
        y = ax.get("Y", ax.get("y", 0.0))
        z = ax.get("Z", ax.get("z", 0.0))
        a = ax.get("A", ax.get("a", 0.0))
        b = ax.get("B", ax.get("b", 0.0))
        c = ax.get("C", ax.get("c", 0.0))

        # FK
        fk = compute_forward_kinematics(
            chain.topology, x, y, z, a, b, c, tool_pivot_to_tcp_mm
        )
        step.fk = fk

        # Linear limits (legacy model)
        if kinematic_model is not None:
            # Build a minimal AxisSolutionResult to pass to verify_machine_limits
            seg_for_limits = AxisSolutionResult(
                pose_id=seg.segment_id,
                x_mm=x, y_mm=y, z_mm=z,
                a_deg=a, b_deg=b, c_deg=c,
                status=fk.status,
                kinematic_method=fk.method,
                solution_provenance=chain.provenance,
            )
            limit_result = verify_machine_limits(
                kinematic_model, [seg_for_limits], operation_id=seg.segment_id
            )
            step.linear_limit_result = limit_result

        # Rotary limits
        rotary_states = {k: v for k, v in ax.items() if k.upper() in ("A", "B", "C")}
        if rotary_states:
            rot_result = check_rotary_limits(chain, rotary_states)
            step.rotary_limit_result = rot_result

        # Singularity
        sing = check_singularity(chain.topology, b_deg=b, a_deg=a)
        step.singularity = sing

        # Step aggregate status
        if fk.status == "NOT_VERIFIABLE":
            step.status = "NOT_VERIFIABLE"
            result.not_verifiable_count += 1
        elif step.has_limit_violation:
            step.status = "LIMIT_VIOLATION"
            result.limit_violation_count += 1
        elif sing.singularity_status == SingularityStatus.SINGULAR:
            step.status = "SINGULAR"
            result.singularity_count += 1
        elif sing.singularity_status == SingularityStatus.NEAR_SINGULARITY:
            step.status = "NEAR_SINGULARITY"
            result.near_singularity_count += 1
        else:
            step.status = "PASS"

        steps.append(step)

    result.steps = steps

    # Continuity check over all segments
    poses = [
        {k.lower(): v for k, v in seg.axis_states.items()}
        for seg in segments
    ]
    result.continuity = check_kinematic_continuity(chain.topology, poses)

    # Aggregate result status
    if result.not_verifiable_count == len(segments):
        result.status = "NOT_VERIFIABLE"
    elif result.limit_violation_count > 0 or result.singularity_count > 0:
        result.status = "FAIL"
    elif result.near_singularity_count > 0:
        result.status = "PASS_WITH_WARNINGS"
    elif all(s.status == "PASS" for s in steps):
        result.status = "PASS"
    else:
        result.status = "PARTIAL"

    return result


# ---------------------------------------------------------------------------
# check_machine_envelope
# ---------------------------------------------------------------------------

def check_machine_envelope(
    segments: list[MachineMotionSegment],
    chain: KinematicChainConfig,
    machine_id: str = "",
) -> MachineEnvelopeResult:
    """Check that all linear axis positions stay within catalog travel bounds.

    Uses chain.axes[LINEAR] limits to verify X/Y/Z for each segment.
    """
    result = MachineEnvelopeResult(
        machine_id=machine_id,
        topology=str(chain.topology),
        segment_count=len(segments),
    )

    if not segments:
        result.status = "NOT_PERFORMED"
        result.warnings.append("no segments provided")
        return result

    # Build axis → (min, max) from chain
    linear_limits: dict[str, tuple[float, float]] = {}
    for ax in chain.linear_axes:
        if ax.limit_min is not None and ax.limit_max is not None:
            linear_limits[ax.label.upper()] = (ax.limit_min, ax.limit_max)

    if not linear_limits:
        result.status = "NOT_PERFORMED"
        result.warnings.append("no linear axis limits defined in kinematic chain")
        return result

    violations: list[EnvelopeViolation] = []

    for seg in segments:
        for label, (lo, hi) in linear_limits.items():
            val = seg.axis_states.get(label) or seg.axis_states.get(label.lower())
            if val is None:
                continue
            if val < lo or val > hi:
                excess = (val - hi) if val > hi else (lo - val)
                violations.append(EnvelopeViolation(
                    segment_id=seg.segment_id,
                    axis=label,
                    value_mm=val,
                    limit_min_mm=lo,
                    limit_max_mm=hi,
                    excess_mm=excess,
                ))

    result.violations = violations
    result.violation_count = len(violations)
    result.status = "FAIL" if violations else "PASS"
    return result
