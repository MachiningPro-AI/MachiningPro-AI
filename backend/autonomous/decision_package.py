"""
Engineering Decision Package builder.

Assembles the canonical ENGINEERING_DECISION_PACKAGE from all stage results.

ENGINEERING_DECISION_PACKAGE_READY=YES
"""

from __future__ import annotations

from .models import (
    AutonomousWorkflowResult,
    EngineeringDecisionPackage,
)


def build_decision_package(result: AutonomousWorkflowResult) -> EngineeringDecisionPackage:
    """
    Assemble the Engineering Decision Package from workflow result state.
    Safety invariants are enforced — never overridable.
    """
    unanswered = sum(1 for q in result.engineering_questions if not q.answered)

    # Collect feature info from first stage that has it
    feature_count = 0
    feature_types: list[str] = []
    for stage in result.stages:
        if "feature_count" in stage.outputs:
            feature_count = stage.outputs["feature_count"]
        if "feature_types" in stage.outputs:
            feature_types = stage.outputs["feature_types"]
            break

    # CAM/simulation/digital twin status from stage results
    cam_status = "NOT_PERFORMED"
    sim_status = "NOT_PERFORMED"
    dt_status = "NOT_PERFORMED"
    nc_gen_status = "NOT_PERFORMED"
    nc_ver_status = "NOT_PERFORMED"
    readiness_status = "NOT_PERFORMED"

    for sr in result.stages:
        s = str(sr.stage)
        st = str(sr.status)
        if s == "S13_CAM":
            cam_status = st
        elif s == "S14_SIMULATION":
            sim_status = st
        elif s == "S15_DIGITAL_TWIN":
            dt_status = st
        elif s == "S16_NC_GENERATION":
            nc_gen_status = st
        elif s == "S17_NC_VERIFICATION":
            nc_ver_status = st
        elif s == "S20_PRODUCTION_READINESS":
            readiness_status = st

    # Collect blockers / warnings from all stages
    all_blockers: list[str] = list(result.stages[0].blockers) if result.stages else []
    all_warnings: list[str] = []
    for sr in result.stages:
        all_blockers.extend(sr.blockers)
        all_warnings.extend(sr.warnings)

    return EngineeringDecisionPackage(
        file_ref=result.request.file_ref,
        input_completeness=result.input_completeness,
        missing_inputs=(
            result.input_completeness.missing_critical
            + result.input_completeness.missing_optional
        ) if result.input_completeness else [],
        engineering_questions=result.engineering_questions,
        unanswered_questions=unanswered,
        feature_count=feature_count,
        feature_types=feature_types,
        process_strategy=result.process_strategy,
        machine_selection=result.machine_selection,
        tool_assignments=result.tool_assignments,
        cutting_parameters=result.cutting_parameters,
        operation_plan=result.operation_plan,
        cam_status=cam_status,
        simulation_status=sim_status,
        digital_twin_status=dt_status,
        nc_generation_status=nc_gen_status,
        nc_verification_status=nc_ver_status,
        cycle_time=result.cycle_time,
        cost_analysis=result.cost_analysis,
        production_readiness_status=readiness_status,
        blockers=list(dict.fromkeys(all_blockers)),   # deduplicate
        warnings=list(dict.fromkeys(all_warnings)),
        confidence=result.confidence,
        alternatives=result.alternatives,
        engineer_review_status="PENDING",
        # Safety invariants — hardcoded
        autonomous_workflow_can_approve_production=False,
        nc_program_can_dispatch_cnc=False,
        real_machine_write_enabled=False,
        production_ready=False,
    )
