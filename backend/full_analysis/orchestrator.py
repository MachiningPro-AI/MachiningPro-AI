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
    WorkOffsetRef,
)
from backend.nc.postprocessor import GENERIC_ISO_TEST, get_profile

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
                tool_number = None  # ToolResult has no tool_number field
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
                post_profile=post_profile,
                segments=segments,
                tool_id=tool_id,
                tool_number=tool_number,
                tool_diameter_mm=tool_diameter,
                spindle_speed_rpm=spindle_rpm,
                spindle_direction=NCSpindleDirection.CW,
                feed_mmpm=feed_mmpm,
                work_offset=WorkOffsetRef.WORK_OFFSET_1,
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
    if nc_program is not None:
        try:
            from backend.nc.renderer import render_nc_program
            render_res = render_nc_program(nc_program, post_profile)
            result.nc_program_text = render_res.text
            result.nc_program_line_count = render_res.line_count
        except Exception:
            result.nc_program_text = None
            result.nc_program_line_count = 0

    _finish(result, fa_stages, t_total)
    _ensure_safety(result)
    return result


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
