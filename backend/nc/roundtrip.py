"""
NC Roundtrip Verification — CAM toolpath → NC IR → G-code text → parse → compare.

Offline only. Never dispatchable. Used for engineering validation of the
NC generation + rendering pipeline.

ROUNDTRIP_OFFLINE_ONLY=YES
IS_DISPATCHABLE=ALWAYS_FALSE
PRODUCTION_RELEASED=NO
NC_FILE_EXECUTED=NO
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from .ir import NCProgram
from .postprocessor import PostProcessorProfile
from .renderer import render_nc_program

_POSITION_TOLERANCE_MM = 0.01


@dataclass
class RoundtripInput:
    program: NCProgram
    profile: PostProcessorProfile


@dataclass
class MotionDeviation:
    segment_index: int
    position_deviation_mm: float
    feed_deviation_mmpm: float | None
    is_cutting_match: bool
    detail: str


@dataclass
class RoundtripResult:
    status: str = "NOT_PERFORMED"  # PASS / FAIL / PARTIAL / NOT_PERFORMED
    max_position_deviation_mm: float = 0.0
    mismatch_count: int = 0
    segment_count: int = 0
    matched_count: int = 0
    deviations: list[MotionDeviation] = field(default_factory=list)
    nc_text_line_count: int = 0
    provenance: str = "ROUNDTRIP_OFFLINE_ONLY"
    is_dispatchable: bool = False  # invariant — always False
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def _extract_ir_motions(program: NCProgram) -> list[dict]:
    """Extract motion elements from NCProgram IR blocks."""
    motions = []
    for block in program.blocks:
        for elem in block.elements:
            if elem.get("kind") == "motion":
                motions.append(elem.get("data", {}))
    return motions


def run_nc_roundtrip(inp: RoundtripInput) -> RoundtripResult:
    """Run NC roundtrip: render NCProgram → parse G-code text → compare positions.

    ROUNDTRIP_OFFLINE_ONLY=YES
    IS_DISPATCHABLE=ALWAYS_FALSE
    """
    result = RoundtripResult()
    result.is_dispatchable = False

    # Step 1: render NCProgram IR → G-code text
    render_result = render_nc_program(inp.program, inp.profile)
    result.nc_text_line_count = render_result.line_count

    if render_result.errors:
        result.status = "FAIL"
        result.errors.extend(render_result.errors)
        result.errors.append("RENDER_FAILED: cannot proceed with roundtrip")
        return result

    nc_text = render_result.text
    if not nc_text.strip():
        result.status = "NOT_PERFORMED"
        result.warnings.append("Empty NC text — no motions to compare")
        return result

    # Step 2: parse G-code text back
    try:
        from backend.interoperability.nc_motion import parse_nc_motion
        parse_nc_motion(nc_text)
    except Exception as exc:
        result.status = "FAIL"
        result.errors.append(f"PARSE_FAILED: {exc}")
        return result

    # Step 3: extract motion XYZ from parsed segments
    # NcMotionResult.segments gives tool-change-bounded segments with distances,
    # but not individual positions. We need to do position tracking ourselves.
    parsed_positions = _extract_positions_from_text(nc_text)

    # Step 4: extract IR motions
    ir_motions = _extract_ir_motions(inp.program)

    result.segment_count = len(ir_motions)
    if result.segment_count == 0:
        result.status = "NOT_PERFORMED"
        result.warnings.append("No motion elements in NCProgram IR")
        return result

    # Step 5: compare IR positions vs parsed positions
    compare_count = min(len(ir_motions), len(parsed_positions))
    deviations: list[MotionDeviation] = []
    max_dev = 0.0
    mismatch_count = 0
    matched_count = 0

    for i in range(compare_count):
        ir_m = ir_motions[i]
        parsed_pos = parsed_positions[i]

        ir_x = ir_m.get("x", 0.0) or 0.0
        ir_y = ir_m.get("y", 0.0) or 0.0
        ir_z = ir_m.get("z", 0.0) or 0.0

        px = parsed_pos.get("x", 0.0) or 0.0
        py = parsed_pos.get("y", 0.0) or 0.0
        pz = parsed_pos.get("z", 0.0) or 0.0

        dx = ir_x - px
        dy = ir_y - py
        dz = ir_z - pz
        dev = math.sqrt(dx * dx + dy * dy + dz * dz)

        feed_dev: float | None = None
        ir_feed = ir_m.get("feed_rate")
        parsed_feed = parsed_pos.get("feed")
        if ir_feed is not None and parsed_feed is not None:
            feed_dev = abs(ir_feed - parsed_feed)

        is_match = dev <= _POSITION_TOLERANCE_MM
        if not is_match:
            mismatch_count += 1
        else:
            matched_count += 1

        if dev > max_dev:
            max_dev = dev

        deviations.append(MotionDeviation(
            segment_index=i,
            position_deviation_mm=dev,
            feed_deviation_mmpm=feed_dev,
            is_cutting_match=is_match,
            detail=(
                    f"IR({ir_x:.3f},{ir_y:.3f},{ir_z:.3f})"
                    f" vs parsed({px:.3f},{py:.3f},{pz:.3f}) dev={dev:.4f}mm"
                ),
        ))

    result.deviations = deviations
    result.matched_count = matched_count
    result.mismatch_count = mismatch_count
    result.max_position_deviation_mm = max_dev

    if compare_count == 0:
        result.status = "NOT_PERFORMED"
    elif mismatch_count == 0:
        result.status = "PASS"
    elif matched_count > 0:
        result.status = "PARTIAL"
    else:
        result.status = "FAIL"

    result.is_dispatchable = False
    return result


def _extract_positions_from_text(nc_text: str) -> list[dict]:
    """Extract XYZ positions from G-code text lines (simple regex pass).

    Returns list of dicts with x/y/z/feed for each motion line.
    """
    import re

    positions = []
    cur_x = 0.0
    cur_y = 0.0
    cur_z = 0.0
    cur_feed: float | None = None

    for line in nc_text.splitlines():
        line = line.strip().upper()
        # skip comments and empty lines
        if not line or line.startswith("(") or line.startswith(";"):
            continue
        # only process lines with motion G-codes
        _motion_re = r"\bG0\b|\bG00\b|\bG1\b|\bG01\b|\bG2\b|\bG02\b|\bG3\b|\bG03\b"
        is_motion = bool(re.search(_motion_re, line))
        if not is_motion:
            continue

        m_x = re.search(r"X([-+]?\d*\.?\d+)", line)
        m_y = re.search(r"Y([-+]?\d*\.?\d+)", line)
        m_z = re.search(r"Z([-+]?\d*\.?\d+)", line)
        m_f = re.search(r"F([-+]?\d*\.?\d+)", line)

        if m_x:
            cur_x = float(m_x.group(1))
        if m_y:
            cur_y = float(m_y.group(1))
        if m_z:
            cur_z = float(m_z.group(1))
        if m_f:
            cur_feed = float(m_f.group(1))

        positions.append({"x": cur_x, "y": cur_y, "z": cur_z, "feed": cur_feed})

    return positions
