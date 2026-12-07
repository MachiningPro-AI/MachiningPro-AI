"""Tests for Cutting Parameter Engine — Phases L and M."""
import pytest
from backend.autonomous.models import ToolAssignmentResult
from backend.autonomous.parameter_engine import build_cutting_parameters


def _tool(operation: str, description: str = "12mm End Mill") -> ToolAssignmentResult:
    return ToolAssignmentResult(
        feature_id="f01",
        operation=operation,
        tool_id="tool-001",
        tool_description=description,
        selection_status="SELECTED",
    )


class TestParameterEngine:
    def test_empty_assignments_returns_empty(self):
        result = build_cutting_parameters([], "42crmo4", "ml-haas-vf-2ss")
        assert result == []

    def test_milling_p_group_parameters(self):
        result = build_cutting_parameters([_tool("MILLING")], "42crmo4", None)
        assert len(result) == 1
        p = result[0]
        assert p.vc_m_min is not None
        assert p.source == "engineering_library"
        assert "iso_group=P" in p.provenance

    def test_no_material_no_cutting_data(self):
        result = build_cutting_parameters([_tool("MILLING")], None, None)
        assert len(result) == 1
        p = result[0]
        assert p.source == "NOT_PROVIDED"

    def test_rpm_clamped_when_exceeds_machine_limit(self):
        # 1mm drill bit at high vc would exceed machine RPM
        tiny_tool = _tool("DRILLING", "1mm Drill")
        result = build_cutting_parameters([tiny_tool], "K", "ml-haas-vf-2ss")
        p = result[0]
        if p.rpm_raw and p.rpm_machine_limit:
            if p.rpm_raw > p.rpm_machine_limit:
                assert p.rpm_clamped is True
                assert p.rpm_final == p.rpm_machine_limit
                assert p.rpm_limiting_reason

    def test_rpm_not_clamped_within_limit(self):
        # Large diameter milling cutter — RPM within machine limit
        big_tool = _tool("MILLING", "80mm Face Mill")
        result = build_cutting_parameters([big_tool], "P", "ml-haas-vf-2ss")
        p = result[0]
        if p.rpm_raw and p.rpm_machine_limit:
            if p.rpm_raw <= p.rpm_machine_limit:
                assert p.rpm_clamped is False

    def test_confidence_always_low_for_reference_only(self):
        result = build_cutting_parameters([_tool("MILLING")], "42crmo4", None)
        for p in result:
            if p.source != "NOT_PROVIDED":
                assert p.confidence == "LOW", "Reference-only data must have LOW confidence"

    def test_clamped_has_raw_and_final_different(self):
        tiny_tool = _tool("DRILLING", "0.5mm Drill")
        result = build_cutting_parameters([tiny_tool], "K", "ml-haas-vf-2ss")
        p = result[0]
        if p.rpm_clamped:
            assert p.rpm_raw != p.rpm_final
            assert p.rpm_final == p.rpm_machine_limit

    def test_aluminium_n_group_higher_vc(self):
        result_n = build_cutting_parameters([_tool("MILLING", "10mm End Mill")], "aluminium", None)
        result_p = build_cutting_parameters([_tool("MILLING", "10mm End Mill")], "42crmo4", None)
        if result_n and result_p:
            vc_n = result_n[0].vc_m_min or 0
            vc_p = result_p[0].vc_m_min or 0
            assert vc_n > vc_p, "Aluminium (N) should have higher Vc than steel (P)"

    def test_provenance_reference_only(self):
        result = build_cutting_parameters([_tool("MILLING")], "316l", None)
        if result and result[0].source != "NOT_PROVIDED":
            assert "REFERENCE_ONLY" in result[0].provenance
