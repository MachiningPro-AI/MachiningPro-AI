"""Deployment readiness checks for MachiningPro AI.

Verifies that runtime dependencies (database, Python packages, version parity)
are healthy and consistent before serving production traffic.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class DeployCheckStatus(str, Enum):
    PASS = "PASS"
    WARN = "WARN"
    FAIL = "FAIL"


@dataclass(frozen=True)
class DeployCheck:
    check_id: str
    description: str
    status: DeployCheckStatus
    detail: str = ""


@dataclass
class DeploymentReport:
    checks: list[DeployCheck] = field(default_factory=list)

    @property
    def all_pass_or_warn(self) -> bool:
        ok = (DeployCheckStatus.PASS, DeployCheckStatus.WARN)
        return all(c.status in ok for c in self.checks)

    @property
    def has_failures(self) -> bool:
        return any(c.status == DeployCheckStatus.FAIL for c in self.checks)

    @property
    def pass_count(self) -> int:
        return sum(1 for c in self.checks if c.status == DeployCheckStatus.PASS)

    @property
    def warn_count(self) -> int:
        return sum(1 for c in self.checks if c.status == DeployCheckStatus.WARN)

    @property
    def fail_count(self) -> int:
        return sum(1 for c in self.checks if c.status == DeployCheckStatus.FAIL)

    def as_dict(self) -> dict:
        return {
            "all_pass_or_warn": self.all_pass_or_warn,
            "has_failures": self.has_failures,
            "pass_count": self.pass_count,
            "warn_count": self.warn_count,
            "fail_count": self.fail_count,
            "checks": [
                {
                    "check_id": c.check_id,
                    "description": c.description,
                    "status": c.status.value,
                    "detail": c.detail,
                }
                for c in self.checks
            ],
        }


# ---------------------------------------------------------------------------
# Individual checks
# ---------------------------------------------------------------------------

def _check_workflow_store_health() -> DeployCheck:
    """DC-01: WorkflowStore (SQLite) is healthy."""
    try:
        from backend.persistence import get_workflow_store  # noqa: PLC0415
        store = get_workflow_store()
        if store.is_healthy():
            return DeployCheck(
                check_id="DC-01",
                description="WorkflowStore (SQLite) is healthy",
                status=DeployCheckStatus.PASS,
                detail="WorkflowStore health check passed",
            )
        return DeployCheck(
            check_id="DC-01",
            description="WorkflowStore (SQLite) is healthy",
            status=DeployCheckStatus.FAIL,
            detail="WorkflowStore.is_healthy() returned False",
        )
    except Exception as exc:  # noqa: BLE001
        return DeployCheck(
            check_id="DC-01",
            description="WorkflowStore (SQLite) is healthy",
            status=DeployCheckStatus.FAIL,
            detail=f"WorkflowStore health check raised: {exc}",
        )


def _check_artifact_store_health() -> DeployCheck:
    """DC-02: ArtifactStore (SQLite) is healthy."""
    try:
        from backend.persistence import get_artifact_store  # noqa: PLC0415
        store = get_artifact_store()
        if store.is_healthy():
            return DeployCheck(
                check_id="DC-02",
                description="ArtifactStore (SQLite) is healthy",
                status=DeployCheckStatus.PASS,
                detail="ArtifactStore health check passed",
            )
        return DeployCheck(
            check_id="DC-02",
            description="ArtifactStore (SQLite) is healthy",
            status=DeployCheckStatus.FAIL,
            detail="ArtifactStore.is_healthy() returned False",
        )
    except Exception as exc:  # noqa: BLE001
        return DeployCheck(
            check_id="DC-02",
            description="ArtifactStore (SQLite) is healthy",
            status=DeployCheckStatus.FAIL,
            detail=f"ArtifactStore health check raised: {exc}",
        )


def _check_required_packages() -> DeployCheck:
    """DC-03: Core runtime packages are importable."""
    required = [
        ("fastapi", "FastAPI web framework"),
        ("uvicorn", "ASGI server"),
        ("jwt", "JWT authentication (pyjwt)"),
        ("bcrypt", "Password hashing"),
        ("jinja2", "Template rendering"),
        ("openpyxl", "Excel export"),
        ("PIL", "Image processing"),
        ("pdfplumber", "PDF parsing"),
    ]
    missing: list[str] = []
    for module, description in required:
        try:
            __import__(module)
        except ImportError:
            missing.append(f"{module} ({description})")

    if missing:
        return DeployCheck(
            check_id="DC-03",
            description="Core runtime packages are importable",
            status=DeployCheckStatus.FAIL,
            detail=f"Missing packages: {missing}",
        )
    return DeployCheck(
        check_id="DC-03",
        description="Core runtime packages are importable",
        status=DeployCheckStatus.PASS,
        detail=f"All {len(required)} required packages importable",
    )


def _check_nc_pipeline_importable() -> DeployCheck:
    """DC-04: NC pipeline modules are importable (parser, reconstruct, diff, overlay)."""
    nc_modules = [
        "backend.nc.parser",
        "backend.nc.reconstruct",
        "backend.nc.diff",
        "backend.nc.overlay",
        "backend.nc.wcs",
        "backend.nc.machine_limits",
    ]
    failed: list[str] = []
    for mod in nc_modules:
        try:
            __import__(mod)
        except ImportError as exc:
            failed.append(f"{mod}: {exc}")

    if failed:
        return DeployCheck(
            check_id="DC-04",
            description="NC pipeline modules are importable",
            status=DeployCheckStatus.FAIL,
            detail=f"Import failures: {failed}",
        )
    return DeployCheck(
        check_id="DC-04",
        description="NC pipeline modules are importable",
        status=DeployCheckStatus.PASS,
        detail=f"All {len(nc_modules)} NC pipeline modules importable",
    )


def _check_full_analysis_importable() -> DeployCheck:
    """DC-05: Full Auto Analysis modules are importable."""
    modules = [
        "backend.full_analysis.models",
        "backend.full_analysis.orchestrator",
        "backend.autocam.orchestrator",
    ]
    failed: list[str] = []
    for mod in modules:
        try:
            __import__(mod)
        except ImportError as exc:
            failed.append(f"{mod}: {exc}")

    if failed:
        return DeployCheck(
            check_id="DC-05",
            description="Full Auto Analysis modules are importable",
            status=DeployCheckStatus.FAIL,
            detail=f"Import failures: {failed}",
        )
    return DeployCheck(
        check_id="DC-05",
        description="Full Auto Analysis modules are importable",
        status=DeployCheckStatus.PASS,
        detail=f"All {len(modules)} Full Auto Analysis modules importable",
    )


def _check_version_parity() -> DeployCheck:
    """DC-06: Backend (pyproject.toml) and frontend (package.json) versions match."""
    import json  # noqa: PLC0415
    import pathlib  # noqa: PLC0415

    repo_root = pathlib.Path(__file__).resolve().parents[2]
    be_version: str | None = None
    fe_version: str | None = None

    try:
        pyproject = (repo_root / "pyproject.toml").read_text(encoding="utf-8")
        for line in pyproject.splitlines():
            line = line.strip()
            if line.startswith("version") and "=" in line:
                be_version = line.split("=", 1)[1].strip().strip('"').strip("'")
                break
    except OSError:
        pass

    try:
        pkg_path = repo_root / "frontend" / "app" / "package.json"
        pkg_json = json.loads(pkg_path.read_text(encoding="utf-8"))
        fe_version = pkg_json.get("version")
    except (OSError, KeyError, ValueError):
        pass

    if be_version is None or fe_version is None:
        return DeployCheck(
            check_id="DC-06",
            description="Backend and frontend versions match",
            status=DeployCheckStatus.WARN,
            detail=f"Could not read versions: backend={be_version!r}, frontend={fe_version!r}",
        )

    if be_version != fe_version:
        return DeployCheck(
            check_id="DC-06",
            description="Backend and frontend versions match",
            status=DeployCheckStatus.FAIL,
            detail=f"Version mismatch: backend={be_version!r}, frontend={fe_version!r}",
        )

    return DeployCheck(
        check_id="DC-06",
        description="Backend and frontend versions match",
        status=DeployCheckStatus.PASS,
        detail=f"Both backend and frontend at version {be_version}",
    )


def _check_python_version() -> DeployCheck:
    """DC-07: Python version meets minimum requirement (>=3.11)."""
    import sys  # noqa: PLC0415
    major, minor = sys.version_info[:2]
    if major < 3 or (major == 3 and minor < 11):
        return DeployCheck(
            check_id="DC-07",
            description="Python version >= 3.11",
            status=DeployCheckStatus.FAIL,
            detail=f"Python {major}.{minor} is below minimum 3.11",
        )
    return DeployCheck(
        check_id="DC-07",
        description="Python version >= 3.11",
        status=DeployCheckStatus.PASS,
        detail=f"Python {major}.{minor} meets minimum requirement",
    )


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def run_deployment_checks() -> DeploymentReport:
    """Run all deployment checks and return a report."""
    report = DeploymentReport()
    report.checks = [
        _check_workflow_store_health(),
        _check_artifact_store_health(),
        _check_required_packages(),
        _check_nc_pipeline_importable(),
        _check_full_analysis_importable(),
        _check_version_parity(),
        _check_python_version(),
    ]
    return report
