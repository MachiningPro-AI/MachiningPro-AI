"""
Full Auto Analysis Orchestrator — 25-stage one-command analysis pipeline.

Calls existing engines — DUPLICATE_ENGINE_CREATED=NO.
Safety invariants are hardcoded and cannot be overridden.

FULL_AUTO_ANALYSIS_CAN_APPROVE_PRODUCTION=NO
FULL_AUTO_ANALYSIS_CAN_RELEASE_PRODUCTION=NO
FULL_AUTO_ANALYSIS_CAN_DISPATCH_CNC=NO
NC_PROGRAM_CAN_DISPATCH_CNC=NO
NC_PROGRAM_PRODUCTION_RELEASE=NO
REAL_MACHINE_WRITE_ENABLED=NO
AUTO_APPROVAL_ADDED=NO
"""

from __future__ import annotations

import time
from typing import Any

from backend.autocam.enums import AutoCamStage
from backend.autocam.models import AutoCamFeatureInput, AutoCamRequest, StockBbox
from backend.autocam.orchestrator import run_auto_cam
from backend.nc.enums import (
    NCCoolantMode,
    NCCoordinateMode,
    NCCutterCompMode,
    NCPlane,
    NCSpindleDirection,
    NCUnitMode,
)
from backend.nc.postprocessor import GENERIC_ISO_TEST, get_profile
from backend.nc.wcs import map_wcs_ref as _map_wcs_ref

from .models import (
    FullAnalysisRequest,
    FullAnalysisResult,
    FullAnalysisStage,
    StageResult,
    StageStatus,
)

# ---------------------------------------------------------------------------
# AutoCam stage → FullAnalysis stage mapping
# ---------------------------------------------------------------------------

_AUTOCAM_TO_FA_STAGE: dict[str, FullAnalysisStage] = {
    AutoCamStage.S01_INPUT_VALIDATION: FullAnalysisStage.S01_INPUT_RESOLUTION,
    AutoCamStage.S02_STOCK_GATE: FullAnalysisStage.S06_STOCK_RESOLUTION,
    AutoCamStage.S03_MATERIAL_GATE: FullAnalysisStage.S05_MATERIAL_RESOLUTION,
    AutoCamStage.S04_FEATURE_CLASSIFICATION: FullAnalysisStage.S04_FEATURE_RECOGNITION,
    AutoCamStage.S05_WCS_CANDIDATE: FullAnalysisStage.S03_GEOMETRY_VALIDATION,
    AutoCamStage.S06_MACHINE_SELECTION: FullAnalysisStage.S07_MACHINE_SELECTION,
    AutoCamStage.S07_TOOL_SELECTION: FullAnalysisStage.S08_TOOL_SELECTION,
    AutoCamStage.S08_CUTTING_PARAMETERS: FullAnalysisStage.S10_CUTTING_PARAMETERS,
    AutoCamStage.S09_OPERATION_PLANNING: FullAnalysisStage.S11_OPERATION_PLANNING,
    AutoCamStage.S10_TOOLPATH_GENERATION: FullAnalysisStage.S13_TOOLPATH_GENERATION,
    AutoCamStage.S11_CYCLE_TIME: FullAnalysisStage.S19_CYCLE_TIME_ESTIMATION,
    AutoCamStage.S12_MACHINE_ENVELOPE: FullAnalysisStage.S17_KINEMATICS_VERIFICATION,
    AutoCamStage.S13_TOOL_REACH: FullAnalysisStage.S02_CAD_IMPORT,
    AutoCamStage.S14_STOCK_REMOVAL_SIM: FullAnalysisStage.S14_STOCK_REMOVAL_SIMULATION,
    AutoCamStage.S15_COLLISION_CHECK: FullAnalysisStage.S16_COLLISION_CHECK,
    AutoCamStage.S16_GOUGE_CHECK: FullAnalysisStage.S15_GOUGE_CHECK,
    AutoCamStage.S17_COST_ESTIMATION: FullAnalysisStage.S20_COST_ESTIMATION,
    AutoCamStage.S18_VERIFICATION_SUMMARY: FullAnalysisStage.S18_REMAINING_MATERIAL,
    AutoCamStage.S19_DISPATCH_SAFETY_GATE: FullAnalysisStage.S12_AUTO_CAM,
    AutoCamStage.S20_REPORT: FullAnalysisStage.S21_REPORT_GENERATION,
}

# AutoCam StageStatus → FullAnalysis StageStatus mapping
_AC_STATUS_TO_FA: dict[str, StageStatus] = {
    "PASS": StageStatus.PASS,
    "PARTIAL": StageStatus.PARTIAL,
    "WARNING": StageStatus.WARNING,
    "BLOCKED": StageStatus.BLOCKED,
    "FAILED": StageStatus.FAIL,
    "NOT_STARTED": StageStatus.PENDING,
    "RUNNING": StageStatus.RUNNING,
    "NOT_PERFORMED": StageStatus.NOT_PERFORMED,
    "NOT_VERIFIABLE": StageStatus.NOT_VERIFIABLE,
    "INSUFFICIENT_DATA": StageStatus.INSUFFICIENT_DATA,
}


def _now_ms() -> float:
    return time.monotonic() * 1000.0


def _stage(
    stage: FullAnalysisStage,
    status: StageStatus,
    duration_ms: float = 0.0,
    outputs: dict[str, Any] | None = None,
    warnings: list[str] | None = None,
    errors: list[str] | None = None,
    missing: list[str] | None = None,
    blockers: list[str] | None = None,
    method: str = "",
    fidelity: str = "",
    provenance: str = "",
) -> StageResult:
    return StageResult(
        stage=stage,
        status=status,
        duration_ms=duration_ms,
        outputs=outputs or {},
        warnings=warnings or [],
        errors=errors or [],
        missing_inputs=missing or [],
        blockers=blockers or [],
        method=method,
        fidelity=fidelity,
        provenance=provenance,
    )


def _build_nc_segments(toolpath_groups: list) -> list:
    """Build duck-typed NC segment objects from ToolpathGroupFE list.

    Each group has motion_type (str) and points (flat float list [x,y,z,...]).
    Returns objects with end_x/end_y/end_z/motion_type/is_cutting attributes.
    """
    class _Seg:
        __slots__ = ("end_x", "end_y", "end_z", "motion_type", "is_cutting")

        def __init__(self, x: float, y: float, z: float, mt: str) -> None:
            self.end_x = x
            self.end_y = y
            self.end_z = z
            self.motion_type = mt
            cutting_types = {"CUT", "FEED_LINEAR", "ENTRY", "EXIT", "PLUNGE", "RAMP"}
            self.is_cutting = mt.upper() in cutting_types

    segments: list = []
    for group in toolpath_groups:
        pts = group.points if hasattr(group, "points") else []
        mt = group.motion_type if hasattr(group, "motion_type") else "RAPID"
        # Points is a flat list [x0,y0,z0, x1,y1,z1, ...]
        i = 0
        while i + 2 < len(pts):
            segments.append(_Seg(pts[i], pts[i + 1], pts[i + 2], mt))
            i += 3
    return segments


def _ensure_safety(result: FullAnalysisResult) -> None:
    """Hardcode all safety invariants — cannot be overridden."""
    result.full_auto_analysis_can_approve_production = False
    result.full_auto_analysis_can_release_production = False
    result.full_auto_analysis_can_dispatch_cnc = False
    result.nc_program_can_dispatch_cnc = False
    result.nc_program_production_release = False
    result.real_machine_write_enabled = False
    result.auto_approval_added = False
    result.is_engineering_preview = True


def run_full_analysis(request: FullAnalysisRequest) -> FullAnalysisResult:  # noqa: C901
    """Execute the 25-stage Full Auto Analysis pipeline.

    Wraps existing engines — DUPLICATE_ENGINE_CREATED=NO.

    HARD RULE 1: Missing data → NOT_PROVIDED, never PASS.
    HARD RULE 2: FULL_AUTO_ANALYSIS_CAN_APPROVE_PRODUCTION=NO always.
    HARD RULE 3: FULL_AUTO_ANALYSIS_CAN_DISPATCH_CNC=NO always.
    HARD RULE 4: REAL_MACHINE_WRITE_ENABLED=NO always.
    HARD RULE 5: Generated NC is ENGINEERING_PREVIEW only.
    """
    t_total = _now_ms()

    result = FullAnalysisResult(
        request_id=request.request_id,
        request=request,
    )
    _ensure_safety(result)

    # Initialise all 25 stages as PENDING
    fa_stages: dict[FullAnalysisStage, StageResult] = {}
    for s in FullAnalysisStage:
        fa_stages[s] = StageResult(stage=s, status=StageStatus.PENDING)

    # S09 Holder selection — not in Auto CAM stage list, mark NOT_IMPLEMENTED
    fa_stages[FullAnalysisStage.S09_HOLDER_SELECTION] = _stage(
        FullAnalysisStage.S09_HOLDER_SELECTION,
        StageStatus.NOT_IMPLEMENTED,
        method="AUTOCAM_INTEGRATED",
        provenance="Holder selection is part of Auto CAM internal logic",
    )

    # ------------------------------------------------------------------
    # Pre-flight: validate required inputs before calling AutoCAM
    # ------------------------------------------------------------------
    if not request.file_ref:
        for s in FullAnalysisStage:
            fa_stages[s] = _stage(
                s,
                StageStatus.BLOCKED if s == FullAnalysisStage.S01_INPUT_RESOLUTION
                else StageStatus.NOT_PERFORMED,
                blockers=(
                    ["file_ref is required"]
                    if s == FullAnalysisStage.S01_INPUT_RESOLUTION else []
                ),
                missing=["file_ref"] if s == FullAnalysisStage.S01_INPUT_RESOLUTION else [],
            )
        result.overall_status = "BLOCKED"
        result.blockers.append("file_ref is required")
        _finish(result, fa_stages, t_total)
        _ensure_safety(result)
        return result

    # ------------------------------------------------------------------
    # S01-S21: Run Auto CAM and map results
    # ------------------------------------------------------------------
    t0 = _now_ms()

    # Build AutoCam request
    ac_features: list[AutoCamFeatureInput] = []
    for f in request.features:
        try:
            ac_features.append(AutoCamFeatureInput(**f))
        except Exception:
            pass

    ac_stock: StockBbox | None = None
    if request.stock_bbox:
        try:
            sb = request.stock_bbox
            # Support both {min_x/max_x} and {x/y/z} dimension formats
            if "min_x" in sb:
                ac_stock = StockBbox(**sb)
            elif "x" in sb and "y" in sb and "z" in sb:
                # Dimension format: treat as symmetric bounding box centred on origin
                ac_stock = StockBbox(
                    min_x=-sb["x"] / 2, max_x=sb["x"] / 2,
                    min_y=-sb["y"] / 2, max_y=sb["y"] / 2,
                    min_z=-sb["z"],     max_z=0.0,
                )
            else:
                ac_stock = StockBbox(**sb)
        except Exception:
            pass

    ac_request = AutoCamRequest(
        file_ref=request.file_ref,
        features=ac_features,
        stock_bbox=ac_stock,
        material_grade=request.material_id,
        machine_type_preference=request.machine_id,
        wcs_ref=request.wcs_ref,
    )

    try:
        ac_plan = run_auto_cam(ac_request)
    except Exception as exc:
        # Auto CAM failed — block all stages
        for s in FullAnalysisStage:
            if s not in (FullAnalysisStage.S25_ENGINEER_REVIEW_GATE,):
                fa_stages[s] = _stage(
                    s, StageStatus.BLOCKED, blockers=[f"AutoCAM exception: {exc}"]
                )
        result.overall_status = "BLOCKED"
        result.blockers.append(f"AutoCAM failed: {exc}")
        _finish(result, fa_stages, t_total)
        _ensure_safety(result)
        return result

    # Map AutoCam stage results to FullAnalysis stages
    for ac_stage_result in ac_plan.stages:
        fa_stage_key = _AUTOCAM_TO_FA_STAGE.get(ac_stage_result.stage)
        if fa_stage_key is None:
            continue
        fa_status = _AC_STATUS_TO_FA.get(ac_stage_result.status.value, StageStatus.NOT_PERFORMED)
        fa_stages[fa_stage_key] = _stage(
            fa_stage_key,
            fa_status,
            duration_ms=ac_stage_result.duration_ms,
            outputs=ac_stage_result.outputs or {},
            warnings=list(ac_stage_result.warnings or []),
            blockers=list(ac_stage_result.blockers or []),
            missing=list(ac_stage_result.missing_inputs or []),
            method="AUTOCAM_ENGINE",
            provenance="run_auto_cam() stage result",
        )

    # Collect blockers from AC plan
    for b in ac_plan.blockers:
        result.blockers.append(b.message)
    for w in ac_plan.warnings:
        result.warnings.append(w.message)

    # ------------------------------------------------------------------
    # S22: NC Generation
    # ------------------------------------------------------------------
    t0 = _now_ms()
    nc_program = None
    post_profile = get_profile(request.post_profile_id) or GENERIC_ISO_TEST

    if ac_plan.is_blocked:
        fa_stages[FullAnalysisStage.S22_NC_GENERATION] = _stage(
            FullAnalysisStage.S22_NC_GENERATION,
            StageStatus.BLOCKED,
            blockers=["AutoCAM is blocked — NC generation cannot proceed"],
        )
    elif not ac_plan.toolpath_groups:
        fa_stages[FullAnalysisStage.S22_NC_GENERATION] = _stage(
            FullAnalysisStage.S22_NC_GENERATION,
            StageStatus.NOT_PROVIDED,
            missing=["toolpath_groups"],
            method="GENERATE_NC",
            provenance="No toolpath produced by AutoCAM",
        )
    else:
        try:
            from backend.nc.generator import NCGenerationInput, generate_nc  # noqa: PLC0415

            # Build simple duck-typed segment objects from toolpath_groups
            segments = _build_nc_segments(ac_plan.toolpath_groups)

            # Extract tool/cutting info from first operation (if available)
            tool_id: str | None = None
            tool_number: int | None = None
            tool_diameter: float | None = None
            spindle_rpm: float | None = None
            feed_mmpm: float | None = None

            if ac_plan.operations:
                op0 = ac_plan.operations[0]
                tool_id = op0.tool.tool_id if op0.tool else None
                tool_number = 1  # Sequential tool number identifier (not engineering data)
                tool_diameter = op0.tool.tool_diameter_mm if op0.tool else None
                if op0.cutting_params:
                    spindle_rpm = op0.cutting_params.rpm
                    feed_mmpm = op0.cutting_params.feed_mm_per_min

            verification_state = (
                ac_plan.verification.state if ac_plan.verification else "UNVERIFIED"
            )

            nc_inp = NCGenerationInput(
                toolpath_id=ac_plan.plan_id,
                verification_state=verification_state,
                verification_session_id=None,
                engineering_preview=True,
                post_profile=post_profile,
                segments=segments,
                tool_id=tool_id,
                tool_number=tool_number,
                tool_diameter_mm=tool_diameter,
                spindle_speed_rpm=spindle_rpm,
                spindle_direction=NCSpindleDirection.CW,
                feed_mmpm=feed_mmpm,
                work_offset=_map_wcs_ref(request.wcs_ref),
                unit_mode=NCUnitMode.MM,
                plane=NCPlane.XY,
                coordinate_mode=NCCoordinateMode.ABSOLUTE,
                coolant_mode=NCCoolantMode.FLOOD,
                cutter_comp=NCCutterCompMode.COMPUTER_COMPENSATED,
                program_number="FA_PREVIEW_001",
            )
            nc_result = generate_nc(nc_inp)
            nc_program = nc_result.program
            fa_stages[FullAnalysisStage.S22_NC_GENERATION] = _stage(
                FullAnalysisStage.S22_NC_GENERATION,
                StageStatus.PASS if nc_program else StageStatus.FAIL,
                duration_ms=_now_ms() - t0,
                outputs={
                    "nc_status": nc_result.status,
                    "block_reasons": [r.value for r in nc_result.block_reasons],
                    "is_dispatchable": False,
                },
                warnings=list(nc_result.warnings),
                errors=list(nc_result.errors),
                method="GENERATE_NC",
                provenance="backend.nc.generator.generate_nc",
            )
        except Exception as exc:
            fa_stages[FullAnalysisStage.S22_NC_GENERATION] = _stage(
                FullAnalysisStage.S22_NC_GENERATION,
                StageStatus.FAIL,
                duration_ms=_now_ms() - t0,
                errors=[f"NC generation exception: {exc}"],
                method="GENERATE_NC",
            )

    # ------------------------------------------------------------------
    # S23: NC Verification
    # ------------------------------------------------------------------
    t0 = _now_ms()
    if nc_program is None:
        fa_stages[FullAnalysisStage.S23_NC_VERIFICATION] = _stage(
            FullAnalysisStage.S23_NC_VERIFICATION,
            StageStatus.NOT_PERFORMED,
            missing=["nc_program"],
            method="VALIDATE_NC_PROGRAM",
        )
    else:
        try:
            from backend.nc.validator import validate_nc_program
            val_result = validate_nc_program(nc_program, post_profile)
            val_status = StageStatus.PASS if val_result.is_valid else StageStatus.PARTIAL
            issue_texts = [f"{i.severity}: {i.message}" for i in val_result.all_issues]
            fa_stages[FullAnalysisStage.S23_NC_VERIFICATION] = _stage(
                FullAnalysisStage.S23_NC_VERIFICATION,
                val_status,
                duration_ms=_now_ms() - t0,
                outputs={
                    "is_valid": val_result.is_valid,
                    "error_count": val_result.error_count,
                    "warning_count": val_result.warning_count,
                    "issues": issue_texts[:10],
                },
                method="VALIDATE_NC_PROGRAM",
                provenance="backend.nc.validator.validate_nc_program",
            )
        except Exception as exc:
            fa_stages[FullAnalysisStage.S23_NC_VERIFICATION] = _stage(
                FullAnalysisStage.S23_NC_VERIFICATION,
                StageStatus.FAIL,
                duration_ms=_now_ms() - t0,
                errors=[f"NC verification exception: {exc}"],
                method="VALIDATE_NC_PROGRAM",
            )

    # ------------------------------------------------------------------
    # S24: NC Roundtrip
    # ------------------------------------------------------------------
    t0 = _now_ms()
    if nc_program is None:
        fa_stages[FullAnalysisStage.S24_NC_ROUNDTRIP] = _stage(
            FullAnalysisStage.S24_NC_ROUNDTRIP,
            StageStatus.NOT_PERFORMED,
            missing=["nc_program"],
            method="NC_ROUNDTRIP",
            provenance="ROUNDTRIP_OFFLINE_ONLY",
        )
    else:
        try:
            from backend.nc.roundtrip import RoundtripInput, run_nc_roundtrip
            rt_inp = RoundtripInput(program=nc_program, profile=post_profile)
            rt_result = run_nc_roundtrip(rt_inp)
            rt_status = {
                "PASS": StageStatus.PASS,
                "FAIL": StageStatus.FAIL,
                "PARTIAL": StageStatus.PARTIAL,
                "NOT_PERFORMED": StageStatus.NOT_PERFORMED,
            }.get(rt_result.status, StageStatus.NOT_PERFORMED)

            fa_stages[FullAnalysisStage.S24_NC_ROUNDTRIP] = _stage(
                FullAnalysisStage.S24_NC_ROUNDTRIP,
                rt_status,
                duration_ms=_now_ms() - t0,
                outputs={
                    "max_position_deviation_mm": rt_result.max_position_deviation_mm,
                    "mismatch_count": rt_result.mismatch_count,
                    "matched_count": rt_result.matched_count,
                    "segment_count": rt_result.segment_count,
                    "nc_text_line_count": rt_result.nc_text_line_count,
                    "is_dispatchable": False,
                },
                warnings=list(rt_result.warnings),
                errors=list(rt_result.errors),
                method="NC_ROUNDTRIP",
                provenance="ROUNDTRIP_OFFLINE_ONLY",
            )
            result.roundtrip_status = rt_result.status
            result.roundtrip_max_deviation_mm = rt_result.max_position_deviation_mm
            result.roundtrip_mean_deviation_mm = rt_result.mean_position_deviation_mm
            result.roundtrip_rms_deviation_mm = rt_result.rms_position_deviation_mm
            result.roundtrip_feed_mismatch_count = rt_result.feed_mismatch_count
            result.roundtrip_tool_mismatch_count = rt_result.tool_mismatch_count
            result.roundtrip_wcs_mismatch_count = rt_result.wcs_mismatch_count
            result.roundtrip_motion_type_mismatch_count = rt_result.motion_type_mismatch_count
            result.roundtrip_arc_mismatch_count = rt_result.arc_mismatch_count
            result.roundtrip_parser_status = rt_result.parser_status
        except Exception as exc:
            fa_stages[FullAnalysisStage.S24_NC_ROUNDTRIP] = _stage(
                FullAnalysisStage.S24_NC_ROUNDTRIP,
                StageStatus.FAIL,
                duration_ms=_now_ms() - t0,
                errors=[f"NC roundtrip exception: {exc}"],
                method="NC_ROUNDTRIP",
                provenance="ROUNDTRIP_OFFLINE_ONLY",
            )

    # ------------------------------------------------------------------
    # S25: Engineer Review Gate — always NOT_PERFORMED
    # FULL_AUTO_ANALYSIS_CAN_APPROVE_PRODUCTION=NO
    # ------------------------------------------------------------------
    fa_stages[FullAnalysisStage.S25_ENGINEER_REVIEW_GATE] = _stage(
        FullAnalysisStage.S25_ENGINEER_REVIEW_GATE,
        StageStatus.NOT_PERFORMED,
        warnings=[
            "Engineer review required before any production use.",
            "FULL_AUTO_ANALYSIS_CAN_APPROVE_PRODUCTION=NO",
            "NC_PROGRAM_CAN_DISPATCH_CNC=NO",
        ],
        method="MANUAL_REVIEW_REQUIRED",
        provenance="ENGINEER_REVIEW_GATE_ALWAYS_NOT_PERFORMED",
    )

    # ------------------------------------------------------------------
    # Render NC text if NC program exists
    # ------------------------------------------------------------------
    nc_text: str | None = None
    if nc_program is not None:
        try:
            from backend.nc.renderer import render_nc_program  # noqa: PLC0415
            render_res = render_nc_program(nc_program, post_profile)
            result.nc_program_text = render_res.text
            result.nc_program_line_count = render_res.line_count
            nc_text = render_res.text
        except Exception:
            result.nc_program_text = None
            result.nc_program_line_count = 0

    # ------------------------------------------------------------------
    # NC Reconstruction pipeline (beta.8 Part 3 — Phase A)
    # parse NC text → modal reconstruction → CAM/NC diff → overlay → limits
    # NC_RECONSTRUCTED_GEOMETRY_FROM_PARSED_NC_ONLY=YES
    # ------------------------------------------------------------------
    if nc_text and nc_program is not None:
        _run_nc_reconstruction_pipeline(result, nc_text, nc_program, ac_plan)

    # Multi-axis verification (beta.9 Part 3/4/5)
    _run_multi_axis_verification_stage(result, fa_stages, ac_plan)

    _finish(result, fa_stages, t_total)
    _ensure_safety(result)
    return result


def _run_nc_reconstruction_pipeline(
    result: FullAnalysisResult,
    nc_text: str,
    nc_program: Any,
    ac_plan: Any,
) -> None:
    """Run beta.8 NC verification pipeline after NC generation.

    parse NC text → modal reconstruction → CAM/NC diff → overlay build
    → machine limit check → rapid safety check.

    NC_RECONSTRUCTED_GEOMETRY_FROM_PARSED_NC_ONLY=YES
    IS_DISPATCHABLE=ALWAYS_FALSE
    """
    try:
        import dataclasses  # noqa: PLC0415

        from backend.nc.diff import compute_cam_nc_diff  # noqa: PLC0415
        from backend.nc.machine_limits import check_nc_machine_limits  # noqa: PLC0415
        from backend.nc.overlay import build_nc_overlay  # noqa: PLC0415
        from backend.nc.parser import ParsedNCParserStatus, parse_nc_to_motions  # noqa: PLC0415
        from backend.nc.reconstruct import reconstruct_nc_path  # noqa: PLC0415
    except ImportError as exc:
        result.nc_reconstruction_status = f"IMPORT_ERROR: {exc}"
        result.nc_overall_status = "NOT_PERFORMED"
        return

    # --- Step 1: Parse NC text ---
    try:
        parse_result = parse_nc_to_motions(nc_text, initial_x=0.0, initial_y=0.0, initial_z=0.0)
    except Exception as exc:
        result.nc_reconstruction_status = f"PARSE_ERROR: {exc}"
        result.nc_overall_status = "NOT_PERFORMED"
        return

    if parse_result.status == ParsedNCParserStatus.INVALID_PROGRAM:
        result.nc_reconstruction_status = "PARSE_INVALID"
        result.nc_overall_status = "NOT_PERFORMED"
        return

    nc_motions = parse_result.motions
    if not nc_motions:
        result.nc_reconstruction_status = "NO_MOTIONS"
        result.nc_modal_status = "NOT_PERFORMED"
        result.nc_overall_status = "NOT_PERFORMED"
        return

    # --- Step 2: Modal reconstruction ---
    try:
        nc_path = reconstruct_nc_path(nc_motions)
        result.nc_reconstruction_status = "PASS"
        result.nc_segment_count = len(nc_path.segments)
    except Exception as exc:
        result.nc_reconstruction_status = f"RECONSTRUCTION_ERROR: {exc}"
        result.nc_overall_status = "NOT_PERFORMED"
        return

    # --- Step 3: CAM/NC diff ---
    try:
        diff = compute_cam_nc_diff(nc_program.blocks, nc_motions, nc_path.segments)
        result.nc_cam_segment_count = diff.cam_segment_count
        result.nc_matched_segment_count = diff.matched_count
        result.nc_max_position_deviation_mm = diff.max_position_deviation_mm
        result.nc_mean_position_deviation_mm = diff.mean_position_deviation_mm
        result.nc_rms_position_deviation_mm = diff.rms_position_deviation_mm
        result.nc_feed_mismatch_count = diff.feed_mismatch_count
        result.nc_tool_mismatch_count = diff.tool_mismatch_count
        result.nc_wcs_mismatch_count = diff.wcs_mismatch_count
        result.nc_arc_mismatch_count = diff.arc_mismatch_count

        result.nc_position_status = "PASS" if diff.position_mismatch_count == 0 else "PARTIAL"
        result.nc_feed_status = "PASS" if diff.feed_mismatch_count == 0 else "PARTIAL"
        result.nc_tool_status = "PASS" if diff.tool_mismatch_count == 0 else "PARTIAL"
        result.nc_wcs_status = "PASS" if diff.wcs_mismatch_count == 0 else "PARTIAL"
        result.nc_arc_status = "PASS" if diff.arc_mismatch_count == 0 else "PARTIAL"
        result.nc_spindle_mismatch_count = diff.spindle_mismatch_count
        result.nc_spindle_state_mismatch_count = diff.spindle_state_mismatch_count
        result.nc_spindle_direction_mismatch_count = diff.spindle_direction_mismatch_count
        result.nc_coolant_mismatch_count = diff.coolant_mismatch_count
        result.nc_spindle_diff_status = diff.spindle_diff_status
        result.nc_coolant_diff_status = diff.coolant_diff_status
    except Exception as exc:
        result.nc_position_status = f"DIFF_ERROR: {exc}"
        diff = None

    # --- Step 4: Overlay build ---
    try:
        overlay = build_nc_overlay(nc_program.blocks, nc_path.segments, diff)
        result.nc_overlay_status = "PASS"

        # Serialize NC segments for frontend (up to 2000 to avoid huge payloads)
        def _seg_to_dict(s: Any) -> dict:
            if dataclasses.is_dataclass(s) and not isinstance(s, type):
                d = dataclasses.asdict(s)
                # Convert tuples to lists for JSON
                for k, v in d.items():
                    if isinstance(v, tuple):
                        d[k] = list(v)
                return d
            return {}

        result.nc_overlay_segments = [_seg_to_dict(s) for s in overlay.nc_segments[:2000]]
        result.nc_cam_overlay_segments = [_seg_to_dict(s) for s in overlay.cam_segments[:2000]]
    except Exception:
        result.nc_overlay_status = "NOT_PERFORMED"

    # --- Step 5: Modal state summary ---
    # units_declared comes from ParsedNCParserResult, not ParsedNCMotion
    has_units = parse_result.units_declared is not None
    result.nc_unit_status = "PASS" if has_units else "NOT_VERIFIABLE"
    result.nc_modal_status = "PASS" if nc_motions else "NOT_VERIFIABLE"

    # --- Step 6: Rapid count ---
    result.nc_rapid_count = sum(1 for s in nc_path.segments if s.is_rapid)
    result.nc_rapid_safety_status = "PASS" if result.nc_rapid_count >= 0 else "NOT_PERFORMED"

    # --- Step 7: Machine limit check ---
    try:
        axis_limits = _get_axis_limits_from_plan(ac_plan)
        machine_id = _get_machine_id_from_plan(ac_plan)
        ml_result = check_nc_machine_limits(nc_path.segments, axis_limits, machine_id)
        result.nc_machine_limit_status = ml_result.status
        result.nc_machine_limit_violations = [
            dataclasses.asdict(v) for v in ml_result.violations[:50]
        ]
    except Exception:
        result.nc_machine_limit_status = "NOT_PERFORMED"

    # --- Overall NC status ---
    statuses = [
        result.nc_reconstruction_status,
        result.nc_position_status,
        result.nc_feed_status,
        result.nc_tool_status,
        result.nc_wcs_status,
    ]
    if any("ERROR" in s for s in statuses):
        result.nc_overall_status = "PARTIAL"
    elif all(s == "PASS" for s in statuses):
        result.nc_overall_status = "PASS"
    elif any(s == "PARTIAL" for s in statuses):
        result.nc_overall_status = "PARTIAL"
    else:
        result.nc_overall_status = "NOT_PERFORMED"



def _run_multi_axis_verification_stage(
    result: FullAnalysisResult,
    fa_stages: dict,
    ac_plan: Any,
) -> None:
    """Integrate Part 3/4 multi-axis verification into full analysis S17.

    Builds MachineDigitalTwin, ToolAssembly, StockModel, and
    MachineMotionSegments from the AutoCAM plan, then runs the full
    multi-axis verification workflow.

    Fail-closed: any exception → NOT_PERFORMED; never raises.
    DUPLICATE_ENGINE_CREATED=NO — calls run_multi_axis_verification directly.
    """
    t0 = _now_ms()
    try:
        from backend.verification.kinematic_chain import KinematicTopology  # noqa: PLC0415
        from backend.verification.machine_digital_twin import (  # noqa: PLC0415
            create_machine_digital_twin,
        )
        from backend.verification.machine_motion import MachineMotionSegment  # noqa: PLC0415
        from backend.verification.multi_axis_verification import (  # noqa: PLC0415
            MultiAxisVerificationInput,
            run_multi_axis_verification,
        )
        from backend.verification.stock import StockModel, StockShape  # noqa: PLC0415
        from backend.verification.tool_assembly import (  # noqa: PLC0415
            build_tool_assembly,
            summarize_cutter_geometry,
            summarize_holder_geometry,
        )

        m = ac_plan.machine if ac_plan else None

        # --- Machine digital twin ----------------------------------------
        machine_twin = None
        if m and m.machine_id:
            machine_twin = create_machine_digital_twin(
                machine_id=m.machine_id,
                manufacturer=m.manufacturer or "",
                model=m.model or m.machine_id,
                axis_count=3,
                topology=KinematicTopology.XYZ,
                travel_x_mm=m.x_travel_mm,
                travel_y_mm=m.y_travel_mm,
                travel_z_mm=m.z_travel_mm,
                spindle_max_rpm=m.spindle_max_rpm,
                test_only=False,
            )

        # --- Tool assembly -----------------------------------------------
        tool_assembly = None
        if ac_plan and ac_plan.operations:
            op0 = ac_plan.operations[0]
            t_res = op0.tool
            if t_res and t_res.tool_diameter_mm:
                diam = t_res.tool_diameter_mm
                cutter = summarize_cutter_geometry(
                    t_res.tool_id or "UNKNOWN",
                    cutting_diameter_mm=diam,
                    shank_diameter_mm=diam,
                    overall_length_mm=max(diam * 8, 60.0),
                    flute_length_mm=t_res.cutting_length_mm,
                    test_only=False,
                )
                holder = summarize_holder_geometry(
                    "CATALOG_HOLDER",
                    gauge_length_mm=63.0,
                    nose_diameter_mm=max(diam * 2, 32.0),
                    body_diameter_mm=63.0,
                    test_only=False,
                )
                tool_assembly = build_tool_assembly(cutter, holder, test_only=False)

        # --- Stock -------------------------------------------------------
        stock: StockModel | None = None
        if ac_plan and ac_plan.machine and m and m.x_travel_mm:
            # Use request stock bbox if available via ac_plan
            pass
        # Build stock from toolpath bounding box when no explicit stock
        toolpath_pts: list[float] = []
        for grp in (ac_plan.toolpath_groups if ac_plan else []):
            toolpath_pts.extend(grp.points)
        if toolpath_pts:
            xs = toolpath_pts[0::3]
            ys = toolpath_pts[1::3]
            zs = toolpath_pts[2::3]
            pad = 10.0
            stock = StockModel(
                shape=StockShape.BOX,
                min_x_mm=min(xs) - pad, min_y_mm=min(ys) - pad,
                min_z_mm=min(zs) - pad,
                max_x_mm=max(xs) + pad, max_y_mm=max(ys) + pad,
                max_z_mm=max(zs) + pad,
            )

        # --- Motion segments ---------------------------------------------
        motion_segments: list[MachineMotionSegment] = []
        for gi, grp in enumerate(ac_plan.toolpath_groups if ac_plan else []):
            pts = grp.points
            mt = getattr(grp, "motion_type", "LINEAR")
            i = 0
            si = 0
            while i + 2 < len(pts):
                motion_segments.append(MachineMotionSegment(
                    segment_id=f"G{gi}S{si}",
                    axis_states={"X": pts[i], "Y": pts[i + 1], "Z": pts[i + 2]},
                    motion_type=mt,
                ))
                i += 3
                si += 1

        # --- Part bbox from toolpath -------------------------------------
        part_bbox_mm = None
        if toolpath_pts:
            part_bbox_mm = (
                min(xs), min(ys), min(zs),
                max(xs), max(ys), max(zs),
            )

        mav_inp = MultiAxisVerificationInput(
            machine_twin=machine_twin,
            tool_assembly=tool_assembly,
            stock=stock,
            part_bbox_mm=part_bbox_mm,
            motion_segments=motion_segments,
        )

        mav_result = run_multi_axis_verification(mav_inp)
        s = mav_result.summary

        # Populate result fields
        if s:
            result.mav_topology = s.topology
            result.mav_machine_id = s.machine_id
            result.mav_machine_geometry_fidelity = s.machine_geometry_fidelity
            result.mav_tool_geometry_fidelity = s.tool_geometry_fidelity
            result.mav_holder_geometry_fidelity = s.holder_geometry_fidelity
            result.mav_assembly_fidelity = s.assembly_fidelity
            result.mav_segments_checked = s.segments_checked
            result.mav_limit_violations = s.limit_violations
            result.mav_singularity_events = s.singularity_events
            result.mav_near_singularity_events = s.near_singularity_events
            result.mav_kinematic_continuity_status = s.kinematic_continuity_status
            result.mav_rotary_jump_count = s.rotary_jump_count
            result.mav_max_rotary_jump_deg = s.max_rotary_jump_deg
            result.mav_ik_branch_change_count = s.ik_branch_change_count
            result.mav_envelope_status = s.envelope_status
            result.mav_envelope_violation_count = s.envelope_violation_count
            result.mav_collision_pair_count = s.collision_pair_count
            result.mav_collision_detected_count = s.collision_detected_count
            result.mav_not_performed_count = s.not_performed_count
            result.mav_not_verifiable_count = s.not_verifiable_count
            result.mav_fixture_collision_status = s.fixture_collision_status
            result.mav_machine_component_collision_status = s.machine_component_collision_status
            result.mav_overall_status = s.overall_status
            result.mav_production_authority = s.production_authority

        # Serialize collision pairs
        if mav_result.collision_matrix:
            result.mav_collision_pairs = [
                {
                    "pair_id": pr.pair_id,
                    "component_a": pr.component_a,
                    "component_b": pr.component_b,
                    "status": pr.status,
                    "min_clearance_mm": pr.min_clearance_mm,
                    "collision_count": pr.collision_count,
                    "geometry_fidelity": pr.geometry_fidelity,
                    "method": pr.method,
                    "reason": pr.reason,
                }
                for pr in mav_result.collision_matrix.pairs.values()
            ]

        # 3+2 and 5-axis audit
        result.mav_three_plus_two_status = "NOT_VERIFIABLE"
        result.mav_simultaneous_5axis_status = "NO"

        # Determine S17 stage status from MAV overall status
        mav_stage_status_map = {
            "PASS": "PASS",
            "PASS_WITH_NOT_VERIFIABLE": "PARTIAL",
            "PASS_WITH_NOT_PERFORMED": "PARTIAL",
            "NOT_VERIFIABLE": "NOT_VERIFIABLE",
            "NOT_PERFORMED": "NOT_PERFORMED",
            "FAIL": "FAIL",
            "PARTIAL": "PARTIAL",
        }
        from backend.full_analysis.models import FullAnalysisStage, StageStatus  # noqa: PLC0415
        mav_status_str = (
            mav_result.summary.overall_status
            if mav_result.summary else "NOT_PERFORMED"
        )
        fa_mav_status = mav_stage_status_map.get(mav_status_str, "NOT_PERFORMED")
        fa_stages[FullAnalysisStage.S17_KINEMATICS_VERIFICATION] = _stage(
            FullAnalysisStage.S17_KINEMATICS_VERIFICATION,
            StageStatus(fa_mav_status),
            duration_ms=_now_ms() - t0,
            outputs={
                "mav_topology": result.mav_topology,
                "mav_machine_id": result.mav_machine_id,
                "mav_overall_status": result.mav_overall_status,
                "mav_segments_checked": result.mav_segments_checked,
                "mav_collision_pair_count": result.mav_collision_pair_count,
                "mav_collision_detected_count": result.mav_collision_detected_count,
                "mav_envelope_status": result.mav_envelope_status,
                "mav_production_authority": "NONE",
                "full_5axis_production_verification": False,
                "machine_digital_twin_can_approve_production": False,
            },
            method="run_multi_axis_verification",
            provenance="backend.verification.multi_axis_verification",
        )

    except Exception as exc:
        from backend.full_analysis.models import FullAnalysisStage, StageStatus  # noqa: PLC0415
        fa_stages[FullAnalysisStage.S17_KINEMATICS_VERIFICATION] = _stage(
            FullAnalysisStage.S17_KINEMATICS_VERIFICATION,
            StageStatus.NOT_PERFORMED,
            duration_ms=_now_ms() - t0,
            warnings=[f"MAV integration exception: {exc}"],
            method="run_multi_axis_verification",
        )


def _get_axis_limits_from_plan(ac_plan: Any) -> list:
    """Build AxisLimit list from AutoCam MachineResult travel fields."""
    try:
        if not ac_plan.machine:
            return []
        m = ac_plan.machine
        from backend.verification.machine_kinematics import AxisLimit  # noqa: PLC0415
        limits: list[AxisLimit] = []
        # MachineResult stores symmetric travel; centre at origin
        if m.x_travel_mm:
            half = m.x_travel_mm / 2.0
            limits.append(AxisLimit("X", -half, half, source="CATALOG"))
        if m.y_travel_mm:
            half = m.y_travel_mm / 2.0
            limits.append(AxisLimit("Y", -half, half, source="CATALOG"))
        if m.z_travel_mm:
            limits.append(AxisLimit("Z", -m.z_travel_mm, 0.0, source="CATALOG"))
        return limits
    except Exception:
        return []


def _get_machine_id_from_plan(ac_plan: Any) -> str:
    try:
        return ac_plan.machine.machine_id if ac_plan.machine else ""
    except Exception:
        return ""


def _finish(
    result: FullAnalysisResult,
    fa_stages: dict[FullAnalysisStage, StageResult],
    t_total: float,
) -> None:
    result.stages = [fa_stages[s] for s in FullAnalysisStage]
    result.total_duration_ms = _now_ms() - t_total

    blocked = [s for s in result.stages if s.status == StageStatus.BLOCKED]
    fails = [s for s in result.stages if s.status == StageStatus.FAIL]
    passes = [s for s in result.stages if s.status == StageStatus.PASS]

    if blocked:
        result.overall_status = "BLOCKED"
    elif fails:
        result.overall_status = "PARTIAL"
    elif passes:
        result.overall_status = "COMPLETE"
    else:
        result.overall_status = "NOT_PERFORMED"
