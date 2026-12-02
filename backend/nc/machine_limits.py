"""
NC Path Machine Limit Verification — Phase L of beta.8 Part 3.

Checks each reconstructed NC segment's start/end coordinates against
the machine kinematic model's axis limits.

Fail-closed contract:
  Missing axis limits → NOT_PERFORMED (never safe)
  Axis violation → violating segment recorded, status=FAIL
  No violations → PASS
  No segments → NOT_PERFORMED

Safety:
    IS_DISPATCHABLE=ALWAYS_FALSE
    NC_FILE_EXECUTED=NO
    NC_MACHINE_LIMIT_VERIFICATION_CAN_APPROVE_PRODUCTION=NO
    FABRICATED_LIMIT_DATA=NO
"""

from __future__ import annotations

from dataclasses import dataclass
from dataclasses import field as dc_field

from .reconstruct import ReconstructedNCSegment

__all__ = [
    "NcAxisViolation",
    "NcMachineLimitResult",
    "check_nc_machine_limits",
]

POSITION_TOLERANCE_MM: float = 0.001


@dataclass
class NcAxisViolation:
    """One axis limit violation in the NC reconstructed path."""
    axis: str
    command_value: float
    limit_min: float
    limit_max: float
    excess: float                   # positive = amount over limit
    nc_line: int
    sequence: int
    source_text: str = ""


@dataclass
class NcMachineLimitResult:
    """Result of NC path machine limit verification.

    Safety:
        IS_DISPATCHABLE=ALWAYS_FALSE
        NC_FILE_EXECUTED=NO
        NC_MACHINE_LIMIT_VERIFICATION_CAN_APPROVE_PRODUCTION=NO
    """
    machine_id: str = ""
    status: str = "NOT_PERFORMED"       # PASS | FAIL | NOT_PERFORMED | NOT_VERIFIABLE
    segments_checked: int = 0
    axes_checked: list[str] = dc_field(default_factory=list)
    violations: list[NcAxisViolation] = dc_field(default_factory=list)
    warnings: list[str] = dc_field(default_factory=list)
    limitations: list[str] = dc_field(default_factory=list)
    # Immutable safety flags
    is_dispatchable: bool = False
    nc_file_executed: bool = False
    nc_machine_limit_verification_can_approve_production: bool = False


def check_nc_machine_limits(
    segments: list[ReconstructedNCSegment],
    axis_limits: list,          # list[AxisLimit] from machine_kinematics
    machine_id: str = "",
) -> NcMachineLimitResult:
    """Check NC reconstructed path against machine axis limits.

    Checks each segment's start and end (X, Y, Z) coordinates.
    Rotary axes (A/B/C) are not checked — NC text has no rotary commands.

    Fail-closed:
      No axis_limits → NOT_PERFORMED
      No segments → NOT_PERFORMED
      Any violation → status=FAIL (not clamped)

    Safety:
        FABRICATED_LIMIT_DATA=NO — axis_limits must come from catalog/model
        IS_DISPATCHABLE=ALWAYS_FALSE
    """
    result = NcMachineLimitResult(machine_id=machine_id)
    result.is_dispatchable = False
    result.nc_file_executed = False
    result.nc_machine_limit_verification_can_approve_production = False

    if not axis_limits:
        result.status = "NOT_PERFORMED"
        result.limitations.append(
            "NO_AXIS_LIMITS_PROVIDED — machine limits cannot be verified"
        )
        return result

    if not segments:
        result.status = "NOT_PERFORMED"
        result.limitations.append("NO_NC_SEGMENTS — nothing to verify")
        return result

    # Build axis limit map {axis: (min, max)} for X, Y, Z only
    limit_map: dict[str, tuple[float, float]] = {}
    for al in axis_limits:
        if al.axis in ("X", "Y", "Z"):
            limit_map[al.axis] = (al.min_mm_or_deg, al.max_mm_or_deg)

    if not limit_map:
        result.status = "NOT_PERFORMED"
        result.limitations.append(
            "NO_XYZ_AXIS_LIMITS — rotary/spindle limits present but no X/Y/Z limits"
        )
        return result

    result.axes_checked = sorted(limit_map)
    checked = 0
    violations: list[NcAxisViolation] = []

    for seg in segments:
        for label, point in (("start", seg.start), ("end", seg.end)):
            x, y, z = point
            coords = {"X": x, "Y": y, "Z": z}
            for axis, val in coords.items():
                if axis not in limit_map:
                    continue
                lmin, lmax = limit_map[axis]
                if val < lmin - POSITION_TOLERANCE_MM:
                    excess = lmin - val
                    violations.append(NcAxisViolation(
                        axis=axis,
                        command_value=val,
                        limit_min=lmin,
                        limit_max=lmax,
                        excess=excess,
                        nc_line=seg.nc_line,
                        sequence=seg.sequence,
                        source_text=seg.source_text,
                    ))
                elif val > lmax + POSITION_TOLERANCE_MM:
                    excess = val - lmax
                    violations.append(NcAxisViolation(
                        axis=axis,
                        command_value=val,
                        limit_min=lmin,
                        limit_max=lmax,
                        excess=excess,
                        nc_line=seg.nc_line,
                        sequence=seg.sequence,
                        source_text=seg.source_text,
                    ))
        checked += 1

    result.segments_checked = checked
    result.violations = violations
    result.is_dispatchable = False

    if violations:
        result.status = "FAIL"
    else:
        result.status = "PASS"

    return result
