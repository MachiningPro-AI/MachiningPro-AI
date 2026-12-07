"""
Phase L/M/N — Tool geometry, holder geometry, tool assembly tests.

Covers:
  Phase L  — Cutter geometry fidelity classification
  Phase M  — Holder geometry fidelity (separate from cutter)
  Phase N  — Tool assembly: total length, max diameter, gauge length
"""

import pytest

from backend.verification.tool_assembly import (
    CutterGeometrySummary,
    HolderGeometrySummary,
    ToolAssemblyGeometry,
    ToolGeometryFidelity,
    build_tool_assembly,
    summarize_cutter_geometry,
    summarize_holder_geometry,
)

# ---------------------------------------------------------------------------
# Phase L — Cutter geometry
# ---------------------------------------------------------------------------

class TestCutterGeometryFidelity:
    def test_full_dims_give_parametric_brep(self):
        c = summarize_cutter_geometry(
            tool_id="EM16-4F",
            cutting_diameter_mm=16.0,
            shank_diameter_mm=16.0,
            overall_length_mm=92.0,
            flute_length_mm=32.0,
        )
        assert c.geometry_fidelity == ToolGeometryFidelity.PARAMETRIC_BREP

    def test_diameter_and_oal_gives_simplified(self):
        c = summarize_cutter_geometry(
            tool_id="EM16-4F",
            cutting_diameter_mm=16.0,
            overall_length_mm=92.0,
        )
        assert c.geometry_fidelity == ToolGeometryFidelity.SIMPLIFIED

    def test_diameter_only_gives_simplified(self):
        c = summarize_cutter_geometry(
            tool_id="EM16-4F",
            cutting_diameter_mm=16.0,
        )
        assert c.geometry_fidelity == ToolGeometryFidelity.SIMPLIFIED

    def test_no_dims_gives_not_available(self):
        c = summarize_cutter_geometry(tool_id="EM16-4F")
        assert c.geometry_fidelity == ToolGeometryFidelity.NOT_AVAILABLE

    def test_tool_id_stored(self):
        c = summarize_cutter_geometry("EM16-4F", cutting_diameter_mm=16.0)
        assert c.tool_id == "EM16-4F"

    def test_cutting_diameter_stored(self):
        c = summarize_cutter_geometry("T1", cutting_diameter_mm=12.0)
        assert c.cutting_diameter_mm == pytest.approx(12.0)

    def test_number_of_flutes_stored(self):
        c = summarize_cutter_geometry("T1", number_of_flutes=4)
        assert c.number_of_flutes == 4


# ---------------------------------------------------------------------------
# Phase M — Holder geometry (must be separate from cutter)
# ---------------------------------------------------------------------------

class TestHolderGeometryFidelity:
    def test_full_dims_give_parametric_brep(self):
        h = summarize_holder_geometry(
            holder_id="HSK-A63",
            gauge_length_mm=63.0,
            nose_diameter_mm=32.0,
            body_diameter_mm=63.0,
        )
        assert h.geometry_fidelity == ToolGeometryFidelity.PARAMETRIC_BREP

    def test_gauge_only_gives_simplified(self):
        h = summarize_holder_geometry(
            holder_id="HSK-A63",
            gauge_length_mm=63.0,
        )
        assert h.geometry_fidelity == ToolGeometryFidelity.SIMPLIFIED

    def test_no_dims_gives_not_available(self):
        h = summarize_holder_geometry(holder_id="HSK-A63")
        assert h.geometry_fidelity == ToolGeometryFidelity.NOT_AVAILABLE

    def test_holder_id_stored(self):
        h = summarize_holder_geometry("HSK-A63", gauge_length_mm=63.0)
        assert h.holder_id == "HSK-A63"

    def test_gauge_length_stored(self):
        h = summarize_holder_geometry("H1", gauge_length_mm=75.0)
        assert h.gauge_length_mm == pytest.approx(75.0)

    def test_body_diameter_stored(self):
        h = summarize_holder_geometry("H1", body_diameter_mm=63.0)
        assert h.body_diameter_mm == pytest.approx(63.0)


# ---------------------------------------------------------------------------
# Phase N — Tool assembly
# ---------------------------------------------------------------------------

def _full_cutter() -> CutterGeometrySummary:
    return summarize_cutter_geometry(
        tool_id="EM16-4F",
        cutting_diameter_mm=16.0,
        shank_diameter_mm=16.0,
        overall_length_mm=92.0,
        flute_length_mm=32.0,
        test_only=True,
    )


def _full_holder() -> HolderGeometrySummary:
    return summarize_holder_geometry(
        holder_id="HSK-A63",
        gauge_length_mm=63.0,
        nose_diameter_mm=32.0,
        body_diameter_mm=63.0,
        test_only=True,
    )


class TestToolAssemblyBuild:
    def test_returns_assembly(self):
        a = build_tool_assembly(_full_cutter(), _full_holder())
        assert isinstance(a, ToolAssemblyGeometry)

    def test_gauge_length_from_holder(self):
        a = build_tool_assembly(_full_cutter(), _full_holder())
        assert a.gauge_length_mm == pytest.approx(63.0)

    def test_total_assembly_length_gauge_plus_oal(self):
        # gauge=63 + cutter_oal=92 → total=155
        a = build_tool_assembly(_full_cutter(), _full_holder())
        assert a.total_assembly_length_mm == pytest.approx(155.0)

    def test_total_assembly_length_includes_extension(self):
        # gauge=63 + oal=92 + extension=30 → 185
        a = build_tool_assembly(_full_cutter(), _full_holder(), extension_length_mm=30.0)
        assert a.total_assembly_length_mm == pytest.approx(185.0)

    def test_max_assembly_diameter_is_body_diameter(self):
        # body=63, nose=32, cutting=16 → max=63
        a = build_tool_assembly(_full_cutter(), _full_holder())
        assert a.max_assembly_diameter_mm == pytest.approx(63.0)

    def test_assembly_fidelity_minimum_of_parts(self):
        # both PARAMETRIC_BREP → PARAMETRIC_BREP
        a = build_tool_assembly(_full_cutter(), _full_holder())
        assert a.assembly_fidelity == ToolGeometryFidelity.PARAMETRIC_BREP

    def test_assembly_fidelity_limited_by_weaker_part(self):
        # cutter SIMPLIFIED (no shank), holder PARAMETRIC_BREP → SIMPLIFIED
        cutter = summarize_cutter_geometry(
            "T-SIMPLE", cutting_diameter_mm=10.0, overall_length_mm=80.0, test_only=True
        )
        a = build_tool_assembly(cutter, _full_holder())
        assert a.assembly_fidelity == ToolGeometryFidelity.SIMPLIFIED

    def test_no_gauge_length_total_not_computable(self):
        holder_no_gauge = summarize_holder_geometry(
            "H-NOGAUGE", body_diameter_mm=50.0, test_only=True
        )
        a = build_tool_assembly(_full_cutter(), holder_no_gauge)
        assert a.total_assembly_length_mm is None
        assert any("gauge_length" in w for w in a.warnings)

    def test_no_cutter_oal_total_not_computable(self):
        cutter_no_oal = summarize_cutter_geometry(
            "T-NOOAL", cutting_diameter_mm=12.0, test_only=True
        )
        a = build_tool_assembly(cutter_no_oal, _full_holder())
        assert a.total_assembly_length_mm is None
        assert any("cutter_oal" in w for w in a.warnings)

    def test_none_cutter_gives_not_available_fidelity(self):
        a = build_tool_assembly(None, _full_holder())
        assert a.assembly_fidelity == ToolGeometryFidelity.NOT_AVAILABLE

    def test_none_holder_gives_not_available_fidelity(self):
        a = build_tool_assembly(_full_cutter(), None)
        assert a.assembly_fidelity == ToolGeometryFidelity.NOT_AVAILABLE

    def test_no_diameter_data_max_diameter_none(self):
        c = summarize_cutter_geometry("T-NODIAM", test_only=True)
        h = summarize_holder_geometry("H-NODIAM", gauge_length_mm=50.0, test_only=True)
        a = build_tool_assembly(c, h)
        assert a.max_assembly_diameter_mm is None
        assert any("diameter" in w.lower() for w in a.warnings)

    def test_cutter_stored_in_assembly(self):
        cutter = _full_cutter()
        a = build_tool_assembly(cutter, _full_holder())
        assert a.cutter is cutter

    def test_holder_stored_in_assembly(self):
        holder = _full_holder()
        a = build_tool_assembly(_full_cutter(), holder)
        assert a.holder is holder

    def test_extension_length_stored(self):
        a = build_tool_assembly(_full_cutter(), _full_holder(), extension_length_mm=25.0)
        assert a.extension_length_mm == pytest.approx(25.0)
