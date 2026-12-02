"""
CAM-vs-NC Alignment Diff — compares CAM IR motions against reconstructed NC path.

Computes per-segment deviations with:
  - Position deviation (Euclidean distance in mm) with max/mean/RMS metrics
  - Feed mismatch (abs difference > FEED_TOLERANCE_MMPM)
  - Tool mismatch (T-word change doesn't match IR tool)
  - WCS mismatch (G54/G55 mismatch vs IR work offset ref)
  - Motion type mismatch (RAPID/FEED/ARC vs G0/G1/G2/G3)
  - Arc mismatch (arc center/radius deviation when both are arcs)
  - Spindle mismatch (speed rpm, direction M3/M4/M5)
  - Coolant mismatch (mode M7/M8/M9)

Matching strategy: ordered (index-aligned) — the NC is generated from CAM in sequence,
so position N in CAM corresponds to position N in the parsed NC list.

Safety constants:
    IS_DISPATCHABLE=ALWAYS_FALSE
    PRODUCTION_RELEASED=NO
    NC_FILE_EXECUTED=NO
    CAM_NC_DIFF_EQUALS_MACHINE_VERIFICATION=NO
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from dataclasses import field as dc_field

from .parser import ParsedNCMotion
from .reconstruct import ReconstructedNCSegment

__all__ = [
    "SegmentDeviation",
    "CamNcAlignmentDiff",
    "compute_cam_nc_diff",
]

# Tolerances
POSITION_TOLERANCE_MM: float = 0.01
POSITION_TOLERANCE_SOURCE: str = "ROUNDTRIP_ENGINEERING_SPEC_0.01mm"
FEED_TOLERANCE_MMPM: float = 1.0            # mm/min
ARC_RADIUS_TOLERANCE_MM: float = 0.05       # mm


# WorkOffsetRef → G-code string mapping (must match PostProcessorProfile)
_WORK_OFFSET_REF_TO_GCODE: dict[str, str] = {
    "WORK_OFFSET_1": "G54",
    "WORK_OFFSET_2": "G55",
    "WORK_OFFSET_3": "G56",
    "WORK_OFFSET_4": "G57",
    "WORK_OFFSET_5": "G58",
    "WORK_OFFSET_6": "G59",
}

# NCMotionType string → expected G-code motion code
_MOTION_TYPE_TO_GCODE: dict[str, set[str]] = {
    "RAPID_LINEAR": {"G0"},
    "FEED_LINEAR": {"G1"},
    "ARC_CW": {"G2"},
    "ARC_CCW": {"G3"},
}


@dataclass
class SegmentDeviation:
    """Per-segment comparison result between one CAM motion and one NC motion."""

    cam_index: int              # 0-based index into CAM motion list
    nc_index: int               # 0-based index into parsed NC motion list
    nc_line: int                # source NC line number

    position_deviation_mm: float
    within_tolerance: bool      # True when position_deviation_mm <= POSITION_TOLERANCE_MM

    feed_mismatch: bool = False
    tool_mismatch: bool = False
    wcs_mismatch: bool = False
    motion_type_mismatch: bool = False
    arc_mismatch: bool = False
    spindle_mismatch: bool = False
    coolant_mismatch: bool = False

    # Values at time of mismatch
    cam_feed_mmpm: float | None = None
    nc_feed_mmpm: float | None = None
    cam_tool_number: int | None = None
    nc_tool_id_raw: str | None = None
    cam_wcs_ref: str | None = None      # WorkOffsetRef string (e.g. "WORK_OFFSET_1")
    nc_wcs: str | None = None           # G54/G55/... or None
    cam_motion_type: str = ""           # "RAPID_LINEAR" etc.
    nc_motion_code: str = ""            # "G0" etc.

    # Arc comparison
    cam_arc_radius: float | None = None
    nc_arc_radius: float | None = None

    # Spindle/coolant at time of mismatch
    cam_spindle_rpm: float | None = None
    nc_spindle_rpm: float | None = None
    cam_spindle_direction: str | None = None
    nc_spindle_direction: str | None = None
    cam_coolant_mode: str | None = None
    nc_coolant_mode: str | None = None

    detail: str = ""


@dataclass
class CamNcAlignmentDiff:
    """Full CAM-vs-NC alignment result.

    Safety invariants (always enforced):
        IS_DISPATCHABLE=ALWAYS_FALSE
        CAM_NC_DIFF_EQUALS_MACHINE_VERIFICATION=NO
        NC_FILE_EXECUTED=NO
    """

    position_tolerance_mm: float
    position_tolerance_source: str

    cam_segment_count: int
    nc_segment_count: int
    compared_count: int         # min(cam, nc) — number of index-aligned pairs checked

    matched_count: int          # positions within tolerance
    position_mismatch_count: int

    feed_mismatch_count: int
    tool_mismatch_count: int
    wcs_mismatch_count: int
    motion_type_mismatch_count: int
    arc_mismatch_count: int

    # Position deviation statistics (over ALL compared pairs)
    max_position_deviation_mm: float
    mean_position_deviation_mm: float
    rms_position_deviation_mm: float

    # Spindle/coolant diff (default-valued — optional diff types)
    spindle_mismatch_count: int = 0
    spindle_state_mismatch_count: int = 0
    spindle_direction_mismatch_count: int = 0
    coolant_mismatch_count: int = 0
    spindle_diff_status: str = "NOT_VERIFIABLE"
    coolant_diff_status: str = "NOT_VERIFIABLE"

    deviations: list[SegmentDeviation] = dc_field(default_factory=list)
    limitations: list[str] = dc_field(default_factory=list)

    status: str = "NOT_PERFORMED"   # "PASS"|"FAIL"|"PARTIAL"|"NOT_PERFORMED"

    # Immutable safety flags
    provenance: str = "CAM_NC_DIFF_OFFLINE_ONLY"
    is_dispatchable: bool = False
    cam_nc_diff_equals_machine_verification: bool = False
    nc_file_executed: bool = False


def _extract_cam_motions_with_context(
    ir_blocks: list,
) -> list[dict]:
    """Extract motion elements from NCProgram IR blocks with active tool/WCS/spindle/coolant.


    Processes blocks in order and tracks the most recent tool_change,
    work_offset_declaration, spindle_command, and coolant_command preceding each
    motion element.

    Returns list of dicts with:
        motion_type, x, y, z, feed_rate, i, j, k, arc_mode, radius,
        active_tool_number (int|None), active_wcs_ref (str|None),
        active_spindle_rpm (float|None), active_spindle_direction (str|None),
        active_coolant_mode (str|None)
    """
    motions: list[dict] = []
    active_tool_number: int | None = None
    active_wcs_ref: str | None = None
    active_spindle_rpm: float | None = None
    active_spindle_direction: str | None = None
    active_coolant_mode: str | None = None

    for block in ir_blocks:
        for elem in block.elements:
            kind = elem.get("kind", "")
            data = elem.get("data", {})

            if kind == "tool_change":
                tn = data.get("tool_number")
                if tn is not None:
                    active_tool_number = int(tn)

            elif kind == "work_offset_declaration":
                ref = data.get("ref")
                if ref:
                    active_wcs_ref = ref

            elif kind == "spindle_command":
                rpm = data.get("rpm")
                if rpm is not None:
                    active_spindle_rpm = float(rpm)
                direction = data.get("direction")
                if direction:
                    active_spindle_direction = str(direction)

            elif kind == "coolant_command":
                mode = data.get("mode")
                if mode:
                    active_coolant_mode = str(mode)

            elif kind == "motion":
                entry = dict(data)
                entry["active_tool_number"] = active_tool_number
                entry["active_wcs_ref"] = active_wcs_ref
                entry["active_spindle_rpm"] = active_spindle_rpm
                entry["active_spindle_direction"] = active_spindle_direction
                entry["active_coolant_mode"] = active_coolant_mode
                motions.append(entry)

    return motions


def compute_cam_nc_diff(
    ir_blocks: list,
    nc_motions: list[ParsedNCMotion],
    nc_segments: list[ReconstructedNCSegment] | None = None,
) -> CamNcAlignmentDiff:
    """Compare CAM IR motion blocks against parsed NC motion records.

    Matching: ordered (index-aligned). Position N in CAM vs position N in NC.

    Safety:
        IS_DISPATCHABLE=ALWAYS_FALSE
        CAM_NC_DIFF_EQUALS_MACHINE_VERIFICATION=NO
        NC_FILE_EXECUTED=NO
    """
    cam_motions = _extract_cam_motions_with_context(ir_blocks)

    cam_count = len(cam_motions)
    nc_count = len(nc_motions)
    compared = min(cam_count, nc_count)

    limitations: list[str] = []

    if compared == 0:
        return CamNcAlignmentDiff(
            position_tolerance_mm=POSITION_TOLERANCE_MM,
            position_tolerance_source=POSITION_TOLERANCE_SOURCE,
            cam_segment_count=cam_count,
            nc_segment_count=nc_count,
            compared_count=0,
            matched_count=0,
            position_mismatch_count=0,
            feed_mismatch_count=0,
            tool_mismatch_count=0,
            wcs_mismatch_count=0,
            motion_type_mismatch_count=0,
            arc_mismatch_count=0,
            max_position_deviation_mm=0.0,
            mean_position_deviation_mm=0.0,
            rms_position_deviation_mm=0.0,
            limitations=["NO_MOTIONS_TO_COMPARE"],
            status="NOT_PERFORMED",
            spindle_diff_status="NOT_PERFORMED",
            coolant_diff_status="NOT_PERFORMED",
        )

    if cam_count != nc_count:
        limitations.append(
            f"COUNT_MISMATCH — CAM has {cam_count} motions, NC has {nc_count}. "
            f"Only first {compared} pairs compared (index-aligned)."
        )

    # Build a lookup from sequence to ReconstructedNCSegment
    seg_by_seq: dict[int, ReconstructedNCSegment] = {}
    if nc_segments:
        for s in nc_segments:
            seg_by_seq[s.sequence] = s

    deviations: list[SegmentDeviation] = []
    matched = 0
    pos_mismatch = 0
    feed_mismatch_total = 0
    tool_mismatch_total = 0
    wcs_mismatch_total = 0
    motion_type_mismatch_total = 0
    arc_mismatch_total = 0
    spindle_mismatch_total = 0
    spindle_state_mismatch_total = 0
    spindle_direction_mismatch_total = 0
    coolant_mismatch_total = 0
    has_cam_spindle = False
    has_nc_spindle = False
    has_cam_coolant = False
    has_nc_coolant = False
    sum_dev = 0.0
    sum_sq_dev = 0.0
    max_dev = 0.0

    for idx in range(compared):
        cam = cam_motions[idx]
        nc = nc_motions[idx]
        nc_seq_seg = seg_by_seq.get(nc.sequence)

        # --- Position comparison ---
        cam_x = float(cam.get("x") or 0.0)
        cam_y = float(cam.get("y") or 0.0)
        cam_z = float(cam.get("z") or 0.0)
        nc_x = nc.end_x if nc.end_x is not None else 0.0
        nc_y = nc.end_y if nc.end_y is not None else 0.0
        nc_z = nc.end_z if nc.end_z is not None else 0.0
        dx, dy, dz = cam_x - nc_x, cam_y - nc_y, cam_z - nc_z
        pos_dev = math.sqrt(dx * dx + dy * dy + dz * dz)
        within_tol = pos_dev <= POSITION_TOLERANCE_MM
        if within_tol:
            matched += 1
        else:
            pos_mismatch += 1
        sum_dev += pos_dev
        sum_sq_dev += pos_dev ** 2
        if pos_dev > max_dev:
            max_dev = pos_dev

        # --- Feed mismatch ---
        cam_feed = cam.get("feed_rate")
        nc_feed = nc.feed_mmpm
        feed_mm = False
        if cam_feed is not None and nc_feed is not None:
            if abs(cam_feed - nc_feed) > FEED_TOLERANCE_MMPM:
                feed_mm = True
                feed_mismatch_total += 1
        elif cam_feed is None and nc_feed is not None and not nc.is_rapid:
            # CAM has no feed but NC does — flag
            feed_mm = True
            feed_mismatch_total += 1

        # --- Tool mismatch ---
        cam_tool = cam.get("active_tool_number")
        nc_tool_raw = nc.tool_id_raw
        tool_mm = False
        if cam_tool is not None and nc_tool_raw is not None:
            if str(cam_tool) != nc_tool_raw:
                tool_mm = True
                tool_mismatch_total += 1

        # --- WCS mismatch ---
        cam_wcs_ref = cam.get("active_wcs_ref")
        nc_wcs = nc.wcs
        wcs_mm = False
        if cam_wcs_ref is not None and nc_wcs is not None:
            expected_gcode = _WORK_OFFSET_REF_TO_GCODE.get(cam_wcs_ref)
            if expected_gcode is not None and expected_gcode != nc_wcs:
                wcs_mm = True
                wcs_mismatch_total += 1
        elif cam_wcs_ref is not None and nc_wcs is None:
            # CAM has WCS but NC doesn't declare one — flag
            wcs_mm = True
            wcs_mismatch_total += 1

        # --- Motion type mismatch ---
        cam_mt = cam.get("motion_type", "")
        nc_mc = nc.motion_code
        motion_type_mm = False
        expected_codes = _MOTION_TYPE_TO_GCODE.get(cam_mt, set())
        if cam_mt and expected_codes and nc_mc not in expected_codes:
            motion_type_mm = True
            motion_type_mismatch_total += 1

        # --- Arc mismatch ---
        arc_mm = False
        cam_arc_r: float | None = None
        nc_arc_r: float | None = None
        if nc.is_arc and nc_seq_seg is not None:
            nc_arc_r = nc_seq_seg.arc_radius
        cam_is_arc = cam_mt in ("ARC_CW", "ARC_CCW")
        if cam_is_arc and nc.is_arc:
            # Both are arcs — compare radius
            cam_i = cam.get("i") or 0.0
            cam_j = cam.get("j") or 0.0
            cam_arc_r = math.sqrt(cam_i ** 2 + cam_j ** 2)
            if nc_arc_r is not None and cam_arc_r > 0:
                if abs(cam_arc_r - nc_arc_r) > ARC_RADIUS_TOLERANCE_MM:
                    arc_mm = True
                    arc_mismatch_total += 1
        elif cam_is_arc != nc.is_arc:
            # One is arc, other isn't — already caught by motion_type_mismatch
            arc_mm = True
            arc_mismatch_total += 1

        # --- Spindle mismatch ---
        cam_spindle_rpm = cam.get("active_spindle_rpm")
        cam_spindle_dir = cam.get("active_spindle_direction")
        nc_spindle_rpm = nc.spindle_speed_rpm
        nc_spindle_dir = nc.spindle_direction
        spindle_mm = False
        if cam_spindle_rpm is not None:
            has_cam_spindle = True
        if nc_spindle_rpm is not None:
            has_nc_spindle = True
        if cam_spindle_rpm is not None and nc_spindle_rpm is not None:
            if abs(cam_spindle_rpm - nc_spindle_rpm) > 1.0:
                spindle_mm = True
                spindle_mismatch_total += 1
                spindle_state_mismatch_total += 1
        elif cam_spindle_rpm is not None and nc_spindle_rpm is None:
            spindle_mm = True
            spindle_mismatch_total += 1
            spindle_state_mismatch_total += 1
        if cam_spindle_dir is not None and nc_spindle_dir is not None:
            if cam_spindle_dir != nc_spindle_dir:
                spindle_mm = True
                spindle_direction_mismatch_total += 1
                if spindle_mismatch_total == 0 or not (
                    cam_spindle_rpm is not None and (
                        (nc_spindle_rpm is None)
                        or abs(cam_spindle_rpm - nc_spindle_rpm) > 1.0
                    )
                ):
                    spindle_mismatch_total += 1
        elif cam_spindle_dir is not None and nc_spindle_dir is None:
            spindle_mm = True
            spindle_direction_mismatch_total += 1

        # --- Coolant mismatch ---
        cam_coolant = cam.get("active_coolant_mode")
        nc_coolant = nc.coolant_mode
        coolant_mm = False
        if cam_coolant is not None:
            has_cam_coolant = True
        if nc_coolant is not None:
            has_nc_coolant = True
        if cam_coolant is not None and nc_coolant is not None:
            if cam_coolant != nc_coolant:
                coolant_mm = True
                coolant_mismatch_total += 1
        elif cam_coolant is not None and nc_coolant is None:
            coolant_mm = True
            coolant_mismatch_total += 1

        # Build detail string
        detail = (
            f"cam({cam_x:.4f},{cam_y:.4f},{cam_z:.4f})"
            f" nc({nc_x:.4f},{nc_y:.4f},{nc_z:.4f})"
            f" dev={pos_dev:.6f}mm"
        )
        if feed_mm:
            detail += f" feed_mismatch(cam={cam_feed},nc={nc_feed})"
        if tool_mm:
            detail += f" tool_mismatch(cam={cam_tool},nc={nc_tool_raw})"
        if wcs_mm:
            detail += f" wcs_mismatch(cam={cam_wcs_ref},nc={nc_wcs})"
        if motion_type_mm:
            detail += f" motion_type_mismatch(cam={cam_mt},nc={nc_mc})"
        if spindle_mm:
            detail += (
                f" spindle_mismatch(cam_rpm={cam_spindle_rpm},nc_rpm={nc_spindle_rpm},"
                f"cam_dir={cam_spindle_dir},nc_dir={nc_spindle_dir})"
            )
        if coolant_mm:
            detail += f" coolant_mismatch(cam={cam_coolant},nc={nc_coolant})"

        deviations.append(SegmentDeviation(
            cam_index=idx,
            nc_index=idx,
            nc_line=nc.nc_line,
            position_deviation_mm=pos_dev,
            within_tolerance=within_tol,
            feed_mismatch=feed_mm,
            tool_mismatch=tool_mm,
            wcs_mismatch=wcs_mm,
            motion_type_mismatch=motion_type_mm,
            arc_mismatch=arc_mm,
            spindle_mismatch=spindle_mm,
            coolant_mismatch=coolant_mm,
            cam_feed_mmpm=float(cam_feed) if cam_feed is not None else None,
            nc_feed_mmpm=nc_feed,
            cam_tool_number=cam_tool,
            nc_tool_id_raw=nc_tool_raw,
            cam_wcs_ref=cam_wcs_ref,
            nc_wcs=nc_wcs,
            cam_motion_type=cam_mt,
            nc_motion_code=nc_mc,
            cam_arc_radius=cam_arc_r,
            nc_arc_radius=nc_arc_r,
            cam_spindle_rpm=cam_spindle_rpm,
            nc_spindle_rpm=nc_spindle_rpm,
            cam_spindle_direction=cam_spindle_dir,
            nc_spindle_direction=nc_spindle_dir,
            cam_coolant_mode=cam_coolant,
            nc_coolant_mode=nc_coolant,
            detail=detail,
        ))

    mean_dev = sum_dev / compared if compared > 0 else 0.0
    rms_dev = math.sqrt(sum_sq_dev / compared) if compared > 0 else 0.0

    any_mismatch = (
        pos_mismatch > 0
        or feed_mismatch_total > 0
        or tool_mismatch_total > 0
        or wcs_mismatch_total > 0
        or motion_type_mismatch_total > 0
        or arc_mismatch_total > 0
        or cam_count != nc_count
    )

    if compared == 0:
        status = "NOT_PERFORMED"
    elif not any_mismatch:
        status = "PASS"
    elif matched > 0 and pos_mismatch < compared:
        status = "PARTIAL"
    else:
        status = "FAIL"

    # Spindle diff status
    if has_cam_spindle and has_nc_spindle:
        spindle_diff_status = "PASS" if spindle_mismatch_total == 0 else "PARTIAL"
    elif has_cam_spindle and not has_nc_spindle:
        spindle_diff_status = "PARTIAL"
    elif not has_cam_spindle:
        spindle_diff_status = "NOT_VERIFIABLE"
    else:
        spindle_diff_status = "NOT_VERIFIABLE"

    # Coolant diff status
    if has_cam_coolant and has_nc_coolant:
        coolant_diff_status = "PASS" if coolant_mismatch_total == 0 else "PARTIAL"
    elif has_cam_coolant and not has_nc_coolant:
        coolant_diff_status = "PARTIAL"
    elif not has_cam_coolant:
        coolant_diff_status = "NOT_VERIFIABLE"
    else:
        coolant_diff_status = "NOT_VERIFIABLE"

    limitations.append(
        "CAM_NC_DIFF_EQUALS_MACHINE_VERIFICATION=NO — diff is offline engineering "
        "comparison only; does not validate real-machine behavior."
    )
    limitations.append(
        f"POSITION_TOLERANCE={POSITION_TOLERANCE_MM}mm "
        f"SOURCE={POSITION_TOLERANCE_SOURCE}"
    )

    return CamNcAlignmentDiff(
        position_tolerance_mm=POSITION_TOLERANCE_MM,
        position_tolerance_source=POSITION_TOLERANCE_SOURCE,
        cam_segment_count=cam_count,
        nc_segment_count=nc_count,
        compared_count=compared,
        matched_count=matched,
        position_mismatch_count=pos_mismatch,
        feed_mismatch_count=feed_mismatch_total,
        tool_mismatch_count=tool_mismatch_total,
        wcs_mismatch_count=wcs_mismatch_total,
        motion_type_mismatch_count=motion_type_mismatch_total,
        arc_mismatch_count=arc_mismatch_total,
        spindle_mismatch_count=spindle_mismatch_total,
        spindle_state_mismatch_count=spindle_state_mismatch_total,
        spindle_direction_mismatch_count=spindle_direction_mismatch_total,
        coolant_mismatch_count=coolant_mismatch_total,
        spindle_diff_status=spindle_diff_status,
        coolant_diff_status=coolant_diff_status,
        max_position_deviation_mm=round(max_dev, 6),
        mean_position_deviation_mm=round(mean_dev, 6),
        rms_position_deviation_mm=round(rms_dev, 6),
        deviations=deviations,
        limitations=limitations,
        status=status,
    )
