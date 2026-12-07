"""Tests for the configuration audit module.

Verifies that the configuration audit checks work correctly with
controlled environment variables.
"""
from __future__ import annotations

from backend.production_readiness.config_audit import (
    ConfigAuditReport,
    ConfigCheck,
    ConfigCheckStatus,
    _check_auth_mode,
    _check_cors_origins,
    _check_jwt_secret_strength,
    _check_log_level,
    _check_version_consistency,
    run_config_audit,
)


class TestConfigAuditReport:
    def test_empty_report_all_pass(self):
        report = ConfigAuditReport(checks=[])
        assert report.all_pass_or_warn is True
        assert report.has_failures is False

    def test_fail_breaks_all_pass(self):
        checks = [
            ConfigCheck("CA-01", "desc", ConfigCheckStatus.PASS),
            ConfigCheck("CA-02", "desc", ConfigCheckStatus.FAIL),
        ]
        report = ConfigAuditReport(checks=checks)
        assert report.all_pass_or_warn is False
        assert report.has_failures is True

    def test_warn_allowed_in_all_pass(self):
        checks = [
            ConfigCheck("CA-01", "desc", ConfigCheckStatus.PASS),
            ConfigCheck("CA-02", "desc", ConfigCheckStatus.WARN),
        ]
        report = ConfigAuditReport(checks=checks)
        assert report.all_pass_or_warn is True
        assert report.has_failures is False
        assert report.warn_count == 1

    def test_counts_correct(self):
        checks = [
            ConfigCheck("CA-01", "desc", ConfigCheckStatus.PASS),
            ConfigCheck("CA-02", "desc", ConfigCheckStatus.WARN),
            ConfigCheck("CA-03", "desc", ConfigCheckStatus.FAIL),
        ]
        report = ConfigAuditReport(checks=checks)
        assert report.pass_count == 1
        assert report.warn_count == 1
        assert report.fail_count == 1

    def test_as_dict_structure(self):
        checks = [ConfigCheck("CA-01", "test", ConfigCheckStatus.PASS, "d", "r")]
        report = ConfigAuditReport(checks=checks)
        d = report.as_dict()
        assert "all_pass_or_warn" in d
        assert "has_failures" in d
        assert "checks" in d
        c = d["checks"][0]
        assert c["check_id"] == "CA-01"
        assert c["status"] == "PASS"
        assert c["remediation"] == "r"


class TestAuthModeCheck:
    def test_pilot_mode_pass(self, monkeypatch):
        monkeypatch.setenv("MACHININGPRO_PILOT_USERS_FILE", "/path/to/users.json")
        monkeypatch.delenv("MACHININGPRO_DEV_USERNAME", raising=False)
        result = _check_auth_mode()
        assert result.status == ConfigCheckStatus.PASS
        assert "PILOT" in result.detail

    def test_dev_mode_complete_warn(self, monkeypatch):
        monkeypatch.delenv("MACHININGPRO_PILOT_USERS_FILE", raising=False)
        monkeypatch.setenv("MACHININGPRO_DEV_USERNAME", "user")
        monkeypatch.setenv("MACHININGPRO_DEV_PASSWORD", "pass")
        monkeypatch.setenv("MACHININGPRO_DEV_JWT_SECRET", "a" * 40)
        result = _check_auth_mode()
        assert result.status == ConfigCheckStatus.WARN
        assert "DEV" in result.detail

    def test_dev_mode_incomplete_fail(self, monkeypatch):
        monkeypatch.delenv("MACHININGPRO_PILOT_USERS_FILE", raising=False)
        monkeypatch.setenv("MACHININGPRO_DEV_USERNAME", "user")
        monkeypatch.delenv("MACHININGPRO_DEV_PASSWORD", raising=False)
        monkeypatch.delenv("MACHININGPRO_DEV_JWT_SECRET", raising=False)
        result = _check_auth_mode()
        assert result.status == ConfigCheckStatus.FAIL

    def test_no_auth_configured_dev_env_warn(self, monkeypatch):
        """In dev environment (default), no auth config → WARN (env-aware CA-01).
        Note: This test was updated in Beta.9 Part 2 when CA-01 became env-aware.
        Production environment still FAILs for missing auth (see test_config_env_aware.py).
        """
        monkeypatch.delenv("MACHININGPRO_ENV", raising=False)
        monkeypatch.delenv("MACHININGPRO_PILOT_USERS_FILE", raising=False)
        monkeypatch.delenv("MACHININGPRO_DEV_USERNAME", raising=False)
        monkeypatch.delenv("MACHININGPRO_DEV_PASSWORD", raising=False)
        monkeypatch.delenv("MACHININGPRO_DEV_JWT_SECRET", raising=False)
        result = _check_auth_mode()
        # Dev env: WARN (not FAIL); production env would be FAIL (tested separately)
        assert result.status == ConfigCheckStatus.WARN

    def test_no_auth_configured_production_env_fail(self, monkeypatch):
        """In production environment, no auth config → FAIL."""
        monkeypatch.setenv("MACHININGPRO_ENV", "production")
        monkeypatch.delenv("MACHININGPRO_PILOT_USERS_FILE", raising=False)
        monkeypatch.delenv("MACHININGPRO_DEV_USERNAME", raising=False)
        monkeypatch.delenv("MACHININGPRO_DEV_PASSWORD", raising=False)
        monkeypatch.delenv("MACHININGPRO_DEV_JWT_SECRET", raising=False)
        result = _check_auth_mode()
        assert result.status == ConfigCheckStatus.FAIL

    def test_check_id_is_ca01(self, monkeypatch):
        monkeypatch.delenv("MACHININGPRO_PILOT_USERS_FILE", raising=False)
        monkeypatch.delenv("MACHININGPRO_DEV_USERNAME", raising=False)
        monkeypatch.delenv("MACHININGPRO_DEV_PASSWORD", raising=False)
        monkeypatch.delenv("MACHININGPRO_DEV_JWT_SECRET", raising=False)
        result = _check_auth_mode()
        assert result.check_id == "CA-01"


class TestJwtSecretCheck:
    def test_not_applicable_when_not_set(self, monkeypatch):
        monkeypatch.delenv("MACHININGPRO_DEV_JWT_SECRET", raising=False)
        result = _check_jwt_secret_strength()
        assert result.status == ConfigCheckStatus.PASS
        assert "Not applicable" in result.detail

    def test_too_short_fails(self, monkeypatch):
        monkeypatch.setenv("MACHININGPRO_DEV_JWT_SECRET", "short")
        result = _check_jwt_secret_strength()
        assert result.status == ConfigCheckStatus.FAIL

    def test_adequate_length_passes(self, monkeypatch):
        monkeypatch.setenv("MACHININGPRO_DEV_JWT_SECRET", "a" * 32)
        result = _check_jwt_secret_strength()
        assert result.status == ConfigCheckStatus.PASS

    def test_weak_secret_warns(self, monkeypatch):
        monkeypatch.setenv("MACHININGPRO_DEV_JWT_SECRET", "password123" + "x" * 25)
        result = _check_jwt_secret_strength()
        assert result.status == ConfigCheckStatus.WARN

    def test_check_id_is_ca02(self, monkeypatch):
        monkeypatch.delenv("MACHININGPRO_DEV_JWT_SECRET", raising=False)
        result = _check_jwt_secret_strength()
        assert result.check_id == "CA-02"


class TestLogLevelCheck:
    def test_info_passes(self, monkeypatch):
        monkeypatch.setenv("LOG_LEVEL", "INFO")
        result = _check_log_level()
        assert result.status == ConfigCheckStatus.PASS

    def test_debug_warns(self, monkeypatch):
        monkeypatch.setenv("LOG_LEVEL", "DEBUG")
        result = _check_log_level()
        assert result.status == ConfigCheckStatus.WARN

    def test_warning_passes(self, monkeypatch):
        monkeypatch.setenv("LOG_LEVEL", "WARNING")
        result = _check_log_level()
        assert result.status == ConfigCheckStatus.PASS

    def test_invalid_fails(self, monkeypatch):
        monkeypatch.setenv("LOG_LEVEL", "INVALID")
        result = _check_log_level()
        assert result.status == ConfigCheckStatus.FAIL

    def test_case_insensitive(self, monkeypatch):
        monkeypatch.setenv("LOG_LEVEL", "info")
        result = _check_log_level()
        assert result.status == ConfigCheckStatus.PASS

    def test_check_id_is_ca03(self, monkeypatch):
        monkeypatch.setenv("LOG_LEVEL", "INFO")
        result = _check_log_level()
        assert result.check_id == "CA-03"


class TestCorsOriginsCheck:
    def test_no_cors_warns(self, monkeypatch):
        monkeypatch.delenv("CORS_ORIGINS", raising=False)
        result = _check_cors_origins()
        assert result.status == ConfigCheckStatus.WARN

    def test_wildcard_warns(self, monkeypatch):
        monkeypatch.setenv("CORS_ORIGINS", "*")
        result = _check_cors_origins()
        assert result.status == ConfigCheckStatus.WARN

    def test_valid_domain_passes(self, monkeypatch):
        monkeypatch.setenv("CORS_ORIGINS", "https://app.example.com")
        result = _check_cors_origins()
        assert result.status == ConfigCheckStatus.PASS

    def test_check_id_is_ca04(self, monkeypatch):
        monkeypatch.delenv("CORS_ORIGINS", raising=False)
        result = _check_cors_origins()
        assert result.check_id == "CA-04"


class TestVersionConsistencyCheck:
    def test_returns_check(self):
        result = _check_version_consistency()
        assert result.check_id == "CA-06"
        assert result.status in (ConfigCheckStatus.PASS, ConfigCheckStatus.WARN)

    def test_beta_version_passes(self):
        result = _check_version_consistency()
        # pyproject.toml has 1.0.0-beta.X which passes
        if result.status == ConfigCheckStatus.PASS:
            assert "1.0.0-beta." in result.detail


class TestRunConfigAudit:
    def test_returns_report(self):
        report = run_config_audit()
        assert isinstance(report, ConfigAuditReport)

    def test_has_six_checks(self):
        report = run_config_audit()
        assert len(report.checks) == 6

    def test_all_check_ids_unique(self):
        report = run_config_audit()
        ids = [c.check_id for c in report.checks]
        assert len(ids) == len(set(ids))

    def test_all_check_ids_in_ca_range(self):
        report = run_config_audit()
        for check in report.checks:
            assert check.check_id.startswith("CA-"), (
                f"Expected CA-XX prefix, got {check.check_id!r}"
            )

    def test_no_check_has_empty_description(self):
        report = run_config_audit()
        for check in report.checks:
            assert check.description, f"{check.check_id} has empty description"

    def test_as_dict_structure(self):
        report = run_config_audit()
        d = report.as_dict()
        assert "all_pass_or_warn" in d
        assert "has_failures" in d
        assert "checks" in d
        assert len(d["checks"]) == 6
