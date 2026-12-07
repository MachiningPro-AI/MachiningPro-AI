"""
Autonomous Manufacturing Engineering Orchestrator — Data Models.

AUTONOMOUS_WORKFLOW_CAN_APPROVE_PRODUCTION=NO
FULL_AUTO_ANALYSIS_CAN_APPROVE_PRODUCTION=NO
NC_PROGRAM_CAN_DISPATCH_CNC=NO
REAL_MACHINE_WRITE_ENABLED=NO
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any

# ---------------------------------------------------------------------------
# Stage identifiers
# ---------------------------------------------------------------------------

class AutonomousStage(StrEnum):
    S01_INPUT              = "S01_INPUT"
    S02_CAD_IMPORT         = "S02_CAD_IMPORT"
    S03_GEOMETRY_ANALYSIS  = "S03_GEOMETRY_ANALYSIS"
    S04_FEATURE_RECOGNITION= "S04_FEATURE_RECOGNITION"
    S05_MATERIAL           = "S05_MATERIAL"
    S06_STOCK              = "S06_STOCK"
    S07_PROCESS_STRATEGY   = "S07_PROCESS_STRATEGY"
    S08_MACHINE_SELECTION  = "S08_MACHINE_SELECTION"
    S09_TOOL_SELECTION     = "S09_TOOL_SELECTION"
    S10_HOLDER_SELECTION   = "S10_HOLDER_SELECTION"
    S11_CUTTING_PARAMETERS = "S11_CUTTING_PARAMETERS"
    S12_OPERATION_PLANNING = "S12_OPERATION_PLANNING"
    S13_CAM                = "S13_CAM"
    S14_SIMULATION         = "S14_SIMULATION"
    S15_DIGITAL_TWIN       = "S15_DIGITAL_TWIN"
    S16_NC_GENERATION      = "S16_NC_GENERATION"
    S17_NC_VERIFICATION    = "S17_NC_VERIFICATION"
    S18_CYCLE_TIME         = "S18_CYCLE_TIME"
    S19_COST               = "S19_COST"
    S20_PRODUCTION_READINESS = "S20_PRODUCTION_READINESS"
    S21_ENGINEERING_REPORT = "S21_ENGINEERING_REPORT"
    S22_ENGINEER_REVIEW    = "S22_ENGINEER_REVIEW"


# ---------------------------------------------------------------------------
# Stage execution state
# ---------------------------------------------------------------------------

class AutonomousStageStatus(StrEnum):
    NOT_STARTED    = "NOT_STARTED"
    READY          = "READY"
    RUNNING        = "RUNNING"
    PASS           = "PASS"
    PARTIAL        = "PARTIAL"
    BLOCKED        = "BLOCKED"
    NOT_PERFORMED  = "NOT_PERFORMED"
    NOT_VERIFIABLE = "NOT_VERIFIABLE"
    FAILED         = "FAILED"
    STALE          = "STALE"


# ---------------------------------------------------------------------------
# Input completeness
# ---------------------------------------------------------------------------

class InputStatus(StrEnum):
    PROVIDED               = "PROVIDED"
    INFERRED_FROM_GEOMETRY = "INFERRED_FROM_GEOMETRY"
    NOT_PROVIDED           = "NOT_PROVIDED"
    NOT_REQUIRED           = "NOT_REQUIRED"


@dataclass
class InputCompletenessResult:
    cad_file: InputStatus = InputStatus.NOT_PROVIDED
    material: InputStatus = InputStatus.NOT_PROVIDED
    quantity: InputStatus = InputStatus.NOT_PROVIDED
    stock: InputStatus = InputStatus.NOT_PROVIDED
    tolerance_requirements: InputStatus = InputStatus.NOT_PROVIDED
    surface_requirements: InputStatus = InputStatus.NOT_PROVIDED
    machine_constraints: InputStatus = InputStatus.NOT_PROVIDED
    tool_constraints: InputStatus = InputStatus.NOT_PROVIDED
    fixture: InputStatus = InputStatus.NOT_PROVIDED
    commercial_rates: InputStatus = InputStatus.NOT_PROVIDED
    # Flags
    can_proceed: bool = False
    missing_critical: list[str] = field(default_factory=list)
    missing_optional: list[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Engineering questions
# ---------------------------------------------------------------------------

@dataclass
class EngineeringQuestion:
    question_id: str
    stage: AutonomousStage
    priority: str          # CRITICAL | HIGH | MEDIUM | LOW
    field: str             # e.g. "material", "quantity"
    question_text: str
    impact: str            # what degrades if unanswered
    answer: Any = None
    answered: bool = False


# ---------------------------------------------------------------------------
# Process strategy
# ---------------------------------------------------------------------------

class ProcessStrategy(StrEnum):
    THREE_AXIS_MILLING     = "THREE_AXIS_MILLING"
    FOUR_AXIS_INDEXED      = "FOUR_AXIS_INDEXED"
    THREE_PLUS_TWO         = "THREE_PLUS_TWO"
    TURNING                = "TURNING"
    MILL_TURN              = "MILL_TURN"
    DRILLING               = "DRILLING"
    BORING                 = "BORING"
    REAMING                = "REAMING"
    THREADING              = "THREADING"
    UNKNOWN                = "UNKNOWN"


@dataclass
class ProcessStrategyResult:
    recommended: ProcessStrategy = ProcessStrategy.UNKNOWN
    alternatives: list[ProcessStrategy] = field(default_factory=list)
    rationale: str = ""
    confidence: str = "LOW"      # HIGH | MEDIUM | LOW
    limitations: list[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Machine selection with alternatives
# ---------------------------------------------------------------------------

@dataclass
class MachineCandidate:
    machine_id: str
    manufacturer: str = ""
    model: str = ""
    axis_count: int = 3
    rank: int = 1
    selection_reason: str = ""
    rejection_reason: str = ""
    confidence: str = "LOW"


@dataclass
class AutonomousMachineSelectionResult:
    selected: MachineCandidate | None = None
    alternatives: list[MachineCandidate] = field(default_factory=list)
    rejected: list[MachineCandidate] = field(default_factory=list)
    selection_status: str = "NOT_PERFORMED"   # SELECTED | BLOCKED | NOT_PERFORMED
    selection_reason: str = ""
    confidence: str = "LOW"


# ---------------------------------------------------------------------------
# Tool selection with alternatives
# ---------------------------------------------------------------------------

@dataclass
class ToolAssignmentResult:
    feature_id: str = ""
    operation: str = ""
    tool_id: str = ""
    tool_description: str = ""
    holder_id: str = ""
    holder_description: str = ""
    gauge_length_mm: float | None = None
    total_assembly_mm: float | None = None
    selection_status: str = "NOT_PERFORMED"
    selection_reason: str = ""
    alternatives: list[dict] = field(default_factory=list)
    confidence: str = "LOW"


# ---------------------------------------------------------------------------
# Cutting parameter provenance
# ---------------------------------------------------------------------------

@dataclass
class CuttingParameterRecord:
    operation: str = ""
    material_id: str = ""
    tool_id: str = ""
    vc_m_min: float | None = None
    rpm: float | None = None
    rpm_final: float | None = None       # after machine-limit clamping
    fz_mm: float | None = None
    feed_mm_min: float | None = None
    ap_mm: float | None = None
    ae_mm: float | None = None
    source: str = "NOT_PROVIDED"         # catalog | engineering_library | validated_rule | user_input
    provenance: str = "NOT_PROVIDED"
    # Machine limit clamping
    rpm_raw: float | None = None
    rpm_machine_limit: float | None = None
    rpm_clamped: bool = False
    rpm_limiting_reason: str = ""
    feed_raw: float | None = None
    feed_machine_limit: float | None = None
    feed_clamped: bool = False
    feed_limiting_reason: str = ""
    confidence: str = "LOW"


# ---------------------------------------------------------------------------
# Setup / operation planning
# ---------------------------------------------------------------------------

@dataclass
class SetupResult:
    setup_index: int = 0
    orientation: str = ""
    wcs: str = ""
    features: list[str] = field(default_factory=list)
    operations: list[str] = field(default_factory=list)


@dataclass
class AutonomousOperationPlanResult:
    setups: list[SetupResult] = field(default_factory=list)
    setup_count: int = 0
    setup_status: str = "NOT_PERFORMED"   # COMPLETE | PARTIAL | NOT_PERFORMED
    operations: list[dict] = field(default_factory=list)
    operation_count: int = 0
    rationale: str = ""


# ---------------------------------------------------------------------------
# Confidence model
# ---------------------------------------------------------------------------

@dataclass
class EngineeringConfidence:
    geometry_confidence: str = "LOW"
    feature_confidence: str = "LOW"
    machine_selection_confidence: str = "LOW"
    tool_selection_confidence: str = "LOW"
    parameter_confidence: str = "LOW"
    cam_confidence: str = "LOW"
    simulation_confidence: str = "LOW"
    nc_confidence: str = "LOW"
    cost_confidence: str = "LOW"
    overall_confidence: str = "LOW"
    confidence_note: str = "Confidence is HEURISTIC — not a calibrated statistical probability."


# ---------------------------------------------------------------------------
# Cycle time
# ---------------------------------------------------------------------------

@dataclass
class CycleTimeResult:
    cutting_time_s: float | None = None
    rapid_time_s: float | None = None
    tool_change_time_s: float | None = None
    index_time_s: float | None = None
    total_estimated_time_s: float | None = None
    status: str = "NOT_PERFORMED"
    provenance: str = "NOT_PROVIDED"
    confidence: str = "LOW"


# ---------------------------------------------------------------------------
# Cost analysis
# ---------------------------------------------------------------------------

@dataclass
class CostAnalysisResult:
    material_cost: float | None = None
    machine_cost: float | None = None
    tooling_cost: float | None = None
    labor_cost: float | None = None
    energy_cost: float | None = None
    setup_cost: float | None = None
    quality_cost: float | None = None
    other_cost: float | None = None
    total_cost: float | None = None
    currency: str = "NOT_PROVIDED"
    status: str = "NOT_PERFORMED"
    missing_rates: list[str] = field(default_factory=list)
    confidence: str = "LOW"
    provenance: str = "NOT_PROVIDED"


# ---------------------------------------------------------------------------
# Engineering alternatives
# ---------------------------------------------------------------------------

@dataclass
class EngineeringAlternative:
    alternative_id: str = ""
    category: str = ""    # MACHINE | TOOL | STRATEGY | PARAMETER
    description: str = ""
    rationale: str = ""
    trade_off: str = ""


# ---------------------------------------------------------------------------
# Stage result
# ---------------------------------------------------------------------------

@dataclass
class AutonomousStageResult:
    stage: AutonomousStage
    status: AutonomousStageStatus
    duration_ms: float = 0.0
    outputs: dict[str, Any] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    missing_inputs: list[str] = field(default_factory=list)
    blockers: list[str] = field(default_factory=list)
    method: str = ""
    provenance: str = ""


# ---------------------------------------------------------------------------
# Engineering Decision Package
# ---------------------------------------------------------------------------

@dataclass
class EngineeringDecisionPackage:
    package_id: str = field(default_factory=lambda: str(uuid.uuid4())[:12])
    # Input summary
    file_ref: str = ""
    input_completeness: InputCompletenessResult | None = None
    missing_inputs: list[str] = field(default_factory=list)
    engineering_questions: list[EngineeringQuestion] = field(default_factory=list)
    unanswered_questions: int = 0
    # Analysis
    feature_count: int = 0
    feature_types: list[str] = field(default_factory=list)
    # Strategy
    process_strategy: ProcessStrategyResult | None = None
    # Machine
    machine_selection: AutonomousMachineSelectionResult | None = None
    # Tools / Holders
    tool_assignments: list[ToolAssignmentResult] = field(default_factory=list)
    # Parameters
    cutting_parameters: list[CuttingParameterRecord] = field(default_factory=list)
    # Operations
    operation_plan: AutonomousOperationPlanResult | None = None
    # CAM/Simulation
    cam_status: str = "NOT_PERFORMED"
    simulation_status: str = "NOT_PERFORMED"
    digital_twin_status: str = "NOT_PERFORMED"
    # NC
    nc_generation_status: str = "NOT_PERFORMED"
    nc_verification_status: str = "NOT_PERFORMED"
    # Timing / Cost
    cycle_time: CycleTimeResult | None = None
    cost_analysis: CostAnalysisResult | None = None
    # Readiness
    production_readiness_status: str = "NOT_PERFORMED"
    blockers: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    # Confidence
    confidence: EngineeringConfidence | None = None
    # Alternatives
    alternatives: list[EngineeringAlternative] = field(default_factory=list)
    # Engineer review
    engineer_review_status: str = "PENDING"
    # Safety invariants — hardcoded
    autonomous_workflow_can_approve_production: bool = False
    nc_program_can_dispatch_cnc: bool = False
    real_machine_write_enabled: bool = False
    production_ready: bool = False


# ---------------------------------------------------------------------------
# Top-level workflow request / result
# ---------------------------------------------------------------------------

@dataclass
class AutonomousWorkflowRequest:
    file_ref: str
    material_id: str | None = None
    machine_id: str | None = None
    quantity: int | None = None
    quality_mode: str = "BALANCED"
    post_profile_id: str = "GENERIC_ISO_TEST_v1"
    stock_bbox: dict[str, float] | None = None
    fixture_ref: str | None = None
    commercial_rates: dict[str, float] | None = None
    engineer_constraints: dict[str, Any] | None = None
    request_id: str = field(default_factory=lambda: str(uuid.uuid4())[:12])


@dataclass
class AutonomousWorkflowResult:
    request_id: str
    request: AutonomousWorkflowRequest
    stages: list[AutonomousStageResult] = field(default_factory=list)
    overall_status: str = "PENDING"
    total_duration_ms: float = 0.0
    # Key results
    input_completeness: InputCompletenessResult | None = None
    engineering_questions: list[EngineeringQuestion] = field(default_factory=list)
    process_strategy: ProcessStrategyResult | None = None
    machine_selection: AutonomousMachineSelectionResult | None = None
    tool_assignments: list[ToolAssignmentResult] = field(default_factory=list)
    cutting_parameters: list[CuttingParameterRecord] = field(default_factory=list)
    operation_plan: AutonomousOperationPlanResult | None = None
    cycle_time: CycleTimeResult | None = None
    cost_analysis: CostAnalysisResult | None = None
    confidence: EngineeringConfidence | None = None
    alternatives: list[EngineeringAlternative] = field(default_factory=list)
    decision_package: EngineeringDecisionPackage | None = None
    # Full analysis result reference
    full_analysis_request_id: str | None = None
    full_analysis_overall_status: str = "NOT_PERFORMED"
    # Override log
    override_log: list[dict] = field(default_factory=list)
    # Safety invariants — hardcoded, never overridable
    autonomous_workflow_can_approve_production: bool = False
    nc_program_can_dispatch_cnc: bool = False
    real_machine_write_enabled: bool = False
    production_ready: bool = False
