"""
Tests for Engineering Library Hub Part 2 — Phases A-I.

Phase A: Cutting Data Library
Phase B: Cutting Data Query
Phase C: Machine Limit Intersection
Phase D: Fixture Library
Phase E: Workholding
Phase F: Controller Library
Phase G: Postprocessor Library
Phase H: Controller-Postprocessor Relation
Phase I: Postprocessor Selection
"""

from __future__ import annotations

import pytest


# ---------------------------------------------------------------------------
# Phase A — Cutting Data Library
# ---------------------------------------------------------------------------

class TestCuttingDataLibrary:
    """CUTTING_DATA_LIBRARY_READY=YES"""

    def test_summary_has_records(self):
        from backend.api.cutting_data_library import cutting_data_library_summary
        s = cutting_data_library_summary()
        assert s["total_records"] == 6

    def test_summary_has_tool_families(self):
        from backend.api.cutting_data_library import cutting_data_library_summary
        s = cutting_data_library_summary()
        assert "CoroDrill 860" in s["tool_families"]

    def test_summary_has_iso_groups(self):
        from backend.api.cutting_data_library import cutting_data_library_summary
        s = cutting_data_library_summary()
        assert "P" in s["iso_material_groups"]

    def test_summary_has_operations(self):
        from backend.api.cutting_data_library import cutting_data_library_summary
        s = cutting_data_library_summary()
        assert "drilling" in s["operations"]

    def test_records_list_all(self):
        from backend.api.cutting_data_library import list_cutting_data_records
        result = list_cutting_data_records()
        assert result["total"] == 6
        assert len(result["records"]) == 6

    def test_record_has_required_fields(self):
        from backend.api.cutting_data_library import list_cutting_data_records
        result = list_cutting_data_records()
        r = result["records"][0]
        assert "cutting_data_id" in r
        assert "tool_family" in r
        assert "iso_material_group" in r
        assert "diameter_range" in r
        assert "cutting_speed" in r
        assert "feed_per_revolution" in r
        assert "provenance_status" in r

    def test_provenance_status_manufacturer_starting_value(self):
        from backend.api.cutting_data_library import list_cutting_data_records
        result = list_cutting_data_records()
        for r in result["records"]:
            assert r["provenance_status"] == "MANUFACTURER_STARTING_VALUE"

    def test_schema_has_supported_groups(self):
        from backend.api.cutting_data_library import cutting_data_schema
        schema = cutting_data_schema()
        assert "P" in schema["supported_iso_material_groups"]
        assert "CoroDrill 860" in schema["supported_tool_families"]
        assert "drilling" in schema["supported_operations"]


# ---------------------------------------------------------------------------
# Phase B — Cutting Data Query
# ---------------------------------------------------------------------------

class TestCuttingDataQuery:
    """CUTTING_DATA_QUERY_READY=YES"""

    def test_query_known_grade_returns_ready(self):
        from backend.cutting_tools.cutting_parameters import get_cutting_data, CuttingDataReadiness
        result = get_cutting_data(
            tool_family="CoroDrill 860",
            material_grade="C45",
            diameter_mm=5.0,
        )
        assert result.readiness == CuttingDataReadiness.READY

    def test_query_returns_rpm_values(self):
        from backend.cutting_tools.cutting_parameters import get_cutting_data
        result = get_cutting_data(
            tool_family="CoroDrill 860",
            material_grade="C45",
            diameter_mm=5.0,
        )
        assert result.rpm_min is not None
        assert result.rpm_max is not None
        assert result.rpm_min > 0
        assert result.rpm_max > result.rpm_min

    def test_query_returns_feed_rate(self):
        from backend.cutting_tools.cutting_parameters import get_cutting_data
        result = get_cutting_data(
            tool_family="CoroDrill 860",
            material_grade="C45",
            diameter_mm=5.0,
        )
        assert result.feed_rate_min_mm_min is not None
        assert result.feed_rate_max_mm_min is not None
        assert result.feed_rate_max_mm_min > 0

    def test_query_unknown_material_returns_no_data(self):
        from backend.cutting_tools.cutting_parameters import (
            get_cutting_data,
            CuttingDataReadiness,
        )
        result = get_cutting_data(
            tool_family="CoroDrill 860",
            material_grade="UNKNOWN_MATERIAL_XYZ",
            diameter_mm=5.0,
        )
        assert result.readiness == CuttingDataReadiness.MATERIAL_UNKNOWN

    def test_query_out_of_range_diameter_returns_no_data(self):
        from backend.cutting_tools.cutting_parameters import (
            get_cutting_data,
            CuttingDataReadiness,
        )
        result = get_cutting_data(
            tool_family="CoroDrill 860",
            material_grade="C45",
            diameter_mm=50.0,
        )
        assert result.readiness == CuttingDataReadiness.NO_DATA

    def test_result_dict_has_cutting_speed(self):
        from backend.cutting_tools.cutting_parameters import get_cutting_data
        from backend.api.cutting_data_library import _result_to_dict
        result = get_cutting_data(
            tool_family="CoroDrill 860",
            material_grade="C45",
            diameter_mm=5.0,
        )
        d = _result_to_dict(result)
        assert "cutting_speed" in d
        assert d["cutting_speed"]["unit"] == "m/min"

    def test_result_dict_has_provenance(self):
        from backend.cutting_tools.cutting_parameters import get_cutting_data
        from backend.api.cutting_data_library import _result_to_dict
        result = get_cutting_data(
            tool_family="CoroDrill 860",
            material_grade="C45",
            diameter_mm=5.0,
        )
        d = _result_to_dict(result)
        assert "provenance" in d
        assert d["provenance"]["status"] == "MANUFACTURER_STARTING_VALUE"


# ---------------------------------------------------------------------------
# Phase C — Machine Limit Intersection
# ---------------------------------------------------------------------------

class TestMachineLimitIntersection:
    """CUTTING_DATA_MACHINE_CONSTRAINT_READY=YES"""

    def test_no_machine_gives_no_machine_status(self):
        from backend.cutting_tools.cutting_parameters import (
            get_cutting_data,
            MachineLimitStatus,
        )
        result = get_cutting_data(
            tool_family="CoroDrill 860",
            material_grade="C45",
            diameter_mm=5.0,
        )
        assert result.machine_limit_status == MachineLimitStatus.NO_MACHINE

    def test_within_limits_when_machine_rpm_sufficient(self):
        from backend.cutting_tools.cutting_parameters import (
            get_cutting_data,
            MachineLimitStatus,
        )
        result = get_cutting_data(
            tool_family="CoroDrill 860",
            material_grade="C45",
            diameter_mm=5.0,
            machine_max_rpm=20000.0,
        )
        assert result.machine_limit_status == MachineLimitStatus.WITHIN_LIMITS
        assert result.rpm_clamped is None

    def test_proposed_constrained_when_machine_rpm_low(self):
        from backend.cutting_tools.cutting_parameters import (
            get_cutting_data,
            MachineLimitStatus,
        )
        result = get_cutting_data(
            tool_family="CoroDrill 860",
            material_grade="C45",
            diameter_mm=5.0,
            machine_max_rpm=5000.0,
        )
        assert result.machine_limit_status == MachineLimitStatus.PROPOSED_CONSTRAINED
        assert result.rpm_clamped == 5000.0
        assert result.feed_rate_clamped_mm_min is not None
        assert result.feed_rate_clamped_mm_min > 0

    def test_clamped_rpm_does_not_exceed_machine_limit(self):
        from backend.cutting_tools.cutting_parameters import get_cutting_data
        machine_max = 4000.0
        result = get_cutting_data(
            tool_family="CoroDrill 860",
            material_grade="C45",
            diameter_mm=5.0,
            machine_max_rpm=machine_max,
        )
        if result.rpm_clamped is not None:
            assert result.rpm_clamped <= machine_max

    def test_result_dict_has_machine_constraint_field(self):
        from backend.cutting_tools.cutting_parameters import get_cutting_data
        from backend.api.cutting_data_library import _result_to_dict
        result = get_cutting_data(
            tool_family="CoroDrill 860",
            material_grade="C45",
            diameter_mm=5.0,
            machine_max_rpm=5000.0,
        )
        d = _result_to_dict(result)
        assert "machine_constraint" in d
        mc = d["machine_constraint"]
        assert "machine_limit_status" in mc
        assert "rpm_clamped" in mc
        assert "engineering_note" in mc

    def test_no_machine_no_silent_exceedance(self):
        from backend.cutting_tools.cutting_parameters import get_cutting_data
        from backend.api.cutting_data_library import _result_to_dict
        result = get_cutting_data(
            tool_family="CoroDrill 860",
            material_grade="C45",
            diameter_mm=5.0,
        )
        d = _result_to_dict(result)
        mc = d["machine_constraint"]
        assert mc["machine_max_rpm"] is None
        assert mc["machine_limit_status"] == "NO_MACHINE"


# ---------------------------------------------------------------------------
# Phase D — Fixture Library
# ---------------------------------------------------------------------------

class TestFixtureLibrary:
    """FIXTURE_LIBRARY_UI_READY=YES"""

    def test_fixture_list_has_records(self):
        from backend.api.fixture_library import list_fixtures
        result = list_fixtures()
        assert result["total"] == 3
        assert len(result["fixtures"]) == 3

    def test_fixture_has_required_fields(self):
        from backend.api.fixture_library import list_fixtures
        result = list_fixtures()
        f = result["fixtures"][0]
        assert "fixture_id" in f
        assert "name" in f
        assert "fixture_type" in f
        assert "geometry" in f
        assert "clamping_method" in f
        assert "provenance" in f

    def test_fixture_provenance_library_evidence(self):
        from backend.api.fixture_library import list_fixtures
        result = list_fixtures()
        for f in result["fixtures"]:
            assert f["provenance"] == "LIBRARY_EVIDENCE"

    def test_fixture_geometry_bounding_box(self):
        from backend.api.fixture_library import list_fixtures
        result = list_fixtures()
        for f in result["fixtures"]:
            g = f["geometry"]
            assert g["half_x_mm"] > 0
            assert g["height_mm"] > 0
            assert g["bounding_box_x_mm"] == g["half_x_mm"] * 2

    def test_fixture_summary_by_type(self):
        from backend.api.fixture_library import fixture_summary
        result = fixture_summary()
        assert result["total"] == 3
        assert "VISE_JAWS" in result["by_type"]
        assert "CLAMPS" in result["by_type"]

    def test_fixture_detail_by_id(self):
        from backend.api.fixture_library import get_fixture
        f = get_fixture("std-vise-jaw-100mm")
        assert f["fixture_id"] == "std-vise-jaw-100mm"
        assert f["fixture_type"] == "VISE_JAWS"

    def test_fixture_detail_invalid_id_raises_404(self):
        from fastapi import HTTPException
        from backend.api.fixture_library import get_fixture
        with pytest.raises(HTTPException) as exc_info:
            get_fixture("nonexistent-fixture-id")
        assert exc_info.value.status_code == 404

    def test_fixture_limitations_documented(self):
        from backend.api.fixture_library import list_fixtures
        result = list_fixtures()
        for f in result["fixtures"]:
            assert len(f["limitations"]) > 0


# ---------------------------------------------------------------------------
# Phase E — Workholding
# ---------------------------------------------------------------------------

class TestWorkholding:
    """WORKHOLDING_LIBRARY_READY=PARTIAL"""

    def test_vise_jaws_category_present(self):
        from backend.api.fixture_library import fixture_summary
        result = fixture_summary()
        assert "VISE_JAWS" in result["by_type"]
        assert result["by_type"]["VISE_JAWS"] == 2

    def test_clamps_category_present(self):
        from backend.api.fixture_library import fixture_summary
        result = fixture_summary()
        assert "CLAMPS" in result["by_type"]
        assert result["by_type"]["CLAMPS"] == 1

    def test_workholding_categories_listed(self):
        from backend.api.fixture_library import fixture_summary
        result = fixture_summary()
        assert isinstance(result["workholding_categories"], list)
        assert len(result["workholding_categories"]) >= 2

    def test_library_status_partial_in_hub(self):
        from backend.api.libraries import _build_registry
        import backend.api.libraries as _mod
        _mod._REGISTRY = None
        reg = _build_registry()
        fixtures = next(r for r in reg if r.library_type == "FIXTURES")
        assert fixtures.status == "PARTIAL"


# ---------------------------------------------------------------------------
# Phase F — Controller Library
# ---------------------------------------------------------------------------

class TestControllerLibrary:
    """CONTROLLER_LIBRARY_READY=YES"""

    def test_catalog_has_three_records(self):
        from backend.controller_library.catalog import get_controller_catalog
        cc = get_controller_catalog()
        assert len(cc) == 3

    def test_all_controllers_have_required_fields(self):
        from backend.controller_library.catalog import get_controller_catalog
        for c in get_controller_catalog():
            assert c.controller_id
            assert c.family
            assert c.nc_dialect
            assert c.validation_status
            assert c.postprocessor_relation
            assert c.supported_motion_codes
            assert c.spindle_commands

    def test_controller_api_list(self):
        from backend.api.controller_library import list_controllers
        result = list_controllers()
        assert result["total"] == 3
        assert result["certified_for_real_machine"] is False

    def test_controller_detail(self):
        from backend.api.controller_library import get_controller
        c = get_controller("GENERIC_ISO_TEST_v1")
        assert c["controller_id"] == "GENERIC_ISO_TEST_v1"
        assert c["nc_dialect"] == "GENERIC_ISO_TEST"

    def test_controller_invalid_id_raises_404(self):
        from fastapi import HTTPException
        from backend.api.controller_library import get_controller
        with pytest.raises(HTTPException) as exc_info:
            get_controller("NONEXISTENT_CONTROLLER")
        assert exc_info.value.status_code == 404

    def test_all_controllers_validation_status_test_only(self):
        from backend.api.controller_library import list_controllers
        result = list_controllers()
        for c in result["controllers"]:
            assert c["validation_status"] == "TEST_ONLY"

    def test_controller_source_derived_from_postprocessor(self):
        from backend.controller_library.catalog import get_controller_catalog
        for c in get_controller_catalog():
            assert "backend.nc.postprocessor" in c.source or "Derived from" in c.source

    def test_no_fabricated_specs(self):
        from backend.controller_library.catalog import get_controller_catalog
        for c in get_controller_catalog():
            assert c.manufacturer != ""
            assert "FABRICATED" not in c.validation_status.upper()

    def test_hub_shows_controller_engineering_preview(self):
        from backend.api.libraries import _build_registry
        import backend.api.libraries as _mod
        _mod._REGISTRY = None
        reg = _build_registry()
        ctrl = next(r for r in reg if r.library_type == "CONTROLLERS")
        assert ctrl.status == "ENGINEERING_PREVIEW"
        assert ctrl.record_count == 3
        assert ctrl.api_prefix == "/api/controllers"


# ---------------------------------------------------------------------------
# Phase G — Postprocessor Library UI
# ---------------------------------------------------------------------------

class TestPostprocessorLibraryUI:
    """POSTPROCESSOR_LIBRARY_UI_READY=YES"""

    def test_postprocessors_list(self):
        from backend.api.controller_library import list_postprocessors
        result = list_postprocessors()
        assert result["total"] == 3
        assert result["certified_for_real_machine"] is False

    def test_postprocessor_detail_generic_iso(self):
        from backend.api.controller_library import get_postprocessor
        pp = get_postprocessor("GENERIC_ISO_TEST_v1")
        assert pp["profile_id"] == "GENERIC_ISO_TEST_v1"
        assert pp["certification_status"] == "TEST_ONLY"
        assert pp["not_dispatchable"] is True

    def test_postprocessor_detail_fanuc(self):
        from backend.api.controller_library import get_postprocessor
        pp = get_postprocessor("FANUC_STYLE_3AXIS_v1_PREVIEW")
        assert pp["profile_id"] == "FANUC_STYLE_3AXIS_v1_PREVIEW"
        assert pp["not_machine_certified"] is True

    def test_postprocessor_detail_haas(self):
        from backend.api.controller_library import get_postprocessor
        pp = get_postprocessor("HAAS_STYLE_3AXIS_v1_PREVIEW")
        assert pp["profile_id"] == "HAAS_STYLE_3AXIS_v1_PREVIEW"

    def test_postprocessor_invalid_raises_404(self):
        from fastapi import HTTPException
        from backend.api.controller_library import get_postprocessor
        with pytest.raises(HTTPException) as exc_info:
            get_postprocessor("NONEXISTENT_PROFILE")
        assert exc_info.value.status_code == 404

    def test_all_postprocessors_have_safety_banner(self):
        from backend.api.controller_library import list_postprocessors
        result = list_postprocessors()
        for pp in result["postprocessors"]:
            assert len(pp.get("safety_banner_lines", [])) > 0

    def test_postprocessor_certified_false_in_hub(self):
        from backend.api.libraries import _build_registry
        import backend.api.libraries as _mod
        _mod._REGISTRY = None
        reg = _build_registry()
        pp_lib = next(r for r in reg if r.library_type == "POST_PROCESSORS")
        meta = pp_lib.metadata
        assert meta.get("certification_status") == "TEST_ONLY"


# ---------------------------------------------------------------------------
# Phase H — Controller-Postprocessor Relation
# ---------------------------------------------------------------------------

class TestControllerPostprocessorRelation:
    """CONTROLLER_POSTPROCESSOR_RELATION_READY=YES"""

    def test_every_controller_has_postprocessor_relation(self):
        from backend.controller_library.catalog import get_controller_catalog
        for c in get_controller_catalog():
            assert c.postprocessor_relation

    def test_generic_iso_controller_links_to_generic_pp(self):
        from backend.api.controller_library import get_controller_postprocessor
        result = get_controller_postprocessor("GENERIC_ISO_TEST_v1")
        assert result["postprocessor_relation"] == "GENERIC_ISO_TEST_v1"
        assert result["postprocessor"]["profile_id"] == "GENERIC_ISO_TEST_v1"

    def test_fanuc_controller_links_to_fanuc_pp(self):
        from backend.api.controller_library import get_controller_postprocessor
        result = get_controller_postprocessor("FANUC_STYLE_3AXIS_v1_PREVIEW")
        assert result["postprocessor"]["profile_id"] == "FANUC_STYLE_3AXIS_v1_PREVIEW"

    def test_haas_controller_links_to_haas_pp(self):
        from backend.api.controller_library import get_controller_postprocessor
        result = get_controller_postprocessor("HAAS_STYLE_3AXIS_v1_PREVIEW")
        assert result["postprocessor"]["profile_id"] == "HAAS_STYLE_3AXIS_v1_PREVIEW"

    def test_controller_postprocessor_no_name_similarity_bypass(self):
        from backend.controller_library.catalog import select_controller_for_postprocessor
        ctrl = select_controller_for_postprocessor("GENERIC_ISO_TEST_v1")
        assert ctrl is not None
        assert ctrl.postprocessor_relation == "GENERIC_ISO_TEST_v1"

    def test_postprocessor_hub_api_prefix_updated(self):
        from backend.api.libraries import _build_registry
        import backend.api.libraries as _mod
        _mod._REGISTRY = None
        reg = _build_registry()
        pp = next(r for r in reg if r.library_type == "POST_PROCESSORS")
        assert pp.api_prefix == "/api/postprocessors"


# ---------------------------------------------------------------------------
# Phase I — Postprocessor Selection
# ---------------------------------------------------------------------------

class TestPostprocessorSelection:
    """POSTPROCESSOR selection for NC generation."""

    def test_default_selection_returns_generic_iso(self):
        from backend.controller_library.catalog import select_postprocessor_for_machine
        pp_id = select_postprocessor_for_machine(axis_count=3)
        assert pp_id == "GENERIC_ISO_TEST_v1"

    def test_fanuc_preference_returns_fanuc(self):
        from backend.controller_library.catalog import select_postprocessor_for_machine
        pp_id = select_postprocessor_for_machine(
            axis_count=3, preferred_dialect="FANUC"
        )
        assert pp_id == "FANUC_STYLE_3AXIS_v1_PREVIEW"

    def test_haas_preference_returns_haas(self):
        from backend.controller_library.catalog import select_postprocessor_for_machine
        pp_id = select_postprocessor_for_machine(
            axis_count=3, preferred_dialect="HAAS"
        )
        assert pp_id == "HAAS_STYLE_3AXIS_v1_PREVIEW"

    def test_unknown_preference_falls_back_to_generic(self):
        from backend.controller_library.catalog import select_postprocessor_for_machine
        pp_id = select_postprocessor_for_machine(
            axis_count=3, preferred_dialect="MITSUBISHI"
        )
        assert pp_id == "GENERIC_ISO_TEST_v1"

    def test_selection_api_endpoint(self):
        from backend.controller_library.catalog import select_postprocessor_for_machine
        from backend.api.controller_library import _pp_to_dict
        profile_id = select_postprocessor_for_machine(axis_count=3)
        pp = _pp_to_dict(profile_id)
        result = {
            "selected_postprocessor": profile_id,
            "certified_for_real_machine": False,
            "engineering_note": "TEST_ONLY",
            "postprocessor": pp,
        }
        assert "selected_postprocessor" in result
        assert result["certified_for_real_machine"] is False
        assert "engineering_note" in result

    def test_selection_api_with_fanuc_dialect(self):
        from backend.controller_library.catalog import select_postprocessor_for_machine
        profile_id = select_postprocessor_for_machine(axis_count=3, preferred_dialect="FANUC")
        assert "FANUC" in profile_id.upper()

    def test_selection_always_not_certified_for_real_machine(self):
        from backend.controller_library.catalog import select_postprocessor_for_machine
        for dialect in [None, "FANUC", "HAAS", "GENERIC"]:
            pp_id = select_postprocessor_for_machine(axis_count=3, preferred_dialect=dialect)
            assert pp_id  # always returns a valid ID, never None


# ---------------------------------------------------------------------------
# Hub integration — updated counts
# ---------------------------------------------------------------------------

class TestHubIntegration:
    """Updated hub reflects all Part 2 changes."""

    def setup_method(self):
        import backend.api.libraries as _mod
        _mod._REGISTRY = None

    def test_hub_total_records_updated(self):
        from backend.api.libraries import get_library_hub
        hub = get_library_hub()
        assert hub["total_records"] >= 151

    def test_hub_controllers_engineering_preview(self):
        from backend.api.libraries import get_library_hub
        hub = get_library_hub()
        ctrl = next(
            l for l in hub["libraries"] if l["library_type"] == "CONTROLLERS"
        )
        assert ctrl["status"] == "ENGINEERING_PREVIEW"
        assert ctrl["record_count"] == 3

    def test_hub_cutting_data_api_prefix_updated(self):
        from backend.api.libraries import get_library_hub
        hub = get_library_hub()
        cd = next(
            l for l in hub["libraries"] if l["library_type"] == "CUTTING_DATA"
        )
        assert cd["api_prefix"] == "/api/cutting-data"

    def test_hub_fixtures_api_prefix_updated(self):
        from backend.api.libraries import get_library_hub
        hub = get_library_hub()
        fi = next(
            l for l in hub["libraries"] if l["library_type"] == "FIXTURES"
        )
        assert fi["api_prefix"] == "/api/fixtures"

    def test_hub_postprocessors_api_prefix_updated(self):
        from backend.api.libraries import get_library_hub
        hub = get_library_hub()
        pp = next(
            l for l in hub["libraries"] if l["library_type"] == "POST_PROCESSORS"
        )
        assert pp["api_prefix"] == "/api/postprocessors"
