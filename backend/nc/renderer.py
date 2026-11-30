"""
NC Text Renderer — NCProgram IR → G-code text.

Converts a canonical NCProgram (IR) to a text representation using the
active PostProcessorProfile. Used for roundtrip verification, download
preview, and NC safety checks.

RENDERING_EQUALS_DISPATCH=NO
RENDERED_TEXT_IS_ENGINEERING_PREVIEW=YES
PRODUCTION_RELEASED=ALWAYS_FALSE
NO_CNC_DISPATCH=YES
OFFLINE_ONLY=YES
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .enums import ArcMode, NCMotionType
from .ir import NCBlock, NCProgram
from .postprocessor import PostProcessorProfile


@dataclass
class RenderResult:
    """Result of rendering NCProgram IR to G-code text."""

    text: str = ""
    line_count: int = 0
    warnings: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    # Safety invariants — always set, never overridable
    is_engineering_preview: bool = True
    production_released: bool = False
    is_dispatchable: bool = False


def _fmt_num(value: float, decimal_places: int = 3) -> str:
    """Format a numeric value for G-code output."""
    return f"{value:.{decimal_places}f}"


def _render_block(block: NCBlock, profile: PostProcessorProfile) -> str | None:
    """Render one IR block to a G-code line. Returns None if block is empty/skipped."""
    dp = profile.numeric_format.decimal_places
    parts: list[str] = []

    # Optional block number
    # (block numbers disabled in GENERIC_ISO_TEST, skipped)

    for elem in block.elements:
        kind = elem.get("kind", "unknown")
        data = elem.get("data", {})

        if kind == "comment":
            text = data.get("text", "")
            parts.append(f"( {text} )")

        elif kind == "unit_declaration":
            unit = data.get("unit", "MM")
            code = profile.unit_commands.get(unit, "")
            if code:
                parts.append(code)

        elif kind == "plane_declaration":
            plane = data.get("plane", "XY")
            code = profile.plane_commands.get(plane, "")
            if code:
                parts.append(code)

        elif kind == "coordinate_mode_declaration":
            mode = data.get("mode", "ABSOLUTE")
            code = profile.coordinate_mode_commands.get(mode, "")
            if code:
                parts.append(code)

        elif kind == "feed_mode_declaration":
            mode = data.get("mode", "FEED_PER_MINUTE")
            code = profile.feed_mode_commands.get(mode, "")
            if code:
                parts.append(code)

        elif kind == "spindle_command":
            direction = data.get("direction", "")
            rpm = data.get("rpm")
            code = profile.spindle_commands.get(direction, "")
            if rpm is not None:
                parts.append(f"S{_fmt_num(rpm, 0)}")
            if code:
                parts.append(code)

        elif kind == "coolant_command":
            mode = data.get("mode", "OFF")
            code = profile.coolant_commands.get(mode, "")
            if code:
                parts.append(code)

        elif kind == "tool_change":
            tool_number = data.get("tool_number", 1)
            pattern = profile.tool_change_pattern or "T{tool_number}M6"
            parts.append(pattern.format(tool_number=tool_number))

        elif kind == "work_offset_declaration":
            ref = data.get("ref", "WORK_OFFSET_1")
            # Map work offset reference to standard G-code
            _WORK_OFFSET_MAP = {
                "WORK_OFFSET_1": "G54",
                "WORK_OFFSET_2": "G55",
                "WORK_OFFSET_3": "G56",
                "WORK_OFFSET_4": "G57",
                "WORK_OFFSET_5": "G58",
                "WORK_OFFSET_6": "G59",
            }
            code = _WORK_OFFSET_MAP.get(ref, "G54")
            parts.append(code)

        elif kind == "motion":
            mt = data.get("motion_type", "")
            motion_codes = profile.supported_motion_codes
            code = ""
            if mt == NCMotionType.RAPID_LINEAR:
                code = motion_codes.get("RAPID_LINEAR", "G0")
            elif mt == NCMotionType.FEED_LINEAR:
                code = motion_codes.get("FEED_LINEAR", "G1")
            elif mt == NCMotionType.ARC_CW:
                code = motion_codes.get("ARC_CW", "G2")
            elif mt == NCMotionType.ARC_CCW:
                code = motion_codes.get("ARC_CCW", "G3")
            else:
                # Unsupported motion type — emit comment
                parts.append(f"( UNSUPPORTED_MOTION_TYPE: {mt} )")
                continue

            if code:
                parts.append(code)

            # XYZ target
            x = data.get("x")
            y = data.get("y")
            z = data.get("z")
            if x is not None:
                parts.append(f"X{_fmt_num(x, dp)}")
            if y is not None:
                parts.append(f"Y{_fmt_num(y, dp)}")
            if z is not None:
                parts.append(f"Z{_fmt_num(z, dp)}")

            # Arc offset (IJK) for arc motions
            if mt in (NCMotionType.ARC_CW, NCMotionType.ARC_CCW):
                arc_mode = data.get("arc_mode", ArcMode.CENTER_OFFSET)
                if arc_mode == ArcMode.CENTER_OFFSET or arc_mode == "CENTER_OFFSET":
                    i = data.get("i")
                    j = data.get("j")
                    k = data.get("k")
                    if i is not None:
                        parts.append(f"I{_fmt_num(i, dp)}")
                    if j is not None:
                        parts.append(f"J{_fmt_num(j, dp)}")
                    if k is not None:
                        parts.append(f"K{_fmt_num(k, dp)}")
                elif arc_mode == ArcMode.RADIUS or arc_mode == "RADIUS":
                    r = data.get("radius")
                    if r is not None:
                        parts.append(f"R{_fmt_num(r, dp)}")

            # Feed rate (only for cutting motions)
            if mt not in (NCMotionType.RAPID_LINEAR,):
                f_val = data.get("feed_rate")
                if f_val is not None:
                    parts.append(f"F{_fmt_num(f_val, dp)}")

        elif kind == "drill_cycle":
            cycle_type = data.get("cycle_type", "G81")
            x = data.get("x")
            y = data.get("y")
            z_depth = data.get("z_depth")
            r_plane = data.get("r_plane")
            feed = data.get("feed")
            peck_depth = data.get("peck_depth")

            parts.append(cycle_type)
            if x is not None:
                parts.append(f"X{_fmt_num(x, dp)}")
            if y is not None:
                parts.append(f"Y{_fmt_num(y, dp)}")
            if r_plane is not None:
                parts.append(f"R{_fmt_num(r_plane, dp)}")
            if z_depth is not None:
                parts.append(f"Z{_fmt_num(z_depth, dp)}")
            if peck_depth is not None:
                parts.append(f"Q{_fmt_num(peck_depth, dp)}")
            if feed is not None:
                parts.append(f"F{_fmt_num(feed, dp)}")

        elif kind == "program_end":
            for cmd in profile.program_end_commands:
                parts.append(cmd)

        else:
            # Unknown element kind — emit informational comment
            parts.append(f"( UNKNOWN_ELEMENT_KIND: {kind} )")

    if not parts:
        return None

    line = " ".join(parts)

    # Enforce maximum line length if configured
    if profile.maximum_line_length and len(line) > profile.maximum_line_length:
        line = line[: profile.maximum_line_length - 3] + "..."

    return line


def render_nc_program(
    program: NCProgram,
    profile: PostProcessorProfile,
) -> RenderResult:
    """Render NCProgram IR to G-code text using the given PostProcessorProfile.

    PRODUCTION_RELEASED=ALWAYS_FALSE
    IS_ENGINEERING_PREVIEW=YES
    """
    result = RenderResult()

    if program.is_dispatchable:
        result.errors.append("NCProgram.is_dispatchable=True — this should never happen")
        result.warnings.append("SAFETY_INVARIANT_VIOLATION: is_dispatchable=True")

    lines: list[str] = []

    # Header: safety warnings from the program
    for w in program.safety_warnings:
        lines.append(f"( {w} )")

    # Render each block
    for block in program.blocks:
        rendered = _render_block(block, profile)
        if rendered is not None:
            lines.append(rendered)
        # Inline block comment
        if block.comment:
            lines.append(f"( {block.comment} )")

    result.text = "\n".join(lines)
    result.line_count = len(lines)
    result.is_engineering_preview = True
    result.production_released = False
    result.is_dispatchable = False

    return result
