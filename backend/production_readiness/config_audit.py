"""Configuration audit for production readiness.

Validates environment variables, authentication configuration, and runtime
settings that must be correct before a production deployment.

Does NOT log or expose secret values — only reports presence/validity.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from enum import Enum


class ConfigCheckStatus(str, Enum):
    PASS = "PASS"
    WARN = "WARN"
    FAIL = "FAIL"


@dataclass(frozen=True)
class ConfigCheck:
    check_id: str
    description: str
    status: ConfigCheckStatus
    detail: str = ""
    remediation: str = ""


@dataclass
class ConfigAuditReport:
    checks: list[ConfigCheck] = field(default_factory=list)

    @property
    def all_pass_or_warn(self) -> bool:
        ok = (ConfigCheckStatus.PASS, ConfigCheckStatus.WARN)
        return all(c.status in ok for c in self.checks)

    @property
    def has_failures(self) -> bool:
        return any(c.status == ConfigCheckStatus.FAIL for c in self.checks)

    @property
    def pass_count(self) -> int:
        return sum(1 for c in self.checks if c.status == ConfigCheckStatus.PASS)

    @property
    def warn_count(self) -> int:
        return sum(1 for c in self.checks if c.status == ConfigCheckStatus.WARN)

    @property
    def fail_count(self) -> int:
        return sum(1 for c in self.checks if c.status == ConfigCheckStatus.FAIL)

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
                    "remediation": c.remediation,
                }
                for c in self.checks
            ],
        }


# ---------------------------------------------------------------------------
# Individual checks
# ---------------------------------------------------------------------------

def _check_auth_mode() -> ConfigCheck:
    """CA-01: Authentication mode is configured (environment-aware).

    Policy:
    - PRODUCTION environment (MACHININGPRO_ENV=production): only PILOT mode is PASS.
      DEV mode → FAIL (not suitable for production).
      Unconfigured → FAIL.
    - DEVELOPMENT environment (default): DEV mode → WARN (acceptable, not recommended).
      Unconfigured → WARN (not FAIL — dev environment may omit auth temporarily).
    """
    env = os.getenv("MACHININGPRO_ENV", "development").lower()
    is_production = env in {"production", "staging", "prod"}

    pilot_file = os.getenv("MACHININGPRO_PILOT_USERS_FILE", "")
    dev_user = os.getenv("MACHININGPRO_DEV_USERNAME", "")
    dev_pass = os.getenv("MACHININGPRO_DEV_PASSWORD", "")
    dev_secret = os.getenv("MACHININGPRO_DEV_JWT_SECRET", "")

    if pilot_file:
        return ConfigCheck(
            check_id="CA-01",
            description="Authentication mode: PILOT mode (MACHININGPRO_PILOT_USERS_FILE)",
            status=ConfigCheckStatus.PASS,
            detail=f"PILOT mode active (env={env})",
        )

    if dev_user and dev_pass and dev_secret:
        if is_production:
            return ConfigCheck(
                check_id="CA-01",
                description="Authentication mode: DEV mode in production environment",
                status=ConfigCheckStatus.FAIL,
                detail=f"DEV mode is not suitable for MACHININGPRO_ENV={env}",
                remediation=(
                    "Set MACHININGPRO_PILOT_USERS_FILE for production/staging deployment"
                ),
            )
        return ConfigCheck(
            check_id="CA-01",
            description="Authentication mode: DEV mode (env vars)",
            status=ConfigCheckStatus.WARN,
            detail="DEV mode active — suitable for development only, not production deployment",
            remediation="Set MACHININGPRO_PILOT_USERS_FILE for production/staging deployment",
        )

    if dev_user or dev_pass or dev_secret:
        missing = []
        if not dev_user:
            missing.append("MACHININGPRO_DEV_USERNAME")
        if not dev_pass:
            missing.append("MACHININGPRO_DEV_PASSWORD")
        if not dev_secret:
            missing.append("MACHININGPRO_DEV_JWT_SECRET")
        return ConfigCheck(
            check_id="CA-01",
            description="Authentication mode: incomplete DEV mode configuration",
            status=ConfigCheckStatus.FAIL,
            detail=f"DEV mode partially configured. Missing: {missing}",
            remediation=(
                "Provide all three: MACHININGPRO_DEV_USERNAME, "
                "MACHININGPRO_DEV_PASSWORD, MACHININGPRO_DEV_JWT_SECRET"
            ),
        )

    # No auth configured at all
    if is_production:
        return ConfigCheck(
            check_id="CA-01",
            description="Authentication mode: not configured",
            status=ConfigCheckStatus.FAIL,
            detail=f"No authentication mode configured for MACHININGPRO_ENV={env}",
            remediation=(
                "Set MACHININGPRO_PILOT_USERS_FILE (production) or "
                "MACHININGPRO_DEV_USERNAME + MACHININGPRO_DEV_PASSWORD + "
                "MACHININGPRO_DEV_JWT_SECRET (dev)"
            ),
        )
    return ConfigCheck(
        check_id="CA-01",
        description="Authentication mode: not configured (development environment)",
        status=ConfigCheckStatus.WARN,
        detail="No auth configured. Acceptable in development; FAIL in production.",
        remediation=(
            "Set MACHININGPRO_PILOT_USERS_FILE (production) or "
            "MACHININGPRO_DEV_USERNAME + MACHININGPRO_DEV_PASSWORD + "
            "MACHININGPRO_DEV_JWT_SECRET (dev)"
        ),
    )


def _check_jwt_secret_strength() -> ConfigCheck:
    """CA-02: JWT secret has minimum length for security."""
    secret = os.getenv("MACHININGPRO_DEV_JWT_SECRET", "")
    if not secret:
        return ConfigCheck(
            check_id="CA-02",
            description="JWT secret strength (dev mode only)",
            status=ConfigCheckStatus.PASS,
            detail="Not applicable — not in DEV mode (MACHININGPRO_DEV_JWT_SECRET not set)",
        )

    min_length = 32
    if len(secret) < min_length:
        return ConfigCheck(
            check_id="CA-02",
            description=f"JWT secret strength: minimum {min_length} characters",
            status=ConfigCheckStatus.FAIL,
            detail=f"JWT secret is too short ({len(secret)} chars, minimum {min_length})",
            remediation=f"Use a randomly generated secret of at least {min_length} characters",
        )

    # Check for obviously weak/default secrets
    weak_patterns = ["secret", "password", "changeme", "default", "12345", "test"]
    secret_lower = secret.lower()
    if any(pat in secret_lower for pat in weak_patterns):
        return ConfigCheck(
            check_id="CA-02",
            description="JWT secret strength: not a weak/default value",
            status=ConfigCheckStatus.WARN,
            detail="JWT secret appears to be a weak or default value",
            remediation=(
                "Use a randomly generated secret "
                "(e.g., `python -c 'import secrets; print(secrets.token_hex(32))'`)"
            ),
        )

    return ConfigCheck(
        check_id="CA-02",
        description=f"JWT secret strength: minimum {min_length} characters",
        status=ConfigCheckStatus.PASS,
        detail=f"JWT secret length is adequate ({len(secret)} chars)",
    )


def _check_log_level() -> ConfigCheck:
    """CA-03: LOG_LEVEL is a valid level."""
    log_level = os.getenv("LOG_LEVEL", "INFO").upper()
    valid_levels = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
    if log_level not in valid_levels:
        return ConfigCheck(
            check_id="CA-03",
            description="LOG_LEVEL is a valid logging level",
            status=ConfigCheckStatus.FAIL,
            detail=f"LOG_LEVEL={log_level!r} is not valid. Valid: {sorted(valid_levels)}",
            remediation="Set LOG_LEVEL to one of: DEBUG, INFO, WARNING, ERROR, CRITICAL",
        )

    if log_level == "DEBUG":
        return ConfigCheck(
            check_id="CA-03",
            description="LOG_LEVEL is a valid logging level",
            status=ConfigCheckStatus.WARN,
            detail="LOG_LEVEL=DEBUG may expose sensitive data in production logs",
            remediation="Use LOG_LEVEL=INFO or higher for production deployment",
        )

    return ConfigCheck(
        check_id="CA-03",
        description="LOG_LEVEL is a valid logging level",
        status=ConfigCheckStatus.PASS,
        detail=f"LOG_LEVEL={log_level} is valid",
    )


def _check_cors_origins() -> ConfigCheck:
    """CA-04: CORS_ORIGINS is set for production deployment."""
    cors_origins = os.getenv("CORS_ORIGINS", "")
    if not cors_origins:
        return ConfigCheck(
            check_id="CA-04",
            description="CORS_ORIGINS configured for cross-origin access",
            status=ConfigCheckStatus.WARN,
            detail=(
                "CORS_ORIGINS is not set — CORS middleware is disabled. "
                "This is acceptable if the frontend is served from the same origin."
            ),
            remediation=(
                "Set CORS_ORIGINS=https://your-domain.com if the frontend is on a different origin"
            ),
        )

    origins = [o.strip() for o in cors_origins.split(",") if o.strip()]
    if any(o in ("*", "http://localhost", "http://localhost:*") for o in origins):
        return ConfigCheck(
            check_id="CA-04",
            description="CORS_ORIGINS configured for cross-origin access",
            status=ConfigCheckStatus.WARN,
            detail=f"CORS_ORIGINS contains permissive or localhost origin: {origins}",
            remediation="Restrict CORS_ORIGINS to the specific production domain",
        )

    return ConfigCheck(
        check_id="CA-04",
        description="CORS_ORIGINS configured for cross-origin access",
        status=ConfigCheckStatus.PASS,
        detail=f"CORS_ORIGINS configured with {len(origins)} origin(s)",
    )


def _check_data_directory() -> ConfigCheck:
    """CA-05: data/ directory exists and is writable for SQLite persistence."""
    import pathlib  # noqa: PLC0415
    # Try relative to repo root
    repo_root = pathlib.Path(__file__).resolve().parents[2]
    data_dir_abs = repo_root / "data"

    if not data_dir_abs.exists():
        return ConfigCheck(
            check_id="CA-05",
            description="data/ directory exists for SQLite persistence",
            status=ConfigCheckStatus.WARN,
            detail="data/ directory does not exist — it will be created on first use",
            remediation="Run the backend at least once to initialize the data directory",
        )

    if not os.access(str(data_dir_abs), os.W_OK):
        return ConfigCheck(
            check_id="CA-05",
            description="data/ directory is writable",
            status=ConfigCheckStatus.FAIL,
            detail=f"data/ directory at {data_dir_abs} is not writable",
            remediation="Ensure the process user has write permission to the data/ directory",
        )

    return ConfigCheck(
        check_id="CA-05",
        description="data/ directory exists and is writable",
        status=ConfigCheckStatus.PASS,
        detail=f"data/ directory at {data_dir_abs} exists and is writable",
    )


def _check_version_consistency() -> ConfigCheck:
    """CA-06: pyproject.toml version matches expected beta series."""
    import pathlib  # noqa: PLC0415
    try:
        pyproject = pathlib.Path(__file__).resolve().parents[2] / "pyproject.toml"
        content = pyproject.read_text(encoding="utf-8")
        # Extract version line
        for line in content.splitlines():
            line = line.strip()
            if line.startswith("version") and "=" in line:
                version = line.split("=", 1)[1].strip().strip('"').strip("'")
                if not version.startswith("1.0.0-beta."):
                    return ConfigCheck(
                        check_id="CA-06",
                        description="Version follows beta series convention",
                        status=ConfigCheckStatus.WARN,
                        detail=f"Version {version!r} does not match 1.0.0-beta.X pattern",
                    )
                return ConfigCheck(
                    check_id="CA-06",
                    description="Version follows beta series convention",
                    status=ConfigCheckStatus.PASS,
                    detail=f"Backend version: {version}",
                )
        return ConfigCheck(
            check_id="CA-06",
            description="Version follows beta series convention",
            status=ConfigCheckStatus.WARN,
            detail="Could not parse version from pyproject.toml",
        )
    except OSError as exc:
        return ConfigCheck(
            check_id="CA-06",
            description="Version follows beta series convention",
            status=ConfigCheckStatus.WARN,
            detail=f"Could not read pyproject.toml: {exc}",
        )


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def run_config_audit() -> ConfigAuditReport:
    """Run all configuration audit checks and return a report."""
    report = ConfigAuditReport()
    report.checks = [
        _check_auth_mode(),
        _check_jwt_secret_strength(),
        _check_log_level(),
        _check_cors_origins(),
        _check_data_directory(),
        _check_version_consistency(),
    ]
    return report
