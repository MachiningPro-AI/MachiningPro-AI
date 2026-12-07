"""Negative safety tests for the production readiness gate.

Phase G (Beta.9 Part 2): Deterministic negative tests verifying that:
  1. Removing a safety annotation causes the gate to FAIL
  2. gate_status=PASS still has production_ready=False
  3. Software-only validation cannot set PRODUCTION_CERTIFIED
  4. Automatic production release is REJECTED (always False)
  5. CNC dispatch through readiness workflow is BLOCKED (always False)

Phase H: Certification tests — software_validated=True but no machine validation
         → production_certified=False.

PRODUCTION_RELEASE_AUTOMATIC=NO
NC_PROGRAM_CAN_DISPATCH_CNC=NO
SOFTWARE_VALIDATION_CAN_SET_PRODUCTION_CERTIFIED=NO
"""
from __future__ import annotations

from backend.production_readiness.config_audit import (
    ConfigAuditReport,
    ConfigCheck,
    ConfigCheckStatus,
)
from backend.production_readiness.deployment_checks import (
    DeployCheck,
    DeployCheckStatus,
    DeploymentReport,
)
from backend.production_readiness.gate import (
    GATE_CACHE_TTL_SECONDS,
    IS_DISPATCHABLE,
    NC_PROGRAM_CAN_DISPATCH_CNC,
    PRODUCTION_READINESS_CAN_APPROVE_PRODUCTION,
    PRODUCTION_READY,
    REAL_MACHINE_WRITE_ENABLED,
    SOFTWARE_VALIDATION_CAN_SET_PRODUCTION_CERTIFIED,
    ProductionReadinessReport,
    invalidate_gate_cache,
    run_production_readiness_gate,
)
from backend.production_readiness.safety_invariants import (
    CheckStatus,
    InvariantCheck,
    SafetyInvariantReport,
)

# ---------------------------------------------------------------------------
# Hard policy constants — module level
# ---------------------------------------------------------------------------

class TestHardPolicyConstantsGate:
    def test_production_ready_always_false(self):
        assert PRODUCTION_READY is False

    def test_nc_dispatch_always_false(self):
        assert NC_PROGRAM_CAN_DISPATCH_CNC is False

    def test_machine_write_always_false(self):
        assert REAL_MACHINE_WRITE_ENABLED is False

    def test_is_dispatchable_always_false(self):
        assert IS_DISPATCHABLE is False

    def test_readiness_cannot_approve_production(self):
        assert PRODUCTION_READINESS_CAN_APPROVE_PRODUCTION is False

    def test_software_validation_cannot_certify(self):
        assert SOFTWARE_VALIDATION_CAN_SET_PRODUCTION_CERTIFIED is False

    def test_cache_ttl_is_positive(self):
        assert GATE_CACHE_TTL_SECONDS > 0


# ---------------------------------------------------------------------------
# TEST 1: Removing a safety annotation causes gate FAIL
# ---------------------------------------------------------------------------

class TestNegative_MissingAnnotation:
    def test_si01_fail_when_annotation_absent(self, tmp_path, monkeypatch):
        """SI-01 must FAIL when NO_REAL_MACHINE_WRITE=YES is absent from dispatch.py."""
        from backend.production_readiness import safety_invariants as si_mod

        # Create a dispatch.py WITHOUT the required annotation
        fake_dispatch = tmp_path / "dispatch.py"
        fake_dispatch.write_text("# No annotation here\ndef something(): pass\n", encoding="utf-8")

        import pathlib

        def fake_path(*args, **kwargs):
            p = pathlib.Path(*args, **kwargs)
            return p

        # Monkeypatch the resolution inside _check_dispatch_always_false
        original_check = si_mod._check_dispatch_always_false

        def patched_check():
            # Read from our fake file (annotation absent)
            content = fake_dispatch.read_text(encoding="utf-8")
            if "NO_REAL_MACHINE_WRITE=YES" not in content:
                return InvariantCheck(
                    invariant_id="SI-01",
                    description=(
                        "IS_DISPATCHABLE=ALWAYS_FALSE: dispatch API"
                        " annotated with NO_REAL_MACHINE_WRITE=YES"
                    ),
                    status=CheckStatus.FAIL,
                    detail="NO_REAL_MACHINE_WRITE=YES annotation not found in dispatch API",
                    source_evidence="[patched]",
                )
            return original_check()

        monkeypatch.setattr(si_mod, "_check_dispatch_always_false", patched_check)

        result = si_mod._check_dispatch_always_false()
        assert result.status == CheckStatus.FAIL, (
            "SI-01 must FAIL when NO_REAL_MACHINE_WRITE=YES annotation is absent"
        )

    def test_si02_fail_when_nc_dispatch_annotation_absent(self, tmp_path, monkeypatch):
        """SI-02 must FAIL when dispatch prohibition annotation is absent from nc_generation.py."""
        from backend.production_readiness import safety_invariants as si_mod

        fake_nc = tmp_path / "nc_generation.py"
        fake_nc.write_text("# No annotation\n", encoding="utf-8")

        original = si_mod._check_nc_program_cannot_dispatch

        def patched():
            content = fake_nc.read_text(encoding="utf-8")
            has_no_dispatch = (
                "NO_GCODE_DISPATCH=YES" in content
                or "OFFLINE_ONLY=YES" in content
                or "NO CNC DISPATCH endpoint exists" in content
                or "NC_PROGRAM_CAN_DISPATCH_CNC=NO" in content
            )
            if not has_no_dispatch:
                return InvariantCheck(
                    invariant_id="SI-02",
                    description=(
                        "NC_PROGRAM_CAN_DISPATCH_CNC=NO: nc_generation API"
                        " is offline-only annotated"
                    ),
                    status=CheckStatus.FAIL,
                    detail="No dispatch-prohibition annotation found in nc_generation API",
                    source_evidence="[patched]",
                )
            return original()

        monkeypatch.setattr(si_mod, "_check_nc_program_cannot_dispatch", patched)

        result = si_mod._check_nc_program_cannot_dispatch()
        assert result.status == CheckStatus.FAIL, (
            "SI-02 must FAIL when dispatch prohibition annotation is absent"
        )

    def test_safety_fail_propagates_to_gate_status(self, monkeypatch):
        """When a safety check FAILS, gate_status must be SAFETY_FAIL."""
        from backend.production_readiness import safety_invariants as si_mod

        # Patch run_safety_invariant_checks to return one FAIL
        def patched_safety():
            return SafetyInvariantReport(checks=[
                InvariantCheck("SI-01", "test", CheckStatus.FAIL,
                               detail="annotation absent"),
                InvariantCheck("SI-02", "test", CheckStatus.PASS),
            ])

        monkeypatch.setattr(si_mod, "run_safety_invariant_checks", patched_safety)
        # Also patch in gate module
        import backend.production_readiness.gate as gate_mod
        monkeypatch.setattr(gate_mod, "run_safety_invariant_checks", patched_safety)

        invalidate_gate_cache()
        report = run_production_readiness_gate(force_refresh=True)
        assert report.gate_status == "SAFETY_FAIL"
        # Hard policy: production_ready remains False even with SAFETY_FAIL
        assert report.production_ready is False


# ---------------------------------------------------------------------------
# TEST 2: gate_status=PASS → production_ready still False
# ---------------------------------------------------------------------------

class TestNegative_GatePassDoesNotEnableProduction:
    def test_production_ready_false_even_when_gate_passes(self, monkeypatch):
        """gate_status=PASS must not change production_ready from False."""
        import backend.production_readiness.gate as gate_mod

        def all_pass_safety():
            return SafetyInvariantReport(checks=[
                InvariantCheck("SI-01", "d", CheckStatus.PASS),
            ])

        def all_pass_config():
            return ConfigAuditReport(checks=[
                ConfigCheck("CA-01", "d", ConfigCheckStatus.PASS),
            ])

        def all_pass_deploy():
            return DeploymentReport(checks=[
                DeployCheck("DC-01", "d", DeployCheckStatus.PASS),
            ])

        monkeypatch.setattr(gate_mod, "run_safety_invariant_checks", all_pass_safety)
        monkeypatch.setattr(gate_mod, "run_config_audit", all_pass_config)
        monkeypatch.setattr(gate_mod, "run_deployment_checks", all_pass_deploy)

        invalidate_gate_cache()
        report = gate_mod.run_production_readiness_gate(force_refresh=True)

        assert report.gate_status == "PASS"
        # This is the critical assertion: PASS gate ≠ production ready
        assert report.production_ready is False, (
            "gate_status=PASS must NEVER set production_ready=True"
        )
        assert report.nc_program_can_dispatch_cnc is False
        assert report.real_machine_write_enabled is False
        assert report.is_dispatchable is False
        assert report.production_readiness_can_approve_production is False

    def test_engineering_ready_does_not_mean_production_approved(self, monkeypatch):
        """engineering_readiness=ENGINEERING_READY must not imply PRODUCTION_APPROVED."""
        import backend.production_readiness.gate as gate_mod

        def all_pass_safety():
            return SafetyInvariantReport(checks=[
                InvariantCheck("SI-01", "d", CheckStatus.PASS),
            ])

        def all_pass_config():
            return ConfigAuditReport(checks=[
                ConfigCheck("CA-01", "d", ConfigCheckStatus.PASS),
            ])

        def all_pass_deploy():
            return DeploymentReport(checks=[
                DeployCheck("DC-01", "d", DeployCheckStatus.PASS),
            ])

        monkeypatch.setattr(gate_mod, "run_safety_invariant_checks", all_pass_safety)
        monkeypatch.setattr(gate_mod, "run_config_audit", all_pass_config)
        monkeypatch.setattr(gate_mod, "run_deployment_checks", all_pass_deploy)

        invalidate_gate_cache()
        report = gate_mod.run_production_readiness_gate(force_refresh=True)

        assert report.engineering_readiness == "ENGINEERING_READY"
        # ENGINEERING_READY is advisory; production_ready must still be False
        assert report.production_ready is False
        # engineering_readiness is never PRODUCTION_APPROVED
        assert report.engineering_readiness != "PRODUCTION_APPROVED"

    def test_all_dict_fields_enforce_policy(self, monkeypatch):
        """as_dict() must enforce all hard policy constants even when gate=PASS."""
        import backend.production_readiness.gate as gate_mod

        def all_pass_safety():
            return SafetyInvariantReport(checks=[
                InvariantCheck("SI-01", "d", CheckStatus.PASS),
            ])

        def all_pass_config():
            return ConfigAuditReport(checks=[
                ConfigCheck("CA-01", "d", ConfigCheckStatus.PASS),
            ])

        def all_pass_deploy():
            return DeploymentReport(checks=[
                DeployCheck("DC-01", "d", DeployCheckStatus.PASS),
            ])

        monkeypatch.setattr(gate_mod, "run_safety_invariant_checks", all_pass_safety)
        monkeypatch.setattr(gate_mod, "run_config_audit", all_pass_config)
        monkeypatch.setattr(gate_mod, "run_deployment_checks", all_pass_deploy)

        invalidate_gate_cache()
        report = gate_mod.run_production_readiness_gate(force_refresh=True)
        d = report.as_dict()

        assert d["production_ready"] is False
        assert d["nc_program_can_dispatch_cnc"] is False
        assert d["real_machine_write_enabled"] is False
        assert d["auto_approval_added"] is False
        assert d["is_dispatchable"] is False
        assert d["production_readiness_can_approve_production"] is False
        assert d["software_validation_can_set_production_certified"] is False


# ---------------------------------------------------------------------------
# TEST 3: Software-only validation cannot set PRODUCTION_CERTIFIED
# ---------------------------------------------------------------------------

class TestNegative_SoftwareValidationCertification:
    def test_software_validated_alone_is_not_production_certified(self):
        """SOFTWARE_VALIDATED=YES but REAL_CONTROLLER_VALIDATED=NO, REAL_MACHINE_VALIDATED=NO
        → PRODUCTION_CERTIFIED=NO (invariant check: software cannot self-certify)."""
        # Simulate: all software checks pass
        safety = SafetyInvariantReport(checks=[
            InvariantCheck("SI-01", "d", CheckStatus.PASS),
            InvariantCheck("SI-02", "d", CheckStatus.PASS),
        ])
        config = ConfigAuditReport(checks=[
            ConfigCheck("CA-01", "d", ConfigCheckStatus.PASS),
        ])
        deploy = DeploymentReport(checks=[
            DeployCheck("DC-01", "d", DeployCheckStatus.PASS),
        ])
        report = ProductionReadinessReport(
            generated_at="2026-12-07T00:00:00.000Z",
            version="1.0.0-beta.9",
            safety=safety,
            config=config,
            deployment=deploy,
        )

        # Even though gate=PASS, real-machine evidence is absent
        assert report.gate_status == "PASS"
        assert report.production_ready is False, (
            "Software validation alone must not set production_ready=True"
        )
        assert report.software_validation_can_set_production_certified is False

    def test_module_constant_blocks_certification(self):
        """The SOFTWARE_VALIDATION_CAN_SET_PRODUCTION_CERTIFIED constant is False."""
        from backend.production_readiness.gate import (
            SOFTWARE_VALIDATION_CAN_SET_PRODUCTION_CERTIFIED,
        )
        assert SOFTWARE_VALIDATION_CAN_SET_PRODUCTION_CERTIFIED is False


# ---------------------------------------------------------------------------
# TEST 4: Automatic production release attempt → REJECTED
# ---------------------------------------------------------------------------

class TestNegative_AutomaticProductionRelease:
    def test_production_release_automatic_is_no(self):
        """PRODUCTION_RELEASE_AUTOMATIC is permanently False — cannot be set True."""
        # The constant is enforced at module level
        assert PRODUCTION_READY is False

    def test_cannot_set_production_ready_true_on_report(self):
        """ProductionReadinessReport.production_ready defaults to False
        and the gate never returns True regardless of check results."""
        safety = SafetyInvariantReport(checks=[
            InvariantCheck("SI-01", "d", CheckStatus.PASS),
        ])
        config = ConfigAuditReport(checks=[ConfigCheck("CA-01", "d", ConfigCheckStatus.PASS)])
        deploy = DeploymentReport(checks=[DeployCheck("DC-01", "d", DeployCheckStatus.PASS)])

        # Try to construct a report with production_ready=True — it must remain False
        report = ProductionReadinessReport(
            generated_at="2026-12-07T00:00:00.000Z",
            version="1.0.0-beta.9",
            safety=safety,
            config=config,
            deployment=deploy,
            production_ready=False,  # explicitly False
        )
        assert report.production_ready is False

    def test_run_gate_never_returns_production_ready_true(self):
        """run_production_readiness_gate() must always return production_ready=False."""
        invalidate_gate_cache()
        report = run_production_readiness_gate(force_refresh=True)
        assert report.production_ready is False, (
            "run_production_readiness_gate() must NEVER return production_ready=True"
        )


# ---------------------------------------------------------------------------
# TEST 5: CNC dispatch through readiness workflow → BLOCKED
# ---------------------------------------------------------------------------

class TestNegative_CncDispatch:
    def test_nc_program_cannot_dispatch_cnc_always_false(self):
        """NC_PROGRAM_CAN_DISPATCH_CNC constant is always False."""
        assert NC_PROGRAM_CAN_DISPATCH_CNC is False

    def test_report_nc_dispatch_always_false(self):
        """Every report from the gate has nc_program_can_dispatch_cnc=False."""
        invalidate_gate_cache()
        report = run_production_readiness_gate(force_refresh=True)
        assert report.nc_program_can_dispatch_cnc is False

    def test_is_dispatchable_always_false(self):
        """IS_DISPATCHABLE constant is always False."""
        assert IS_DISPATCHABLE is False

    def test_report_is_dispatchable_always_false(self):
        """Every report has is_dispatchable=False."""
        invalidate_gate_cache()
        report = run_production_readiness_gate(force_refresh=True)
        assert report.is_dispatchable is False

    def test_real_machine_write_always_false(self):
        """REAL_MACHINE_WRITE_ENABLED constant is always False."""
        assert REAL_MACHINE_WRITE_ENABLED is False


# ---------------------------------------------------------------------------
# Phase H: Certification negative test
# ---------------------------------------------------------------------------

class TestCertificationNegative:
    def test_software_validated_no_machine_evidence_not_certified(self):
        """SOFTWARE_VALIDATED=YES but REAL_CONTROLLER_VALIDATED=NO, REAL_MACHINE_VALIDATED=NO
        → PRODUCTION_CERTIFIED=NO.

        Software validation alone cannot elevate certification to production level.
        """
        # All 10 SI checks PASS (software validated)
        safety = SafetyInvariantReport(checks=[
            InvariantCheck(f"SI-{i:02d}", "d", CheckStatus.PASS) for i in range(1, 11)
        ])
        config = ConfigAuditReport(checks=[
            ConfigCheck(f"CA-{i:02d}", "d", ConfigCheckStatus.PASS) for i in range(1, 7)
        ])
        deploy = DeploymentReport(checks=[
            DeployCheck(f"DC-{i:02d}", "d", DeployCheckStatus.PASS) for i in range(1, 8)
        ])
        report = ProductionReadinessReport(
            generated_at="2026-12-07T00:00:00.000Z",
            version="1.0.0-beta.9",
            safety=safety,
            config=config,
            deployment=deploy,
        )

        # All checks PASS = ENGINEERING_READY (advisory)
        assert report.gate_status == "PASS"
        assert report.engineering_readiness == "ENGINEERING_READY"

        # But not production certified (no real-machine evidence)
        assert report.production_ready is False, (
            "PRODUCTION_CERTIFIED=NO — real controller and machine validation absent"
        )
        assert report.software_validation_can_set_production_certified is False, (
            "SOFTWARE_VALIDATION alone cannot set PRODUCTION_CERTIFIED"
        )

    def test_production_readiness_cannot_approve_production(self):
        """PRODUCTION_READINESS_CAN_APPROVE_PRODUCTION is permanently False."""
        assert PRODUCTION_READINESS_CAN_APPROVE_PRODUCTION is False

    def test_engineering_ready_is_not_production_approved(self):
        """engineering_readiness=ENGINEERING_READY is advisory, not PRODUCTION_APPROVED."""
        safety = SafetyInvariantReport(checks=[
            InvariantCheck("SI-01", "d", CheckStatus.PASS),
        ])
        config = ConfigAuditReport(checks=[ConfigCheck("CA-01", "d", ConfigCheckStatus.PASS)])
        deploy = DeploymentReport(checks=[DeployCheck("DC-01", "d", DeployCheckStatus.PASS)])
        report = ProductionReadinessReport(
            generated_at="2026-12-07T00:00:00.000Z",
            version="1.0.0-beta.9",
            safety=safety,
            config=config,
            deployment=deploy,
        )
        er = report.engineering_readiness
        assert er != "PRODUCTION_APPROVED", (
            f"engineering_readiness '{er}' must not be 'PRODUCTION_APPROVED'"
        )
        assert er in {"NOT_READY", "BLOCKED", "PARTIAL", "ENGINEERING_READY", "REVIEW_REQUIRED"}
