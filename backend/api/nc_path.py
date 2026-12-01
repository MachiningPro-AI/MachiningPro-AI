"""NC path evidence analysis API.

POST /api/nc-path/analyze  — parse NC text, return PathEvidence records
                             and optional feed/spindle validation summary.

Safety constants:
    NC_FILE_EXECUTED=NO
    NC_FEED_MOVE_EQUALS_CONFIRMED_CUTTING=NO
    ARC_AS_CHORD_APPROXIMATION=NO
    PRIVATE_PATH_IN_API_RESPONSE=NO    (source_name is user-supplied label, not a path)
    FALSE_CONTROLLER_COMPATIBILITY_CLAIM=NO
    FALSE_CUTTING_PATH_CLAIM=NO
    NC_FEED_AUTOMATICALLY_PROMOTED_TO_CUTTING_PATH=NO
    NC_COMMANDED_SPINDLE_SPEED_EQUALS_ACTUAL_RPM=NO
    NC_COMMANDED_FEED_EQUALS_ACTUAL_FEED=NO
    REFERENCE_RANGE_VALIDATION_IS_OPTIMIZATION=NO
    NC_PROGRAM_AUTOMATIC_OPERATION_CLASSIFICATION=NO
    MACHINE_FEED_LIMIT_VALIDATION_IMPLEMENTED=NO
"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from backend.api.cutting_parameters import _get_registry
from backend.compatibility.engine import (
    _HOLDERS,  # tool holders
    _MACHINES,
    _TOOLS,
)
from backend.interoperability.nc_motion import NcMotionResult, parse_nc_motion
from backend.nc.diff import compute_cam_nc_diff
from backend.nc.ir import NCBlock
from backend.nc.parser import ParsedNCParserStatus, parse_nc_to_motions
from backend.nc.reconstruct import reconstruct_nc_path
from backend.process_planning.engineering_review import (
    NCProgramEngineeringReview,
    build_engineering_review,
)
from backend.process_planning.nc_change_review import (
    NCProgramChangeReview,
    compare_engineering_reviews,
)
from backend.process_planning.nc_validation import (
    NCProgramValidationSummary,
    validate_nc_feed_spindle,
)
from backend.process_planning.path_evidence import (
    PathEvidence,
    feed_evidence_from_nc,
    rapid_evidence_from_nc,
)

router = APIRouter(prefix="/api/nc-path", tags=["nc-path"])

_MAX_NC_TEXT_CHARS = 4_000_000  # ~4 MB of text


class NcAnalyzeRequest(BaseModel):
    """Request body for NC motion analysis."""

    nc_text: str = Field(..., description="NC program text (not executed — data only).")

    # PRIVATE_PATH_IN_API_RESPONSE=NO — source_name is a display label only.
    source_name: str | None = Field(
        None,
        max_length=256,
        description="Safe display name for the source (filename only, no path).",
    )

    # Optional initial position. Supply (0, 0, 0) to declare origin start.
    initial_x: float | None = None
    initial_y: float | None = None
    initial_z: float | None = None

    # Optional context for feed/spindle validation (NC_FEED_SPINDLE_PROGRAM_VALIDATION_01)
    # NC_PROGRAM_AUTOMATIC_OPERATION_CLASSIFICATION=NO — caller must supply operation explicitly.
    machine_id: str | None = Field(
        None, description="Catalog machine ID for RPM limit check."
    )
    cutting_tool_id: str | None = Field(
        None, description="Catalog cutting tool ID for RPM limit and Vc/fz derivation."
    )
    tool_holder_id: str | None = Field(
        None, description="Catalog tool holder ID for RPM limit check."
    )
    operation: str | None = Field(
        None,
        description=(
            "Explicit operation type (e.g. MILLING, DRILLING). "
            "NC_PROGRAM_AUTOMATIC_OPERATION_CLASSIFICATION=NO — never inferred from NC."
        ),
    )
    material_iso_group: str | None = Field(
        None, description="ISO material group (P, M, K, N, S, H) for reference range lookup."
    )
    # NC_PROGRAM_TRACEABILITY_AND_AUDIT_01 — optional pass-through fields
    review_id: str | None = Field(
        None,
        max_length=64,
        description="Client-generated UUID v4 for traceability correlation (optional).",
    )
    process_step_id: str | None = Field(
        None,
        max_length=128,
        description="Process plan step ID for process mapping traceability (optional).",
    )


class NcAnalyzeResponse(BaseModel):
    """NC motion analysis result with PathEvidence records and validation summary."""

    feed_evidence: PathEvidence
    rapid_evidence: PathEvidence
    motion_result: NcMotionResult

    # Feed/spindle validation summary (NC_FEED_SPINDLE_PROGRAM_VALIDATION_01)
    # PATH_EVIDENCE_SHOULD_CARRY_VALIDATION_RESULTS=NO — separate model.
    validation_summary: NCProgramValidationSummary

    # Engineering review (NC_PROGRAM_ENGINEERING_REVIEW_01)
    # ENGINEERING_REVIEW_MODEL_IMPLEMENTED=YES
    # VALIDATION_SUMMARY_REMAINS_SEPARATE=YES
    # API_BACKWARD_COMPATIBILITY_PRESERVED=YES — optional field addition
    engineering_review: NCProgramEngineeringReview | None = None

    # Immutable safety flags — always constant; present for explicit audit
    nc_feed_move_equals_confirmed_cutting: bool = False
    arc_chord_approximation_used: bool = False
    nc_file_executed: bool = False
    nc_feed_automatically_promoted_to_cutting_path: bool = False
    nc_commanded_spindle_speed_equals_actual_rpm: bool = False
    nc_commanded_feed_equals_actual_feed: bool = False


@router.post("/analyze", response_model=NcAnalyzeResponse)
def analyze_nc_path(req: NcAnalyzeRequest) -> NcAnalyzeResponse:
    """
    Parse NC program text and extract deterministic motion distances
    and optional feed/spindle validation.

    Returns:
    - feed_evidence: sum of G1 (feed) linear motion (semantic_type=FEED_MOTION)
    - rapid_evidence: sum of G0 (rapid) linear motion (semantic_type=RAPID_MOTION)
    - validation_summary: feed mode, spindle state, RPM limit checks, Vc/fz/feed-rev

    Constraints:
        NC_FILE_EXECUTED=NO — text is parsed as data only; never executed.
        NC_FEED_MOVE_EQUALS_CONFIRMED_CUTTING=NO
        ARC_AS_CHORD_APPROXIMATION=NO
        NC_FEED_AUTOMATICALLY_PROMOTED_TO_CUTTING_PATH=NO
        NC_COMMANDED_SPINDLE_SPEED_EQUALS_ACTUAL_RPM=NO
        NC_COMMANDED_FEED_EQUALS_ACTUAL_FEED=NO
        REFERENCE_RANGE_VALIDATION_IS_OPTIMIZATION=NO
        NC_PROGRAM_AUTOMATIC_OPERATION_CLASSIFICATION=NO
        MACHINE_FEED_LIMIT_VALIDATION_IMPLEMENTED=NO
        PRIVATE_PATH_IN_API_RESPONSE=NO
    """
    if not req.nc_text or not req.nc_text.strip():
        raise HTTPException(status_code=422, detail="nc_text must not be empty")

    if len(req.nc_text) > _MAX_NC_TEXT_CHARS:
        raise HTTPException(
            status_code=422,
            detail=f"nc_text exceeds maximum size ({_MAX_NC_TEXT_CHARS} characters)",
        )

    # PRIVATE_PATH_IN_API_RESPONSE=NO — reject absolute path patterns in source_name
    if req.source_name:
        name = req.source_name
        if (
            name.startswith("/")
            or (len(name) >= 2 and name[1] == ":")
            or "\\" in name
            or "/../" in name
            or name.startswith("../")
        ):
            raise HTTPException(
                status_code=422,
                detail="source_name must be a filename only, not an absolute path.",
            )

    result: NcMotionResult = parse_nc_motion(
        req.nc_text,
        initial_x=req.initial_x,
        initial_y=req.initial_y,
        initial_z=req.initial_z,
    )

    feed_ev = feed_evidence_from_nc(result, source_name_safe=req.source_name)
    rapid_ev = rapid_evidence_from_nc(result, source_name_safe=req.source_name)

    # -----------------------------------------------------------------------
    # Resolve catalog context for validation
    # -----------------------------------------------------------------------
    machine_spindle_max_rpm: int | None = None
    tool_max_rpm: int | None = None
    tool_cutting_diameter_mm: float | None = None
    tool_number_of_flutes: int | None = None
    holder_max_rpm: int | None = None

    if req.machine_id and req.machine_id in _MACHINES:
        machine_spindle_max_rpm = _MACHINES[req.machine_id].spindle_max_rpm

    if req.cutting_tool_id and req.cutting_tool_id in _TOOLS:
        t = _TOOLS[req.cutting_tool_id]
        tool_max_rpm = t.max_rpm
        tool_cutting_diameter_mm = t.cutting_diameter_mm
        tool_number_of_flutes = t.number_of_flutes

    if req.tool_holder_id and req.tool_holder_id in _HOLDERS:
        holder_max_rpm = _HOLDERS[req.tool_holder_id].max_rpm

    registry = _get_registry()

    validation = validate_nc_feed_spindle(
        result,
        machine_spindle_max_rpm=machine_spindle_max_rpm,
        machine_id=req.machine_id,
        tool_max_rpm=tool_max_rpm,
        tool_cutting_diameter_mm=tool_cutting_diameter_mm,
        tool_number_of_flutes=tool_number_of_flutes,
        tool_id=req.cutting_tool_id,
        holder_max_rpm=holder_max_rpm,
        holder_id=req.tool_holder_id,
        operation_type=req.operation,
        material_iso_group=req.material_iso_group,
        cutting_param_registry=registry,
    )

    # -----------------------------------------------------------------------
    # Engineering review synthesis (NC_PROGRAM_ENGINEERING_REVIEW_01)
    # NC_PARSE_RESULT_REUSED=YES, PATH_EVIDENCE_REUSED=YES
    # NC_VALIDATION_SUMMARY_REUSED=YES, FEED_SPINDLE_VALIDATION_DUPLICATED=NO
    # -----------------------------------------------------------------------
    machine_display: str | None = None
    cutting_tool_display: str | None = None
    tool_holder_display: str | None = None
    if req.machine_id and req.machine_id in _MACHINES:
        m = _MACHINES[req.machine_id]
        machine_display = f"{m.manufacturer} {m.model}"
    if req.cutting_tool_id and req.cutting_tool_id in _TOOLS:
        t = _TOOLS[req.cutting_tool_id]
        cutting_tool_display = f"{t.manufacturer} {t.product_name}"
    if req.tool_holder_id and req.tool_holder_id in _HOLDERS:
        h = _HOLDERS[req.tool_holder_id]
        tool_holder_display = f"{h.manufacturer} {h.product_name}"

    engineering_review = build_engineering_review(
        result,
        feed_ev,
        rapid_ev,
        validation,
        source_name_safe=req.source_name,
        machine_id=req.machine_id,
        machine_spindle_max_rpm=machine_spindle_max_rpm,
        machine_display=machine_display,
        cutting_tool_id=req.cutting_tool_id,
        tool_max_rpm=tool_max_rpm,
        cutting_tool_display=cutting_tool_display,
        tool_holder_id=req.tool_holder_id,
        holder_max_rpm=holder_max_rpm,
        tool_holder_display=tool_holder_display,
        operation_association=req.operation,
        # NC_PROGRAM_TRACEABILITY_AND_AUDIT_01
        nc_text=req.nc_text,
        review_id=req.review_id,
        process_step_id=req.process_step_id,
        material_iso_group=req.material_iso_group,
    )

    return NcAnalyzeResponse(
        feed_evidence=feed_ev,
        rapid_evidence=rapid_ev,
        motion_result=result,
        validation_summary=validation,
        engineering_review=engineering_review,
        nc_feed_move_equals_confirmed_cutting=False,
        arc_chord_approximation_used=False,
        nc_file_executed=False,
        nc_feed_automatically_promoted_to_cutting_path=False,
        nc_commanded_spindle_speed_equals_actual_rpm=False,
        nc_commanded_feed_equals_actual_feed=False,
    )


# ---------------------------------------------------------------------------
# NC Change Review — POST /api/nc-path/change-review
# NC_PROGRAM_CHANGE_MANAGEMENT_01
# ---------------------------------------------------------------------------

_MAX_SNAPSHOT_TEXT_CHARS = 2_000_000


class NcChangeReviewRequest(BaseModel):
    """Request to compare two NCProgramEngineeringReview snapshots.

    EXISTING_ANALYZE_CONTRACT_BROKEN=NO — separate endpoint.
    FALSE_CHANGE_APPROVAL_CLAIM=NO
    FALSE_SAFE_CHANGE_CLAIM=NO
    NC_CHANGE_REVIEW_IS_NOT_APPROVAL=YES
    """

    baseline_review: NCProgramEngineeringReview = Field(
        ..., description="Prior NCProgramEngineeringReview (baseline)."
    )
    current_review: NCProgramEngineeringReview = Field(
        ..., description="Current NCProgramEngineeringReview."
    )
    # Optional raw NC texts for block-level diff
    nc_text_baseline: str | None = Field(
        None,
        max_length=_MAX_SNAPSHOT_TEXT_CHARS,
        description="Raw baseline NC text for block diff (optional).",
    )
    nc_text_current: str | None = Field(
        None,
        max_length=_MAX_SNAPSHOT_TEXT_CHARS,
        description="Raw current NC text for block diff (optional).",
    )
    change_review_id: str | None = Field(
        None,
        max_length=64,
        description="Client-supplied UUID v4 (generated if absent).",
    )


@router.post("/change-review", response_model=NCProgramChangeReview)
def nc_change_review(req: NcChangeReviewRequest) -> NCProgramChangeReview:
    """
    Compare two NCProgramEngineeringReview snapshots and return a change review.

    NC_PROGRAM_CHANGE_MANAGEMENT_01
    CENTRAL_CHANGE_COMPARISON_ENGINE_IMPLEMENTED=YES
    EXISTING_ANALYZE_CONTRACT_BROKEN=NO
    NC_CHANGE_REVIEW_IS_NOT_APPROVAL=YES
    FALSE_CHANGE_APPROVAL_CLAIM=NO
    FALSE_SAFE_CHANGE_CLAIM=NO
    FALSE_CONTROLLER_CERTIFICATION_CLAIM=NO
    PROGRAMMED_MOTION_DELTA_EQUALS_EXECUTED_MOTION_DELTA=NO
    COMMANDED_FEED_DELTA_EQUALS_ACTUAL_FEED_DELTA=NO
    COMMANDED_RPM_DELTA_EQUALS_ACTUAL_RPM_DELTA=NO
    T_WORD_CHANGE_EQUALS_CONFIRMED_TOOL_CHANGE=NO
    PARTIAL_CYCLE_TIME_DELTA_EXPORTED_AS_TOTAL_DELTA=NO
    PRIVATE_LOCAL_PATH_VISIBLE=NO
    RAW_NC_LOGGED_IN_CHANGE_EVENT=NO
    """
    # Validate raw NC texts if supplied
    for label, text in [("nc_text_baseline", req.nc_text_baseline),
                         ("nc_text_current", req.nc_text_current)]:
        if text is not None and len(text) > _MAX_SNAPSHOT_TEXT_CHARS:
            raise HTTPException(
                status_code=422,
                detail=f"{label} exceeds maximum size ({_MAX_SNAPSHOT_TEXT_CHARS} characters)",
            )

    return compare_engineering_reviews(
        baseline=req.baseline_review,
        current=req.current_review,
        nc_text_baseline=req.nc_text_baseline,
        nc_text_current=req.nc_text_current,
        change_review_id=req.change_review_id,
    )


# ---------------------------------------------------------------------------
# NC 3D Reconstruction and CAM/NC Overlay  (beta.8)
# POST /api/nc-path/reconstruct-and-diff
#
# Safety:
#   IS_DISPATCHABLE=ALWAYS_FALSE
#   NC_RECONSTRUCTED_GEOMETRY_FROM_PARSED_NC_ONLY=YES
#   NC_FILE_EXECUTED=NO
#   NC_VERIFICATION_CAN_APPROVE_PRODUCTION=NO
# ---------------------------------------------------------------------------

class CamSegmentIn(BaseModel):
    """One CAM segment as supplied by the client for CAM-vs-NC diff.

    Matches the NCMotion field names. Used to reconstruct a minimal
    NCBlock list so compute_cam_nc_diff can be called.
    """
    motion_type: str = "FEED_LINEAR"
    x: float = 0.0
    y: float = 0.0
    z: float = 0.0
    feed_rate: float | None = None
    tool_number: int | None = None
    wcs_ref: str | None = None
    # arc offsets (optional)
    i: float | None = None
    j: float | None = None
    k: float | None = None


class NcReconstructRequest(BaseModel):
    """Request body for NC 3D reconstruction and optional CAM/NC diff.

    nc_text: rendered G-code (not executed — data only)
    cam_segments: optional ordered list of CAM motion segments for diff
    initial_x/y/z: machine start position (default 0,0,0 — rendered NC origin)
    """
    nc_text: str = Field(..., description="Rendered G-code text (not executed — data only).")
    cam_segments: list[CamSegmentIn] | None = Field(
        None,
        description="Optional CAM motion segments in order for CAM-vs-NC diff.",
    )
    initial_x: float = 0.0
    initial_y: float = 0.0
    initial_z: float = 0.0


class NcSegmentOut(BaseModel):
    """Serialized ReconstructedNCSegment."""
    sequence: int
    nc_line: int
    source_text: str
    motion_code: str
    is_rapid: bool
    is_arc: bool
    start: list[float]       # [x, y, z]
    end: list[float]         # [x, y, z]
    arc_center: list[float] | None
    arc_radius: float | None
    arc_plane: str | None
    arc_fidelity: str | None
    feed_mmpm: float | None
    tool_id_raw: str | None
    wcs: str | None
    provenance: str
    # Deviation info (populated when diff available)
    position_deviation_mm: float | None = None
    within_tolerance: bool | None = None
    feed_mismatch: bool = False
    tool_mismatch: bool = False
    wcs_mismatch: bool = False
    motion_type_mismatch: bool = False
    arc_mismatch: bool = False


class WcsChangeOut(BaseModel):
    sequence: int
    nc_line: int
    from_wcs: str | None
    to_wcs: str


class NcDiffSummaryOut(BaseModel):
    cam_segment_count: int
    nc_segment_count: int
    compared_count: int
    matched_count: int
    max_position_deviation_mm: float
    mean_position_deviation_mm: float
    rms_position_deviation_mm: float
    position_mismatch_count: int
    feed_mismatch_count: int
    tool_mismatch_count: int
    wcs_mismatch_count: int
    motion_type_mismatch_count: int
    arc_mismatch_count: int
    position_tolerance_mm: float
    status: str
    limitations: list[str]
    # Safety — always False
    is_dispatchable: bool = False
    cam_nc_diff_equals_machine_verification: bool = False


class NcReconstructResponse(BaseModel):
    """Response: reconstructed NC path + optional CAM/NC diff.

    Safety:
        IS_DISPATCHABLE=ALWAYS_FALSE
        NC_RECONSTRUCTED_GEOMETRY_FROM_PARSED_NC_ONLY=YES
        NC_FILE_EXECUTED=NO
        NC_VERIFICATION_CAN_APPROVE_PRODUCTION=NO
    """
    nc_segments: list[NcSegmentOut]
    diff: NcDiffSummaryOut | None
    wcs_changes: list[WcsChangeOut]
    wcs_change_count: int
    parser_status: str
    nc_text_line_count: int
    total_segment_count: int
    arc_segment_count: int
    limitations: list[str]
    # Safety — immutable (HARD RULE 3: none of these may ever be True)
    is_dispatchable: bool = False
    nc_file_executed: bool = False
    nc_reconstructed_geometry_from_parsed_nc_only: bool = True
    nc_verification_can_approve_production: bool = False
    nc_verification_can_release_production: bool = False
    nc_program_can_dispatch_cnc: bool = False
    real_machine_write_found: bool = False


@router.post("/reconstruct-and-diff", response_model=NcReconstructResponse)
def nc_reconstruct_and_diff(req: NcReconstructRequest) -> NcReconstructResponse:
    """Parse NC text into 3D reconstructed path with optional CAM/NC diff.

    Runs modal-state NC parser → 3D reconstruction → CAM/NC alignment diff.
    Returns per-segment geometry, deviation metrics, and WCS change list.

    Safety invariants (always enforced — never overridable):
        IS_DISPATCHABLE=ALWAYS_FALSE
        NC_RECONSTRUCTED_GEOMETRY_FROM_PARSED_NC_ONLY=YES
        NC_FILE_EXECUTED=NO
        NC_VERIFICATION_CAN_APPROVE_PRODUCTION=NO
        REAL_MACHINE_WRITE_FOUND=NO
    """
    if len(req.nc_text) > _MAX_NC_TEXT_CHARS:
        raise HTTPException(status_code=422, detail="nc_text exceeds maximum size")

    # Step 1: parse NC text with modal-state parser
    parse_result = parse_nc_to_motions(
        req.nc_text,
        initial_x=req.initial_x,
        initial_y=req.initial_y,
        initial_z=req.initial_z,
    )

    nc_text_line_count = len(req.nc_text.splitlines())
    limitations: list[str] = list(parse_result.limitations)

    if parse_result.status == ParsedNCParserStatus.INVALID_PROGRAM:
        return NcReconstructResponse(
            nc_segments=[],
            diff=None,
            wcs_changes=[],
            wcs_change_count=0,
            parser_status=parse_result.status.value,
            nc_text_line_count=nc_text_line_count,
            total_segment_count=0,
            arc_segment_count=0,
            limitations=limitations,
        )

    nc_motions = parse_result.motions

    # Step 2: reconstruct 3D path
    nc_path = reconstruct_nc_path(nc_motions)

    # Step 3: optional CAM/NC diff
    diff_summary: NcDiffSummaryOut | None = None
    deviation_index: dict[int, object] = {}

    if req.cam_segments:
        # Build minimal NCBlock list from supplied CAM segments.
        # compute_cam_nc_diff reads block.elements dicts directly —
        # one motion element per block is the simplest valid structure.
        ir_blocks: list[NCBlock] = []
        for seg in req.cam_segments:
            elem = {"kind": "motion", "data": {
                "motion_type": seg.motion_type,
                "x": seg.x, "y": seg.y, "z": seg.z,
                "feed_rate": seg.feed_rate,
                "tool_number": seg.tool_number,
                "wcs_ref": seg.wcs_ref,
                "i": seg.i, "j": seg.j, "k": seg.k,
            }}
            ir_blocks.append(NCBlock(elements=[elem]))

        diff = compute_cam_nc_diff(ir_blocks, nc_motions, nc_path.segments)
        limitations = list(set(limitations + diff.limitations))

        # Build deviation lookup by nc_index (0-based)
        for dev in diff.deviations:
            deviation_index[dev.nc_index] = dev

        diff_summary = NcDiffSummaryOut(
            cam_segment_count=diff.cam_segment_count,
            nc_segment_count=diff.nc_segment_count,
            compared_count=diff.compared_count,
            matched_count=diff.matched_count,
            max_position_deviation_mm=diff.max_position_deviation_mm,
            mean_position_deviation_mm=diff.mean_position_deviation_mm,
            rms_position_deviation_mm=diff.rms_position_deviation_mm,
            position_mismatch_count=diff.position_mismatch_count,
            feed_mismatch_count=diff.feed_mismatch_count,
            tool_mismatch_count=diff.tool_mismatch_count,
            wcs_mismatch_count=diff.wcs_mismatch_count,
            motion_type_mismatch_count=diff.motion_type_mismatch_count,
            arc_mismatch_count=diff.arc_mismatch_count,
            position_tolerance_mm=diff.position_tolerance_mm,
            status=diff.status,
            limitations=diff.limitations,
        )

    # Step 4: build NC segment output with deviation info
    nc_segs_out: list[NcSegmentOut] = []
    for seg in nc_path.segments:
        dev = deviation_index.get(seg.sequence - 1)  # 0-based nc_index
        nc_segs_out.append(NcSegmentOut(
            sequence=seg.sequence,
            nc_line=seg.nc_line,
            source_text=seg.source_text,
            motion_code=seg.motion_code,
            is_rapid=seg.is_rapid,
            is_arc=seg.is_arc,
            start=list(seg.start),
            end=list(seg.end),
            arc_center=list(seg.arc_center) if seg.arc_center else None,
            arc_radius=seg.arc_radius,
            arc_plane=seg.arc_plane,
            arc_fidelity=seg.arc_fidelity,
            feed_mmpm=seg.feed_mmpm,
            tool_id_raw=seg.tool_id_raw,
            wcs=seg.wcs,
            provenance=seg.provenance,
            position_deviation_mm=dev.position_deviation_mm if dev else None,
            within_tolerance=dev.within_tolerance if dev else None,
            feed_mismatch=dev.feed_mismatch if dev else False,
            tool_mismatch=dev.tool_mismatch if dev else False,
            wcs_mismatch=dev.wcs_mismatch if dev else False,
            motion_type_mismatch=dev.motion_type_mismatch if dev else False,
            arc_mismatch=dev.arc_mismatch if dev else False,
        ))

    # Step 5: WCS change tracking — detect transitions in wcs field
    wcs_changes: list[WcsChangeOut] = []
    prev_wcs: str | None = None
    for seg in nc_path.segments:
        if seg.wcs is not None and seg.wcs != prev_wcs:
            wcs_changes.append(WcsChangeOut(
                sequence=seg.sequence,
                nc_line=seg.nc_line,
                from_wcs=prev_wcs,
                to_wcs=seg.wcs,
            ))
            prev_wcs = seg.wcs

    return NcReconstructResponse(
        nc_segments=nc_segs_out,
        diff=diff_summary,
        wcs_changes=wcs_changes,
        wcs_change_count=len(wcs_changes),
        parser_status=parse_result.status.value,
        nc_text_line_count=nc_text_line_count,
        total_segment_count=len(nc_path.segments),
        arc_segment_count=sum(1 for s in nc_path.segments if s.is_arc),
        limitations=limitations,
    )
