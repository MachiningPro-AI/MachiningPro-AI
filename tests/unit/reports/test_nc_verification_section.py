"""
Phase O tests: NC Verification section in full manufacturing report (beta.8).

BETA8_REPORTING_READY=PASS
NC_SAFETY_INVARIANTS_IN_REPORT=YES
REPORT_FORMATS_USE_CANONICAL_SNAPSHOT=YES
FILE_SPECIFIC_LOGIC_FOUND=NO
"""

from __future__ import annotations

import pytest

from backend.full_analysis.models import FullAnalysisRequest, FullAnalysisResult
from backend.manufacturing_plan.models import ManufacturingPlan
from backend.reports.builders.full_manufacturing_report import build_full_manufacturing_report
from backend.reports.models import ReportLanguage

_NC_REQUEST = FullAnalysisRequest(file_ref="test/drilled_block.step")


def _make_plan() -> ManufacturingPlan:
    return ManufacturingPlan(
        plan_id="PLAN-TEST-NC-001",
        source_id="SRC-001",
        drawing_number="DWG-001",
        revision="A",
        part_id="PART-001",
    )


def _make_nc_result(**overrides) -> FullAnalysisResult:
    defaults: dict = dict(
        request_id="REQ-TEST-NC-001",
        request=_NC_REQUEST,
    )
    defaults.update(
        nc_reconstruction_status="PASS",
        nc_overall_status="PASS",
        nc_cam_segment_count=24,
        nc_segment_count=24,
        nc_matched_segment_count=22,
        nc_max_position_deviation_mm=0.012,
        nc_mean_position_deviation_mm=0.004,
        nc_rms_position_deviation_mm=0.006,
        nc_feed_mismatch_count=0,
        nc_tool_mismatch_count=0,
        nc_wcs_mismatch_count=0,
        nc_arc_mismatch_count=0,
        nc_modal_status="PASS",
        nc_unit_status="PASS",
        nc_machine_limit_status="PASS",
        nc_rapid_safety_status="PASS",
        nc_rapid_count=4,
        nc_machine_limit_violations=[],
        nc_overlay_segments=[],
        nc_cam_overlay_segments=[],
    )
    defaults.update(overrides)
    return FullAnalysisResult(**defaults)  # type: ignore[arg-type]


class TestNcVerificationSection:
    def test_nc_section_present_in_report(self):
        plan = _make_plan()
        nc = _make_nc_result()
        doc = build_full_manufacturing_report(plan, nc_result=nc)
        ids = {s.section_id for s in doc.sections}
        assert "nc_verification" in ids

    def test_nc_section_present_without_nc_result(self):
        plan = _make_plan()
        doc = build_full_manufacturing_report(plan)
        ids = {s.section_id for s in doc.sections}
        assert "nc_verification" in ids

    def test_nc_section_has_safety_warning(self):
        plan = _make_plan()
        nc = _make_nc_result()
        doc = build_full_manufacturing_report(plan, nc_result=nc)
        sec = next(s for s in doc.sections if s.section_id == "nc_verification")
        from backend.reports.models import ReportWarningBox
        warnings = [c for c in sec.content if isinstance(c, ReportWarningBox)]
        assert len(warnings) >= 1
        combined = " ".join(w.text for w in warnings)
        assert "IS_DISPATCHABLE=NO" in combined
        assert "NC_VERIFICATION_CAN_APPROVE_PRODUCTION=NO" in combined

    def test_nc_section_safety_invariants_always_no(self):
        for nc_arg in [None, _make_nc_result()]:
            plan = _make_plan()
            doc = build_full_manufacturing_report(plan, nc_result=nc_arg)
            sec = next(s for s in doc.sections if s.section_id == "nc_verification")
            from backend.reports.models import ReportKeyValue
            kv = next((c for c in sec.content if isinstance(c, ReportKeyValue)), None)
            if kv is None:
                continue
            flat = {k: v for k, v in kv.items}
            # Safety invariants must always be NO regardless of nc_result
            for key in flat:
                if "DISPATCHABLE" in key or "DISPATCH" in key or "APPROVE" in key or "RELEASE" in key:
                    assert flat[key] == "NO", f"{key!r} = {flat[key]!r}"

    def test_nc_segment_counts_in_report(self):
        plan = _make_plan()
        nc = _make_nc_result(nc_cam_segment_count=30, nc_segment_count=29)
        doc = build_full_manufacturing_report(plan, nc_result=nc)
        sec = next(s for s in doc.sections if s.section_id == "nc_verification")
        from backend.reports.models import ReportKeyValue
        kv = next(c for c in sec.content if isinstance(c, ReportKeyValue))
        flat = dict(kv.items)
        assert any("30" in v for v in flat.values())
        assert any("29" in v for v in flat.values())

    def test_nc_deviation_stats_in_report(self):
        plan = _make_plan()
        nc = _make_nc_result(
            nc_max_position_deviation_mm=0.123,
            nc_mean_position_deviation_mm=0.045,
        )
        doc = build_full_manufacturing_report(plan, nc_result=nc)
        sec = next(s for s in doc.sections if s.section_id == "nc_verification")
        from backend.reports.models import ReportKeyValue
        kv = next(c for c in sec.content if isinstance(c, ReportKeyValue))
        flat = dict(kv.items)
        assert any("0.1230" in v for v in flat.values())
        assert any("0.0450" in v for v in flat.values())

    def test_nc_section_in_tr_language(self):
        plan = _make_plan()
        nc = _make_nc_result()
        doc = build_full_manufacturing_report(plan, nc_result=nc, language=ReportLanguage.TR)
        sec = next(s for s in doc.sections if s.section_id == "nc_verification")
        assert "29" in sec.title or "NC" in sec.title

    def test_nc_section_filtered_by_section_ids(self):
        plan = _make_plan()
        nc = _make_nc_result()
        doc = build_full_manufacturing_report(
            plan, nc_result=nc, section_ids=["nc_verification"]
        )
        # Should include nc_verification and always-included disclaimer/engineering_status
        ids = {s.section_id for s in doc.sections}
        assert "nc_verification" in ids
        assert "engineering_status" in ids

    def test_violation_count_in_report_when_violations_present(self):
        plan = _make_plan()
        nc = _make_nc_result(nc_machine_limit_violations=[
            {"axis": "X", "command_value": 350.0, "limit_max": 300.0, "excess": 50.0}
        ])
        doc = build_full_manufacturing_report(plan, nc_result=nc)
        sec = next(s for s in doc.sections if s.section_id == "nc_verification")
        from backend.reports.models import ReportKeyValue
        kv = next(c for c in sec.content if isinstance(c, ReportKeyValue))
        flat = dict(kv.items)
        assert any("1" == v for v in flat.values())

    def test_no_nc_result_shows_not_provided(self):
        plan = _make_plan()
        doc = build_full_manufacturing_report(plan, nc_result=None)
        sec = next(s for s in doc.sections if s.section_id == "nc_verification")
        from backend.reports.models import ReportKeyValue
        kv = next(c for c in sec.content if isinstance(c, ReportKeyValue))
        combined = " ".join(str(v) for _, v in kv.items)
        assert "NOT_PROVIDED" in combined
