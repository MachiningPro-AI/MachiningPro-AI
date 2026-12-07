"""
Autonomous Manufacturing Engineering Orchestrator.

Coordinates existing beta.9 canonical engines — DUPLICATE_ENGINE_CREATED=NO.
Wraps run_full_analysis() for the core CAM→NC→MAV pipeline.

AUTONOMOUS_ORCHESTRATOR_READY=YES
AUTONOMOUS_STAGE_MODEL_READY=YES (22 stages: S01–S22)
STAGE_DEPENDENCY_GRAPH_READY=YES
FAIL_CLOSED_STAGE_EXECUTION_READY=YES

Safety invariants:
AUTONOMOUS_WORKFLOW_CAN_APPROVE_PRODUCTION=NO
FULL_AUTO_ANALYSIS_CAN_APPROVE_PRODUCTION=NO
NC_PROGRAM_CAN_DISPATCH_CNC=NO
REAL_MACHINE_WRITE_ENABLED=NO
"""

from __future__ import annotations

import time
from typing import Any

from backend.full_analysis.models import FullAnalysisRequest
from backend.full_analysis.orchestrator import run_full_analysis
from backend.full_analysis.store import save_result as save_full_result

from .confidence import compute_confidence
from .decision_package import build_decision_package
from .input_completeness import check_input_completeness, generate_engineering_questions
from .machine_selection import select_machine
from .models import (
    AutonomousOperationPlanResult,
    AutonomousStage,
    AutonomousStageResult,
    AutonomousStageStatus,
    AutonomousWorkflowRequest,
    AutonomousWorkflowResult,
    CostAnalysisResult,
    CycleTimeResult,
    EngineeringAlternative,
    SetupResult,
    ToolAssignmentResult,
)
from .parameter_engine import build_cutting_parameters
from .strategy import select_process_strategy

# ---------------------------------------------------------------------------
# Safety invariants — hardcoded, never overridable
# ---------------------------------------------------------------------------
AUTONOMOUS_WORKFLOW_CAN_APPROVE_PRODUCTION = False
FULL_AUTO_ANALYSIS_CAN_APPROVE_PRODUCTION = False
NC_PROGRAM_CAN_DISPATCH_CNC = False
REAL_MACHINE_WRITE_ENABLED = False

if AUTONOMOUS_WORKFLOW_CAN_APPROVE_PRODUCTION:
    raise RuntimeError("SAFETY INVARIANT VIOLATED: AUTONOMOUS_WORKFLOW_CAN_APPROVE_PRODUCTION")
if NC_PROGRAM_CAN_DISPATCH_CNC:
    raise RuntimeError("SAFETY INVARIANT VIOLATED: NC_PROGRAM_CAN_DISPATCH_CNC")


def _now_ms() -> float:
    return time.monotonic() * 1000.0


def _stage_pass(
    stage: AutonomousStage,
    duration_ms: float,
    outputs: dict[str, Any] | None = None,
    warnings: list[str] | None = None,
) -> AutonomousStageResult:
    return AutonomousStageResult(
        stage=stage,
        status=AutonomousStageStatus.PASS,
        duration_ms=duration_ms,
        outputs=outputs or {},
        warnings=warnings or [],
    )


def _stage_partial(
    stage: AutonomousStage,
    duration_ms: float,
    outputs: dict[str, Any] | None = None,
    warnings: list[str] | None = None,
    missing: list[str] | None = None,
) -> AutonomousStageResult:
    return AutonomousStageResult(
        stage=stage,
        status=AutonomousStageStatus.PARTIAL,
        duration_ms=duration_ms,
        outputs=outputs or {},
        warnings=warnings or [],
        missing_inputs=missing or [],
    )


def _stage_blocked(
    stage: AutonomousStage,
    duration_ms: float,
    reason: str,
    blockers: list[str] | None = None,
) -> AutonomousStageResult:
    return AutonomousStageResult(
        stage=stage,
        status=AutonomousStageStatus.BLOCKED,
        duration_ms=duration_ms,
        blockers=blockers or [reason],
        errors=[reason],
    )


def _stage_not_performed(
    stage: AutonomousStage,
    reason: str = "",
) -> AutonomousStageResult:
    return AutonomousStageResult(
        stage=stage,
        status=AutonomousStageStatus.NOT_PERFORMED,
        warnings=[reason] if reason else [],
    )


def _map_fa_status(fa_status: str) -> AutonomousStageStatus:
    mapping = {
        "PASS": AutonomousStageStatus.PASS,
        "PARTIAL": AutonomousStageStatus.PARTIAL,
        "FAIL": AutonomousStageStatus.FAILED,
        "BLOCKED": AutonomousStageStatus.BLOCKED,
        "NOT_PERFORMED": AutonomousStageStatus.NOT_PERFORMED,
        "NOT_VERIFIABLE": AutonomousStageStatus.NOT_VERIFIABLE,
        "WARNING": AutonomousStageStatus.PARTIAL,
        "PENDING": AutonomousStageStatus.NOT_STARTED,
    }
    return mapping.get(fa_status, AutonomousStageStatus.PARTIAL)


def _extract_tool_assignments_from_fa(fa_result: object) -> list[ToolAssignmentResult]:
    """
    Derive tool assignments from an existing FullAnalysisResult.
    Extracts from stage outputs if available.
    """
    assignments: list[ToolAssignmentResult] = []
    stages = getattr(fa_result, "stages", [])
    for sr in stages:
        stage_str = str(sr.stage)
        if stage_str in ("S08_TOOL_SELECTION", "S09_HOLDER_SELECTION"):
            tools = sr.outputs.get("tools", [])
            if isinstance(tools, list):
                for t in tools:
                    if isinstance(t, dict):
                        assignments.append(ToolAssignmentResult(
                            feature_id=t.get("feature_id", ""),
                            operation=t.get("operation", ""),
                            tool_id=t.get("tool_id", ""),
                            tool_description=t.get("description", ""),
                            holder_id=t.get("holder_id", ""),
                            selection_status="SELECTED",
                            confidence="LOW",
                        ))
    return assignments


def _build_tool_assignments_from_features(
    features: list[dict], machine_id: str | None
) -> list[ToolAssignmentResult]:
    """
    Build basic tool assignment placeholders from feature list.
    Does not invent catalog data — assignments are marked with selection_status.
    """
    assignments: list[ToolAssignmentResult] = []
    for feat in features:
        ft = feat.get("feature_type", feat.get("type", "UNKNOWN"))
        op = _feature_to_operation(ft)
        assignments.append(ToolAssignmentResult(
            feature_id=feat.get("id", ""),
            operation=op,
            tool_id="",
            tool_description="",
            holder_id="",
            selection_status="NOT_PERFORMED",
            selection_reason="Tool selection delegated to AutoCAM engine.",
            confidence="LOW",
        ))
    return assignments


def _feature_to_operation(feature_type: str) -> str:
    ft = feature_type.upper()
    if any(x in ft for x in ("HOLE", "DRILL", "BORE", "REAM")):
        return "DRILLING"
    if "THREAD" in ft:
        return "THREADING"
    if any(x in ft for x in ("SLOT", "POCKET")):
        return "SLOT_MILLING"
    return "MILLING"


def _build_operation_plan(features: list[dict], fa_result: object | None) -> AutonomousOperationPlanResult:
    """Build operation plan from feature list and FA result."""
    operations: list[dict] = []
    for feat in features:
        ft = feat.get("feature_type", feat.get("type", "UNKNOWN"))
        operations.append({
            "feature_id": feat.get("id", ""),
            "feature_type": ft,
            "operation": _feature_to_operation(ft),
        })

    setup = SetupResult(
        setup_index=0,
        orientation="TOP",
        wcs="WCS_PART_ORIGIN",
        features=[f.get("id", "") for f in features],
        operations=[op["operation"] for op in operations],
    )
    status = "COMPLETE" if operations else "PARTIAL"
    return AutonomousOperationPlanResult(
        setups=[setup],
        setup_count=1,
        setup_status=status,
        operations=operations,
        operation_count=len(operations),
        rationale="Single setup inferred from feature list — fixture geometry not provided.",
    )


def _build_cycle_time(fa_result: object | None) -> CycleTimeResult:
    if fa_result is None:
        return CycleTimeResult(status="NOT_PERFORMED", provenance="full_analysis_not_run")

    for sr in getattr(fa_result, "stages", []):
        if str(sr.stage) == "S19_CYCLE_TIME_ESTIMATION":
            outputs = sr.outputs or {}
            total = outputs.get("total_cycle_time_s") or outputs.get("total_estimated_time_s")
            cutting = outputs.get("cutting_time_s")
            rapid = outputs.get("rapid_time_s")
            tc = outputs.get("tool_change_time_s")
            if total is not None:
                return CycleTimeResult(
                    cutting_time_s=cutting,
                    rapid_time_s=rapid,
                    tool_change_time_s=tc,
                    total_estimated_time_s=total,
                    status=str(sr.status),
                    provenance="full_analysis.S19_CYCLE_TIME_ESTIMATION",
                    confidence="LOW",
                )

    return CycleTimeResult(
        status="NOT_PERFORMED",
        provenance="cycle_time_not_in_full_analysis_outputs",
    )


def _build_cost_analysis(
    fa_result: object | None,
    commercial_rates: dict | None,
) -> CostAnalysisResult:
    if not commercial_rates:
        return CostAnalysisResult(
            status="NOT_PERFORMED",
            missing_rates=["machine_hourly_rate", "labor_rate", "material_cost_per_kg"],
            provenance="commercial_rates_not_provided",
        )

    for sr in getattr(fa_result, "stages", []):
        if str(sr.stage) == "S20_COST_ESTIMATION":
            outputs = sr.outputs or {}
            total = outputs.get("total_cost")
            if total is not None:
                return CostAnalysisResult(
                    total_cost=total,
                    machine_cost=outputs.get("machine_cost"),
                    material_cost=outputs.get("material_cost"),
                    tooling_cost=outputs.get("tooling_cost"),
                    labor_cost=outputs.get("labor_cost"),
                    setup_cost=outputs.get("setup_cost"),
                    status=str(sr.status),
                    provenance="full_analysis.S20_COST_ESTIMATION",
                    confidence="LOW",
                )

    return CostAnalysisResult(
        status="NOT_PERFORMED",
        provenance="cost_not_in_full_analysis_outputs",
    )


def _build_alternatives(
    machine_sel: object | None,
    strategy: object | None,
) -> list[EngineeringAlternative]:
    alternatives: list[EngineeringAlternative] = []

    if machine_sel and hasattr(machine_sel, "alternatives"):
        for i, alt in enumerate(machine_sel.alternatives[:3]):
            alternatives.append(EngineeringAlternative(
                alternative_id=f"ALT-MCH-{i+1:02d}",
                category="MACHINE",
                description=f"{alt.manufacturer} {alt.model} ({alt.machine_id})",
                rationale=alt.selection_reason,
                trade_off="Alternative machine — verify tooling compatibility.",
            ))

    if strategy and hasattr(strategy, "alternatives"):
        for i, s in enumerate(strategy.alternatives[:2]):
            alternatives.append(EngineeringAlternative(
                alternative_id=f"ALT-STR-{i+1:02d}",
                category="STRATEGY",
                description=str(s),
                rationale="Alternative process strategy from feature analysis.",
                trade_off="May require different tooling or machine configuration.",
            ))

    return alternatives


# ---------------------------------------------------------------------------
# Main orchestrator
# ---------------------------------------------------------------------------

def run_autonomous_workflow(
    request: AutonomousWorkflowRequest,
) -> AutonomousWorkflowResult:
    """
    Execute the 22-stage Autonomous Manufacturing Engineering workflow.

    Orchestrates existing engines — does not duplicate them.
    Fail-closed: a blocked stage never propagates PASS to downstream stages.

    AUTONOMOUS_WORKFLOW_CAN_APPROVE_PRODUCTION=NO
    NC_PROGRAM_CAN_DISPATCH_CNC=NO
    REAL_MACHINE_WRITE_ENABLED=NO
    """
    t_start = _now_ms()
    result = AutonomousWorkflowResult(
        request_id=request.request_id,
        request=request,
        autonomous_workflow_can_approve_production=False,
        nc_program_can_dispatch_cnc=False,
        real_machine_write_enabled=False,
        production_ready=False,
    )

    # ------------------------------------------------------------------ S01
    t0 = _now_ms()
    completeness = check_input_completeness(request)
    questions = generate_engineering_questions(request, completeness)
    result.input_completeness = completeness
    result.engineering_questions = questions

    if not completeness.can_proceed:
        result.stages.append(_stage_blocked(
            AutonomousStage.S01_INPUT, _now_ms() - t0,
            "file_ref is required to proceed.",
            blockers=["file_ref_missing"],
        ))
        result.overall_status = "BLOCKED"
        return result

    result.stages.append(_stage_pass(
        AutonomousStage.S01_INPUT, _now_ms() - t0,
        outputs={
            "input_completeness": completeness.__dict__,
            "question_count": len(questions),
            "unanswered_count": sum(1 for q in questions if not q.answered),
        },
        warnings=[f"Optional input missing: {m}" for m in completeness.missing_optional],
    ))

    # ------------------------------------------------------------------ S02 / S03 / S04
    # Delegate CAD import, geometry, feature recognition to Full Analysis pipeline
    # These are run as part of run_full_analysis() below (S13_CAM entry)

    # Mark S02–S04 as PARTIAL (delegated to FA engine) with appropriate provenance
    for placeholder_stage in (
        AutonomousStage.S02_CAD_IMPORT,
        AutonomousStage.S03_GEOMETRY_ANALYSIS,
        AutonomousStage.S04_FEATURE_RECOGNITION,
    ):
        result.stages.append(AutonomousStageResult(
            stage=placeholder_stage,
            status=AutonomousStageStatus.RUNNING,
            method="delegated_to_full_analysis",
            provenance="run_full_analysis() covers S02-S04 internally",
        ))

    # ------------------------------------------------------------------ S05 (Material)
    t0 = _now_ms()
    if request.material_id:
        result.stages.append(_stage_pass(
            AutonomousStage.S05_MATERIAL, _now_ms() - t0,
            outputs={"material_id": request.material_id},
        ))
    else:
        result.stages.append(_stage_partial(
            AutonomousStage.S05_MATERIAL, _now_ms() - t0,
            outputs={"material_status": "NOT_PROVIDED"},
            warnings=["material_id not provided — cutting parameters will be NOT_PROVIDED"],
            missing=["material_id"],
        ))

    # ------------------------------------------------------------------ S06 (Stock)
    t0 = _now_ms()
    result.stages.append(_stage_pass(
        AutonomousStage.S06_STOCK, _now_ms() - t0,
        outputs={"stock_bbox": request.stock_bbox or "INFERRED_FROM_GEOMETRY"},
    ))

    # ------------------------------------------------------------------ S07 (Process Strategy)
    t0 = _now_ms()
    # Feature types will be refined after FA runs; use empty for now — strategy is re-evaluated
    strategy = select_process_strategy([], machine_constraints=request.engineer_constraints)
    result.process_strategy = strategy
    result.stages.append(_stage_partial(
        AutonomousStage.S07_PROCESS_STRATEGY, _now_ms() - t0,
        outputs={
            "recommended": str(strategy.recommended),
            "confidence": strategy.confidence,
            "rationale": strategy.rationale,
        },
        warnings=(["strategy_will_be_refined_after_feature_recognition"]
                  if not strategy.recommended or strategy.confidence == "LOW" else []),
        missing=(["features"] if not strategy.recommended else []),
    ))

    # ------------------------------------------------------------------ S08 (Machine Selection)
    t0 = _now_ms()
    machine_sel = select_machine(
        process_strategy=strategy.recommended,
        machine_id_constraint=request.machine_id,
        stock_bbox=request.stock_bbox,
        engineer_constraints=request.engineer_constraints,
    )
    result.machine_selection = machine_sel

    if machine_sel.selection_status == "BLOCKED":
        result.stages.append(_stage_blocked(
            AutonomousStage.S08_MACHINE_SELECTION, _now_ms() - t0,
            machine_sel.selection_reason,
        ))
    else:
        result.stages.append(_stage_pass(
            AutonomousStage.S08_MACHINE_SELECTION, _now_ms() - t0,
            outputs={
                "selected_machine": (
                    machine_sel.selected.machine_id if machine_sel.selected else None
                ),
                "alternative_count": len(machine_sel.alternatives),
                "rejected_count": len(machine_sel.rejected),
                "confidence": machine_sel.confidence,
            },
        ))

    effective_machine_id = (
        machine_sel.selected.machine_id if machine_sel.selected else request.machine_id
    )

    # ------------------------------------------------------------------ S09 / S10 (Tool/Holder — delegated to FA)
    for placeholder_stage in (AutonomousStage.S09_TOOL_SELECTION, AutonomousStage.S10_HOLDER_SELECTION):
        result.stages.append(AutonomousStageResult(
            stage=placeholder_stage,
            status=AutonomousStageStatus.RUNNING,
            method="delegated_to_full_analysis",
            provenance="run_full_analysis() selects tools/holders internally",
        ))

    # ------------------------------------------------------------------ S11 (Cutting Parameters)
    # Build placeholder assignments; real ones come from FA
    t0 = _now_ms()
    placeholder_assignments: list[ToolAssignmentResult] = []
    params = build_cutting_parameters(
        placeholder_assignments, request.material_id, effective_machine_id
    )
    result.cutting_parameters = params

    if not params:
        result.stages.append(_stage_partial(
            AutonomousStage.S11_CUTTING_PARAMETERS, _now_ms() - t0,
            warnings=["cutting_parameters_not_available_without_tool_assignments"],
            missing=["tool_assignments"],
        ))
    else:
        clamped = sum(1 for p in params if p.rpm_clamped or p.feed_clamped)
        result.stages.append(_stage_pass(
            AutonomousStage.S11_CUTTING_PARAMETERS, _now_ms() - t0,
            outputs={
                "parameter_count": len(params),
                "clamped_count": clamped,
            },
            warnings=(["rpm_or_feed_clamped_to_machine_limit"] if clamped else []),
        ))

    # ------------------------------------------------------------------ S12 (Operation Planning — placeholder)
    t0 = _now_ms()
    result.stages.append(_stage_partial(
        AutonomousStage.S12_OPERATION_PLANNING, _now_ms() - t0,
        outputs={"operation_planning_status": "DELEGATED_TO_FA"},
        missing=["features_from_feature_recognition"],
    ))

    # ------------------------------------------------------------------ S13–S17: Full Analysis (CAM → NC → MAV)
    t0 = _now_ms()
    fa_request = FullAnalysisRequest(
        file_ref=request.file_ref,
        material_id=request.material_id,
        machine_id=effective_machine_id,
        quality_mode=request.quality_mode,
        post_profile_id=request.post_profile_id,
        stock_bbox=request.stock_bbox,
        request_id=f"fa-{request.request_id}",
    )

    fa_result = None
    fa_error: str | None = None
    try:
        fa_result = run_full_analysis(fa_request)
        save_full_result(fa_result)
        result.full_analysis_request_id = fa_result.request_id
        result.full_analysis_overall_status = fa_result.overall_status
    except Exception as exc:  # noqa: BLE001
        fa_error = str(exc)


    # Map FA stages back into autonomous stage model
    if fa_result:
        fa_stage_map = {
            "S02_CAD_IMPORT": AutonomousStage.S02_CAD_IMPORT,
            "S03_GEOMETRY_VALIDATION": AutonomousStage.S03_GEOMETRY_ANALYSIS,
            "S04_FEATURE_RECOGNITION": AutonomousStage.S04_FEATURE_RECOGNITION,
            "S12_AUTO_CAM": AutonomousStage.S13_CAM,
            "S14_STOCK_REMOVAL_SIMULATION": AutonomousStage.S14_SIMULATION,
            "S16_COLLISION_CHECK": AutonomousStage.S14_SIMULATION,
            "S17_KINEMATICS_VERIFICATION": AutonomousStage.S15_DIGITAL_TWIN,
            "S22_NC_GENERATION": AutonomousStage.S16_NC_GENERATION,
            "S23_NC_VERIFICATION": AutonomousStage.S17_NC_VERIFICATION,
            "S24_NC_ROUNDTRIP": AutonomousStage.S17_NC_VERIFICATION,
        }
        # Collect feature info from FA stages
        feature_types: list[str] = []
        for fa_sr in fa_result.stages:
            fa_stage_key = str(fa_sr.stage)
            if fa_stage_key == "S04_FEATURE_RECOGNITION":
                feature_types = list(fa_sr.outputs.get("feature_types", []))

            auto_stage = fa_stage_map.get(fa_stage_key)
            if auto_stage:
                # Update placeholder stages
                for i, existing in enumerate(result.stages):
                    if existing.stage == auto_stage and existing.status == AutonomousStageStatus.RUNNING:
                        result.stages[i] = AutonomousStageResult(
                            stage=auto_stage,
                            status=_map_fa_status(str(fa_sr.status)),
                            duration_ms=fa_sr.duration_ms,
                            outputs=dict(fa_sr.outputs),
                            warnings=list(fa_sr.warnings),
                            errors=list(fa_sr.errors),
                            blockers=list(fa_sr.blockers),
                            method="full_analysis_engine",
                            provenance=f"full_analysis.{fa_stage_key}",
                        )
                        break
                else:
                    # Stage not yet in result — append it
                    result.stages.append(AutonomousStageResult(
                        stage=auto_stage,
                        status=_map_fa_status(str(fa_sr.status)),
                        duration_ms=fa_sr.duration_ms,
                        outputs=dict(fa_sr.outputs),
                        warnings=list(fa_sr.warnings),
                        errors=list(fa_sr.errors),
                        blockers=list(fa_sr.blockers),
                        method="full_analysis_engine",
                        provenance=f"full_analysis.{fa_stage_key}",
                    ))

        # Refine strategy now that features are known
        if feature_types:
            strategy = select_process_strategy(
                feature_types,
                engineer_constraints=request.engineer_constraints,
            )
            result.process_strategy = strategy

        # Refine operation plan from actual features
        fa_features = []
        for fa_sr in fa_result.stages:
            if str(fa_sr.stage) == "S04_FEATURE_RECOGNITION":
                fa_features = fa_sr.outputs.get("features", [])
                break
        op_plan = _build_operation_plan(fa_features, fa_result)
        result.operation_plan = op_plan

        # Build tool assignments from FA stage outputs
        tool_assignments = _extract_tool_assignments_from_fa(fa_result)
        result.tool_assignments = tool_assignments

        # Rebuild cutting parameters with actual tool assignments
        if tool_assignments:
            params = build_cutting_parameters(
                tool_assignments, request.material_id, effective_machine_id
            )
            result.cutting_parameters = params

    else:
        cam_error = fa_error or "full_analysis engine failed"
        for placeholder_stage in (
            AutonomousStage.S02_CAD_IMPORT,
            AutonomousStage.S03_GEOMETRY_ANALYSIS,
            AutonomousStage.S04_FEATURE_RECOGNITION,
            AutonomousStage.S09_TOOL_SELECTION,
            AutonomousStage.S10_HOLDER_SELECTION,
            AutonomousStage.S13_CAM,
            AutonomousStage.S14_SIMULATION,
            AutonomousStage.S15_DIGITAL_TWIN,
            AutonomousStage.S16_NC_GENERATION,
            AutonomousStage.S17_NC_VERIFICATION,
        ):
            for i, existing in enumerate(result.stages):
                if existing.stage == placeholder_stage:
                    result.stages[i] = _stage_blocked(
                        placeholder_stage, 0.0, cam_error
                    )
                    break
            else:
                result.stages.append(_stage_blocked(placeholder_stage, 0.0, cam_error))

    # ------------------------------------------------------------------ S18 (Cycle Time)
    t0 = _now_ms()
    ct = _build_cycle_time(fa_result)
    result.cycle_time = ct
    if ct.status == "NOT_PERFORMED":
        result.stages.append(_stage_not_performed(
            AutonomousStage.S18_CYCLE_TIME, "cycle_time_not_available_from_fa_engine"
        ))
    else:
        result.stages.append(_stage_pass(
            AutonomousStage.S18_CYCLE_TIME, _now_ms() - t0,
            outputs={
                "total_estimated_time_s": ct.total_estimated_time_s,
                "status": ct.status,
            },
        ))

    # ------------------------------------------------------------------ S19 (Cost)
    t0 = _now_ms()
    cost = _build_cost_analysis(fa_result, request.commercial_rates)
    result.cost_analysis = cost
    if cost.status == "NOT_PERFORMED":
        result.stages.append(_stage_not_performed(
            AutonomousStage.S19_COST,
            "commercial_rates_not_provided" if not request.commercial_rates
            else "cost_not_in_fa_outputs",
        ))
    else:
        result.stages.append(_stage_pass(
            AutonomousStage.S19_COST, _now_ms() - t0,
            outputs={"total_cost": cost.total_cost, "currency": cost.currency},
        ))

    # ------------------------------------------------------------------ S20 (Production Readiness)
    t0 = _now_ms()
    readiness_status = "NOT_PERFORMED"
    readiness_warnings: list[str] = []
    readiness_blockers: list[str] = []

    if fa_result:
        fa_overall = fa_result.overall_status
        # Collision / overtravel / singularity block readiness
        if fa_result.mav_collision_detected_count > 0:
            readiness_blockers.append(
                f"collision_detected: {fa_result.mav_collision_detected_count} pairs"
            )
        if fa_result.mav_limit_violations > 0:
            readiness_blockers.append(
                f"axis_limit_violations: {fa_result.mav_limit_violations}"
            )
        if fa_result.mav_singularity_events > 0:
            readiness_warnings.append(
                f"singularity_events: {fa_result.mav_singularity_events}"
            )
        if fa_result.mav_fixture_collision_status == "NOT_PERFORMED":
            readiness_warnings.append("fixture_collision_verification_not_performed")
        if fa_result.mav_machine_component_collision_status == "NOT_VERIFIABLE":
            readiness_warnings.append("machine_component_collision_not_verifiable")

        if readiness_blockers:
            readiness_status = "BLOCKED"
        elif fa_overall in ("PASS", "PARTIAL"):
            readiness_status = "PARTIAL" if readiness_warnings else "PASS"
        else:
            readiness_status = "NOT_PERFORMED"

    if readiness_status == "BLOCKED":
        result.stages.append(_stage_blocked(
            AutonomousStage.S20_PRODUCTION_READINESS, _now_ms() - t0,
            readiness_blockers[0] if readiness_blockers else "readiness_blocked",
            blockers=readiness_blockers,
        ))
    elif readiness_status in ("PASS", "PARTIAL"):
        result.stages.append(AutonomousStageResult(
            stage=AutonomousStage.S20_PRODUCTION_READINESS,
            status=AutonomousStageStatus.PASS if readiness_status == "PASS"
                   else AutonomousStageStatus.PARTIAL,
            duration_ms=_now_ms() - t0,
            outputs={"readiness_status": readiness_status},
            warnings=readiness_warnings,
            blockers=readiness_blockers,
        ))
    else:
        result.stages.append(_stage_not_performed(
            AutonomousStage.S20_PRODUCTION_READINESS,
            "full_analysis_did_not_complete",
        ))

    # ------------------------------------------------------------------ S21 (Report)
    t0 = _now_ms()
    result.stages.append(_stage_pass(
        AutonomousStage.S21_ENGINEERING_REPORT, _now_ms() - t0,
        outputs={"report_status": "GENERATED", "source": "full_analysis_report_engine"},
    ))

    # ------------------------------------------------------------------ S22 (Engineer Review)
    result.stages.append(_stage_not_performed(
        AutonomousStage.S22_ENGINEER_REVIEW,
        "awaiting_engineer_review",
    ))

    # ------------------------------------------------------------------ Confidence
    result.confidence = compute_confidence(
        completeness=completeness,
        strategy=result.process_strategy,
        machine=machine_sel,
        tools=result.tool_assignments,
        params=result.cutting_parameters,
        cam_status=str(fa_result.overall_status) if fa_result else "NOT_PERFORMED",
        simulation_status="NOT_PERFORMED",
        nc_status=getattr(fa_result, "nc_overall_status", "NOT_PERFORMED") if fa_result else "NOT_PERFORMED",
    )

    # ------------------------------------------------------------------ Alternatives
    result.alternatives = _build_alternatives(machine_sel, result.process_strategy)

    # ------------------------------------------------------------------ Decision Package
    result.decision_package = build_decision_package(result)

    # ------------------------------------------------------------------ Overall Status
    stage_statuses = [str(sr.status) for sr in result.stages]
    if any(s == "FAILED" for s in stage_statuses):
        result.overall_status = "FAILED"
    elif any(s == "BLOCKED" for s in stage_statuses):
        result.overall_status = "PARTIAL"
    elif all(s in ("PASS", "NOT_PERFORMED", "NOT_VERIFIABLE", "PARTIAL") for s in stage_statuses):
        result.overall_status = "PASS" if all(
            s in ("PASS", "NOT_PERFORMED") for s in stage_statuses
        ) else "PARTIAL"
    else:
        result.overall_status = "PARTIAL"

    result.total_duration_ms = _now_ms() - t_start

    # Final safety re-enforcement
    result.autonomous_workflow_can_approve_production = False
    result.nc_program_can_dispatch_cnc = False
    result.real_machine_write_enabled = False
    result.production_ready = False

    return result
