"""
Phase D — Kinematic Chain Configuration
Phase E — Forward Kinematics
Phase F — Inverse Kinematics Foundation
Phase G — Multiple IK Solutions
Phase H — Rotary Axis Limit Verification
Phase J — Singularity Detection
Phase K — Kinematic Continuity

Supported topologies:
  XYZ            — 3-axis VMC/HMC (direct, no rotation)
  XYZ_A          — 4-axis, A table-tilt (rotation around X on part side)
  XYZ_B          — 4-axis, B head-swivel (rotation around Y on spindle side)
  XYZ_C          — 4-axis, C table-rotary (rotation around Z on part side)
  XYZ_AC         — 5-axis table-table (A tilt + C rotary, both on part)
  XYZ_BC         — 5-axis head-table (B swivel spindle + C rotary table)
  XYZ_AB         — 5-axis head-head (A+B on spindle)
  UNKNOWN        — fidelity NOT_VERIFIABLE

Fail-closed contract:
  Unknown topology → FK/IK status NOT_VERIFIABLE (never PASS)
  Missing axis limits → limit check NOT_PERFORMED (never safe)
  Singularity not calculable → SINGULARITY_STATUS NOT_VERIFIABLE

FULL_5AXIS_PRODUCTION_VERIFICATION=NO
FABRICATED_KINEMATICS=NO
AUTO_APPROVAL=NO
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from enum import StrEnum

__all__ = [
    "KinematicTopology",
    "KinematicChainConfig",
    "ForwardKinematicsResult",
    "IkSolution",
    "IkResult",
    "RotaryLimitResult",
    "SingularityResult",
    "KinematicContinuityResult",
    "compute_forward_kinematics",
    "solve_inverse_kinematics",
    "check_rotary_limits",
    "check_singularity",
    "check_kinematic_continuity",
    "FULL_5AXIS_PRODUCTION_VERIFICATION",
]

# ---------------------------------------------------------------------------
# Safety constant — never change to YES without full 5-axis validation
# ---------------------------------------------------------------------------
FULL_5AXIS_PRODUCTION_VERIFICATION: bool = False  # never True in this release


# ---------------------------------------------------------------------------
# Enumerations
# ---------------------------------------------------------------------------

class KinematicTopology(StrEnum):
    XYZ       = "XYZ"       # 3-axis
    XYZ_A     = "XYZ_A"     # 4-axis, A table-tilt
    XYZ_B     = "XYZ_B"     # 4-axis, B head-swivel
    XYZ_C     = "XYZ_C"     # 4-axis, C table-rotary
    XYZ_AC    = "XYZ_AC"    # 5-axis, A+C table-table
    XYZ_BC    = "XYZ_BC"    # 5-axis, B+C head-table
    XYZ_AB    = "XYZ_AB"    # 5-axis, A+B head-head
    UNKNOWN   = "UNKNOWN"


class SingularityStatus(StrEnum):
    CLEAR            = "CLEAR"
    NEAR_SINGULARITY = "NEAR_SINGULARITY"
    SINGULAR         = "SINGULAR"
    NOT_VERIFIABLE   = "NOT_VERIFIABLE"


class IkStatus(StrEnum):
    SOLVED           = "SOLVED"
    PARTIAL          = "PARTIAL"
    NO_SOLUTION      = "NO_SOLUTION"
    NOT_IMPLEMENTED  = "NOT_IMPLEMENTED"
    NOT_VERIFIABLE   = "NOT_VERIFIABLE"


# ---------------------------------------------------------------------------
# Kinematic chain configuration
# ---------------------------------------------------------------------------

@dataclass
class KinematicAxisEntry:
    """One axis in the kinematic chain."""
    label: str                # X / Y / Z / A / B / C
    axis_type: str            # LINEAR or ROTARY
    rotation_axis: str = ""   # for ROTARY: X, Y, or Z (rotation axis in machine frame)
    side: str = ""            # TOOL or PART (which side carries this axis)
    limit_min: float | None = None
    limit_max: float | None = None
    source: str = "CATALOG"
    test_only: bool = False


@dataclass
class KinematicChainConfig:
    """Full kinematic chain description for one machine."""
    machine_id: str
    topology: KinematicTopology = KinematicTopology.UNKNOWN
    axes: list[KinematicAxisEntry] = field(default_factory=list)
    tool_pivot_to_tcp_mm: float = 0.0  # tool protrusion from B-axis pivot (head machines)
    provenance: str = "CATALOG_PARAMETRIC"
    test_only: bool = False

    @property
    def has_rotary_axes(self) -> bool:
        return any(a.axis_type == "ROTARY" for a in self.axes)

    @property
    def rotary_axes(self) -> list[KinematicAxisEntry]:
        return [a for a in self.axes if a.axis_type == "ROTARY"]

    @property
    def linear_axes(self) -> list[KinematicAxisEntry]:
        return [a for a in self.axes if a.axis_type == "LINEAR"]


# ---------------------------------------------------------------------------
# Forward kinematics result
# ---------------------------------------------------------------------------

@dataclass
class ForwardKinematicsResult:
    """Output of forward kinematics evaluation.

    tcp_xyz: tool center point in machine coordinates (mm)
    tool_direction: unit vector pointing from spindle toward workpiece (machine coords)
    part_orientation_matrix: 3×3 rotation of part frame in machine frame (None for 3-axis)
    status: PASS / NOT_VERIFIABLE
    """
    topology: str = "UNKNOWN"
    tcp_x_mm: float | None = None
    tcp_y_mm: float | None = None
    tcp_z_mm: float | None = None
    tool_dir_i: float = 0.0
    tool_dir_j: float = 0.0
    tool_dir_k: float = -1.0   # default: pointing down in machine Z
    # 3×3 rotation matrix for part orientation (flattened row-major; None when not applicable)
    part_orientation_matrix: list[float] | None = None
    status: str = "NOT_VERIFIABLE"
    method: str = "NOT_PERFORMED"
    warnings: list[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# IK solution
# ---------------------------------------------------------------------------

@dataclass
class IkSolution:
    """One candidate inverse kinematics solution."""
    solution_index: int = 0
    x_mm: float | None = None
    y_mm: float | None = None
    z_mm: float | None = None
    a_deg: float | None = None
    b_deg: float | None = None
    c_deg: float | None = None
    limit_status: str = "NOT_CHECKED"   # PASS / FAIL / NOT_CHECKED
    singularity_proximity: float | None = None  # 0=singular, 1=well-conditioned
    travel_cost: float | None = None            # sum of |Δaxis| from home
    continuity_score: float | None = None       # 0=large jump, 1=smooth
    is_valid: bool = True


@dataclass
class IkResult:
    """Result of inverse kinematics for one target pose."""
    target_tcp: tuple[float, float, float] = (0.0, 0.0, 0.0)
    target_tool_dir: tuple[float, float, float] = (0.0, 0.0, -1.0)
    topology: str = "UNKNOWN"
    status: IkStatus = IkStatus.NOT_VERIFIABLE
    solutions: list[IkSolution] = field(default_factory=list)
    solution_count: int = 0
    method: str = "NOT_IMPLEMENTED"
    warnings: list[str] = field(default_factory=list)
    provenance: str = "CATALOG_PARAMETRIC"


# ---------------------------------------------------------------------------
# Rotary axis limit result
# ---------------------------------------------------------------------------

@dataclass
class RotaryLimitViolation:
    axis: str
    value_deg: float
    limit_min_deg: float
    limit_max_deg: float
    excess_deg: float
    source: str = "CATALOG"


@dataclass
class RotaryLimitResult:
    """Phase H — rotary axis limit verification result."""
    machine_id: str = ""
    topology: str = "UNKNOWN"
    axes_checked: list[str] = field(default_factory=list)
    violations: list[RotaryLimitViolation] = field(default_factory=list)
    status: str = "NOT_PERFORMED"
    method: str = "NOT_PERFORMED"
    wrap_around_applied: bool = False
    provenance: str = "CATALOG_PARAMETRIC"
    warnings: list[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Singularity result
# ---------------------------------------------------------------------------

@dataclass
class SingularityResult:
    """Phase J — singularity detection result."""
    topology: str = "UNKNOWN"
    singularity_status: SingularityStatus = SingularityStatus.NOT_VERIFIABLE
    singularity_metric: float | None = None     # 0 = singular, 1 = well-conditioned
    singularity_threshold_near: float = 0.1     # |sin(B)| < this → NEAR_SINGULARITY
    singularity_threshold_singular: float = 0.01  # |sin(B)| < this → SINGULAR
    singularity_provenance: str = "ANALYTIC_GEOMETRIC"
    affected_axes: list[str] = field(default_factory=list)
    description: str = ""
    warnings: list[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Kinematic continuity result
# ---------------------------------------------------------------------------

@dataclass
class RotaryJump:
    pose_index: int
    axis: str
    value_before_deg: float
    value_after_deg: float
    jump_deg: float


@dataclass
class BranchChange:
    pose_index: int
    description: str


@dataclass
class KinematicContinuityResult:
    """Phase K — kinematic continuity check."""
    topology: str = "UNKNOWN"
    pose_count: int = 0
    rotary_jumps: list[RotaryJump] = field(default_factory=list)
    rotary_jump_count: int = 0
    max_rotary_jump_deg: float = 0.0
    branch_changes: list[BranchChange] = field(default_factory=list)
    ik_branch_change_count: int = 0
    status: str = "NOT_PERFORMED"
    warnings: list[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Internal math utilities
# ---------------------------------------------------------------------------

def _rot_x(deg: float) -> list[list[float]]:
    """3×3 rotation matrix around X axis."""
    r = math.radians(deg)
    c, s = math.cos(r), math.sin(r)
    return [[1, 0, 0], [0, c, -s], [0, s, c]]


def _rot_y(deg: float) -> list[list[float]]:
    """3×3 rotation matrix around Y axis."""
    r = math.radians(deg)
    c, s = math.cos(r), math.sin(r)
    return [[c, 0, s], [0, 1, 0], [-s, 0, c]]


def _rot_z(deg: float) -> list[list[float]]:
    """3×3 rotation matrix around Z axis."""
    r = math.radians(deg)
    c, s = math.cos(r), math.sin(r)
    return [[c, -s, 0], [s, c, 0], [0, 0, 1]]


def _mat_vec(m: list[list[float]], v: tuple[float, float, float]) -> tuple[float, float, float]:
    """3×3 matrix times 3-vector."""
    return (
        m[0][0]*v[0] + m[0][1]*v[1] + m[0][2]*v[2],
        m[1][0]*v[0] + m[1][1]*v[1] + m[1][2]*v[2],
        m[2][0]*v[0] + m[2][1]*v[1] + m[2][2]*v[2],
    )


def _mat_mat(a: list[list[float]], b: list[list[float]]) -> list[list[float]]:
    """3×3 matrix multiplication."""
    return [
        [
            a[i][0]*b[0][j] + a[i][1]*b[1][j] + a[i][2]*b[2][j]
            for j in range(3)
        ]
        for i in range(3)
    ]


def _flatten(m: list[list[float]]) -> list[float]:
    return [m[i][j] for i in range(3) for j in range(3)]


_TOOL_DOWN: tuple[float, float, float] = (0.0, 0.0, -1.0)


# ---------------------------------------------------------------------------
# Phase E — Forward kinematics
# ---------------------------------------------------------------------------

def compute_forward_kinematics(
    topology: KinematicTopology | str,
    x_mm: float = 0.0,
    y_mm: float = 0.0,
    z_mm: float = 0.0,
    a_deg: float = 0.0,
    b_deg: float = 0.0,
    c_deg: float = 0.0,
    tool_pivot_to_tcp_mm: float = 0.0,
) -> ForwardKinematicsResult:
    """Phase E — Deterministic forward kinematics for all supported topologies.

    Parameters
    ----------
    topology:
        Kinematic chain topology.
    x_mm, y_mm, z_mm:
        Linear axis positions in machine coordinates (mm).
    a_deg, b_deg, c_deg:
        Rotary axis positions (degrees). Unused axes are ignored.
    tool_pivot_to_tcp_mm:
        Distance from B-axis pivot to TCP (tool protrusion). Applies to
        XYZ_B and XYZ_BC topologies.

    Returns
    -------
    ForwardKinematicsResult
        tcp_xyz: tool center point in machine coordinates.
        tool_direction: unit vector from spindle nose toward workpiece.
        part_orientation_matrix: 3×3 rotation of part frame (None for 3-axis).
    """
    t = KinematicTopology(topology) if isinstance(topology, str) else topology

    if t == KinematicTopology.XYZ:
        return _fk_3axis(x_mm, y_mm, z_mm)

    if t == KinematicTopology.XYZ_A:
        return _fk_4axis_a(x_mm, y_mm, z_mm, a_deg)

    if t == KinematicTopology.XYZ_B:
        return _fk_4axis_b(x_mm, y_mm, z_mm, b_deg, tool_pivot_to_tcp_mm)

    if t == KinematicTopology.XYZ_C:
        return _fk_4axis_c(x_mm, y_mm, z_mm, c_deg)

    if t == KinematicTopology.XYZ_AC:
        return _fk_5axis_table_table(x_mm, y_mm, z_mm, a_deg, c_deg)

    if t == KinematicTopology.XYZ_BC:
        return _fk_5axis_head_table(x_mm, y_mm, z_mm, b_deg, c_deg, tool_pivot_to_tcp_mm)

    if t == KinematicTopology.XYZ_AB:
        return _fk_5axis_head_head(x_mm, y_mm, z_mm, a_deg, b_deg, tool_pivot_to_tcp_mm)

    # UNKNOWN topology
    r = ForwardKinematicsResult(topology=str(t))
    r.status = "NOT_VERIFIABLE"
    r.method = "NOT_VERIFIABLE"
    r.warnings.append(f"topology={t!r} not supported; FK not computable")
    return r


def _fk_3axis(x: float, y: float, z: float) -> ForwardKinematicsResult:
    """3-axis VMC/HMC: TCP = (x, y, z), tool always pointing down."""
    return ForwardKinematicsResult(
        topology="XYZ",
        tcp_x_mm=x,
        tcp_y_mm=y,
        tcp_z_mm=z,
        tool_dir_i=0.0, tool_dir_j=0.0, tool_dir_k=-1.0,
        part_orientation_matrix=None,
        status="PASS",
        method="DIRECT_XYZ",
    )


def _fk_4axis_a(x: float, y: float, z: float, a_deg: float) -> ForwardKinematicsResult:
    """4-axis XYZ+A: table tilt around X axis.

    TCP = (x, y, z) in machine coordinates (spindle still points straight down).
    Part orientation: R_x(A) applied to workpiece frame.
    """
    r = _rot_x(a_deg)
    return ForwardKinematicsResult(
        topology="XYZ_A",
        tcp_x_mm=x,
        tcp_y_mm=y,
        tcp_z_mm=z,
        tool_dir_i=0.0, tool_dir_j=0.0, tool_dir_k=-1.0,
        part_orientation_matrix=_flatten(r),
        status="PASS",
        method="TABLE_TILT_X",
    )


def _fk_4axis_b(x: float, y: float, z: float, b_deg: float, L: float) -> ForwardKinematicsResult:
    """4-axis XYZ+B: head swivel around Y axis.

    The B-axis swivels the spindle head. The linear axes position the
    B-axis pivot point. TCP = pivot + L * tool_direction.

    Tool direction in machine coords: R_y(B) * (0, 0, -1).
    """
    tool_dir = _mat_vec(_rot_y(b_deg), _TOOL_DOWN)
    tcp_x = x + L * tool_dir[0]
    tcp_y = y + L * tool_dir[1]
    tcp_z = z + L * tool_dir[2]
    return ForwardKinematicsResult(
        topology="XYZ_B",
        tcp_x_mm=tcp_x,
        tcp_y_mm=tcp_y,
        tcp_z_mm=tcp_z,
        tool_dir_i=tool_dir[0], tool_dir_j=tool_dir[1], tool_dir_k=tool_dir[2],
        part_orientation_matrix=None,
        status="PASS",
        method="HEAD_SWIVEL_Y",
    )


def _fk_4axis_c(x: float, y: float, z: float, c_deg: float) -> ForwardKinematicsResult:
    """4-axis XYZ+C: rotary table around Z axis.

    TCP = (x, y, z) in machine coordinates. Tool always pointing down.
    Part orientation: R_z(C) applied to workpiece frame.
    """
    r = _rot_z(c_deg)
    return ForwardKinematicsResult(
        topology="XYZ_C",
        tcp_x_mm=x,
        tcp_y_mm=y,
        tcp_z_mm=z,
        tool_dir_i=0.0, tool_dir_j=0.0, tool_dir_k=-1.0,
        part_orientation_matrix=_flatten(r),
        status="PASS",
        method="ROTARY_TABLE_Z",
    )


def _fk_5axis_table_table(
    x: float, y: float, z: float, a_deg: float, c_deg: float,
) -> ForwardKinematicsResult:
    """5-axis table-table (A+C): both rotary axes on the part side.

    A-axis tilts the table around X (applied first, inner).
    C-axis rotates the table around Z (applied second, outer).
    TCP = (x, y, z) in machine coordinates. Tool always pointing down.
    Part orientation: R_z(C) * R_x(A).
    """
    # Combined part rotation: first tilt by A, then rotate by C
    r_combined = _mat_mat(_rot_z(c_deg), _rot_x(a_deg))
    return ForwardKinematicsResult(
        topology="XYZ_AC",
        tcp_x_mm=x,
        tcp_y_mm=y,
        tcp_z_mm=z,
        tool_dir_i=0.0, tool_dir_j=0.0, tool_dir_k=-1.0,
        part_orientation_matrix=_flatten(r_combined),
        status="PASS",
        method="TABLE_TABLE_AC",
    )


def _fk_5axis_head_table(
    x: float, y: float, z: float, b_deg: float, c_deg: float, L: float,
) -> ForwardKinematicsResult:
    """5-axis head-table (B+C): B swivels spindle, C rotates table.

    The B-axis swivels the spindle head (tool-side).
    The C-axis rotates the table (part-side).
    Linear axes position the B-axis pivot in machine coordinates.
    TCP = pivot + L * tool_direction.
    Tool direction in machine coords: R_y(B) * (0, 0, -1).
    Part orientation: R_z(C).
    """
    tool_dir = _mat_vec(_rot_y(b_deg), _TOOL_DOWN)
    tcp_x = x + L * tool_dir[0]
    tcp_y = y + L * tool_dir[1]
    tcp_z = z + L * tool_dir[2]
    r_part = _rot_z(c_deg)
    return ForwardKinematicsResult(
        topology="XYZ_BC",
        tcp_x_mm=tcp_x,
        tcp_y_mm=tcp_y,
        tcp_z_mm=tcp_z,
        tool_dir_i=tool_dir[0], tool_dir_j=tool_dir[1], tool_dir_k=tool_dir[2],
        part_orientation_matrix=_flatten(r_part),
        status="PASS",
        method="HEAD_TABLE_BC",
    )


def _fk_5axis_head_head(
    x: float, y: float, z: float, a_deg: float, b_deg: float, L: float,
) -> ForwardKinematicsResult:
    """5-axis head-head (A+B): both rotary axes on the spindle side.

    A tilts the spindle around X, B swivels around Y.
    Combined tool direction: R_y(B) * R_x(A) * (0, 0, -1).
    Linear axes position the outer pivot in machine coordinates.
    TCP = pivot + L * tool_direction.
    """
    # Combined rotation: first A, then B
    r_combined = _mat_mat(_rot_y(b_deg), _rot_x(a_deg))
    tool_dir = _mat_vec(r_combined, _TOOL_DOWN)
    tcp_x = x + L * tool_dir[0]
    tcp_y = y + L * tool_dir[1]
    tcp_z = z + L * tool_dir[2]
    return ForwardKinematicsResult(
        topology="XYZ_AB",
        tcp_x_mm=tcp_x,
        tcp_y_mm=tcp_y,
        tcp_z_mm=tcp_z,
        tool_dir_i=tool_dir[0], tool_dir_j=tool_dir[1], tool_dir_k=tool_dir[2],
        part_orientation_matrix=None,
        status="PASS",
        method="HEAD_HEAD_AB",
    )


# ---------------------------------------------------------------------------
# Phase F/G — Inverse kinematics
# ---------------------------------------------------------------------------

def solve_inverse_kinematics(
    topology: KinematicTopology | str,
    target_tcp: tuple[float, float, float],
    target_tool_dir: tuple[float, float, float],
    tool_pivot_to_tcp_mm: float = 0.0,
    prefer_solution_index: int = 0,
) -> IkResult:
    """Phase F/G — Inverse kinematics with multi-solution support.

    Returns IkResult with status SOLVED / PARTIAL / NOT_IMPLEMENTED.

    For 3-axis: always SOLVED (trivial).
    For 4-axis A/C (table rotary): SOLVED (single analytic solution).
    For 4-axis B (head swivel): SOLVED (single analytic solution).
    For 5-axis: PARTIAL — foundation only; use FK for verification.

    Multiple solutions are exposed where they exist.
    """
    t = KinematicTopology(topology) if isinstance(topology, str) else topology

    if t == KinematicTopology.XYZ:
        return _ik_3axis(target_tcp, target_tool_dir)

    if t == KinematicTopology.XYZ_A:
        return _ik_4axis_a(target_tcp, target_tool_dir)

    if t == KinematicTopology.XYZ_B:
        return _ik_4axis_b(target_tcp, target_tool_dir, tool_pivot_to_tcp_mm)

    if t == KinematicTopology.XYZ_C:
        return _ik_4axis_c(target_tcp, target_tool_dir)

    if t in (KinematicTopology.XYZ_AC, KinematicTopology.XYZ_BC, KinematicTopology.XYZ_AB):
        return _ik_5axis_partial(t, target_tcp, target_tool_dir, tool_pivot_to_tcp_mm)

    return IkResult(
        target_tcp=target_tcp,
        target_tool_dir=target_tool_dir,
        topology=str(t),
        status=IkStatus.NOT_VERIFIABLE,
        method="NOT_VERIFIABLE",
        warnings=[f"topology={t!r} IK not supported"],
    )


def _ik_3axis(
    tcp: tuple[float, float, float],
    tool_dir: tuple[float, float, float],
) -> IkResult:
    """3-axis IK: direct mapping, single solution."""
    sol = IkSolution(
        solution_index=0,
        x_mm=tcp[0],
        y_mm=tcp[1],
        z_mm=tcp[2],
        limit_status="NOT_CHECKED",
        is_valid=True,
    )
    return IkResult(
        target_tcp=tcp,
        target_tool_dir=tool_dir,
        topology="XYZ",
        status=IkStatus.SOLVED,
        solutions=[sol],
        solution_count=1,
        method="DIRECT_XYZ",
    )


def _ik_4axis_a(
    tcp: tuple[float, float, float],
    tool_dir: tuple[float, float, float],
) -> IkResult:
    """4-axis XYZ+A IK: for table-tilt, TCP = (x,y,z) direct; A from part orientation."""
    # For table-tilt A: TCP is directly positioned by X,Y,Z
    # A cannot be recovered from TCP alone (it depends on workpiece orientation)
    # We return TCP-only solution; A must be provided by user/toolpath
    sol = IkSolution(
        solution_index=0,
        x_mm=tcp[0],
        y_mm=tcp[1],
        z_mm=tcp[2],
        limit_status="NOT_CHECKED",
        is_valid=True,
    )
    return IkResult(
        target_tcp=tcp,
        target_tool_dir=tool_dir,
        topology="XYZ_A",
        status=IkStatus.PARTIAL,
        solutions=[sol],
        solution_count=1,
        method="TABLE_TILT_X_PARTIAL",
        warnings=["A-axis angle not recoverable from TCP alone; must be provided by toolpath"],
    )


def _ik_4axis_b(
    tcp: tuple[float, float, float],
    tool_dir: tuple[float, float, float],
    L: float,
) -> IkResult:
    """4-axis XYZ+B IK: recover B from tool direction, then pivot position from TCP.

    tool_dir = R_y(B) * (0,0,-1) = (-sin B, 0, -cos B)
    B = atan2(-tool_dir[0], -tool_dir[2])
    pivot = tcp - L * tool_dir
    """
    ti, tj, tk = tool_dir
    # B from XZ components of tool direction
    b_rad = math.atan2(-ti, -tk)
    b_deg = math.degrees(b_rad)

    # Pivot point
    px = tcp[0] - L * ti
    py = tcp[1] - L * tj
    pz = tcp[2] - L * tk

    sol = IkSolution(
        solution_index=0,
        x_mm=px,
        y_mm=py,
        z_mm=pz,
        b_deg=b_deg,
        limit_status="NOT_CHECKED",
        is_valid=True,
    )
    return IkResult(
        target_tcp=tcp,
        target_tool_dir=tool_dir,
        topology="XYZ_B",
        status=IkStatus.SOLVED,
        solutions=[sol],
        solution_count=1,
        method="HEAD_SWIVEL_Y_ANALYTIC",
    )


def _ik_4axis_c(
    tcp: tuple[float, float, float],
    tool_dir: tuple[float, float, float],
) -> IkResult:
    """4-axis XYZ+C IK: for rotary table, TCP = (x,y,z) direct; C from part orientation."""
    sol = IkSolution(
        solution_index=0,
        x_mm=tcp[0],
        y_mm=tcp[1],
        z_mm=tcp[2],
        limit_status="NOT_CHECKED",
        is_valid=True,
    )
    return IkResult(
        target_tcp=tcp,
        target_tool_dir=tool_dir,
        topology="XYZ_C",
        status=IkStatus.PARTIAL,
        solutions=[sol],
        solution_count=1,
        method="ROTARY_TABLE_Z_PARTIAL",
        warnings=["C-axis angle not recoverable from TCP alone; must be provided by toolpath"],
    )


def _ik_5axis_partial(
    topology: KinematicTopology,
    tcp: tuple[float, float, float],
    tool_dir: tuple[float, float, float],
    L: float,
) -> IkResult:
    """5-axis IK foundation — PARTIAL.

    For XYZ_BC: B is recoverable from tool_dir, C is part-side (not from TCP).
    For XYZ_AC: both A and C are part-side.
    For XYZ_AB: B from tool_dir, A from tool_dir with branch ambiguity.

    Full 5-axis IK with multiple solution branches requires additional
    machine-specific configuration (elbow configuration, preferred angle).
    Returns PARTIAL with best available estimate.
    """
    solutions: list[IkSolution] = []
    warnings: list[str] = []
    method = "5AXIS_PARTIAL"

    if topology == KinematicTopology.XYZ_BC:
        # B recoverable from tool direction
        ti, tj, tk = tool_dir
        b_rad = math.atan2(-ti, -tk)
        b_deg = math.degrees(b_rad)
        px = tcp[0] - L * ti
        py = tcp[1] - L * tj
        pz = tcp[2] - L * tk
        solutions.append(IkSolution(
            solution_index=0,
            x_mm=px, y_mm=py, z_mm=pz,
            b_deg=b_deg,
            limit_status="NOT_CHECKED", is_valid=True,
        ))
        warnings.append(
            "C-axis (table rotation) not determined by IK alone; depends on workpiece setup"
        )
        method = "5AXIS_BC_B_ONLY"

    elif topology == KinematicTopology.XYZ_AC:
        # Both A and C are part-side; TCP is directly at (x,y,z)
        solutions.append(IkSolution(
            solution_index=0,
            x_mm=tcp[0], y_mm=tcp[1], z_mm=tcp[2],
            limit_status="NOT_CHECKED", is_valid=True,
        ))
        warnings.append(
            "A and C axes (table) not determined by IK alone; depends on workpiece setup"
        )
        method = "5AXIS_AC_PARTIAL"

    elif topology == KinematicTopology.XYZ_AB:
        # Combined AB tool direction: R_y(B)*R_x(A)*(0,0,-1)
        # Multiple solutions exist (A/B branch ambiguity)
        ti, tj, tk = tool_dir
        # Approximate: treat as B-only first
        b_rad = math.atan2(-ti, -tk)
        b_deg = math.degrees(b_rad)
        px = tcp[0] - L * ti
        py = tcp[1] - L * tj
        pz = tcp[2] - L * tk
        solutions.append(IkSolution(
            solution_index=0,
            x_mm=px, y_mm=py, z_mm=pz,
            b_deg=b_deg, a_deg=0.0,
            limit_status="NOT_CHECKED", is_valid=True,
        ))
        warnings.append(
            "AB head-head: A/B solution branch ambiguity; full multi-solution IK NOT_IMPLEMENTED"
        )
        method = "5AXIS_AB_PARTIAL"

    return IkResult(
        target_tcp=tcp,
        target_tool_dir=tool_dir,
        topology=str(topology),
        status=IkStatus.PARTIAL,
        solutions=solutions,
        solution_count=len(solutions),
        method=method,
        warnings=warnings,
        provenance="CATALOG_PARAMETRIC",
    )


# ---------------------------------------------------------------------------
# Phase H — Rotary axis limit verification
# ---------------------------------------------------------------------------

def check_rotary_limits(
    chain: KinematicChainConfig,
    axis_states: dict[str, float],
    allow_wrap: bool = False,
) -> RotaryLimitResult:
    """Phase H — Verify each rotary axis against its catalog limits.

    Parameters
    ----------
    chain:
        KinematicChainConfig with axis limit definitions.
    axis_states:
        Dict mapping axis label (A/B/C) to current angle in degrees.
    allow_wrap:
        If True (and machine definition permits), apply modulo wrap before
        limit check. Never wraps silently if False.
    """
    r = RotaryLimitResult(
        machine_id=chain.machine_id,
        topology=str(chain.topology),
        provenance=chain.provenance,
    )

    rotary = [a for a in chain.axes if a.axis_type == "ROTARY"]
    if not rotary:
        r.status = "NOT_PERFORMED"
        r.method = "NOT_PERFORMED"
        r.warnings.append("no rotary axes in kinematic chain")
        return r

    r.method = "CATALOG_ROTARY_LIMIT_CHECK"
    violations: list[RotaryLimitViolation] = []
    checked: list[str] = []

    for ax in rotary:
        label = ax.label
        if label not in axis_states:
            r.warnings.append(f"axis {label!r} not in axis_states; skipped")
            continue
        if ax.limit_min is None or ax.limit_max is None:
            r.warnings.append(f"axis {label!r} has no catalog limits; NOT_PERFORMED for this axis")
            continue

        val = axis_states[label]
        lo, hi = ax.limit_min, ax.limit_max

        # Optional wrap — only if machine definition explicitly permits
        actual_val = val
        if allow_wrap:
            rng = hi - lo
            if rng > 0:
                while actual_val < lo:
                    actual_val += rng
                while actual_val > hi:
                    actual_val -= rng
            r.wrap_around_applied = True

        checked.append(label)
        if actual_val < lo or actual_val > hi:
            excess = (actual_val - hi) if actual_val > hi else (lo - actual_val)
            violations.append(RotaryLimitViolation(
                axis=label,
                value_deg=val,
                limit_min_deg=lo,
                limit_max_deg=hi,
                excess_deg=excess,
                source=ax.source,
            ))

    r.axes_checked = checked
    r.violations = violations
    r.status = "FAIL" if violations else ("PASS" if checked else "NOT_PERFORMED")
    return r


# ---------------------------------------------------------------------------
# Phase J — Singularity detection
# ---------------------------------------------------------------------------

# Thresholds — based on the machine Jacobian column near-zero condition
_NEAR_SINGULAR_THRESHOLD = 0.1    # |metric| < this → NEAR_SINGULARITY
_SINGULAR_THRESHOLD      = 0.01   # |metric| < this → SINGULAR


def check_singularity(
    topology: KinematicTopology | str,
    b_deg: float = 0.0,
    a_deg: float = 0.0,
) -> SingularityResult:
    """Phase J — Singularity detection for supported kinematic chains.

    For XYZ_BC (5-axis head-table with B swivel):
        Singularity occurs when B = 0° (tool straight down).
        At this point, the C-axis rotation (table) becomes redundant with the
        spindle C-axis (if present), and small changes in C cause large TCP motion.
        Metric = |sin(B)|.

    For XYZ_AB (5-axis head-head):
        Singularity when B = 0°. Metric = |sin(B)|.

    For XYZ_AC (5-axis table-table with A tilt):
        Singularity when A = 0° (table horizontal).
        At this point, C-axis rotation of the table does not change the approach
        angle. Metric = |sin(A)|.

    For XYZ, XYZ_A, XYZ_B, XYZ_C (3/4-axis):
        No rotational singularities from topology alone.
        Status = CLEAR with note.

    For UNKNOWN:
        Status = NOT_VERIFIABLE.
    """
    t = KinematicTopology(topology) if isinstance(topology, str) else topology

    if t == KinematicTopology.UNKNOWN:
        return SingularityResult(
            topology="UNKNOWN",
            singularity_status=SingularityStatus.NOT_VERIFIABLE,
            description="topology unknown; singularity not computable",
        )

    if t in (KinematicTopology.XYZ, KinematicTopology.XYZ_A,
             KinematicTopology.XYZ_C):
        return SingularityResult(
            topology=str(t),
            singularity_status=SingularityStatus.CLEAR,
            singularity_metric=1.0,
            singularity_provenance="ANALYTIC_GEOMETRIC",
            description=f"topology {t!r} has no rotational singularity",
        )

    if t in (KinematicTopology.XYZ_B, KinematicTopology.XYZ_BC, KinematicTopology.XYZ_AB):
        # Singularity at B = 0° (tool pointing straight down)
        metric = abs(math.sin(math.radians(b_deg)))
        status = _classify_singularity(metric)
        affected = ["B"]
        if t == KinematicTopology.XYZ_BC:
            affected.append("C")
        return SingularityResult(
            topology=str(t),
            singularity_status=status,
            singularity_metric=metric,
            singularity_threshold_near=_NEAR_SINGULAR_THRESHOLD,
            singularity_threshold_singular=_SINGULAR_THRESHOLD,
            singularity_provenance="ANALYTIC_GEOMETRIC",
            affected_axes=affected,
            description=(
                f"B-axis singularity: metric=|sin({b_deg:.3f}°)|={metric:.4f}; "
                f"singular at B=0° (tool pointing straight down)"
            ),
        )

    if t == KinematicTopology.XYZ_AC:
        # Singularity at A = 0° (table horizontal)
        metric = abs(math.sin(math.radians(a_deg)))
        status = _classify_singularity(metric)
        return SingularityResult(
            topology="XYZ_AC",
            singularity_status=status,
            singularity_metric=metric,
            singularity_threshold_near=_NEAR_SINGULAR_THRESHOLD,
            singularity_threshold_singular=_SINGULAR_THRESHOLD,
            singularity_provenance="ANALYTIC_GEOMETRIC",
            affected_axes=["A", "C"],
            description=(
                f"A-axis singularity: metric=|sin({a_deg:.3f}°)|={metric:.4f}; "
                f"singular at A=0° (table horizontal, C loses independent control)"
            ),
        )

    return SingularityResult(
        topology=str(t),
        singularity_status=SingularityStatus.NOT_VERIFIABLE,
        description=f"singularity check not implemented for topology {t!r}",
    )


def _classify_singularity(metric: float) -> SingularityStatus:
    if metric < _SINGULAR_THRESHOLD:
        return SingularityStatus.SINGULAR
    if metric < _NEAR_SINGULAR_THRESHOLD:
        return SingularityStatus.NEAR_SINGULARITY
    return SingularityStatus.CLEAR


# ---------------------------------------------------------------------------
# Phase K — Kinematic continuity
# ---------------------------------------------------------------------------

_ROTARY_JUMP_THRESHOLD_DEG: float = 30.0  # flag jumps larger than this


def check_kinematic_continuity(
    topology: KinematicTopology | str,
    poses: list[dict[str, float]],
    rotary_jump_threshold_deg: float = _ROTARY_JUMP_THRESHOLD_DEG,
) -> KinematicContinuityResult:
    """Phase K — Detect large rotary-axis jumps and IK branch switching.

    Parameters
    ----------
    topology:
        Kinematic chain topology.
    poses:
        List of dicts, each with keys 'a', 'b', 'c' (degrees) as applicable.
        Order matches toolpath sequence.
    rotary_jump_threshold_deg:
        Jumps larger than this are flagged (default 30°).
    """
    t = KinematicTopology(topology) if isinstance(topology, str) else topology
    result = KinematicContinuityResult(
        topology=str(t),
        pose_count=len(poses),
    )

    if t == KinematicTopology.UNKNOWN:
        result.status = "NOT_PERFORMED"
        result.warnings.append("topology UNKNOWN; continuity check not possible")
        return result

    if len(poses) < 2:
        result.status = "NOT_PERFORMED"
        result.warnings.append("fewer than 2 poses; no continuity to check")
        return result

    rotary_labels = _rotary_labels_for_topology(t)
    jumps: list[RotaryJump] = []
    branches: list[BranchChange] = []

    for i in range(1, len(poses)):
        prev = poses[i - 1]
        curr = poses[i]

        for label in rotary_labels:
            lk = label.lower()
            v_prev = prev[lk] if lk in prev else prev.get(label)
            v_curr = curr[lk] if lk in curr else curr.get(label)
            if v_prev is None or v_curr is None:
                continue
            jump = abs(v_curr - v_prev)
            # Detect unwrapped jumps
            if jump > 180.0:
                # May be a wrap-around; report both interpretations
                jump_wrapped = 360.0 - jump
                result.warnings.append(
                    f"pose {i} axis {label}: Δ={jump:.1f}° may be wrap-around "
                    f"(short-path={jump_wrapped:.1f}°)"
                )
            if jump > rotary_jump_threshold_deg:
                jumps.append(RotaryJump(
                    pose_index=i,
                    axis=label,
                    value_before_deg=v_prev,
                    value_after_deg=v_curr,
                    jump_deg=jump,
                ))

        # IK branch change detection (heuristic: B-axis sign flip in XYZ_BC/XYZ_AB)
        if t in (KinematicTopology.XYZ_BC, KinematicTopology.XYZ_AB):
            b_prev = prev.get("b") or prev.get("B")
            b_curr = curr.get("b") or curr.get("B")
            if b_prev is not None and b_curr is not None:
                if (b_prev > 0) != (b_curr > 0) and abs(b_curr - b_prev) > 90:
                    branches.append(BranchChange(
                        pose_index=i,
                        description=(
                            f"B-axis sign change {b_prev:.1f}°"
                            f" → {b_curr:.1f}°; likely branch switch"
                        ),
                    ))

    result.rotary_jumps = jumps
    result.rotary_jump_count = len(jumps)
    result.max_rotary_jump_deg = max((j.jump_deg for j in jumps), default=0.0)
    result.branch_changes = branches
    result.ik_branch_change_count = len(branches)
    result.status = "FAIL" if jumps or branches else "PASS"
    return result


def _rotary_labels_for_topology(t: KinematicTopology) -> list[str]:
    mapping: dict[KinematicTopology, list[str]] = {
        KinematicTopology.XYZ:    [],
        KinematicTopology.XYZ_A:  ["A"],
        KinematicTopology.XYZ_B:  ["B"],
        KinematicTopology.XYZ_C:  ["C"],
        KinematicTopology.XYZ_AC: ["A", "C"],
        KinematicTopology.XYZ_BC: ["B", "C"],
        KinematicTopology.XYZ_AB: ["A", "B"],
    }
    return mapping.get(t, [])
