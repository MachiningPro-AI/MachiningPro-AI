"""
Stage dependency graph for the Autonomous Manufacturing Engineering Orchestrator.

Each stage declares its required inputs, dependencies, outputs, failure modes,
and what becomes stale when upstream results change.

FAIL_CLOSED_STAGE_EXECUTION_READY=YES
No stage returns PASS when mandatory dependencies are missing.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .models import AutonomousStage


@dataclass(frozen=True)
class StageDependencySpec:
    stage: AutonomousStage
    required_inputs: tuple[str, ...] = field(default_factory=tuple)
    optional_inputs: tuple[str, ...] = field(default_factory=tuple)
    depends_on: tuple[AutonomousStage, ...] = field(default_factory=tuple)
    outputs: tuple[str, ...] = field(default_factory=tuple)
    failure_modes: tuple[str, ...] = field(default_factory=tuple)
    stale_when_changed: tuple[str, ...] = field(default_factory=tuple)


STAGE_DEPENDENCY_GRAPH: dict[AutonomousStage, StageDependencySpec] = {
    AutonomousStage.S01_INPUT: StageDependencySpec(
        stage=AutonomousStage.S01_INPUT,
        required_inputs=("file_ref",),
        optional_inputs=("material_id", "machine_id", "quantity", "stock_bbox",
                         "fixture_ref", "commercial_rates", "engineer_constraints"),
        depends_on=(),
        outputs=("input_completeness", "engineering_questions"),
        failure_modes=("file_ref_missing",),
        stale_when_changed=("file_ref", "material_id", "machine_id"),
    ),
    AutonomousStage.S02_CAD_IMPORT: StageDependencySpec(
        stage=AutonomousStage.S02_CAD_IMPORT,
        required_inputs=("file_ref",),
        optional_inputs=(),
        depends_on=(AutonomousStage.S01_INPUT,),
        outputs=("cad_geometry", "bounding_box"),
        failure_modes=("file_not_found", "unsupported_format", "parse_error"),
        stale_when_changed=("file_ref",),
    ),
    AutonomousStage.S03_GEOMETRY_ANALYSIS: StageDependencySpec(
        stage=AutonomousStage.S03_GEOMETRY_ANALYSIS,
        required_inputs=("cad_geometry",),
        optional_inputs=(),
        depends_on=(AutonomousStage.S02_CAD_IMPORT,),
        outputs=("geometry_summary", "axis_symmetry", "envelope"),
        failure_modes=("geometry_invalid", "insufficient_topology"),
        stale_when_changed=("cad_geometry",),
    ),
    AutonomousStage.S04_FEATURE_RECOGNITION: StageDependencySpec(
        stage=AutonomousStage.S04_FEATURE_RECOGNITION,
        required_inputs=("cad_geometry",),
        optional_inputs=(),
        depends_on=(AutonomousStage.S03_GEOMETRY_ANALYSIS,),
        outputs=("features", "feature_count", "feature_types"),
        failure_modes=("no_features_recognized", "partial_recognition"),
        stale_when_changed=("cad_geometry",),
    ),
    AutonomousStage.S05_MATERIAL: StageDependencySpec(
        stage=AutonomousStage.S05_MATERIAL,
        required_inputs=(),
        optional_inputs=("material_id",),
        depends_on=(AutonomousStage.S01_INPUT,),
        outputs=("material_record", "material_status"),
        failure_modes=("material_not_provided",),
        stale_when_changed=("material_id",),
    ),
    AutonomousStage.S06_STOCK: StageDependencySpec(
        stage=AutonomousStage.S06_STOCK,
        required_inputs=("cad_geometry",),
        optional_inputs=("stock_bbox",),
        depends_on=(AutonomousStage.S02_CAD_IMPORT,),
        outputs=("stock_model", "stock_volume"),
        failure_modes=("stock_not_determinable",),
        stale_when_changed=("cad_geometry", "stock_bbox"),
    ),
    AutonomousStage.S07_PROCESS_STRATEGY: StageDependencySpec(
        stage=AutonomousStage.S07_PROCESS_STRATEGY,
        required_inputs=("features",),
        optional_inputs=("machine_constraints", "material_record"),
        depends_on=(AutonomousStage.S04_FEATURE_RECOGNITION,),
        outputs=("process_strategy", "strategy_confidence"),
        failure_modes=("no_viable_strategy", "unsupported_geometry"),
        stale_when_changed=("features", "machine_constraints"),
    ),
    AutonomousStage.S08_MACHINE_SELECTION: StageDependencySpec(
        stage=AutonomousStage.S08_MACHINE_SELECTION,
        required_inputs=("process_strategy",),
        optional_inputs=("machine_id", "machine_constraints", "stock_model"),
        depends_on=(AutonomousStage.S07_PROCESS_STRATEGY,),
        outputs=("machine_selection", "alternative_machines"),
        failure_modes=("no_machine_fits_envelope", "machine_id_not_found",
                       "axis_count_insufficient"),
        stale_when_changed=("process_strategy", "machine_constraints", "stock_model"),
    ),
    AutonomousStage.S09_TOOL_SELECTION: StageDependencySpec(
        stage=AutonomousStage.S09_TOOL_SELECTION,
        required_inputs=("features", "machine_selection"),
        optional_inputs=("material_record", "tool_constraints"),
        depends_on=(AutonomousStage.S04_FEATURE_RECOGNITION,
                    AutonomousStage.S08_MACHINE_SELECTION),
        outputs=("tool_assignments",),
        failure_modes=("no_tool_adequate_reach", "catalog_no_match",
                       "material_cutting_data_missing"),
        stale_when_changed=("features", "machine_selection", "material_record"),
    ),
    AutonomousStage.S10_HOLDER_SELECTION: StageDependencySpec(
        stage=AutonomousStage.S10_HOLDER_SELECTION,
        required_inputs=("tool_assignments", "machine_selection"),
        optional_inputs=(),
        depends_on=(AutonomousStage.S09_TOOL_SELECTION,
                    AutonomousStage.S08_MACHINE_SELECTION),
        outputs=("tool_assignments",),   # enriched with holder data
        failure_modes=("holder_incompatible", "gauge_length_insufficient"),
        stale_when_changed=("tool_assignments", "machine_selection"),
    ),
    AutonomousStage.S11_CUTTING_PARAMETERS: StageDependencySpec(
        stage=AutonomousStage.S11_CUTTING_PARAMETERS,
        required_inputs=("tool_assignments",),
        optional_inputs=("material_record", "machine_selection"),
        depends_on=(AutonomousStage.S09_TOOL_SELECTION,
                    AutonomousStage.S10_HOLDER_SELECTION),
        outputs=("cutting_parameters",),
        failure_modes=("cutting_data_not_available", "rpm_exceeds_machine_limit"),
        stale_when_changed=("tool_assignments", "material_record", "machine_selection"),
    ),
    AutonomousStage.S12_OPERATION_PLANNING: StageDependencySpec(
        stage=AutonomousStage.S12_OPERATION_PLANNING,
        required_inputs=("features", "tool_assignments", "process_strategy"),
        optional_inputs=("fixture_ref",),
        depends_on=(AutonomousStage.S04_FEATURE_RECOGNITION,
                    AutonomousStage.S09_TOOL_SELECTION,
                    AutonomousStage.S07_PROCESS_STRATEGY),
        outputs=("operation_plan", "setup_count"),
        failure_modes=("operation_sequence_invalid", "fixture_data_missing"),
        stale_when_changed=("features", "tool_assignments", "process_strategy"),
    ),
    AutonomousStage.S13_CAM: StageDependencySpec(
        stage=AutonomousStage.S13_CAM,
        required_inputs=("operation_plan", "tool_assignments", "machine_selection"),
        optional_inputs=("cutting_parameters",),
        depends_on=(AutonomousStage.S12_OPERATION_PLANNING,
                    AutonomousStage.S08_MACHINE_SELECTION,
                    AutonomousStage.S09_TOOL_SELECTION),
        outputs=("cam_plan", "toolpath_groups"),
        failure_modes=("autocam_blocked", "toolpath_generation_failed"),
        stale_when_changed=(
            "operation_plan", "tool_assignments", "machine_selection",
            "cutting_parameters",
        ),
    ),
    AutonomousStage.S14_SIMULATION: StageDependencySpec(
        stage=AutonomousStage.S14_SIMULATION,
        required_inputs=("cam_plan",),
        optional_inputs=("fixture_ref",),
        depends_on=(AutonomousStage.S13_CAM,),
        outputs=("simulation_result",),
        failure_modes=("gouge_detected", "stock_removal_failed"),
        stale_when_changed=("cam_plan", "fixture_ref"),
    ),
    AutonomousStage.S15_DIGITAL_TWIN: StageDependencySpec(
        stage=AutonomousStage.S15_DIGITAL_TWIN,
        required_inputs=("machine_selection", "tool_assignments"),
        optional_inputs=("cam_plan", "fixture_ref"),
        depends_on=(AutonomousStage.S08_MACHINE_SELECTION,
                    AutonomousStage.S09_TOOL_SELECTION,
                    AutonomousStage.S13_CAM),
        outputs=("mav_result",),
        failure_modes=("collision_detected", "axis_limit_exceeded",
                       "singularity_detected", "machine_geometry_unavailable"),
        stale_when_changed=("machine_selection", "tool_assignments", "cam_plan"),
    ),
    AutonomousStage.S16_NC_GENERATION: StageDependencySpec(
        stage=AutonomousStage.S16_NC_GENERATION,
        required_inputs=("cam_plan", "machine_selection"),
        optional_inputs=("post_profile_id",),
        depends_on=(AutonomousStage.S13_CAM, AutonomousStage.S08_MACHINE_SELECTION),
        outputs=("nc_program_text", "nc_program_line_count"),
        failure_modes=("post_processor_blocked", "nc_generation_failed"),
        stale_when_changed=("cam_plan", "machine_selection", "post_profile_id"),
    ),
    AutonomousStage.S17_NC_VERIFICATION: StageDependencySpec(
        stage=AutonomousStage.S17_NC_VERIFICATION,
        required_inputs=("nc_program_text", "cam_plan"),
        optional_inputs=(),
        depends_on=(AutonomousStage.S16_NC_GENERATION, AutonomousStage.S13_CAM),
        outputs=("nc_verification_status", "nc_diff_summary"),
        failure_modes=("nc_parse_failed", "nc_mismatch_detected",
                       "machine_limit_violated"),
        stale_when_changed=("nc_program_text", "cam_plan"),
    ),
    AutonomousStage.S18_CYCLE_TIME: StageDependencySpec(
        stage=AutonomousStage.S18_CYCLE_TIME,
        required_inputs=("cam_plan",),
        optional_inputs=("machine_selection",),
        depends_on=(AutonomousStage.S13_CAM,),
        outputs=("cycle_time",),
        failure_modes=("insufficient_toolpath_data",),
        stale_when_changed=("cam_plan", "machine_selection"),
    ),
    AutonomousStage.S19_COST: StageDependencySpec(
        stage=AutonomousStage.S19_COST,
        required_inputs=("cycle_time",),
        optional_inputs=("commercial_rates", "machine_selection",
                         "tool_assignments", "material_record"),
        depends_on=(AutonomousStage.S18_CYCLE_TIME,),
        outputs=("cost_analysis",),
        failure_modes=("commercial_rates_not_provided",),
        stale_when_changed=("cycle_time", "commercial_rates", "machine_selection"),
    ),
    AutonomousStage.S20_PRODUCTION_READINESS: StageDependencySpec(
        stage=AutonomousStage.S20_PRODUCTION_READINESS,
        required_inputs=("full_analysis_result",),
        optional_inputs=(),
        depends_on=(AutonomousStage.S17_NC_VERIFICATION,
                    AutonomousStage.S15_DIGITAL_TWIN),
        outputs=("readiness_status", "blockers", "warnings"),
        failure_modes=("collision_blocks_readiness", "nc_failure_blocks_readiness",
                       "overtravel_blocks_readiness"),
        stale_when_changed=("nc_program_text", "mav_result", "cam_plan"),
    ),
    AutonomousStage.S21_ENGINEERING_REPORT: StageDependencySpec(
        stage=AutonomousStage.S21_ENGINEERING_REPORT,
        required_inputs=("full_analysis_result",),
        optional_inputs=("cost_analysis", "cycle_time"),
        depends_on=(AutonomousStage.S20_PRODUCTION_READINESS,),
        outputs=("report_snapshot",),
        failure_modes=("report_generation_failed",),
        stale_when_changed=("full_analysis_result",),
    ),
    AutonomousStage.S22_ENGINEER_REVIEW: StageDependencySpec(
        stage=AutonomousStage.S22_ENGINEER_REVIEW,
        required_inputs=("decision_package",),
        optional_inputs=(),
        depends_on=(AutonomousStage.S21_ENGINEERING_REPORT,),
        outputs=("engineer_review_status",),
        failure_modes=(),
        stale_when_changed=("decision_package",),
    ),
}


def get_dependencies(stage: AutonomousStage) -> tuple[AutonomousStage, ...]:
    """Return direct dependencies for a stage."""
    return STAGE_DEPENDENCY_GRAPH[stage].depends_on


def get_required_inputs(stage: AutonomousStage) -> tuple[str, ...]:
    """Return required input keys for a stage."""
    return STAGE_DEPENDENCY_GRAPH[stage].required_inputs


def stages_stale_after_change(changed_field: str) -> list[AutonomousStage]:
    """Return all stages that must be re-run when a field changes."""
    return [
        spec.stage
        for spec in STAGE_DEPENDENCY_GRAPH.values()
        if changed_field in spec.stale_when_changed
    ]
