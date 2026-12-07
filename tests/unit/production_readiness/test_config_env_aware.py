"""Tests for environment-aware config audit (Phase N/O — Beta.9 Part 2).

CA-01 must distinguish:
  - DEVELOPMENT environment: unconfigured auth → WARN (not FAIL)
  - PRODUCTION environment: unconfigured auth → FAIL
  - DEV mode in production → FAIL

PRODUCTION_READINESS_CAN_APPROVE_PRODUCTION=NO
"""
from __future__ import annotations

from backend.production_readiness.config_audit import (
    ConfigCheckStatus,
    _check_auth_mode,
)


class TestCA01DevEnvironment:
    """Development environment (default): unconfigured auth → WARN."""

    def test_no_auth_dev_env_is_warn(self, monkeypatch):
        """In dev environment, missing auth config is WARN not FAIL."""
        monkeypatch.delenv("MACHININGPRO_ENV", raising=False)
        monkeypatch.delenv("MACHININGPRO_PILOT_USERS_FILE", raising=False)
        monkeypatch.delenv("MACHININGPRO_DEV_USERNAME", raising=False)
        monkeypatch.delenv("MACHININGPRO_DEV_PASSWORD", raising=False)
        monkeypatch.delenv("MACHININGPRO_DEV_JWT_SECRET", raising=False)
        result = _check_auth_mode()
        assert result.status == ConfigCheckStatus.WARN, (
            f"Dev env + no auth should be WARN, got {result.status}"
        )

    def test_dev_mode_configured_dev_env_is_warn(self, monkeypatch):
        """DEV mode (all 3 vars set) in dev environment → WARN."""
        monkeypatch.setenv("MACHININGPRO_ENV", "development")
        monkeypatch.setenv("MACHININGPRO_DEV_USERNAME", "admin")
        monkeypatch.setenv("MACHININGPRO_DEV_PASSWORD", "password123")
        monkeypatch.setenv("MACHININGPRO_DEV_JWT_SECRET", "test-secret-key-long-enough")
        monkeypatch.delenv("MACHININGPRO_PILOT_USERS_FILE", raising=False)
        result = _check_auth_mode()
        assert result.status == ConfigCheckStatus.WARN

    def test_pilot_mode_dev_env_is_pass(self, monkeypatch):
        """PILOT mode always PASS regardless of environment."""
        monkeypatch.setenv("MACHININGPRO_ENV", "development")
        monkeypatch.setenv("MACHININGPRO_PILOT_USERS_FILE", "/etc/machiningpro/users.json")
        monkeypatch.delenv("MACHININGPRO_DEV_USERNAME", raising=False)
        result = _check_auth_mode()
        assert result.status == ConfigCheckStatus.PASS


class TestCA01ProductionEnvironment:
    """Production environment: missing/DEV auth → FAIL."""

    def test_no_auth_production_env_is_fail(self, monkeypatch):
        """In production environment, missing auth config is FAIL."""
        monkeypatch.setenv("MACHININGPRO_ENV", "production")
        monkeypatch.delenv("MACHININGPRO_PILOT_USERS_FILE", raising=False)
        monkeypatch.delenv("MACHININGPRO_DEV_USERNAME", raising=False)
        monkeypatch.delenv("MACHININGPRO_DEV_PASSWORD", raising=False)
        monkeypatch.delenv("MACHININGPRO_DEV_JWT_SECRET", raising=False)
        result = _check_auth_mode()
        assert result.status == ConfigCheckStatus.FAIL, (
            f"Production env + no auth must be FAIL, got {result.status}"
        )

    def test_dev_mode_in_production_env_is_fail(self, monkeypatch):
        """DEV mode in production environment → FAIL (not secure for production)."""
        monkeypatch.setenv("MACHININGPRO_ENV", "production")
        monkeypatch.setenv("MACHININGPRO_DEV_USERNAME", "admin")
        monkeypatch.setenv("MACHININGPRO_DEV_PASSWORD", "password123")
        monkeypatch.setenv("MACHININGPRO_DEV_JWT_SECRET", "test-secret-key")
        monkeypatch.delenv("MACHININGPRO_PILOT_USERS_FILE", raising=False)
        result = _check_auth_mode()
        assert result.status == ConfigCheckStatus.FAIL, (
            "DEV mode in production environment must FAIL"
        )

    def test_staging_env_treated_as_production(self, monkeypatch):
        """Staging environment is treated as production-class (strict)."""
        monkeypatch.setenv("MACHININGPRO_ENV", "staging")
        monkeypatch.delenv("MACHININGPRO_PILOT_USERS_FILE", raising=False)
        monkeypatch.delenv("MACHININGPRO_DEV_USERNAME", raising=False)
        result = _check_auth_mode()
        assert result.status == ConfigCheckStatus.FAIL

    def test_pilot_mode_production_env_is_pass(self, monkeypatch):
        """PILOT mode in production environment → PASS."""
        monkeypatch.setenv("MACHININGPRO_ENV", "production")
        monkeypatch.setenv("MACHININGPRO_PILOT_USERS_FILE", "/etc/machiningpro/users.json")
        result = _check_auth_mode()
        assert result.status == ConfigCheckStatus.PASS


class TestCA01IncompleteDevMode:
    """Partial DEV mode (some vars missing) → always FAIL regardless of env."""

    def test_partial_dev_mode_dev_env_is_fail(self, monkeypatch):
        monkeypatch.setenv("MACHININGPRO_ENV", "development")
        monkeypatch.setenv("MACHININGPRO_DEV_USERNAME", "admin")
        monkeypatch.delenv("MACHININGPRO_DEV_PASSWORD", raising=False)
        monkeypatch.delenv("MACHININGPRO_DEV_JWT_SECRET", raising=False)
        monkeypatch.delenv("MACHININGPRO_PILOT_USERS_FILE", raising=False)
        result = _check_auth_mode()
        assert result.status == ConfigCheckStatus.FAIL

    def test_partial_dev_mode_production_env_is_fail(self, monkeypatch):
        monkeypatch.setenv("MACHININGPRO_ENV", "production")
        monkeypatch.setenv("MACHININGPRO_DEV_USERNAME", "admin")
        monkeypatch.delenv("MACHININGPRO_DEV_PASSWORD", raising=False)
        monkeypatch.delenv("MACHININGPRO_DEV_JWT_SECRET", raising=False)
        monkeypatch.delenv("MACHININGPRO_PILOT_USERS_FILE", raising=False)
        result = _check_auth_mode()
        assert result.status == ConfigCheckStatus.FAIL


class TestCA01CheckId:
    def test_check_id_is_ca01(self, monkeypatch):
        monkeypatch.delenv("MACHININGPRO_ENV", raising=False)
        result = _check_auth_mode()
        assert result.check_id == "CA-01"
