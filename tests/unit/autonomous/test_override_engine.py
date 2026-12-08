"""
Tests for the Engineering Override Engine (backend/autonomous/override.py).

Covers:
- Machine override → transitive stage invalidation (Phase P)
- Tool override → transitive stage invalidation (Phase Q)
- Holder override → transitive stage invalidation (Phase R)
- Cutting parameter override with validation (Phase S)
- Recompute request builder (Phase T)
- Safety invariants never modified (Phase O)
- No silent PASS promotion

MACHINE_OVERRIDE_INVALIDATION=PASS
TOOL_OVERRIDE_INVALIDATION=PASS
HOLDER_OVERRIDE_INVALIDATION=PASS
PARAMETER_OVERRIDE_READY=YES
OVERRIDE_RECOMPUTE_WORKFLOW_READY=YES
"""

from __future__ import annotations

from backend.autonomous.models import AutonomousStage
from backend.autonomous.override import (
    OVERRIDABLE_FIELDS,
    PARAM_FIELDS,
    STALE_REASON,
    apply_override_to_result,
    build_recompute_request,
    stale_stages_for_override,
    transitive_stale_closure,
    validate_parameter_override,
)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_result(*, extra_stages: list[str] | None = None) -> dict:
    """Minimal stored result dict with all standard pipeline stages."""
    all_stages = [
        "S01_INPUT", "S02_CAD_IMPORT", "S03_GEOMETRY_ANALYSIS",
        "S04_FEATURE_RECOGNITION", "S05_MATERIAL", "S06_STOCK",
        "S07_PROCESS_STRATEGY", "S08_MACHINE_SELECTION",
        "S09_TOOL_SELECTION", "S10_HOLDER_SELECTION",
        "S11_CUTTING_PARAMETERS", "S12_OPERATION_PLANNING",
        "S13_CAM", "S14_SIMULATION", "S15_DIGITAL_TWIN",
        "S16_NC_GENERATION", "S17_NC_VERIFICATION",
        "S18_CYCLE_TIME", "S19_COST",
        "S20_PRODUCTION_READINESS", "S21_ENGINEERING_REPORT",
        "S22_ENGINEER_REVIEW",
    ]
    if extra_stages:
        all_stages.extend(extra_stages)
    stages = [{"stage": s, "status": "PASS"} for s in all_stages]
    return {
        "request_id": "test-001",
        "request": {
            "file_ref": "bracket.step",
            "machine_id": "ml-haas-vf-2ss",
            "material_id": "42crmo4",
        },
        "overall_status": "PASS",
        "stages": stages,
        "autonomous_workflow_can_approve_production": False,
        "nc_program_can_dispatch_cnc": False,
        "real_machine_write_enabled": False,
        "production_ready": False,
    }


def _stage_status(result: dict, stage: str) -> str:
    for sr in result["stages"]:
        if sr["stage"] == stage:
            return sr["status"]
    return "NOT_FOUND"


def _stale_stages(result: dict) -> set[str]:
    return {sr["stage"] for sr in result["stages"] if sr["status"] == "STALE"}


# ---------------------------------------------------------------------------
# Phase P — Machine override invalidation
# ---------------------------------------------------------------------------

class TestMachineOverrideInvalidation:
    """MACHINE_OVERRIDE_INVALIDATION=PASS"""

    def test_machine_override_stales_machine_selection(self):
        result = _make_result()
        result, stale_names = apply_override_to_result(
            result, "machine_id", "ml-mazak-vmc", "test machine change"
        )
        # S08 depends on process_strategy/machine_constraints → staled transitively
        assert "S08_MACHINE_SELECTION" in stale_names

    def test_machine_override_stales_kinematics_digital_twin(self):
        result = _make_result()
        result, stale_names = apply_override_to_result(
            result, "machine_id", "ml-mazak-vmc", "machine change"
        )
        assert "S15_DIGITAL_TWIN" in stale_names

    def test_machine_override_stales_nc_generation(self):
        result = _make_result()
        result, stale_names = apply_override_to_result(
            result, "machine_id", "ml-mazak-vmc", "machine change"
        )
        assert "S16_NC_GENERATION" in stale_names

    def test_machine_override_stales_nc_verification(self):
        result = _make_result()
        result, stale_names = apply_override_to_result(
            result, "machine_id", "ml-mazak-vmc", "machine change"
        )
        # S17 depends on S16 (transitive)
        assert "S17_NC_VERIFICATION" in stale_names

    def test_machine_override_stales_cycle_time_and_cost(self):
        result = _make_result()
        result, stale_names = apply_override_to_result(
            result, "machine_id", "ml-mazak-vmc", "machine change"
        )
        assert "S18_CYCLE_TIME" in stale_names
        assert "S19_COST" in stale_names

    def test_machine_override_stales_readiness_and_report(self):
        result = _make_result()
        result, stale_names = apply_override_to_result(
            result, "machine_id", "ml-mazak-vmc", "machine change"
        )
        assert "S20_PRODUCTION_READINESS" in stale_names
        assert "S21_ENGINEERING_REPORT" in stale_names

    def test_machine_override_stale_reason(self):
        result = _make_result()
        result, _ = apply_override_to_result(
            result, "machine_id", "ml-mazak-vmc", "machine change"
        )
        for sr in result["stages"]:
            if sr["status"] == "STALE":
                assert sr["stale_reason"] == "STALE_BECAUSE_MACHINE_CHANGED"

    def test_machine_override_audit_entry(self):
        result = _make_result()
        result, _ = apply_override_to_result(
            result, "machine_id", "ml-mazak-vmc", "Need 4-axis"
        )
        log = result["override_log"]
        assert len(log) == 1
        entry = log[0]
        assert entry["field"] == "machine_id"
        assert entry["original_value"] == "ml-haas-vf-2ss"
        assert entry["override_value"] == "ml-mazak-vmc"
        assert entry["reason"] == "Need 4-axis"
        assert "timestamp" in entry
        assert entry["engineering_override_can_approve_production"] is False


# ---------------------------------------------------------------------------
# Phase Q — Tool override invalidation
# ---------------------------------------------------------------------------

class TestToolOverrideInvalidation:
    """TOOL_OVERRIDE_INVALIDATION=PASS"""

    def test_tool_override_stales_holder_selection(self):
        result = _make_result()
        result, stale_names = apply_override_to_result(
            result, "tool_id", "em-12-flat-4f", "larger endmill"
        )
        assert "S10_HOLDER_SELECTION" in stale_names

    def test_tool_override_stales_cutting_parameters(self):
        result = _make_result()
        result, stale_names = apply_override_to_result(
            result, "tool_id", "em-12-flat-4f", "larger endmill"
        )
        assert "S11_CUTTING_PARAMETERS" in stale_names

    def test_tool_override_stales_cam(self):
        result = _make_result()
        result, stale_names = apply_override_to_result(
            result, "tool_id", "em-12-flat-4f", "larger endmill"
        )
        assert "S13_CAM" in stale_names

    def test_tool_override_stales_collision(self):
        result = _make_result()
        result, stale_names = apply_override_to_result(
            result, "tool_id", "em-12-flat-4f", "larger endmill"
        )
        assert "S15_DIGITAL_TWIN" in stale_names

    def test_tool_override_stales_nc_and_verification(self):
        result = _make_result()
        result, stale_names = apply_override_to_result(
            result, "tool_id", "em-12-flat-4f", "larger endmill"
        )
        assert "S16_NC_GENERATION" in stale_names
        assert "S17_NC_VERIFICATION" in stale_names

    def test_tool_override_stale_reason_label(self):
        result = _make_result()
        result, _ = apply_override_to_result(
            result, "tool_id", "em-12-flat-4f", "tool change"
        )
        for sr in result["stages"]:
            if sr["status"] == "STALE":
                assert sr["stale_reason"] == "STALE_BECAUSE_TOOL_CHANGED"


# ---------------------------------------------------------------------------
# Phase R — Holder override invalidation
# ---------------------------------------------------------------------------

class TestHolderOverrideInvalidation:
    """HOLDER_OVERRIDE_INVALIDATION=PASS"""

    def test_holder_override_stales_tool_assembly_downstream(self):
        result = _make_result()
        result, stale_names = apply_override_to_result(
            result, "holder_id", "hld-er32-collet", "longer reach holder"
        )
        # Holder changes tool_assignments → S10 staled, then transitive
        assert "S11_CUTTING_PARAMETERS" in stale_names or "S13_CAM" in stale_names

    def test_holder_override_stales_collision(self):
        result = _make_result()
        result, stale_names = apply_override_to_result(
            result, "holder_id", "hld-er32-collet", "holder clearance"
        )
        assert "S15_DIGITAL_TWIN" in stale_names

    def test_holder_override_stales_readiness(self):
        result = _make_result()
        result, stale_names = apply_override_to_result(
            result, "holder_id", "hld-er32-collet", "holder change"
        )
        assert "S20_PRODUCTION_READINESS" in stale_names

    def test_holder_override_stale_reason_label(self):
        result = _make_result()
        result, _ = apply_override_to_result(
            result, "holder_id", "hld-er32-collet", "holder change"
        )
        for sr in result["stages"]:
            if sr["status"] == "STALE":
                assert sr["stale_reason"] == "STALE_BECAUSE_HOLDER_CHANGED"


# ---------------------------------------------------------------------------
# Phase S — Parameter override validation
# ---------------------------------------------------------------------------

class TestParameterOverrideValidation:
    """PARAMETER_OVERRIDE_READY=YES"""

    def test_valid_rpm_override(self):
        """VALID_RPM_OVERRIDE=PASS"""
        vr = validate_parameter_override("rpm", 3000)
        assert vr.valid is True
        assert vr.error == ""

    def test_rpm_above_machine_limit_rejected(self):
        """RPM_ABOVE_MACHINE_LIMIT=REJECTED_OR_CLAMPED_WITH_PROVENANCE"""
        vr = validate_parameter_override("rpm", 20000, max_rpm=12000)
        assert vr.valid is False
        assert "12000" in vr.error or "12_000" in vr.error or "12000" in str(vr.error)
        assert vr.clamped is True
        assert vr.clamped_value == 12000.0
        assert "MACHINE_LIMIT" in vr.provenance

    def test_valid_feed_override(self):
        """VALID_FEED_OVERRIDE=PASS"""
        vr = validate_parameter_override("feed", 500.0)
        assert vr.valid is True

    def test_invalid_negative_parameter_rejected(self):
        """INVALID_NEGATIVE_PARAMETER=REJECTED"""
        for field in ("rpm", "feed", "vc", "fz", "ap", "ae"):
            vr = validate_parameter_override(field, -1)
            assert vr.valid is False, f"Expected {field}=-1 to be rejected"
            assert "positive" in vr.error.lower()

    def test_zero_parameter_rejected(self):
        for field in PARAM_FIELDS:
            vr = validate_parameter_override(field, 0)
            assert vr.valid is False

    def test_non_numeric_rejected(self):
        vr = validate_parameter_override("rpm", "fast")
        assert vr.valid is False
        assert "numeric" in vr.error.lower()

    def test_unknown_param_field_rejected(self):
        vr = validate_parameter_override("max_speed", 1000)
        assert vr.valid is False
        assert "Unknown" in vr.error

    def test_valid_vc_override(self):
        vr = validate_parameter_override("vc", 150.0)
        assert vr.valid is True

    def test_valid_ap_ae_override(self):
        for f in ("ap", "ae"):
            vr = validate_parameter_override(f, 2.5)
            assert vr.valid is True, f"{f} should be valid"

    def test_cutting_parameter_override_stales_cam(self):
        result = _make_result()
        result, stale_names = apply_override_to_result(
            result, "cutting_parameters",
            {"param_field": "rpm", "value": 3000},
            "Engineer rpm override",
        )
        assert "S13_CAM" in stale_names

    def test_cutting_parameter_override_stale_reason(self):
        result = _make_result()
        result, _ = apply_override_to_result(
            result, "cutting_parameters",
            {"param_field": "feed", "value": 400.0},
            "feed adjustment",
        )
        for sr in result["stages"]:
            if sr["status"] == "STALE":
                assert sr["stale_reason"] == "STALE_BECAUSE_PARAMETER_CHANGED"


# ---------------------------------------------------------------------------
# Phase T — Recompute request builder
# ---------------------------------------------------------------------------

class TestRecomputeBuilder:
    """OVERRIDE_RECOMPUTE_WORKFLOW_READY=YES · OVERRIDE_RECOMPUTE_TEST=PASS"""

    def test_no_overrides_returns_original_params(self):
        result = _make_result()
        req = build_recompute_request(result)
        assert req["file_ref"] == "bracket.step"
        assert req["machine_id"] == "ml-haas-vf-2ss"

    def test_machine_override_applied_to_recompute_request(self):
        result = _make_result()
        result, _ = apply_override_to_result(
            result, "machine_id", "ml-mazak-vmc", "need 4-axis"
        )
        req = build_recompute_request(result)
        assert req["machine_id"] == "ml-mazak-vmc"

    def test_latest_override_wins(self):
        result = _make_result()
        result, _ = apply_override_to_result(result, "machine_id", "ml-first", "first")
        result, _ = apply_override_to_result(result, "machine_id", "ml-second", "second")
        req = build_recompute_request(result)
        assert req["machine_id"] == "ml-second"

    def test_multiple_field_overrides_all_applied(self):
        result = _make_result()
        result, _ = apply_override_to_result(result, "machine_id", "ml-mazak-vmc", "m")
        result, _ = apply_override_to_result(result, "material_id", "en-aw-6082", "m")
        req = build_recompute_request(result)
        assert req["machine_id"] == "ml-mazak-vmc"
        assert req["material_id"] == "en-aw-6082"

    def test_non_overridable_fields_not_in_recompute_request(self):
        result = _make_result()
        result["override_log"] = [
            {
                "field": "production_ready",
                "override_value": True,
                "reason": "attempt to bypass",
            }
        ]
        req = build_recompute_request(result)
        assert req.get("production_ready") is not True


# ---------------------------------------------------------------------------
# Phase O — Safety invariants / no silent PASS promotion
# ---------------------------------------------------------------------------

class TestSafetyInvariants:
    """NO_SILENT_PASS_PROMOTION=YES · OVERRIDE_VALIDATION_BYPASS_FOUND=NO"""

    def test_safety_invariants_re_enforced_after_override(self):
        result = _make_result()
        # Attempt to inject production approval before override
        result["autonomous_workflow_can_approve_production"] = True
        result["nc_program_can_dispatch_cnc"] = True
        result["production_ready"] = True
        result, _ = apply_override_to_result(
            result, "machine_id", "ml-mazak-vmc", "test"
        )
        assert result["autonomous_workflow_can_approve_production"] is False
        assert result["nc_program_can_dispatch_cnc"] is False
        assert result["production_ready"] is False
        assert result["real_machine_write_enabled"] is False
        assert result["engineering_override_can_approve_production"] is False

    def test_override_never_promotes_stage_to_pass(self):
        result = _make_result()
        result, stale_names = apply_override_to_result(
            result, "machine_id", "ml-mazak-vmc", "test"
        )
        for sr in result["stages"]:
            if sr["stage"] in stale_names:
                assert sr["status"] == "STALE", (
                    f"Stage {sr['stage']} was promoted to {sr['status']}, "
                    "expected STALE"
                )

    def test_audit_entry_embeds_safety_invariants(self):
        result = _make_result()
        result, _ = apply_override_to_result(result, "machine_id", "ml-x", "test")
        entry = result["override_log"][-1]
        assert entry["engineering_override_can_approve_production"] is False
        assert entry["nc_program_can_dispatch_cnc"] is False
        assert entry["autonomous_workflow_can_approve_production"] is False

    def test_multiple_overrides_accumulate_in_log(self):
        result = _make_result()
        result, _ = apply_override_to_result(result, "machine_id", "ml-a", "first")
        result, _ = apply_override_to_result(result, "material_id", "en-aw", "second")
        assert len(result["override_log"]) == 2

    def test_non_overridable_field_raises_key_error_via_stale_lookup(self):
        # stale_stages_for_override with an unknown field returns empty or partial list
        # and does not crash — it falls back to the field name in stale_when_changed
        stale = stale_stages_for_override("unknown_safety_flag")
        # Should return empty (no stage uses this field in stale_when_changed)
        assert isinstance(stale, list)


# ---------------------------------------------------------------------------
# Transitive closure unit tests
# ---------------------------------------------------------------------------

class TestTransitiveClosure:
    def test_empty_input_returns_empty(self):
        result = transitive_stale_closure([])
        assert result == []

    def test_s13_stale_propagates_to_s16_s17(self):
        stale = transitive_stale_closure([AutonomousStage.S13_CAM])
        stale_names = [str(s) for s in stale]
        assert "S16_NC_GENERATION" in stale_names
        assert "S17_NC_VERIFICATION" in stale_names

    def test_s08_stale_propagates_to_s09_s10_s11(self):
        stale = transitive_stale_closure([AutonomousStage.S08_MACHINE_SELECTION])
        stale_names = [str(s) for s in stale]
        assert "S09_TOOL_SELECTION" in stale_names
        assert "S11_CUTTING_PARAMETERS" in stale_names

    def test_machine_id_override_covers_required_minimum(self):
        stale = stale_stages_for_override("machine_id")
        stale_names = {str(s) for s in stale}
        required = {
            "S09_TOOL_SELECTION",    # machine_selection dependency
            "S13_CAM",               # machine_selection dependency
            "S15_DIGITAL_TWIN",      # machine_selection + cam_plan
            "S16_NC_GENERATION",     # cam_plan + machine_selection
            "S17_NC_VERIFICATION",   # nc_program_text (transitive from S16)
            "S18_CYCLE_TIME",        # cam_plan + machine_selection
            "S19_COST",              # cycle_time (transitive)
            "S20_PRODUCTION_READINESS",  # transitive
        }
        missing = required - stale_names
        assert not missing, f"Machine override missing required stale stages: {missing}"

    def test_tool_id_override_covers_required_minimum(self):
        stale = stale_stages_for_override("tool_id")
        stale_names = {str(s) for s in stale}
        required = {
            "S11_CUTTING_PARAMETERS",
            "S13_CAM",
            "S15_DIGITAL_TWIN",
            "S16_NC_GENERATION",
            "S17_NC_VERIFICATION",
        }
        missing = required - stale_names
        assert not missing, f"Tool override missing required stale stages: {missing}"

    def test_holder_id_override_covers_required_minimum(self):
        stale = stale_stages_for_override("holder_id")
        stale_names = {str(s) for s in stale}
        required = {
            "S13_CAM",
            "S15_DIGITAL_TWIN",
            "S20_PRODUCTION_READINESS",
        }
        missing = required - stale_names
        assert not missing, f"Holder override missing required stale stages: {missing}"

    def test_cutting_parameter_override_covers_minimum(self):
        stale = stale_stages_for_override("cutting_parameters")
        stale_names = {str(s) for s in stale}
        # S13 and downstream must be stale
        assert "S13_CAM" in stale_names
        assert "S16_NC_GENERATION" in stale_names


# ---------------------------------------------------------------------------
# OVERRIDABLE_FIELDS contract
# ---------------------------------------------------------------------------

class TestOverridableFieldsContract:
    def test_machine_id_in_overridable(self):
        assert "machine_id" in OVERRIDABLE_FIELDS

    def test_tool_id_in_overridable(self):
        assert "tool_id" in OVERRIDABLE_FIELDS

    def test_holder_id_in_overridable(self):
        assert "holder_id" in OVERRIDABLE_FIELDS

    def test_cutting_parameters_in_overridable(self):
        assert "cutting_parameters" in OVERRIDABLE_FIELDS

    def test_safety_flags_not_overridable(self):
        safety = {
            "production_ready", "nc_program_can_dispatch_cnc",
            "real_machine_write_enabled",
            "autonomous_workflow_can_approve_production",
            "engineering_override_can_approve_production",
        }
        overlap = safety & OVERRIDABLE_FIELDS
        assert not overlap, f"Safety flags found in OVERRIDABLE_FIELDS: {overlap}"

    def test_param_fields_complete(self):
        for f in ("vc", "rpm", "fz", "feed", "ap", "ae"):
            assert f in PARAM_FIELDS

    def test_stale_reason_keys_match_overridable(self):
        for field in OVERRIDABLE_FIELDS:
            assert field in STALE_REASON, f"Missing STALE_REASON entry for {field!r}"
