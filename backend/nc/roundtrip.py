"""
NC Roundtrip Verification — CAM toolpath → NC IR → G-code text → parse → compare.

Offline only. Never dispatchable. Used for engineering validation of the
NC generation + rendering pipeline.

ROUNDTRIP_OFFLINE_ONLY=YES
IS_DISPATCHABLE=ALWAYS_FALSE
PRODUCTION_RELEASED=NO
NC_FILE_EXECUTED=NO
NC_RECONSTRUCTED_GEOMETRY_FROM_PARSED_NC_ONLY=YES

Metrics computed:
  - max/mean/RMS position deviation (mm)
  - position_mismatch_count (> POSITION_TOLERANCE_MM)
  - feed_mismatch_count
  - tool_mismatch_count
  - wcs_mismatch_count
  - motion_type_mismatch_count
  - arc_mismatch_count
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .diff import compute_cam_nc_diff
from .ir import NCProgram
from .parser import ParsedNCParserStatus, parse_nc_to_motions
from .postprocessor import PostProcessorProfile
from .reconstruct import reconstruct_nc_path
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
    is_cutting_match: bool  # True when position_deviation_mm <= POSITION_TOLERANCE_MM
    feed_mismatch: bool = False
    tool_mismatch: bool = False
    wcs_mismatch: bool = False
    motion_type_mismatch: bool = False
    arc_mismatch: bool = False
    detail: str = ""


@dataclass
class RoundtripResult:
    status: str = "NOT_PERFORMED"       # PASS | FAIL | PARTIAL | NOT_PERFORMED
    # Position statistics
    max_position_deviation_mm: float = 0.0
    mean_position_deviation_mm: float = 0.0
    rms_position_deviation_mm: float = 0.0
    # Mismatch counts
    mismatch_count: int = 0             # position mismatches (alias for position_mismatch_count)
    position_mismatch_count: int = 0
    feed_mismatch_count: int = 0
    tool_mismatch_count: int = 0
    wcs_mismatch_count: int = 0
    motion_type_mismatch_count: int = 0
    arc_mismatch_count: int = 0
    # Counts
    segment_count: int = 0
    matched_count: int = 0
    # Detail
    deviations: list[MotionDeviation] = field(default_factory=list)
    nc_text_line_count: int = 0
    parser_status: str = "NOT_PERFORMED"
    # Safety invariants
    provenance: str = "ROUNDTRIP_OFFLINE_ONLY"
    is_dispatchable: bool = False
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    limitations: list[str] = field(default_factory=list)


def _extract_ir_motions(program: NCProgram) -> list[dict]:
    """Extract motion elements from NCProgram IR blocks."""
    motions = []
    for block in program.blocks:
        for elem in block.elements:
            if elem.get("kind") == "motion":
                motions.append(elem.get("data", {}))
    return motions


def run_nc_roundtrip(inp: RoundtripInput) -> RoundtripResult:
    """Run NC roundtrip: render NCProgram → parse G-code text → compare.

    Uses modal-state NC parser (parse_nc_to_motions) for position extraction.
    Computes max/mean/RMS position deviation and feed/tool/WCS/motion-type/arc mismatches.

    ROUNDTRIP_OFFLINE_ONLY=YES
    IS_DISPATCHABLE=ALWAYS_FALSE
    NC_RECONSTRUCTED_GEOMETRY_FROM_PARSED_NC_ONLY=YES
    """
    result = RoundtripResult()
    result.is_dispatchable = False

    # Step 1: render NCProgram IR → G-code text
    render_result = render_nc_program(inp.program, inp.profile)
    result.nc_text_line_count = render_result.line_count

    # Early exit: check IR motion count before parsing
    ir_motions_early = _extract_ir_motions(inp.program)
    if not ir_motions_early:
        result.status = "NOT_PERFORMED"
        result.warnings.append("No motion elements in NCProgram IR")
        result.nc_text_line_count = render_result.line_count
        return result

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

    # Step 2: parse G-code text using modal-state parser.
    # ROUNDTRIP_INITIAL_POSITION_ASSUMED_ORIGIN=YES — the NC was generated from
    # a CAM IR that begins at machine origin; supply (0,0,0) to prevent the
    # first motion from being skipped due to UNKNOWN_INITIAL_POSITION_GUESSED=NO.
    # NC_RECONSTRUCTED_GEOMETRY_FROM_PARSED_NC_ONLY=YES
    parse_result = parse_nc_to_motions(
        nc_text, initial_x=0.0, initial_y=0.0, initial_z=0.0
    )
    result.parser_status = parse_result.status.value

    if parse_result.status == ParsedNCParserStatus.INVALID_PROGRAM:
        result.status = "FAIL"
        result.errors.append(f"PARSE_INVALID: {parse_result.limitations}")
        return result

    if parse_result.status == ParsedNCParserStatus.INSUFFICIENT_DATA:
        result.status = "NOT_PERFORMED"
        result.warnings.append("NC parser returned INSUFFICIENT_DATA — no motions parsed")
        result.limitations.extend(parse_result.limitations)
        return result

    nc_motions = parse_result.motions

    # Step 3: use IR motions already extracted above
    result.segment_count = len(ir_motions_early)

    if not nc_motions:
        result.status = "NOT_PERFORMED"
        result.warnings.append("NC parser produced no motion records")
        result.limitations.extend(parse_result.limitations)
        return result

    # Step 4: reconstruct NC 3D path
    nc_path = reconstruct_nc_path(nc_motions)

    # Step 5: compute CAM-vs-NC alignment diff
    diff = compute_cam_nc_diff(inp.program.blocks, nc_motions, nc_path.segments)

    # Step 6: map diff results to RoundtripResult fields
    result.max_position_deviation_mm = diff.max_position_deviation_mm
    result.mean_position_deviation_mm = diff.mean_position_deviation_mm
    result.rms_position_deviation_mm = diff.rms_position_deviation_mm
    result.matched_count = diff.matched_count
    result.position_mismatch_count = diff.position_mismatch_count
    result.mismatch_count = diff.position_mismatch_count  # alias
    result.feed_mismatch_count = diff.feed_mismatch_count
    result.tool_mismatch_count = diff.tool_mismatch_count
    result.wcs_mismatch_count = diff.wcs_mismatch_count
    result.motion_type_mismatch_count = diff.motion_type_mismatch_count
    result.arc_mismatch_count = diff.arc_mismatch_count
    result.limitations = diff.limitations + parse_result.limitations

    # Map to MotionDeviation list for backward compatibility
    deviations: list[MotionDeviation] = []
    for sd in diff.deviations:
        feed_dev = None
        if sd.cam_feed_mmpm is not None and sd.nc_feed_mmpm is not None:
            feed_dev = abs(sd.cam_feed_mmpm - sd.nc_feed_mmpm)
        deviations.append(MotionDeviation(
            segment_index=sd.cam_index,
            position_deviation_mm=sd.position_deviation_mm,
            feed_deviation_mmpm=feed_dev,
            is_cutting_match=sd.within_tolerance,
            feed_mismatch=sd.feed_mismatch,
            tool_mismatch=sd.tool_mismatch,
            wcs_mismatch=sd.wcs_mismatch,
            motion_type_mismatch=sd.motion_type_mismatch,
            arc_mismatch=sd.arc_mismatch,
            detail=sd.detail,
        ))
    result.deviations = deviations

    # Determine overall status
    # Count mismatch is a warning, not a fail (extra NC motions can be preamble/epilogue)
    if diff.compared_count == 0:
        result.status = "NOT_PERFORMED"
    elif (diff.position_mismatch_count == 0
            and diff.feed_mismatch_count == 0
            and diff.tool_mismatch_count == 0
            and diff.wcs_mismatch_count == 0
            and diff.motion_type_mismatch_count == 0
            and diff.arc_mismatch_count == 0):
        result.status = "PASS"
    elif diff.matched_count > 0:
        result.status = "PARTIAL"
    else:
        result.status = "FAIL"

    if parse_result.unknown_start_skipped_count > 0:
        result.warnings.append(
            f"NC_PARSER_SKIPPED={parse_result.unknown_start_skipped_count} "
            "motions with unknown start position."
        )
    if diff.cam_segment_count != diff.nc_segment_count:
        result.warnings.append(
            f"COUNT_MISMATCH: CAM={diff.cam_segment_count} NC={diff.nc_segment_count}. "
            f"Compared first {diff.compared_count} pairs."
        )

    result.is_dispatchable = False
    return result
