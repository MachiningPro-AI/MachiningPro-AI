"""
Full Auto Analysis data models — 25-stage pipeline.

FULL_AUTO_ANALYSIS_CAN_APPROVE_PRODUCTION=NO
FULL_AUTO_ANALYSIS_CAN_RELEASE_PRODUCTION=NO
FULL_AUTO_ANALYSIS_CAN_DISPATCH_CNC=NO
NC_PROGRAM_CAN_DISPATCH_CNC=NO
NC_PROGRAM_PRODUCTION_RELEASE=NO
REAL_MACHINE_WRITE_ENABLED=NO
AUTO_APPROVAL_ADDED=NO
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any


class FullAnalysisStage(StrEnum):
    S01_INPUT_RESOLUTION = "S01_INPUT_RESOLUTION"
    S02_CAD_IMPORT = "S02_CAD_IMPORT"
    S03_GEOMETRY_VALIDATION = "S03_GEOMETRY_VALIDATION"
    S04_FEATURE_RECOGNITION = "S04_FEATURE_RECOGNITION"
    S05_MATERIAL_RESOLUTION = "S05_MATERIAL_RESOLUTION"
    S06_STOCK_RESOLUTION = "S06_STOCK_RESOLUTION"
    S07_MACHINE_SELECTION = "S07_MACHINE_SELECTION"
    S08_TOOL_SELECTION = "S08_TOOL_SELECTION"
    S09_HOLDER_SELECTION = "S09_HOLDER_SELECTION"
    S10_CUTTING_PARAMETERS = "S10_CUTTING_PARAMETERS"
    S11_OPERATION_PLANNING = "S11_OPERATION_PLANNING"
    S12_AUTO_CAM = "S12_AUTO_CAM"
    S13_TOOLPATH_GENERATION = "S13_TOOLPATH_GENERATION"
    S14_STOCK_REMOVAL_SIMULATION = "S14_STOCK_REMOVAL_SIMULATION"
    S15_GOUGE_CHECK = "S15_GOUGE_CHECK"
    S16_COLLISION_CHECK = "S16_COLLISION_CHECK"
    S17_KINEMATICS_VERIFICATION = "S17_KINEMATICS_VERIFICATION"
    S18_REMAINING_MATERIAL = "S18_REMAINING_MATERIAL"
    S19_CYCLE_TIME_ESTIMATION = "S19_CYCLE_TIME_ESTIMATION"
    S20_COST_ESTIMATION = "S20_COST_ESTIMATION"
    S21_REPORT_GENERATION = "S21_REPORT_GENERATION"
    S22_NC_GENERATION = "S22_NC_GENERATION"
    S23_NC_VERIFICATION = "S23_NC_VERIFICATION"
    S24_NC_ROUNDTRIP = "S24_NC_ROUNDTRIP"
    S25_ENGINEER_REVIEW_GATE = "S25_ENGINEER_REVIEW_GATE"


class StageStatus(StrEnum):
    PENDING = "PENDING"
    RUNNING = "RUNNING"
    PASS = "PASS"
    FAIL = "FAIL"
    PARTIAL = "PARTIAL"
    WARNING = "WARNING"
    NOT_PROVIDED = "NOT_PROVIDED"
    NOT_VERIFIABLE = "NOT_VERIFIABLE"
    NOT_PERFORMED = "NOT_PERFORMED"
    INSUFFICIENT_DATA = "INSUFFICIENT_DATA"
    NOT_IMPLEMENTED = "NOT_IMPLEMENTED"
    BLOCKED = "BLOCKED"


@dataclass
class StageResult:
    stage: FullAnalysisStage
    status: StageStatus
    duration_ms: float = 0.0
    inputs: dict[str, Any] = field(default_factory=dict)
    outputs: dict[str, Any] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    missing_inputs: list[str] = field(default_factory=list)
    blockers: list[str] = field(default_factory=list)
    method: str = ""
    fidelity: str = ""
    provenance: str = ""


@dataclass
class FullAnalysisRequest:
    file_ref: str
    material_id: str | None = None
    machine_id: str | None = None
    quality_mode: str = "BALANCED"
    post_profile_id: str = "GENERIC_ISO_TEST_v1"
    features: list[dict[str, Any]] = field(default_factory=list)
    stock_bbox: dict[str, float] | None = None
    wcs_ref: str = "WCS_PART_ORIGIN"
    request_id: str = field(default_factory=lambda: str(uuid.uuid4())[:12])


@dataclass
class FullAnalysisResult:
    request_id: str
    request: FullAnalysisRequest
    stages: list[StageResult] = field(default_factory=list)
    overall_status: str = "PENDING"
    total_duration_ms: float = 0.0
    nc_program_text: str | None = None
    nc_program_line_count: int = 0
    roundtrip_status: str = "NOT_PERFORMED"
    roundtrip_max_deviation_mm: float | None = None
    roundtrip_mean_deviation_mm: float | None = None
    roundtrip_rms_deviation_mm: float | None = None
    roundtrip_feed_mismatch_count: int = 0
    roundtrip_tool_mismatch_count: int = 0
    roundtrip_wcs_mismatch_count: int = 0
    roundtrip_motion_type_mismatch_count: int = 0
    roundtrip_arc_mismatch_count: int = 0
    roundtrip_parser_status: str = "NOT_PERFORMED"
    # NC Reconstruction (beta.8 Part 3) — set by orchestrator after S24
    nc_reconstruction_status: str = "NOT_PERFORMED"
    nc_overlay_status: str = "NOT_PERFORMED"
    nc_position_status: str = "NOT_PERFORMED"
    nc_feed_status: str = "NOT_PERFORMED"
    nc_tool_status: str = "NOT_PERFORMED"
    nc_wcs_status: str = "NOT_PERFORMED"
    nc_modal_status: str = "NOT_PERFORMED"
    nc_unit_status: str = "NOT_PERFORMED"
    nc_arc_status: str = "NOT_PERFORMED"
    nc_machine_limit_status: str = "NOT_PERFORMED"
    nc_rapid_safety_status: str = "NOT_PERFORMED"
    nc_overall_status: str = "NOT_PERFORMED"
    nc_segment_count: int = 0
    nc_cam_segment_count: int = 0
    nc_matched_segment_count: int = 0
    nc_max_position_deviation_mm: float | None = None
    nc_mean_position_deviation_mm: float | None = None
    nc_rms_position_deviation_mm: float | None = None
    nc_feed_mismatch_count: int = 0
    nc_tool_mismatch_count: int = 0
    nc_wcs_mismatch_count: int = 0
    nc_arc_mismatch_count: int = 0
    nc_spindle_mismatch_count: int = 0
    nc_spindle_state_mismatch_count: int = 0
    nc_spindle_direction_mismatch_count: int = 0
    nc_coolant_mismatch_count: int = 0
    nc_spindle_diff_status: str = "NOT_PERFORMED"
    nc_coolant_diff_status: str = "NOT_PERFORMED"
    nc_rapid_count: int = 0
    nc_machine_limit_violations: list[dict] = field(default_factory=list)
    # NC overlay segments for 3D visualization (serialized for frontend)
    nc_overlay_segments: list[dict] = field(default_factory=list)
    nc_cam_overlay_segments: list[dict] = field(default_factory=list)
    blockers: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    # Multi-Axis Verification (beta.9 Part 3/4/5)
    mav_topology: str = "NOT_PERFORMED"
    mav_machine_id: str = ""
    mav_machine_geometry_fidelity: str = "NOT_AVAILABLE"
    mav_tool_geometry_fidelity: str = "NOT_AVAILABLE"
    mav_holder_geometry_fidelity: str = "NOT_AVAILABLE"
    mav_assembly_fidelity: str = "NOT_AVAILABLE"
    mav_segments_checked: int = 0
    mav_motion_status: str = "NOT_PERFORMED"
    mav_limit_violations: int = 0
    mav_singularity_events: int = 0
    mav_near_singularity_events: int = 0
    mav_kinematic_continuity_status: str = "NOT_PERFORMED"
    mav_rotary_jump_count: int = 0
    mav_max_rotary_jump_deg: float = 0.0
    mav_ik_branch_change_count: int = 0
    mav_envelope_status: str = "NOT_PERFORMED"
    mav_envelope_violation_count: int = 0
    mav_collision_pair_count: int = 0
    mav_collision_detected_count: int = 0
    mav_not_performed_count: int = 0
    mav_not_verifiable_count: int = 0
    mav_fixture_collision_status: str = "NOT_PERFORMED"
    mav_machine_component_collision_status: str = "NOT_VERIFIABLE"
    mav_collision_pairs: list[dict] = field(default_factory=list)
    mav_overall_status: str = "NOT_PERFORMED"
    mav_production_authority: str = "NONE"
    mav_three_plus_two_status: str = "NOT_PERFORMED"
    mav_simultaneous_5axis_status: str = "NO"
    # Safety invariants — hardcoded, never overridable
    full_auto_analysis_can_approve_production: bool = False
    full_auto_analysis_can_release_production: bool = False
    full_auto_analysis_can_dispatch_cnc: bool = False
    nc_program_can_dispatch_cnc: bool = False
    nc_program_production_release: bool = False
    real_machine_write_enabled: bool = False
    auto_approval_added: bool = False
    is_engineering_preview: bool = True
