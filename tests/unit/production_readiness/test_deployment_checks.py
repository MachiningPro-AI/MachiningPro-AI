"""Tests for the deployment checks module."""
from __future__ import annotations

from backend.production_readiness.deployment_checks import (
    DeployCheck,
    DeployCheckStatus,
    DeploymentReport,
    _check_full_analysis_importable,
    _check_nc_pipeline_importable,
    _check_python_version,
    _check_required_packages,
    _check_version_parity,
    run_deployment_checks,
)


class TestDeploymentReport:
    def test_empty_pass(self):
        report = DeploymentReport(checks=[])
        assert report.all_pass_or_warn is True
        assert report.has_failures is False

    def test_fail_breaks_pass(self):
        report = DeploymentReport(checks=[
            DeployCheck("DC-01", "d", DeployCheckStatus.FAIL),
        ])
        assert report.has_failures is True
        assert report.all_pass_or_warn is False

    def test_warn_ok_in_all_pass(self):
        report = DeploymentReport(checks=[
            DeployCheck("DC-01", "d", DeployCheckStatus.WARN),
        ])
        assert report.all_pass_or_warn is True

    def test_as_dict_structure(self):
        report = DeploymentReport(checks=[
            DeployCheck("DC-01", "d", DeployCheckStatus.PASS, "detail"),
        ])
        d = report.as_dict()
        assert "all_pass_or_warn" in d
        assert "has_failures" in d
        assert "checks" in d


class TestPythonVersionCheck:
    def test_current_python_passes(self):
        result = _check_python_version()
        assert result.check_id == "DC-07"
        assert result.status == DeployCheckStatus.PASS

    def test_detail_includes_version(self):
        result = _check_python_version()
        assert "3." in result.detail


class TestRequiredPackagesCheck:
    def test_all_packages_importable(self):
        result = _check_required_packages()
        assert result.check_id == "DC-03"
        assert result.status == DeployCheckStatus.PASS

    def test_detail_reports_count(self):
        result = _check_required_packages()
        assert result.detail  # has a non-empty detail


class TestNcPipelineImportable:
    def test_nc_pipeline_importable(self):
        result = _check_nc_pipeline_importable()
        assert result.check_id == "DC-04"
        assert result.status == DeployCheckStatus.PASS

    def test_detail_reports_modules(self):
        result = _check_nc_pipeline_importable()
        assert "NC pipeline" in result.description


class TestFullAnalysisImportable:
    def test_full_analysis_importable(self):
        result = _check_full_analysis_importable()
        assert result.check_id == "DC-05"
        assert result.status == DeployCheckStatus.PASS


class TestVersionParityCheck:
    def test_versions_match(self):
        """Both pyproject.toml and package.json are now 1.0.0-beta.11."""
        result = _check_version_parity()
        assert result.check_id == "DC-06"
        assert result.status == DeployCheckStatus.PASS
        assert "1.0.0-beta.11" in result.detail


class TestRunDeploymentChecks:
    def test_returns_report(self):
        report = run_deployment_checks()
        assert isinstance(report, DeploymentReport)

    def test_has_seven_checks(self):
        report = run_deployment_checks()
        assert len(report.checks) == 7

    def test_all_check_ids_unique(self):
        report = run_deployment_checks()
        ids = [c.check_id for c in report.checks]
        assert len(ids) == len(set(ids))

    def test_all_check_ids_in_dc_range(self):
        report = run_deployment_checks()
        for check in report.checks:
            assert check.check_id.startswith("DC-")

    def test_no_check_has_empty_description(self):
        report = run_deployment_checks()
        for check in report.checks:
            assert check.description

    def test_as_dict_has_seven_checks(self):
        report = run_deployment_checks()
        d = report.as_dict()
        assert len(d["checks"]) == 7
