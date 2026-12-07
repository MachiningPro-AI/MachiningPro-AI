"""Production readiness gate for MachiningPro AI.

Aggregates safety invariant checks, configuration audit, and deployment checks
into a single certification report.

PRODUCTION_READY=NO — always enforced by policy, regardless of gate outcome.
This module cannot and does not change that policy.

The gate is used to:
  1. Surface actionable pre-deployment issues
  2. Provide evidence for the certification record
  3. Track improvement across beta releases
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime

from .config_audit import ConfigAuditReport, run_config_audit
from .deployment_checks import DeploymentReport, run_deployment_checks
from .safety_invariants import SafetyInvariantReport, run_safety_invariant_checks

# Hard policy constants — cannot be changed by any check outcome
PRODUCTION_READY: bool = False
NC_PROGRAM_CAN_DISPATCH_CNC: bool = False
REAL_MACHINE_WRITE_ENABLED: bool = False
AUTO_APPROVAL_ADDED: bool = False
IS_DISPATCHABLE: bool = False


@dataclass
class ProductionReadinessReport:
    generated_at: str
    version: str
    safety: SafetyInvariantReport
    config: ConfigAuditReport
    deployment: DeploymentReport

    # Hard policy fields — always NO
    production_ready: bool = False
    nc_program_can_dispatch_cnc: bool = False
    real_machine_write_enabled: bool = False
    auto_approval_added: bool = False
    is_dispatchable: bool = False

    @property
    def safety_pass(self) -> bool:
        return self.safety.all_pass

    @property
    def config_pass(self) -> bool:
        return self.config.all_pass_or_warn

    @property
    def deployment_pass(self) -> bool:
        return self.deployment.all_pass_or_warn

    @property
    def gate_status(self) -> str:
        """Gate status — reflects check results only, never unlocks production."""
        if not self.safety_pass:
            return "SAFETY_FAIL"
        if self.config.has_failures:
            return "CONFIG_FAIL"
        if self.deployment.has_failures:
            return "DEPLOYMENT_FAIL"
        if self.config.warn_count > 0 or self.deployment.warn_count > 0:
            return "PASS_WITH_WARNINGS"
        return "PASS"

    @property
    def total_checks(self) -> int:
        return (
            len(self.safety.checks)
            + len(self.config.checks)
            + len(self.deployment.checks)
        )

    @property
    def total_pass(self) -> int:
        return self.safety.pass_count + self.config.pass_count + self.deployment.pass_count

    @property
    def total_warn(self) -> int:
        return self.config.warn_count + self.deployment.warn_count

    @property
    def total_fail(self) -> int:
        return self.safety.fail_count + self.config.fail_count + self.deployment.fail_count

    def as_dict(self) -> dict:
        return {
            "generated_at": self.generated_at,
            "version": self.version,
            "gate_status": self.gate_status,
            "total_checks": self.total_checks,
            "total_pass": self.total_pass,
            "total_warn": self.total_warn,
            "total_fail": self.total_fail,
            # Hard policy invariants — always NO
            "production_ready": self.production_ready,
            "nc_program_can_dispatch_cnc": self.nc_program_can_dispatch_cnc,
            "real_machine_write_enabled": self.real_machine_write_enabled,
            "auto_approval_added": self.auto_approval_added,
            "is_dispatchable": self.is_dispatchable,
            # Subsystem reports
            "safety": self.safety.as_dict(),
            "config": self.config.as_dict(),
            "deployment": self.deployment.as_dict(),
        }


def _get_version() -> str:
    """Read version from pyproject.toml."""
    import pathlib  # noqa: PLC0415
    try:
        pyproject = pathlib.Path(__file__).resolve().parents[2] / "pyproject.toml"
        for line in pyproject.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line.startswith("version") and "=" in line:
                return line.split("=", 1)[1].strip().strip('"').strip("'")
    except OSError:
        pass
    return "unknown"


def run_production_readiness_gate() -> ProductionReadinessReport:
    """Run all production readiness checks and return the aggregated report.

    PRODUCTION_READY=NO is always enforced — this gate cannot change that.
    """
    safety_report = run_safety_invariant_checks()
    config_report = run_config_audit()
    deploy_report = run_deployment_checks()

    return ProductionReadinessReport(
        generated_at=datetime.now(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z"),
        version=_get_version(),
        safety=safety_report,
        config=config_report,
        deployment=deploy_report,
        # Hard policy — these are always False, never changed by check outcome
        production_ready=False,
        nc_program_can_dispatch_cnc=False,
        real_machine_write_enabled=False,
        auto_approval_added=False,
        is_dispatchable=False,
    )
