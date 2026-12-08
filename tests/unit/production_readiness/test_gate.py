"""Tests for the production readiness gate."""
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
    AUTO_APPROVAL_ADDED,
    IS_DISPATCHABLE,
    NC_PROGRAM_CAN_DISPATCH_CNC,
    PRODUCTION_READY,
    REAL_MACHINE_WRITE_ENABLED,
    ProductionReadinessReport,
    run_production_readiness_gate,
)
from backend.production_readiness.safety_invariants import (
    CheckStatus,
    InvariantCheck,
    SafetyInvariantReport,
)


class TestGateHardPolicyConstants:
    def test_production_ready_false(self):
        assert PRODUCTION_READY is False

    def test_nc_program_cannot_dispatch(self):
        assert NC_PROGRAM_CAN_DISPATCH_CNC is False

    def test_real_machine_write_disabled(self):
        assert REAL_MACHINE_WRITE_ENABLED is False

    def test_auto_approval_not_added(self):
        assert AUTO_APPROVAL_ADDED is False

    def test_is_dispatchable_false(self):
        assert IS_DISPATCHABLE is False


class TestProductionReadinessReport:
    def _make_report(
        self,
        safety_checks=None,
        config_checks=None,
        deploy_checks=None,
    ) -> ProductionReadinessReport:
        safety = SafetyInvariantReport(
            checks=safety_checks or [InvariantCheck("SI-01", "d", CheckStatus.PASS)]
        )
        config = ConfigAuditReport(
            checks=config_checks or [ConfigCheck("CA-01", "d", ConfigCheckStatus.PASS)]
        )
        deploy = DeploymentReport(
            checks=deploy_checks or [DeployCheck("DC-01", "d", DeployCheckStatus.PASS)]
        )
        return ProductionReadinessReport(
            generated_at="2026-12-07T00:00:00.000Z",
            version="1.0.0-beta.9",
            safety=safety,
            config=config,
            deployment=deploy,
        )

    def test_production_ready_always_false(self):
        report = self._make_report()
        assert report.production_ready is False

    def test_nc_dispatch_always_false(self):
        report = self._make_report()
        assert report.nc_program_can_dispatch_cnc is False

    def test_machine_write_always_false(self):
        report = self._make_report()
        assert report.real_machine_write_enabled is False

    def test_auto_approval_always_false(self):
        report = self._make_report()
        assert report.auto_approval_added is False

    def test_is_dispatchable_always_false(self):
        report = self._make_report()
        assert report.is_dispatchable is False

    def test_gate_status_pass_all_ok(self):
        report = self._make_report()
        assert report.gate_status == "PASS"

    def test_gate_status_safety_fail(self):
        report = self._make_report(
            safety_checks=[InvariantCheck("SI-01", "d", CheckStatus.FAIL)]
        )
        assert report.gate_status == "SAFETY_FAIL"

    def test_gate_status_config_fail(self):
        report = self._make_report(
            config_checks=[ConfigCheck("CA-01", "d", ConfigCheckStatus.FAIL)]
        )
        assert report.gate_status == "CONFIG_FAIL"

    def test_gate_status_deployment_fail(self):
        report = self._make_report(
            deploy_checks=[DeployCheck("DC-01", "d", DeployCheckStatus.FAIL)]
        )
        assert report.gate_status == "DEPLOYMENT_FAIL"

    def test_gate_status_pass_with_warnings(self):
        report = self._make_report(
            config_checks=[ConfigCheck("CA-01", "d", ConfigCheckStatus.WARN)]
        )
        assert report.gate_status == "PASS_WITH_WARNINGS"

    def test_total_checks_sum(self):
        report = self._make_report(
            safety_checks=[
                InvariantCheck("SI-01", "d", CheckStatus.PASS),
                InvariantCheck("SI-02", "d", CheckStatus.PASS),
            ],
            config_checks=[ConfigCheck("CA-01", "d", ConfigCheckStatus.PASS)],
            deploy_checks=[DeployCheck("DC-01", "d", DeployCheckStatus.PASS)],
        )
        assert report.total_checks == 4

    def test_total_pass_sum(self):
        report = self._make_report(
            safety_checks=[InvariantCheck("SI-01", "d", CheckStatus.PASS)],
            config_checks=[ConfigCheck("CA-01", "d", ConfigCheckStatus.PASS)],
            deploy_checks=[DeployCheck("DC-01", "d", DeployCheckStatus.PASS)],
        )
        assert report.total_pass == 3

    def test_total_fail_sum(self):
        report = self._make_report(
            safety_checks=[InvariantCheck("SI-01", "d", CheckStatus.FAIL)],
            config_checks=[ConfigCheck("CA-01", "d", ConfigCheckStatus.FAIL)],
            deploy_checks=[DeployCheck("DC-01", "d", DeployCheckStatus.PASS)],
        )
        assert report.total_fail == 2

    def test_as_dict_contains_hard_invariants(self):
        report = self._make_report()
        d = report.as_dict()
        assert d["production_ready"] is False
        assert d["nc_program_can_dispatch_cnc"] is False
        assert d["real_machine_write_enabled"] is False
        assert d["auto_approval_added"] is False
        assert d["is_dispatchable"] is False

    def test_as_dict_contains_subsystems(self):
        report = self._make_report()
        d = report.as_dict()
        assert "safety" in d
        assert "config" in d
        assert "deployment" in d

    def test_as_dict_contains_gate_status(self):
        report = self._make_report()
        d = report.as_dict()
        assert "gate_status" in d

    def test_as_dict_generated_at(self):
        report = self._make_report()
        d = report.as_dict()
        assert "generated_at" in d
        assert d["generated_at"] == "2026-12-07T00:00:00.000Z"

    def test_as_dict_version(self):
        report = self._make_report()
        d = report.as_dict()
        assert d["version"] == "1.0.0-beta.9"


class TestRunProductionReadinessGate:
    def test_returns_report(self):
        report = run_production_readiness_gate()
        assert isinstance(report, ProductionReadinessReport)

    def test_production_ready_always_false(self):
        report = run_production_readiness_gate()
        assert report.production_ready is False

    def test_nc_dispatch_always_false(self):
        report = run_production_readiness_gate()
        assert report.nc_program_can_dispatch_cnc is False

    def test_machine_write_always_false(self):
        report = run_production_readiness_gate()
        assert report.real_machine_write_enabled is False

    def test_auto_approval_always_false(self):
        report = run_production_readiness_gate()
        assert report.auto_approval_added is False

    def test_is_dispatchable_always_false(self):
        report = run_production_readiness_gate()
        assert report.is_dispatchable is False

    def test_has_all_subsystems(self):
        report = run_production_readiness_gate()
        assert isinstance(report.safety, SafetyInvariantReport)
        assert isinstance(report.config, ConfigAuditReport)
        assert isinstance(report.deployment, DeploymentReport)

    def test_safety_has_ten_checks(self):
        report = run_production_readiness_gate()
        assert len(report.safety.checks) == 10

    def test_config_has_six_checks(self):
        report = run_production_readiness_gate()
        assert len(report.config.checks) == 6

    def test_deployment_has_seven_checks(self):
        report = run_production_readiness_gate()
        assert len(report.deployment.checks) == 7

    def test_total_checks_is_23(self):
        """10 safety + 6 config + 7 deployment = 23 total checks."""
        report = run_production_readiness_gate()
        assert report.total_checks == 23

    def test_generated_at_is_iso8601(self):
        report = run_production_readiness_gate()
        assert "T" in report.generated_at
        assert report.generated_at.endswith("Z")

    def test_version_is_beta10(self):
        report = run_production_readiness_gate()
        assert report.version == "1.0.0-beta.10"

    def test_as_dict_serializable(self):
        import json  # noqa: PLC0415
        report = run_production_readiness_gate()
        d = report.as_dict()
        # Must be JSON-serializable
        json.dumps(d)

    def test_gate_status_valid_string(self):
        report = run_production_readiness_gate()
        valid_statuses = {
            "PASS", "PASS_WITH_WARNINGS", "SAFETY_FAIL", "CONFIG_FAIL", "DEPLOYMENT_FAIL"
        }
        assert report.gate_status in valid_statuses

    def test_no_critical_safety_failures(self):
        """Safety checks for NC dispatch and machine write must not fail."""
        report = run_production_readiness_gate()
        for check in report.safety.checks:
            if check.invariant_id in {"SI-02", "SI-03", "SI-06", "SI-08"}:
                assert check.status.value != "FAIL", (
                    f"Critical safety check {check.invariant_id} failed: {check.detail}"
                )
