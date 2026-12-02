"""
NC Per-Motion Position Parser — extracts individual motion positions with full modal state.

Reuses the same modal-state approach as backend/interoperability/nc_motion.py but
outputs one ParsedNCMotion record per G0/G1/G2/G3 block instead of distance aggregates.

HARD RULE: NC_RECONSTRUCTED_GEOMETRY_FROM_PARSED_NC_ONLY=YES
  — no CAM geometry is reused and labeled as reconstructed NC.

Supported modal codes:
    G20/G21, G90/G91, G17/G18/G19, G0/G1/G2/G3
    G54-G59 (WCS tracking), T+M6 (tool tracking), F word (feed)
    G2/G3 IJK relative-center arcs. R-format arcs: SKIPPED, not approximated.

Safety constants:
    NC_FILE_EXECUTED=NO
    ARC_FALLBACK_TO_CHORD=NO
    UNKNOWN_INITIAL_POSITION_GUESSED=NO
    PRIVATE_PATH_IN_PATH_EVIDENCE=NO
    NC_TOOL_ID_AUTOMATICALLY_MAPPED_TO_CATALOG=NO
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from dataclasses import field as dc_field
from enum import StrEnum

__all__ = [
    "ParsedNCMotion",
    "ParsedNCParserStatus",
    "ParsedNCParserResult",
    "parse_nc_to_motions",
]

_INCH_TO_MM = 25.4
_MAX_LINES = 100_000

_PAREN_COMMENT_RE = re.compile(r"\(.*?\)", re.DOTALL)
_WORD_RE = re.compile(r"([A-Za-z])([-+]?(?:\d+\.?\d*|\.\d+))", re.IGNORECASE)


# ---------------------------------------------------------------------------
# Public types
# ---------------------------------------------------------------------------


class ParsedNCParserStatus(StrEnum):
    COMPLETE = "COMPLETE"
    PARTIAL = "PARTIAL"
    UNSUPPORTED_SEMANTICS = "UNSUPPORTED_SEMANTICS"
    INVALID_PROGRAM = "INVALID_PROGRAM"
    INSUFFICIENT_DATA = "INSUFFICIENT_DATA"


@dataclass
class ParsedNCMotion:
    """One motion command with modal state resolved to absolute mm coordinates.

    Safety invariants (always enforced):
        NC_RECONSTRUCTED_GEOMETRY_FROM_PARSED_NC_ONLY=YES
        NC_FILE_EXECUTED=NO
        ARC_FALLBACK_TO_CHORD=NO
        UNKNOWN_INITIAL_POSITION_GUESSED=NO
        NC_TOOL_ID_AUTOMATICALLY_MAPPED_TO_CATALOG=NO
    """

    sequence: int           # 1-indexed — order among motions in this program
    nc_line: int            # 1-indexed source line number in original NC text
    source_text: str        # original NC text line (stripped of leading/trailing whitespace)

    motion_code: str        # "G0" | "G1" | "G2" | "G3"
    is_rapid: bool          # True for G0
    is_arc: bool            # True for G2/G3

    # Absolute start position (mm) — position BEFORE this move
    start_x: float | None
    start_y: float | None
    start_z: float | None
    # Absolute end position (mm) — commanded endpoint
    end_x: float | None
    end_y: float | None
    end_z: float | None

    # Arc center offsets (relative to start, mm; None for linear moves)
    arc_i: float | None = None
    arc_j: float | None = None
    arc_k: float | None = None

    # Modal state at time of this motion
    feed_mmpm: float | None = None      # G94 mm/min feed; None for G0 or unknown
    tool_id_raw: str | None = None      # NC T-word after last M6; NOT catalog-mapped
    wcs: str | None = None              # "G54"|"G55"|"G56"|"G57"|"G58"|"G59" or None
    plane: str = "G17"                  # "G17"|"G18"|"G19"
    spindle_speed_rpm: float | None = None  # S-word value active at this motion
    spindle_direction: str | None = None    # "CW"|"CCW"|"OFF" from M3/M4/M5
    coolant_mode: str | None = None         # "FLOOD"|"MIST"|"OFF" from M7/M8/M9

    # Immutable safety flags
    nc_file_executed: bool = False
    arc_chord_approximation_used: bool = False
    provenance: str = "NC_RECONSTRUCTED_FROM_PARSED_TEXT"


@dataclass
class ParsedNCParserResult:
    """Result of parsing NC text to individual motion records."""

    status: ParsedNCParserStatus
    motions: list[ParsedNCMotion] = dc_field(default_factory=list)
    unsupported_features: list[str] = dc_field(default_factory=list)
    limitations: list[str] = dc_field(default_factory=list)
    units_declared: str | None = None
    unknown_start_skipped_count: int = 0
    # Immutable safety flags
    nc_file_executed: bool = False
    arc_chord_approximation_used: bool = False


# ---------------------------------------------------------------------------
# Internal modal state
# ---------------------------------------------------------------------------


@dataclass
class _State:
    units: str | None = None        # None | "mm" | "inch"
    positioning: str = "absolute"   # "absolute" | "incremental"
    motion: str | None = None       # None | "G0" | "G1" | "G2" | "G3"
    plane: str = "G17"              # "G17" | "G18" | "G19"
    x: float | None = None
    y: float | None = None
    z: float | None = None
    feed_mm_min: float | None = None
    tool_id_raw: str | None = None
    wcs: str | None = None          # "G54" | "G55" | "G56" | "G57" | "G58" | "G59"
    spindle_speed: float | None = None   # S-word value
    spindle_direction: str | None = None # "CW" | "CCW" | "OFF"
    coolant_mode: str | None = None      # "FLOOD" | "MIST" | "OFF"


def _strip_comments(line: str) -> str:
    line = _PAREN_COMMENT_RE.sub("", line)
    semi = line.find(";")
    if semi >= 0:
        line = line[:semi]
    return line.strip()


def _parse_words(line: str) -> list[tuple[str, float]]:
    result: list[tuple[str, float]] = []
    for m in _WORD_RE.finditer(line):
        try:
            result.append((m.group(1).upper(), float(m.group(2))))
        except ValueError:
            pass
    return result


def _to_mm(val: float, state: _State) -> float:
    return val * _INCH_TO_MM if state.units == "inch" else val


def _abs_coord(
    state: _State,
    new_val: float | None,
    cur: float | None,
) -> float | None:
    """Resolve a word value to absolute mm, handling incremental mode."""
    if new_val is None:
        return cur
    mm = _to_mm(new_val, state)
    if state.positioning == "incremental":
        return (cur + mm) if cur is not None else None
    return mm


# ---------------------------------------------------------------------------
# Public parser
# ---------------------------------------------------------------------------


def parse_nc_to_motions(
    text: str,
    *,
    initial_x: float | None = None,
    initial_y: float | None = None,
    initial_z: float | None = None,
) -> ParsedNCParserResult:
    """Parse NC G-code text, extract one ParsedNCMotion per G0/G1/G2/G3 block.

    Safety contract:
        NC_FILE_EXECUTED=NO — text is treated as plain data only.
        ARC_FALLBACK_TO_CHORD=NO — R-format arcs are skipped, not approximated.
        UNKNOWN_INITIAL_POSITION_GUESSED=NO — motions with unknown start are skipped.
        NC_TOOL_ID_AUTOMATICALLY_MAPPED_TO_CATALOG=NO — tool_id_raw is the raw T-word.
    """
    state = _State(x=initial_x, y=initial_y, z=initial_z)

    motions: list[ParsedNCMotion] = []
    unsupported: list[str] = []
    limitations: list[str] = []
    unknown_start_skipped = 0
    has_partial = False
    has_unsupported_semantics = False
    sequence = 0
    pending_t: int | None = None

    lines = text.splitlines()
    if len(lines) > _MAX_LINES:
        return ParsedNCParserResult(
            status=ParsedNCParserStatus.INVALID_PROGRAM,
            limitations=[f"Program exceeds maximum line count ({_MAX_LINES})."],
        )

    for raw_idx, raw_line in enumerate(lines):
        line_no = raw_idx + 1

        cleaned = _strip_comments(raw_line)
        if not cleaned or cleaned in ("%",):
            continue
        # Skip O-number lines
        if re.match(r"^[Oo]\d+\s*$", cleaned):
            continue

        words = _parse_words(cleaned)
        if not words:
            continue

        g_nums: list[int] = []
        m_nums: list[int] = []
        t_num: int | None = None
        new_x_raw: float | None = None
        new_y_raw: float | None = None
        new_z_raw: float | None = None
        new_i_raw: float | None = None
        new_j_raw: float | None = None
        new_k_raw: float | None = None
        new_r: float | None = None
        new_f: float | None = None
        new_s: float | None = None

        for letter, val in words:
            if letter == "G":
                g_nums.append(int(val))
            elif letter == "M":
                m_nums.append(int(val))
            elif letter == "T":
                t_num = int(val)
            elif letter == "X":
                new_x_raw = val
            elif letter == "Y":
                new_y_raw = val
            elif letter == "Z":
                new_z_raw = val
            elif letter == "I":
                new_i_raw = val
            elif letter == "J":
                new_j_raw = val
            elif letter == "K":
                new_k_raw = val
            elif letter == "R":
                new_r = val
            elif letter == "F":
                new_f = val
            elif letter == "S":
                new_s = val

        # --- Unit declaration (must precede coord conversion) ---
        for gn in g_nums:
            if gn == 20:
                state.units = "inch"
            elif gn == 21:
                state.units = "mm"

        # --- Convert raw coord words to mm ---
        new_x = _to_mm(new_x_raw, state) if new_x_raw is not None else None
        new_y = _to_mm(new_y_raw, state) if new_y_raw is not None else None
        new_z = _to_mm(new_z_raw, state) if new_z_raw is not None else None
        new_i = _to_mm(new_i_raw, state) if new_i_raw is not None else None
        new_j = _to_mm(new_j_raw, state) if new_j_raw is not None else None
        new_k = _to_mm(new_k_raw, state) if new_k_raw is not None else None

        # --- Feed (G94 mm/min only; other modes noted but not converted) ---
        if new_f is not None:
            # Treat as mm/min by default; G95/G93 not fully modelled here
            if state.units == "inch":
                state.feed_mm_min = new_f * _INCH_TO_MM
            else:
                state.feed_mm_min = new_f

        # --- Spindle speed S-word ---
        if new_s is not None:
            state.spindle_speed = new_s

        # --- Process G codes ---
        this_motion_code: str | None = None
        this_line_end = False

        for gn in g_nums:
            if gn == 0:
                state.motion = "G0"
                this_motion_code = "G0"
            elif gn == 1:
                state.motion = "G1"
                this_motion_code = "G1"
            elif gn == 2:
                state.motion = "G2"
                this_motion_code = "G2"
            elif gn == 3:
                state.motion = "G3"
                this_motion_code = "G3"
            elif gn in (17, 18, 19):
                state.plane = f"G{gn}"
            elif gn == 90:
                state.positioning = "absolute"
            elif gn == 91:
                state.positioning = "incremental"
            elif gn == 80:
                # Cancel canned cycle modal — reset to non-arc motion
                if state.motion in ("G2", "G3", "CANNED"):
                    state.motion = "G1"
            elif gn in (54, 55, 56, 57, 58, 59):
                state.wcs = f"G{gn}"
            elif gn in (81, 82, 83, 84, 85, 86, 87, 88, 89):
                # Canned cycles — noted but not expanded here
                if "CANNED_CYCLE_NOT_EXPANDED" not in unsupported:
                    unsupported.append("CANNED_CYCLE_NOT_EXPANDED")
                    limitations.append(
                        "CANNED_CYCLE_NOT_EXPANDED — canned cycle holes "
                        "not included in ParsedNCMotion list."
                    )
                state.motion = "CANNED"
            elif gn in (41, 42):
                if "CUTTER_RADIUS_COMP_DETECTED" not in unsupported:
                    unsupported.append("CUTTER_RADIUS_COMP_DETECTED")
                has_partial = True
            elif gn == 96:
                if "G96_CSS_DEFERRED" not in unsupported:
                    unsupported.append("G96_CSS_DEFERRED")
            elif gn == 95:
                if "G95_FEED_PER_REV_PARTIAL" not in unsupported:
                    unsupported.append("G95_FEED_PER_REV_PARTIAL")
                    has_partial = True

        # --- M codes ---
        for mn in m_nums:
            if mn == 6:
                raw_tid = str(t_num if t_num is not None else pending_t)
                if raw_tid != "None":
                    state.tool_id_raw = raw_tid
                pending_t = None
            elif mn == 3:
                state.spindle_direction = "CW"
            elif mn == 4:
                state.spindle_direction = "CCW"
            elif mn == 5:
                state.spindle_direction = "OFF"
            elif mn == 7:
                state.coolant_mode = "MIST"
            elif mn == 8:
                state.coolant_mode = "FLOOD"
            elif mn == 9:
                state.coolant_mode = "OFF"
            elif mn in (2, 30):
                this_line_end = True
            elif mn in (98, 99):
                has_unsupported_semantics = True
                if "SUBPROGRAM_UNSUPPORTED" not in unsupported:
                    unsupported.append("SUBPROGRAM_UNSUPPORTED")

        if t_num is not None:
            pending_t = t_num

        # --- Determine effective motion code ---
        effective_motion = this_motion_code if this_motion_code else state.motion

        has_coords = new_x is not None or new_y is not None or new_z is not None

        if has_coords and effective_motion in ("G0", "G1", "G2", "G3"):
            is_arc = effective_motion in ("G2", "G3")
            is_rapid = effective_motion == "G0"

            # Capture start position
            start_x = state.x
            start_y = state.y
            start_z = state.z

            # Compute absolute end position
            if state.positioning == "incremental":
                abs_end_x = (
                    (state.x + new_x)
                    if (state.x is not None and new_x is not None)
                    else (new_x if new_x is not None else state.x)
                )
                abs_end_y = (
                    (state.y + new_y)
                    if (state.y is not None and new_y is not None)
                    else (new_y if new_y is not None else state.y)
                )
                abs_end_z = (
                    (state.z + new_z)
                    if (state.z is not None and new_z is not None)
                    else (new_z if new_z is not None else state.z)
                )
            else:
                abs_end_x = new_x if new_x is not None else state.x
                abs_end_y = new_y if new_y is not None else state.y
                abs_end_z = new_z if new_z is not None else state.z

            if is_arc:
                # R-format arcs: skip entirely (ARC_FALLBACK_TO_CHORD=NO)
                if new_r is not None and new_i is None and new_j is None and new_k is None:
                    has_partial = True
                    if "R_FORMAT_ARC_SKIPPED" not in unsupported:
                        unsupported.append("R_FORMAT_ARC_SKIPPED")
                        limitations.append(
                            "R_FORMAT_ARC_SKIPPED — G2/G3 R-format arcs not parsed. "
                            "ARC_FALLBACK_TO_CHORD=NO. Use IJK relative-center."
                        )
                    # Still update position
                    state.x = abs_end_x
                    state.y = abs_end_y
                    state.z = abs_end_z
                elif start_x is None or start_y is None:
                    unknown_start_skipped += 1
                    has_partial = True
                    state.x = abs_end_x
                    state.y = abs_end_y
                    state.z = abs_end_z
                else:
                    sequence += 1
                    motions.append(ParsedNCMotion(
                        sequence=sequence,
                        nc_line=line_no,
                        source_text=raw_line.strip(),
                        motion_code=effective_motion,
                        is_rapid=False,
                        is_arc=True,
                        start_x=start_x,
                        start_y=start_y,
                        start_z=start_z,
                        end_x=abs_end_x,
                        end_y=abs_end_y,
                        end_z=abs_end_z,
                        arc_i=new_i,
                        arc_j=new_j,
                        arc_k=new_k,
                        feed_mmpm=state.feed_mm_min,
                        tool_id_raw=state.tool_id_raw,
                        wcs=state.wcs,
                        plane=state.plane,
                        spindle_speed_rpm=state.spindle_speed,
                        spindle_direction=state.spindle_direction,
                        coolant_mode=state.coolant_mode,
                    ))
                    state.x = abs_end_x
                    state.y = abs_end_y
                    state.z = abs_end_z
            else:
                # Linear motion (G0/G1)
                if start_x is None and new_x is not None:
                    # Starting position unknown for X — skip if absolute mode
                    if state.positioning == "absolute":
                        unknown_start_skipped += 1
                        has_partial = True
                        state.x = abs_end_x
                        state.y = abs_end_y
                        state.z = abs_end_z
                    else:
                        # Incremental: start unknown, end also unknown
                        unknown_start_skipped += 1
                        has_partial = True
                        # Don't update state if start was unknown in incremental
                else:
                    sequence += 1
                    motions.append(ParsedNCMotion(
                        sequence=sequence,
                        nc_line=line_no,
                        source_text=raw_line.strip(),
                        motion_code=effective_motion,
                        is_rapid=is_rapid,
                        is_arc=False,
                        start_x=start_x,
                        start_y=start_y,
                        start_z=start_z,
                        end_x=abs_end_x,
                        end_y=abs_end_y,
                        end_z=abs_end_z,
                        feed_mmpm=state.feed_mm_min if not is_rapid else None,
                        tool_id_raw=state.tool_id_raw,
                        wcs=state.wcs,
                        plane=state.plane,
                        spindle_speed_rpm=state.spindle_speed,
                        spindle_direction=state.spindle_direction,
                        coolant_mode=state.coolant_mode,
                    ))
                    state.x = abs_end_x
                    state.y = abs_end_y
                    state.z = abs_end_z

        elif has_coords and effective_motion not in ("G0", "G1", "G2", "G3"):
            # Coordinates on a non-motion block — just update position
            if state.positioning == "absolute":
                if new_x is not None:
                    state.x = new_x
                if new_y is not None:
                    state.y = new_y
                if new_z is not None:
                    state.z = new_z

        if this_line_end:
            break

    # Build final status
    if not lines or all(not _strip_comments(ln) for ln in lines):
        status = ParsedNCParserStatus.INVALID_PROGRAM
    elif has_unsupported_semantics:
        status = ParsedNCParserStatus.UNSUPPORTED_SEMANTICS
    elif has_partial:
        status = ParsedNCParserStatus.PARTIAL
    elif not motions and unknown_start_skipped == 0:
        status = ParsedNCParserStatus.INSUFFICIENT_DATA
    else:
        status = ParsedNCParserStatus.COMPLETE

    limitations.append(
        "NC_FILE_EXECUTED=NO — G-code text parsed as data only; never dispatched."
    )
    limitations.append(
        "NC_RECONSTRUCTED_GEOMETRY_FROM_PARSED_NC_ONLY=YES — no CAM geometry reused."
    )

    return ParsedNCParserResult(
        status=status,
        motions=motions,
        unsupported_features=unsupported,
        limitations=limitations,
        units_declared=state.units,
        unknown_start_skipped_count=unknown_start_skipped,
        nc_file_executed=False,
        arc_chord_approximation_used=False,
    )
