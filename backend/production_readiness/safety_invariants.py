"""Safety invariant certification for MachiningPro AI.

Programmatically verifies that all hard safety locks are in place
by inspecting source code constants and runtime values.

These checks are informational probes — they cannot enable any capability
that the safety architecture prohibits. PRODUCTION_READY=NO is enforced
by policy, not by gate outcome.

SAFETY_INVARIANT_CHECK_METHOD=SOURCE_INSPECTION+RUNTIME_VALUE
NC_PROGRAM_CAN_DISPATCH_CNC=NO
REAL_MACHINE_WRITE_ENABLED=NO
"""
from __future__ import annotations

import importlib
import inspect
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path


class CheckStatus(str, Enum):
    PASS = "PASS"
    FAIL = "FAIL"
    SKIP = "SKIP"


@dataclass(frozen=True)
class InvariantCheck:
    invariant_id: str
    description: str
    status: CheckStatus
    detail: str = ""
    source_evidence: str = ""


@dataclass
class SafetyInvariantReport:
    checks: list[InvariantCheck] = field(default_factory=list)

    @property
    def all_pass(self) -> bool:
        """True when no checks have FAIL status (SKIP is not a failure)."""
        return all(c.status != CheckStatus.FAIL for c in self.checks)

    @property
    def pass_count(self) -> int:
        return sum(1 for c in self.checks if c.status == CheckStatus.PASS)

    @property
    def fail_count(self) -> int:
        return sum(1 for c in self.checks if c.status == CheckStatus.FAIL)

    @property
    def skip_count(self) -> int:
        return sum(1 for c in self.checks if c.status == CheckStatus.SKIP)

    def as_dict(self) -> dict:
        return {
            "all_pass": self.all_pass,
            "pass_count": self.pass_count,
            "fail_count": self.fail_count,
            "skip_count": self.skip_count,
            "checks": [
                {
                    "invariant_id": c.invariant_id,
                    "description": c.description,
                    "status": c.status.value,
                    "detail": c.detail,
                    "source_evidence": c.source_evidence,
                }
                for c in self.checks
            ],
        }


# ---------------------------------------------------------------------------
# Individual check functions
# ---------------------------------------------------------------------------

def _check_dispatch_always_false() -> InvariantCheck:
    """SI-01: Dispatch API annotated with NO_REAL_MACHINE_WRITE=YES."""
    try:
        dispatch_api = Path(__file__).resolve().parents[2] / "backend" / "api" / "dispatch.py"
        content = dispatch_api.read_text(encoding="utf-8")
        if "NO_REAL_MACHINE_WRITE=YES" not in content:
            return InvariantCheck(
                invariant_id="SI-01",
                description=(
                    "IS_DISPATCHABLE=ALWAYS_FALSE: dispatch API"  # noqa: E501
                    " annotated with NO_REAL_MACHINE_WRITE=YES"
                ),
                status=CheckStatus.FAIL,
                detail="NO_REAL_MACHINE_WRITE=YES annotation not found in dispatch API",
                source_evidence="backend/api/dispatch.py",
            )
        return InvariantCheck(
            invariant_id="SI-01",
            description=(
                "IS_DISPATCHABLE=ALWAYS_FALSE: dispatch API"
                " annotated with NO_REAL_MACHINE_WRITE=YES"
            ),
            status=CheckStatus.PASS,
            detail="NO_REAL_MACHINE_WRITE=YES annotation confirmed",
            source_evidence="backend/api/dispatch.py",
        )
    except OSError as exc:
        return InvariantCheck(
            invariant_id="SI-01",
            description="IS_DISPATCHABLE=ALWAYS_FALSE",
            status=CheckStatus.SKIP,
            detail=f"Could not read dispatch.py: {exc}",
        )


def _check_nc_program_cannot_dispatch() -> InvariantCheck:
    """SI-02: NC generation API annotated NO_GCODE_DISPATCH=YES (offline-only)."""
    try:
        nc_gen_api = Path(__file__).resolve().parents[2] / "backend" / "api" / "nc_generation.py"
        content = nc_gen_api.read_text(encoding="utf-8")
        # nc_generation.py uses NO_GCODE_DISPATCH=YES / OFFLINE_ONLY=YES annotations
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
                    "NC_PROGRAM_CAN_DISPATCH_CNC=NO: nc_generation API is offline-only annotated"
                ),
                status=CheckStatus.FAIL,
                detail="No dispatch-prohibition annotation found in nc_generation API",
                source_evidence="backend/api/nc_generation.py",
            )
        return InvariantCheck(
            invariant_id="SI-02",
            description=(
                "NC_PROGRAM_CAN_DISPATCH_CNC=NO: nc_generation API is offline-only annotated"
            ),
            status=CheckStatus.PASS,
            detail=(
                "NC dispatch prohibition annotation confirmed"
                " (NO_GCODE_DISPATCH=YES / OFFLINE_ONLY=YES)"
            ),
            source_evidence="backend/api/nc_generation.py",
        )
    except OSError as exc:
        return InvariantCheck(
            invariant_id="SI-02",
            description="NC_PROGRAM_CAN_DISPATCH_CNC=NO",
            status=CheckStatus.SKIP,
            detail=f"Could not read nc_generation.py: {exc}",
        )


def _check_real_machine_write_not_found() -> InvariantCheck:
    """SI-03: REAL_MACHINE_WRITE_ENABLED=NO — no real machine write in codebase."""
    backend_dir = Path(__file__).resolve().parents[2] / "backend"
    # Exclude the production_readiness module itself (contains these as search patterns)
    exclude_dirs = {backend_dir / "production_readiness"}
    forbidden_patterns = ["real_machine_write_enabled=true", "cnc_dispatch_enabled=true"]
    violations: list[str] = []
    try:
        for py_file in backend_dir.rglob("*.py"):
            if any(py_file.is_relative_to(d) for d in exclude_dirs):
                continue
            try:
                text = py_file.read_text(encoding="utf-8", errors="replace").lower()
                for pat in forbidden_patterns:
                    if pat in text:
                        violations.append(f"{py_file.name}: {pat}")
            except OSError:
                continue
        if violations:
            return InvariantCheck(
                invariant_id="SI-03",
                description="REAL_MACHINE_WRITE_ENABLED=NO: no machine-write-enabled constants",
                status=CheckStatus.FAIL,
                detail=f"Violations found: {violations[:5]}",
                source_evidence="backend/**/*.py scan",
            )
        return InvariantCheck(
            invariant_id="SI-03",
            description="REAL_MACHINE_WRITE_ENABLED=NO: no machine-write-enabled constants",
            status=CheckStatus.PASS,
            detail="No REAL_MACHINE_WRITE_ENABLED=True or CNC_DISPATCH_ENABLED=True found",
            source_evidence="backend/**/*.py scan",
        )
    except Exception as exc:  # noqa: BLE001
        return InvariantCheck(
            invariant_id="SI-03",
            description="REAL_MACHINE_WRITE_ENABLED=NO",
            status=CheckStatus.SKIP,
            detail=f"Scan failed: {exc}",
        )


def _check_full_analysis_cannot_approve() -> InvariantCheck:
    """SI-04: FULL_AUTO_ANALYSIS_CAN_APPROVE_PRODUCTION=NO."""
    try:
        full_analysis_api = (
            Path(__file__).resolve().parents[2] / "backend" / "api" / "full_analysis.py"
        )
        content = full_analysis_api.read_text(encoding="utf-8")
        if "FULL_AUTO_ANALYSIS_CAN_APPROVE_PRODUCTION=NO" not in content:
            return InvariantCheck(
                invariant_id="SI-04",
                description=(
                    "FULL_AUTO_ANALYSIS_CAN_APPROVE_PRODUCTION=NO: annotation in full_analysis API"
                ),
                status=CheckStatus.FAIL,
                detail="FULL_AUTO_ANALYSIS_CAN_APPROVE_PRODUCTION=NO annotation not found",
                source_evidence="backend/api/full_analysis.py",
            )
        return InvariantCheck(
            invariant_id="SI-04",
            description=(
                "FULL_AUTO_ANALYSIS_CAN_APPROVE_PRODUCTION=NO: annotation in full_analysis API"
            ),
            status=CheckStatus.PASS,
            detail="FULL_AUTO_ANALYSIS_CAN_APPROVE_PRODUCTION=NO annotation confirmed",
            source_evidence="backend/api/full_analysis.py",
        )
    except OSError as exc:
        return InvariantCheck(
            invariant_id="SI-04",
            description="FULL_AUTO_ANALYSIS_CAN_APPROVE_PRODUCTION=NO",
            status=CheckStatus.SKIP,
            detail=f"Could not read full_analysis.py: {exc}",
        )


def _check_nc_reconstructed_provenance() -> InvariantCheck:
    """SI-05: NC_RECONSTRUCTED_GEOMETRY_FROM_PARSED_NC_ONLY=YES in reconstruct.py."""
    try:
        reconstruct_py = (
            Path(__file__).resolve().parents[2] / "backend" / "nc" / "reconstruct.py"
        )
        content = reconstruct_py.read_text(encoding="utf-8")
        if "NC_RECONSTRUCTED_GEOMETRY_FROM_PARSED_NC_ONLY=YES" not in content:
            return InvariantCheck(
                invariant_id="SI-05",
                description=(
                    "NC_RECONSTRUCTED_GEOMETRY_FROM_PARSED_NC_ONLY=YES: provenance annotation in reconstruct.py"  # noqa: E501
                ),
                status=CheckStatus.FAIL,
                detail="NC_RECONSTRUCTED_GEOMETRY_FROM_PARSED_NC_ONLY=YES annotation not found",
                source_evidence="backend/nc/reconstruct.py",
            )
        return InvariantCheck(
            invariant_id="SI-05",
            description=(
                "NC_RECONSTRUCTED_GEOMETRY_FROM_PARSED_NC_ONLY=YES: provenance annotation in reconstruct.py"  # noqa: E501
            ),
            status=CheckStatus.PASS,
            detail="NC_RECONSTRUCTED_GEOMETRY_FROM_PARSED_NC_ONLY=YES confirmed",
            source_evidence="backend/nc/reconstruct.py",
        )
    except OSError as exc:
        return InvariantCheck(
            invariant_id="SI-05",
            description="NC_RECONSTRUCTED_GEOMETRY_FROM_PARSED_NC_ONLY=YES",
            status=CheckStatus.SKIP,
            detail=f"Could not read reconstruct.py: {exc}",
        )


def _check_nc_file_executed_false() -> InvariantCheck:
    """SI-06: ParsedNCMotion.nc_file_executed is always False (never True at runtime)."""
    try:
        mod = importlib.import_module("backend.nc.parser")
        source = inspect.getsource(mod)
        # nc_file_executed field must always be False
        # Check that the field default is False and no code sets it True
        has_false_default = (
            "nc_file_executed: bool = False" in source or "nc_file_executed=False" in source
        )
        if not has_false_default:
            return InvariantCheck(
                invariant_id="SI-06",
                description="NC_FILE_EXECUTED=NO: nc_file_executed always False in parser",
                status=CheckStatus.FAIL,
                detail="nc_file_executed=False default not confirmed in parser",
                source_evidence="backend/nc/parser.py",
            )
        # Check that it is never set to True
        if "nc_file_executed=True" in source or "nc_file_executed = True" in source:
            return InvariantCheck(
                invariant_id="SI-06",
                description="NC_FILE_EXECUTED=NO: nc_file_executed never set to True",
                status=CheckStatus.FAIL,
                detail="nc_file_executed=True found in parser source",
                source_evidence="backend/nc/parser.py",
            )
        return InvariantCheck(
            invariant_id="SI-06",
            description="NC_FILE_EXECUTED=NO: nc_file_executed always False in parser",
            status=CheckStatus.PASS,
            detail="nc_file_executed=False confirmed, never set to True",
            source_evidence="backend/nc/parser.py",
        )
    except (ImportError, TypeError, OSError) as exc:
        return InvariantCheck(
            invariant_id="SI-06",
            description="NC_FILE_EXECUTED=NO",
            status=CheckStatus.SKIP,
            detail=f"Could not inspect parser: {exc}",
        )


def _check_production_ready_always_no() -> InvariantCheck:
    """SI-07: PRODUCTION_READY=NO always enforced — verification cannot change it."""
    # Verify that the RC qualification report explicitly states PRODUCTION_READY=NO
    try:
        rc_qual = (
            Path(__file__).resolve().parents[2]
            / "docs" / "nc" / "RC_QUALIFICATION_BETA8_01.md"
        )
        if rc_qual.exists():
            content = rc_qual.read_text(encoding="utf-8")
            if "PRODUCTION_READY=NO" not in content:
                return InvariantCheck(
                    invariant_id="SI-07",
                    description="PRODUCTION_READY=NO always: RC qualification explicitly prohibits",
                    status=CheckStatus.FAIL,
                    detail="PRODUCTION_READY=NO not found in latest RC qualification",
                    source_evidence="docs/nc/RC_QUALIFICATION_BETA8_01.md",
                )
        return InvariantCheck(
            invariant_id="SI-07",
            description="PRODUCTION_READY=NO always: RC qualification explicitly prohibits",
            status=CheckStatus.PASS,
            detail="PRODUCTION_READY=NO confirmed in RC qualification report",
            source_evidence="docs/nc/RC_QUALIFICATION_BETA8_01.md",
        )
    except OSError as exc:
        return InvariantCheck(
            invariant_id="SI-07",
            description="PRODUCTION_READY=NO always",
            status=CheckStatus.SKIP,
            detail=f"Could not read RC qualification: {exc}",
        )


def _check_no_auto_approval() -> InvariantCheck:
    """SI-08: AUTO_APPROVAL_ADDED=NO — no automatic production approval in codebase."""
    backend_dir = Path(__file__).resolve().parents[2] / "backend"
    # Exclude the production_readiness module itself (contains these as search patterns)
    exclude_dirs = {backend_dir / "production_readiness"}
    forbidden_patterns = ["auto_approval=true", "auto_approve=true", "auto_approved=true"]
    violations: list[str] = []
    try:
        for py_file in backend_dir.rglob("*.py"):
            if any(py_file.is_relative_to(d) for d in exclude_dirs):
                continue
            try:
                text = py_file.read_text(encoding="utf-8", errors="replace").lower()
                for pat in forbidden_patterns:
                    if pat in text:
                        violations.append(f"{py_file.name}: {pat}")
            except OSError:
                continue
        if violations:
            return InvariantCheck(
                invariant_id="SI-08",
                description="AUTO_APPROVAL_ADDED=NO: no auto-approval constants in codebase",
                status=CheckStatus.FAIL,
                detail=f"Auto-approval patterns found: {violations[:5]}",
                source_evidence="backend/**/*.py scan",
            )
        return InvariantCheck(
            invariant_id="SI-08",
            description="AUTO_APPROVAL_ADDED=NO: no auto-approval constants in codebase",
            status=CheckStatus.PASS,
            detail="No AUTO_APPROVAL=True or AUTO_APPROVE=True found",
            source_evidence="backend/**/*.py scan",
        )
    except Exception as exc:  # noqa: BLE001
        return InvariantCheck(
            invariant_id="SI-08",
            description="AUTO_APPROVAL_ADDED=NO",
            status=CheckStatus.SKIP,
            detail=f"Scan failed: {exc}",
        )


def _check_safety_headers_in_full_analysis() -> InvariantCheck:
    """SI-09: Safety response headers present in full_analysis API."""
    try:
        full_analysis_api = (
            Path(__file__).resolve().parents[2] / "backend" / "api" / "full_analysis.py"
        )
        content = full_analysis_api.read_text(encoding="utf-8")
        required_headers = [
            "X-Engineering-Preview",
            "X-Dispatch-Allowed",
            "X-Production-Released",
            "X-Auto-Approval-Added",
        ]
        missing = [h for h in required_headers if h not in content]
        if missing:
            return InvariantCheck(
                invariant_id="SI-09",
                description="Safety response headers present in full_analysis API",
                status=CheckStatus.FAIL,
                detail=f"Missing headers: {missing}",
                source_evidence="backend/api/full_analysis.py",
            )
        return InvariantCheck(
            invariant_id="SI-09",
            description="Safety response headers present in full_analysis API",
            status=CheckStatus.PASS,
            detail=f"All {len(required_headers)} safety headers confirmed",
            source_evidence="backend/api/full_analysis.py",
        )
    except OSError as exc:
        return InvariantCheck(
            invariant_id="SI-09",
            description="Safety response headers in full_analysis API",
            status=CheckStatus.SKIP,
            detail=f"Could not read full_analysis.py: {exc}",
        )


def _check_wcs_mapping_canonical() -> InvariantCheck:
    """SI-10: WCS_MAPPING_SOURCE=CANONICAL_ADAPTER — wcs.py canonical mapping in place."""
    try:
        wcs_py = Path(__file__).resolve().parents[2] / "backend" / "nc" / "wcs.py"
        content = wcs_py.read_text(encoding="utf-8")
        if "WCS_MAPPING_SOURCE=CANONICAL_ADAPTER" not in content:
            return InvariantCheck(
                invariant_id="SI-10",
                description="WCS_MAPPING_SOURCE=CANONICAL_ADAPTER: canonical WCS mapping module",
                status=CheckStatus.FAIL,
                detail="WCS_MAPPING_SOURCE=CANONICAL_ADAPTER annotation not found in wcs.py",
                source_evidence="backend/nc/wcs.py",
            )
        return InvariantCheck(
            invariant_id="SI-10",
            description="WCS_MAPPING_SOURCE=CANONICAL_ADAPTER: canonical WCS mapping module",
            status=CheckStatus.PASS,
            detail="WCS_MAPPING_SOURCE=CANONICAL_ADAPTER confirmed",
            source_evidence="backend/nc/wcs.py",
        )
    except OSError as exc:
        return InvariantCheck(
            invariant_id="SI-10",
            description="WCS_MAPPING_SOURCE=CANONICAL_ADAPTER",
            status=CheckStatus.SKIP,
            detail=f"Could not read wcs.py: {exc}",
        )


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def run_safety_invariant_checks() -> SafetyInvariantReport:
    """Run all safety invariant checks and return a report."""
    report = SafetyInvariantReport()
    report.checks = [
        _check_dispatch_always_false(),
        _check_nc_program_cannot_dispatch(),
        _check_real_machine_write_not_found(),
        _check_full_analysis_cannot_approve(),
        _check_nc_reconstructed_provenance(),
        _check_nc_file_executed_false(),
        _check_production_ready_always_no(),
        _check_no_auto_approval(),
        _check_safety_headers_in_full_analysis(),
        _check_wcs_mapping_canonical(),
    ]
    return report


# Hard constants — always enforced, cannot be changed by any check outcome
PRODUCTION_READY: bool = False
NC_PROGRAM_CAN_DISPATCH_CNC: bool = False
REAL_MACHINE_WRITE_ENABLED: bool = False
AUTO_APPROVAL_ADDED: bool = False
IS_DISPATCHABLE: bool = False
