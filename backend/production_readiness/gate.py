"""Production readiness gate for MachiningPro AI.

Aggregates safety invariant checks, configuration audit, and deployment checks
into a single certification report with a short-lived in-process cache.

PRODUCTION_READY=NO — always enforced by policy, regardless of gate outcome.
PRODUCTION_READINESS_CAN_APPROVE_PRODUCTION=NO — advisory only.
This module cannot and does not change that policy.

The gate is used to:
  1. Surface actionable pre-deployment issues
  2. Provide evidence for the certification record
  3. Track improvement across beta releases

Caching:
  GATE_CACHE_TTL_SECONDS=60 — cached results are valid for 60 s.
  Callers may force a fresh evaluation with force_refresh=True.
  Cache is in-process only; it does not survive restarts (intentional).
"""
from __future__ import annotations

import threading
import time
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
PRODUCTION_READINESS_CAN_APPROVE_PRODUCTION: bool = False
SOFTWARE_VALIDATION_CAN_SET_PRODUCTION_CERTIFIED: bool = False

# Cache configuration — provenance: Beta.9 Part 2 hardening
GATE_CACHE_TTL_SECONDS: int = 60


@dataclass
class ProductionReadinessReport:
    generated_at: str
    version: str
    safety: SafetyInvariantReport
    config: ConfigAuditReport
    deployment: DeploymentReport

    # Hard policy fields — always NO (cannot be overridden by gate result)
    production_ready: bool = False
    nc_program_can_dispatch_cnc: bool = False
    real_machine_write_enabled: bool = False
    auto_approval_added: bool = False
    is_dispatchable: bool = False
    production_readiness_can_approve_production: bool = False
    software_validation_can_set_production_certified: bool = False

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
    def engineering_readiness(self) -> str:
        """Advisory engineering readiness level.

        Allowed values: NOT_READY | BLOCKED | PARTIAL | ENGINEERING_READY | REVIEW_REQUIRED
        PRODUCTION_APPROVED is never returned — that decision is made by humans.
        """
        if not self.safety_pass:
            return "BLOCKED"
        if self.config.has_failures or self.deployment.has_failures:
            return "PARTIAL"
        if self.config.warn_count > 0 or self.deployment.warn_count > 0:
            return "REVIEW_REQUIRED"
        return "ENGINEERING_READY"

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
            "engineering_readiness": self.engineering_readiness,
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
            "production_readiness_can_approve_production": (
                self.production_readiness_can_approve_production
            ),
            "software_validation_can_set_production_certified": (
                self.software_validation_can_set_production_certified
            ),
            # Subsystem reports
            "safety": self.safety.as_dict(),
            "config": self.config.as_dict(),
            "deployment": self.deployment.as_dict(),
        }


# ---------------------------------------------------------------------------
# In-process cache (Phase A/B)
# ---------------------------------------------------------------------------

@dataclass
class _CacheEntry:
    timestamp: float
    report: ProductionReadinessReport


_cache_lock = threading.Lock()
_cache: _CacheEntry | None = None


def invalidate_gate_cache() -> None:
    """Invalidate the in-process gate cache.

    Call this when a readiness-relevant state transition occurs:
    machine selection, tool selection, WCS change, CAM plan commit,
    toolpath acceptance, post-processor selection, NC program generation,
    NC verification, engineering review state change, or certification evidence.
    """
    global _cache  # noqa: PLW0603
    with _cache_lock:
        _cache = None


def get_cache_age_seconds() -> float | None:
    """Return age of cached result in seconds, or None if no valid cache."""
    with _cache_lock:
        if _cache is None:
            return None
        return time.monotonic() - _cache.timestamp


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


def run_production_readiness_gate(
    force_refresh: bool = False,
) -> ProductionReadinessReport:
    """Run all production readiness checks and return the aggregated report.

    Results are cached in-process for GATE_CACHE_TTL_SECONDS (default 60 s).
    Pass force_refresh=True to bypass the cache.

    PRODUCTION_READY=NO is always enforced — this gate cannot change that.
    PRODUCTION_READINESS_CAN_APPROVE_PRODUCTION=NO — advisory only.
    """
    global _cache  # noqa: PLW0603

    if not force_refresh:
        with _cache_lock:
            if _cache is not None:
                age = time.monotonic() - _cache.timestamp
                if age < GATE_CACHE_TTL_SECONDS:
                    return _cache.report

    safety_report = run_safety_invariant_checks()
    config_report = run_config_audit()
    deploy_report = run_deployment_checks()

    report = ProductionReadinessReport(
        generated_at=(
            datetime.now(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")
        ),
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
        production_readiness_can_approve_production=False,
        software_validation_can_set_production_certified=False,
    )

    with _cache_lock:
        _cache = _CacheEntry(timestamp=time.monotonic(), report=report)

    return report
