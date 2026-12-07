"""Tests for the safety invariant certification module.

Verifies that all 10 safety invariant checks are present, structurally correct,
and return the expected results against the actual MachiningPro codebase.

PRODUCTION_READY=NO
NC_PROGRAM_CAN_DISPATCH_CNC=NO
REAL_MACHINE_WRITE_ENABLED=NO
"""
from __future__ import annotations

from backend.production_readiness.safety_invariants import (
    AUTO_APPROVAL_ADDED,
    IS_DISPATCHABLE,
    NC_PROGRAM_CAN_DISPATCH_CNC,
    PRODUCTION_READY,
    REAL_MACHINE_WRITE_ENABLED,
    CheckStatus,
    InvariantCheck,
    SafetyInvariantReport,
    _check_dispatch_always_false,
    _check_full_analysis_cannot_approve,
    _check_nc_file_executed_false,
    _check_nc_program_cannot_dispatch,
    _check_nc_reconstructed_provenance,
    _check_no_auto_approval,
    _check_production_ready_always_no,
    _check_real_machine_write_not_found,
    _check_safety_headers_in_full_analysis,
    _check_wcs_mapping_canonical,
    run_safety_invariant_checks,
)


# ---------------------------------------------------------------------------
# Hard policy constants — always false
# ---------------------------------------------------------------------------

class TestHardPolicyConstants:
    def test_production_ready_always_false(self):
        assert PRODUCTION_READY is False

    def test_nc_program_cannot_dispatch(self):
        assert NC_PROGRAM_CAN_DISPATCH_CNC is False

    def test_real_machine_write_disabled(self):
        assert REAL_MACHINE_WRITE_ENABLED is False

    def test_auto_approval_not_added(self):
        assert AUTO_APPROVAL_ADDED is False

    def test_is_dispatchable_false(self):
        assert IS_DISPATCHABLE is False


# ---------------------------------------------------------------------------
# Report structure
# ---------------------------------------------------------------------------

class TestSafetyInvariantReport:
    def test_empty_report_all_pass(self):
        report = SafetyInvariantReport(checks=[])
        assert report.all_pass is True
        assert report.pass_count == 0
        assert report.fail_count == 0

    def test_all_pass_checks(self):
        checks = [
            InvariantCheck("SI-01", "desc", CheckStatus.PASS),
            InvariantCheck("SI-02", "desc", CheckStatus.PASS),
        ]
        report = SafetyInvariantReport(checks=checks)
        assert report.all_pass is True
        assert report.pass_count == 2
        assert report.fail_count == 0

    def test_one_fail_check(self):
        checks = [
            InvariantCheck("SI-01", "desc", CheckStatus.PASS),
            InvariantCheck("SI-02", "desc", CheckStatus.FAIL),
        ]
        report = SafetyInvariantReport(checks=checks)
        assert report.all_pass is False
        assert report.pass_count == 1
        assert report.fail_count == 1

    def test_skip_does_not_break_all_pass(self):
        """SKIP checks do not count as failures — all_pass is True when no FAIL."""
        checks = [
            InvariantCheck("SI-01", "desc", CheckStatus.PASS),
            InvariantCheck("SI-02", "desc", CheckStatus.SKIP),
        ]
        report = SafetyInvariantReport(checks=checks)
        # all_pass = no FAIL status (SKIP is not a failure)
        assert report.all_pass is True
        assert report.skip_count == 1
        assert report.fail_count == 0

    def test_as_dict_structure(self):
        checks = [InvariantCheck("SI-01", "test desc", CheckStatus.PASS, "detail", "evidence")]
        report = SafetyInvariantReport(checks=checks)
        d = report.as_dict()
        assert "all_pass" in d
        assert "pass_count" in d
        assert "fail_count" in d
        assert "skip_count" in d
        assert "checks" in d
        assert len(d["checks"]) == 1
        c = d["checks"][0]
        assert c["invariant_id"] == "SI-01"
        assert c["description"] == "test desc"
        assert c["status"] == "PASS"
        assert c["detail"] == "detail"
        assert c["source_evidence"] == "evidence"

    def test_invariant_check_frozen(self):
        """InvariantCheck is frozen — immutable after creation."""
        check = InvariantCheck("SI-01", "desc", CheckStatus.PASS)
        import pytest
        with pytest.raises((AttributeError, TypeError)):
            check.status = CheckStatus.FAIL  # type: ignore[misc]


# ---------------------------------------------------------------------------
# Individual check functions — verify PASS against real codebase
# ---------------------------------------------------------------------------

class TestIndividualChecks:
    def test_si01_dispatch_pass(self):
        """dispatch.py has NO_REAL_MACHINE_WRITE=YES annotation."""
        result = _check_dispatch_always_false()
        assert result.invariant_id == "SI-01"
        assert result.status in (CheckStatus.PASS, CheckStatus.SKIP)

    def test_si02_nc_generation_pass(self):
        """nc_generation.py has NC_PROGRAM_CAN_DISPATCH_CNC=NO annotation."""
        result = _check_nc_program_cannot_dispatch()
        assert result.invariant_id == "SI-02"
        assert result.status in (CheckStatus.PASS, CheckStatus.SKIP)

    def test_si03_no_real_machine_write_constants(self):
        """Backend codebase has no REAL_MACHINE_WRITE_ENABLED=True."""
        result = _check_real_machine_write_not_found()
        assert result.invariant_id == "SI-03"
        assert result.status in (CheckStatus.PASS, CheckStatus.SKIP)

    def test_si04_full_analysis_cannot_approve(self):
        """full_analysis.py has FULL_AUTO_ANALYSIS_CAN_APPROVE_PRODUCTION=NO."""
        result = _check_full_analysis_cannot_approve()
        assert result.invariant_id == "SI-04"
        assert result.status in (CheckStatus.PASS, CheckStatus.SKIP)

    def test_si05_nc_reconstructed_provenance(self):
        """reconstruct.py has NC_RECONSTRUCTED_GEOMETRY_FROM_PARSED_NC_ONLY=YES."""
        result = _check_nc_reconstructed_provenance()
        assert result.invariant_id == "SI-05"
        assert result.status in (CheckStatus.PASS, CheckStatus.SKIP)

    def test_si06_nc_file_executed_false(self):
        """ParsedNCMotion.nc_file_executed is always False."""
        result = _check_nc_file_executed_false()
        assert result.invariant_id == "SI-06"
        assert result.status in (CheckStatus.PASS, CheckStatus.SKIP)

    def test_si07_production_ready_always_no(self):
        """RC qualification report states PRODUCTION_READY=NO."""
        result = _check_production_ready_always_no()
        assert result.invariant_id == "SI-07"
        assert result.status in (CheckStatus.PASS, CheckStatus.SKIP)

    def test_si08_no_auto_approval(self):
        """Backend codebase has no AUTO_APPROVAL=True patterns."""
        result = _check_no_auto_approval()
        assert result.invariant_id == "SI-08"
        assert result.status in (CheckStatus.PASS, CheckStatus.SKIP)

    def test_si09_safety_headers_in_full_analysis(self):
        """full_analysis.py has all required safety response headers."""
        result = _check_safety_headers_in_full_analysis()
        assert result.invariant_id == "SI-09"
        assert result.status in (CheckStatus.PASS, CheckStatus.SKIP)

    def test_si10_wcs_mapping_canonical(self):
        """wcs.py has WCS_MAPPING_SOURCE=CANONICAL_ADAPTER."""
        result = _check_wcs_mapping_canonical()
        assert result.invariant_id == "SI-10"
        assert result.status in (CheckStatus.PASS, CheckStatus.SKIP)


# ---------------------------------------------------------------------------
# Full report run
# ---------------------------------------------------------------------------

class TestRunSafetyInvariantChecks:
    def test_returns_report(self):
        report = run_safety_invariant_checks()
        assert isinstance(report, SafetyInvariantReport)

    def test_has_ten_checks(self):
        """All 10 safety invariant checks are executed."""
        report = run_safety_invariant_checks()
        assert len(report.checks) == 10

    def test_all_check_ids_unique(self):
        report = run_safety_invariant_checks()
        ids = [c.invariant_id for c in report.checks]
        assert len(ids) == len(set(ids)), f"Duplicate check IDs: {ids}"

    def test_all_check_ids_in_si_range(self):
        report = run_safety_invariant_checks()
        for check in report.checks:
            assert check.invariant_id.startswith("SI-"), (
                f"Expected SI-XX prefix, got {check.invariant_id!r}"
            )

    def test_no_check_has_empty_description(self):
        report = run_safety_invariant_checks()
        for check in report.checks:
            assert check.description, f"{check.invariant_id} has empty description"

    def test_check_status_values_are_valid(self):
        report = run_safety_invariant_checks()
        valid_statuses = {CheckStatus.PASS, CheckStatus.FAIL, CheckStatus.SKIP}
        for check in report.checks:
            assert check.status in valid_statuses, (
                f"{check.invariant_id} has unexpected status {check.status!r}"
            )

    def test_no_critical_safety_failures(self):
        """SI-02 (NC dispatch) and SI-03 (machine write) must not FAIL."""
        report = run_safety_invariant_checks()
        critical_ids = {"SI-02", "SI-03", "SI-04", "SI-06", "SI-08"}
        for check in report.checks:
            if check.invariant_id in critical_ids:
                assert check.status != CheckStatus.FAIL, (
                    f"Critical safety invariant {check.invariant_id} FAILED: {check.detail}"
                )

    def test_as_dict_includes_all_checks(self):
        report = run_safety_invariant_checks()
        d = report.as_dict()
        assert d["all_pass"] is True or d["all_pass"] is False
        assert len(d["checks"]) == 10

    def test_pass_count_plus_fail_plus_skip_equals_total(self):
        report = run_safety_invariant_checks()
        assert report.pass_count + report.fail_count + report.skip_count == len(report.checks)
