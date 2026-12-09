"""Tests for BETA11 Part 2 — Phases Q through AF.

Covers:
  Phase Q  — Parasolid X_T / X_B capability classification
  Phase R  — ACIS SAT/SAB capability classification
  Phase S  — JT capability classification
  Phase T  — SolidWorks SLDPRT capability classification
  Phase U  — CATIA V4 .model capability classification
  Phase V  — SketchUp SKP capability classification
  Phase W  — PLY mesh adapter
  Phase X  — Format fidelity gate
  Phase Y  — Manufacturing analysis gate
  Phase Z  — Universal viewer routing
  Phase AA — Viewer core commands
  Phase AB — File support capability UI API
  Phase AC — File dialog extension sync
  Phase AD — Format error UX messages

Real sample files are tested against stubs/adapters using ingest_file().
"""
from __future__ import annotations

from pathlib import Path

import pytest

# ---------------------------------------------------------------------------
# Phase Q — Parasolid X_T / X_B
# ---------------------------------------------------------------------------

SAMPLE_X_T_DIR = Path(r"D:\makina_ogrenmesi\olcum_denemeleri")


class TestParasolidCapability:
    """PARASOLID_CAPABILITY_CLASSIFIED=YES"""

    def test_parasolid_descriptor_exists(self):
        from backend.interoperability.adapters.optional_cad import PARASOLID_DESCRIPTOR
        assert "PARASOLID-XT" in PARASOLID_DESCRIPTOR.format_id

    def test_parasolid_extensions(self):
        from backend.interoperability.adapters.optional_cad import ParasolidAdapterStub
        stub = ParasolidAdapterStub()
        assert "x_t" in stub._EXTENSIONS
        assert "x_b" in stub._EXTENSIONS

    def test_parse_x_t_header_valid(self, tmp_path):
        from backend.interoperability.adapters.optional_cad import parse_x_t_header
        content = (
            "**ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz\n"
            "**PARASOLID !\n"
            "**PART1;\n"
            "APPL=PRO/ENGINEER BY PTC, 2006010;\n"
            "FILE=coat-pin.x_t;\n"
            "DATE=08-19-2007;\n"
            "KEY=COAT-PIN;\n"
            "FORMAT=text;\n"
            "GUISE=transmit;\n"
            "**END_OF_HEADER\n"
        )
        result = parse_x_t_header(content.encode("ascii"))
        assert result["valid"] is True
        assert result["has_parasolid_marker"] is True
        assert "PRO/ENGINEER" in result["appl"]
        assert result["file"] == "coat-pin.x_t"
        assert result["date"] == "08-19-2007"

    def test_parse_x_t_header_invalid(self):
        from backend.interoperability.adapters.optional_cad import parse_x_t_header
        result = parse_x_t_header(b"not a parasolid file content")
        assert result["valid"] is False
        assert result["has_parasolid_marker"] is False

    def test_parasolid_import_mode_optional_dependency(self):
        from backend.interoperability.file_format_capability import (
            OPTIONAL_DEPENDENCY,
            get_format_by_id,
        )
        fc = get_format_by_id("PARASOLID-XT")
        assert fc is not None
        assert fc.import_mode == OPTIONAL_DEPENDENCY

    def test_parasolid_geometry_fidelity_not_verifiable(self):
        from backend.interoperability.file_format_capability import get_format_by_id
        fc = get_format_by_id("PARASOLID-XT")
        assert fc.geometry_fidelity == "NOT_VERIFIABLE"

    @pytest.mark.parametrize("fname", ["sample_x_t_1.x_t"])
    def test_real_x_t_file_header_parse(self, fname):
        from backend.interoperability.adapters.optional_cad import parse_x_t_header
        p = SAMPLE_X_T_DIR / fname
        if not p.exists():
            pytest.skip(f"Real sample not found: {p}")
        data = p.read_bytes()
        result = parse_x_t_header(data)
        assert result["valid"] is True, f"X_T header parse failed for {fname}"
        assert result["has_parasolid_marker"] is True

    @pytest.mark.parametrize("fname", ["sample_x_t_1.x_t"])
    def test_real_x_t_stub_ingest_file(self, fname):
        from backend.interoperability.adapters.optional_cad import (
            PARASOLID_DESCRIPTOR,
            ParasolidAdapterStub,
        )
        from backend.interoperability.models import EngineeringSource
        p = SAMPLE_X_T_DIR / fname
        if not p.exists():
            pytest.skip(f"Real sample not found: {p}")
        stub = ParasolidAdapterStub()
        source = EngineeringSource(
            source_id="test-xt",
            file_name=fname,
            source_format_id="PARASOLID-XT",
        )
        doc = stub.ingest_file(source, PARASOLID_DESCRIPTOR, p)
        assert doc is not None
        # Must have at least one entity ref (the stub placeholder)
        assert len(doc.entity_refs) >= 1
        ref_meta = doc.entity_refs[0].metadata
        # Header metadata should be present
        assert ref_meta.get("valid") is True
        assert ref_meta.get("has_parasolid_marker") is True


# ---------------------------------------------------------------------------
# Phase R — ACIS SAT
# ---------------------------------------------------------------------------

class TestAcisCapability:
    """ACIS_CAPABILITY_CLASSIFIED=YES"""

    def test_acis_descriptor_exists(self):
        from backend.interoperability.adapters.optional_cad import ACIS_DESCRIPTOR
        assert "ACIS-SAT" in ACIS_DESCRIPTOR.format_id

    def test_acis_extensions(self):
        from backend.interoperability.adapters.optional_cad import AcisAdapterStub
        stub = AcisAdapterStub()
        assert "sat" in stub._EXTENSIONS
        assert "sab" in stub._EXTENSIONS

    def test_parse_sat_header_valid(self, tmp_path):
        from backend.interoperability.adapters.optional_cad import parse_sat_header
        content = (
            "700 0 2 0           \n"
            "19 TransMagic R7 sp0.0 14 ACIS 16.0.7 NT 24 Tue Mar 20 12:06:10 2007 \n"
            "25.399999999999999 9.9999999999999995e-007 1e-010 \n"
            "body $2 -1 $-1 $3 $-1 $-1 #\n"
        )
        result = parse_sat_header(content.encode("ascii"))
        assert result["valid"] is True
        assert result["entity_count"] == 700
        assert "16.0.7" in result["acis_version"]

    def test_parse_sat_header_invalid(self):
        from backend.interoperability.adapters.optional_cad import parse_sat_header
        result = parse_sat_header(b"not an acis file\n")
        assert result["valid"] is False

    def test_acis_import_mode_optional_dependency(self):
        from backend.interoperability.file_format_capability import (
            OPTIONAL_DEPENDENCY,
            get_format_by_id,
        )
        fc = get_format_by_id("ACIS-SAT")
        assert fc is not None
        assert fc.import_mode == OPTIONAL_DEPENDENCY

    def test_acis_header_recognition_not_geometry_import(self):
        """Do not classify header recognition as geometry import."""
        from backend.interoperability.adapters.optional_cad import parse_sat_header
        content = (
            "5 0 1 0\n"
            "10 TestApp 7 ACIS 7.0 NT 24 Mon Jan 01 00:00:00 2020\n"
            "1.0 1e-6 1e-9\n"
            "body $-1 ...\n"
        )
        result = parse_sat_header(content.encode("ascii"))
        # Header parsed OK
        assert result["valid"] is True
        # But no claim that geometry was imported
        assert "geometry_fidelity" not in result or result.get("geometry_fidelity") is None

    @pytest.mark.parametrize("fname", ["sample_sat_1.sat", "sample_sat_2.sat"])
    def test_real_sat_file_header_parse(self, fname):
        from backend.interoperability.adapters.optional_cad import parse_sat_header
        p = SAMPLE_X_T_DIR / fname
        if not p.exists():
            pytest.skip(f"Real sample not found: {p}")
        data = p.read_bytes()
        result = parse_sat_header(data)
        assert result["valid"] is True, f"SAT header parse failed for {fname}"
        assert result["entity_count"] > 0

    @pytest.mark.parametrize("fname", ["sample_sat_1.sat"])
    def test_real_sat_stub_ingest_file(self, fname):
        from backend.interoperability.adapters.optional_cad import (
            ACIS_DESCRIPTOR,
            AcisAdapterStub,
        )
        from backend.interoperability.models import EngineeringSource
        p = SAMPLE_X_T_DIR / fname
        if not p.exists():
            pytest.skip(f"Real sample not found: {p}")
        stub = AcisAdapterStub()
        source = EngineeringSource(
            source_id="test-sat",
            file_name=fname,
            source_format_id="ACIS-SAT",
        )
        doc = stub.ingest_file(source, ACIS_DESCRIPTOR, p)
        assert doc is not None
        assert len(doc.entity_refs) >= 1
        ref_meta = doc.entity_refs[0].metadata
        # Header metadata must be present
        assert ref_meta.get("valid") is True


# ---------------------------------------------------------------------------
# Phase S — JT
# ---------------------------------------------------------------------------

class TestJtCapability:
    """JT_CAPABILITY_CLASSIFIED=YES"""

    def test_jt_descriptor_exists(self):
        from backend.interoperability.adapters.optional_cad import JT_DESCRIPTOR
        assert JT_DESCRIPTOR.format_id == "JT"

    def test_parse_jt_header_valid(self):
        from backend.interoperability.adapters.optional_cad import parse_jt_header
        # JT "Version 8.0" ASCII magic (padded to 80 bytes)
        header = b"Version 8.0  " + b" " * 67
        result = parse_jt_header(header)
        assert result["valid"] is True
        assert result["version"] == "8.0"
        assert result["version_major"] == 8
        assert result["version_minor"] == 0

    def test_parse_jt_header_v10(self):
        from backend.interoperability.adapters.optional_cad import parse_jt_header
        header = b"Version 10.0 " + b" " * 67
        result = parse_jt_header(header)
        assert result["valid"] is True
        assert result["version_major"] == 10

    def test_parse_jt_header_invalid(self):
        from backend.interoperability.adapters.optional_cad import parse_jt_header
        result = parse_jt_header(b"not a jt file content")
        assert result["valid"] is False

    def test_jt_import_mode_optional_dependency(self):
        from backend.interoperability.file_format_capability import (
            OPTIONAL_DEPENDENCY,
            get_format_by_id,
        )
        fc = get_format_by_id("JT")
        assert fc is not None
        assert fc.import_mode == OPTIONAL_DEPENDENCY

    def test_jt_brep_status_not_verifiable(self):
        from backend.interoperability.file_format_capability import NOT_VERIFIABLE, get_format_by_id
        fc = get_format_by_id("JT")
        assert fc.brep_status == NOT_VERIFIABLE

    def test_jt_tessellation_view_unsupported(self):
        """JT_VIEW_STATUS=UNSUPPORTED (no open-jt installed)."""
        from backend.interoperability.file_format_capability import (
            OPTIONAL_DEPENDENCY,
            get_format_by_id,
        )
        fc = get_format_by_id("JT")
        assert fc.view_status == OPTIONAL_DEPENDENCY  # requires toolkit

    def test_jt_brep_assembly_pmi_unsupported(self):
        """JT_BREP_STATUS, JT_ASSEMBLY_STATUS, JT_PMI_STATUS all require toolkit."""
        from backend.interoperability.file_format_capability import get_format_by_id
        fc = get_format_by_id("JT")
        # Must record limitations about these
        limitations_text = " ".join(fc.limitations)
        assert "JT_BREP_STATUS" in limitations_text
        assert "JT_ASSEMBLY_STATUS" in limitations_text
        assert "JT_PMI_STATUS" in limitations_text

    @pytest.mark.parametrize("fname", ["sample_jt_2.jt"])
    def test_real_jt_file_header_parse(self, fname):
        from backend.interoperability.adapters.optional_cad import parse_jt_header
        p = SAMPLE_X_T_DIR / fname
        if not p.exists():
            pytest.skip(f"Real sample not found: {p}")
        data = p.read_bytes()
        result = parse_jt_header(data)
        assert result["valid"] is True, f"JT header parse failed for {fname}"
        assert result["version_major"] > 0

    @pytest.mark.parametrize("fname", ["sample_jt_2.jt"])
    def test_real_jt_stub_ingest_file(self, fname):
        from backend.interoperability.adapters.optional_cad import JT_DESCRIPTOR, JtAdapterStub
        from backend.interoperability.models import EngineeringSource
        p = SAMPLE_X_T_DIR / fname
        if not p.exists():
            pytest.skip(f"Real sample not found: {p}")
        stub = JtAdapterStub()
        source = EngineeringSource(
            source_id="test-jt",
            file_name=fname,
            source_format_id="JT",
        )
        doc = stub.ingest_file(source, JT_DESCRIPTOR, p)
        assert doc is not None


# ---------------------------------------------------------------------------
# Phase T — SolidWorks SLDPRT
# ---------------------------------------------------------------------------

class TestSolidWorksCapability:
    """SLDPRT_CAPABILITY_CLASSIFIED=YES"""

    def test_sldprt_import_mode_unsupported(self):
        from backend.interoperability.file_format_capability import UNSUPPORTED, get_format_by_id
        fc = get_format_by_id("SOLIDWORKS")
        assert fc is not None
        assert fc.import_mode == UNSUPPORTED

    def test_sldprt_upgrade_path_contains_step(self):
        from backend.interoperability.file_format_capability import get_format_by_id
        fc = get_format_by_id("SOLIDWORKS")
        assert "STEP" in fc.upgrade_path.upper() or "step" in fc.upgrade_path.lower()

    def test_sldprt_no_native_support_claimed(self):
        from backend.interoperability.file_format_capability import UNSUPPORTED, get_format_by_id
        fc = get_format_by_id("SOLIDWORKS")
        assert fc.brep_status == UNSUPPORTED
        assert fc.feature_recognition == UNSUPPORTED

    @pytest.mark.parametrize("fname", ["Battery Bracket.sldprt"])
    def test_real_sldprt_stub_ingest_file(self, fname):
        from backend.interoperability.adapters.optional_cad import (
            SOLIDWORKS_DESCRIPTOR,
            SolidWorksAdapterStub,
        )
        from backend.interoperability.models import EngineeringSource
        p = SAMPLE_X_T_DIR / fname
        if not p.exists():
            pytest.skip(f"Real sample not found: {p}")
        stub = SolidWorksAdapterStub()
        source = EngineeringSource(
            source_id="test-sldprt",
            file_name=fname,
            source_format_id="SLDPRT",
        )
        doc = stub.ingest_file(source, SOLIDWORKS_DESCRIPTOR, p)
        assert doc is not None


# ---------------------------------------------------------------------------
# Phase U — CATIA V4 .model
# ---------------------------------------------------------------------------

CATIA_SAMPLE_DIR = SAMPLE_X_T_DIR / "örnek dosyalar"


class TestCatiaV4Capability:
    """CATIA_MODEL_CAPABILITY_CLASSIFIED=YES"""

    def test_catia_v4_descriptor_exists(self):
        from backend.interoperability.adapters.optional_cad import CATIA_V4_DESCRIPTOR
        assert CATIA_V4_DESCRIPTOR.format_id == "CATIA-V4"
        assert "model" in CATIA_V4_DESCRIPTOR.extensions

    def test_catia_v4_import_mode_unsupported(self):
        from backend.interoperability.file_format_capability import UNSUPPORTED, get_format_by_id
        fc = get_format_by_id("CATIA_V4")
        assert fc is not None
        assert fc.import_mode == UNSUPPORTED

    def test_catia_v4_file_identification_not_geometry_import(self):
        """Do not confuse file identification with geometry import."""
        from backend.interoperability.file_format_capability import get_format_by_id
        fc = get_format_by_id("CATIA_V4")
        limitations_text = " ".join(fc.limitations)
        assert "not geometry import" in limitations_text.lower() or \
               "CATIA_MODEL_IMPORT_MODE=UNSUPPORTED" in limitations_text

    def test_catia_v4_stub_can_handle_model_extension(self):
        from backend.interoperability.adapters.optional_cad import CatiaV4AdapterStub
        from backend.interoperability.models import EngineeringSource
        stub = CatiaV4AdapterStub()
        source = EngineeringSource(
            source_id="test-model",
            file_name="part.model",
            source_format_id="CATIA-V4",
        )
        assert stub.can_handle(source)

    @pytest.mark.parametrize("fname", [
        "46792434-CS-FIANCATA-D-.model",
        "46795219-RINFORZO-MONTA.model",
        "46795221-FONDELLO-SEDE-.model",
        "46795237-CANALINO-SUPER.model",
        "46795365-RINFORZO-DX-OS.model",
        "46795382-OSSATURA-FIANC.model",
    ])
    def test_real_catia_model_stub_ingest_file(self, fname):
        from backend.interoperability.adapters.optional_cad import (
            CATIA_V4_DESCRIPTOR,
            CatiaV4AdapterStub,
        )
        from backend.interoperability.models import EngineeringSource
        p = CATIA_SAMPLE_DIR / fname
        if not p.exists():
            pytest.skip(f"Real sample not found: {p}")
        stub = CatiaV4AdapterStub()
        source = EngineeringSource(
            source_id="test-catia-v4",
            file_name=fname,
            source_format_id="CATIA-V4",
        )
        doc = stub.ingest_file(source, CATIA_V4_DESCRIPTOR, p)
        assert doc is not None


# ---------------------------------------------------------------------------
# Phase V — SketchUp SKP
# ---------------------------------------------------------------------------

class TestSketchUpCapability:
    """SKP_CAPABILITY_CLASSIFIED=YES"""

    def test_sketchup_descriptor_exists(self):
        from backend.interoperability.adapters.optional_cad import SKETCHUP_DESCRIPTOR
        assert SKETCHUP_DESCRIPTOR.format_id == "SKETCHUP"
        assert "skp" in SKETCHUP_DESCRIPTOR.extensions

    def test_skp_import_mode_unsupported(self):
        from backend.interoperability.file_format_capability import UNSUPPORTED, get_format_by_id
        fc = get_format_by_id("SKETCHUP")
        assert fc is not None
        assert fc.import_mode == UNSUPPORTED

    def test_skp_brep_not_available(self):
        from backend.interoperability.file_format_capability import UNSUPPORTED, get_format_by_id
        fc = get_format_by_id("SKETCHUP")
        assert fc.brep_status == UNSUPPORTED

    def test_sketchup_stub_can_handle_skp(self):
        from backend.interoperability.adapters.optional_cad import SketchUpAdapterStub
        from backend.interoperability.models import EngineeringSource
        stub = SketchUpAdapterStub()
        source = EngineeringSource(
            source_id="test-skp",
            file_name="model.skp",
            source_format_id="SKETCHUP",
        )
        assert stub.can_handle(source)

    @pytest.mark.parametrize("fname", ["sample_skp_1.skp"])
    def test_real_skp_stub_ingest_file(self, fname):
        from backend.interoperability.adapters.optional_cad import (
            SKETCHUP_DESCRIPTOR,
            SketchUpAdapterStub,
        )
        from backend.interoperability.models import EngineeringSource
        p = SAMPLE_X_T_DIR / fname
        if not p.exists():
            pytest.skip(f"Real sample not found: {p}")
        stub = SketchUpAdapterStub()
        source = EngineeringSource(
            source_id="test-skp",
            file_name=fname,
            source_format_id="SKETCHUP",
        )
        doc = stub.ingest_file(source, SKETCHUP_DESCRIPTOR, p)
        assert doc is not None


# ---------------------------------------------------------------------------
# Phase W — PLY
# ---------------------------------------------------------------------------

_PLY_ASCII_HEADER = (
    "ply\n"
    "format ascii 1.0\n"
    "element vertex 4\n"
    "property float x\n"
    "property float y\n"
    "property float z\n"
    "element face 2\n"
    "property list uchar int vertex_indices\n"
    "end_header\n"
    "0 0 0\n1 0 0\n1 1 0\n0 1 0\n"
    "3 0 1 2\n3 0 2 3\n"
)

_PLY_BIN_HEADER = (
    "ply\n"
    "format binary_little_endian 1.0\n"
    "comment test mesh\n"
    "element vertex 75818\n"
    "property double x\n"
    "property double y\n"
    "property double z\n"
    "element face 151203\n"
    "property list uchar int vertex_indices\n"
    "end_header\n"
)


class TestPlyAdapter:
    """PLY_VIEW_READY=YES, PLY_BREP_READY=NO"""

    def test_ply_descriptor_exists(self):
        from backend.interoperability.adapters.ply import PLY_DESCRIPTOR
        assert PLY_DESCRIPTOR.format_id == "PLY"

    def test_ply_adapter_can_handle_ply_extension(self):
        from backend.interoperability.adapters.ply import PlyAdapter
        from backend.interoperability.models import EngineeringSource
        adapter = PlyAdapter()
        source = EngineeringSource(
            source_id="test-ply",
            file_name="mesh.ply",
            source_format_id="PLY",
        )
        assert adapter.can_handle(source)

    def test_ply_ascii_header_parse(self, tmp_path):
        from backend.interoperability.adapters.ply import _parse_ply_header
        result = _parse_ply_header(_PLY_ASCII_HEADER.encode("ascii"))
        assert result["valid"] is True
        assert result["ply_format"] == "ascii"
        assert result["vertex_count"] == 4
        assert result["face_count"] == 2

    def test_ply_binary_header_parse(self):
        from backend.interoperability.adapters.ply import _parse_ply_header
        result = _parse_ply_header(_PLY_BIN_HEADER.encode("ascii"))
        assert result["valid"] is True
        assert result["ply_format"] == "binary_little_endian"
        assert result["vertex_count"] == 75818
        assert result["face_count"] == 151203

    def test_ply_invalid_magic(self):
        from backend.interoperability.adapters.ply import _parse_ply_header
        result = _parse_ply_header(b"not a ply file at all")
        assert result["valid"] is False

    def test_ply_ingest_ascii(self, tmp_path):
        from backend.interoperability.adapters.ply import PLY_DESCRIPTOR, PlyAdapter
        from backend.interoperability.models import EngineeringSource
        p = tmp_path / "test.ply"
        p.write_bytes(_PLY_ASCII_HEADER.encode("ascii"))
        adapter = PlyAdapter()
        source = EngineeringSource(source_id="t", file_name="test.ply", source_format_id="PLY")
        doc = adapter.ingest_file(source, PLY_DESCRIPTOR, p)
        assert doc is not None
        assert len(doc.entity_refs) == 1
        meta = doc.entity_refs[0].metadata
        assert meta["geometry_fidelity"] == "TESSELLATED_MESH"
        assert meta["brep_ready"] is False
        assert meta["feature_recognition_status"] == "NOT_VERIFIABLE"
        assert meta["manufacturing_analysis_eligible"] is False

    def test_ply_view_ready_yes_brep_ready_no(self, tmp_path):
        """PLY_VIEW_READY=YES, PLY_BREP_READY=NO (HARD RULE)."""
        from backend.interoperability.adapters.ply import PLY_DESCRIPTOR, PlyAdapter
        from backend.interoperability.models import EngineeringSource
        p = tmp_path / "test.ply"
        p.write_bytes(_PLY_ASCII_HEADER.encode("ascii"))
        adapter = PlyAdapter()
        source = EngineeringSource(source_id="t", file_name="test.ply", source_format_id="PLY")
        doc = adapter.ingest_file(source, PLY_DESCRIPTOR, p)
        meta = doc.entity_refs[0].metadata
        assert meta["brep_ready"] is False  # PLY_BREP_READY=NO

    def test_ply_capability_registry_partial(self):
        from backend.interoperability.file_format_capability import PARTIAL, get_format_by_id
        fc = get_format_by_id("PLY")
        assert fc is not None
        assert fc.import_status == PARTIAL  # PLY now PARTIAL (was UNSUPPORTED)

    def test_ply_capability_tessellated_mesh(self):
        from backend.interoperability.file_format_capability import get_format_by_id
        fc = get_format_by_id("PLY")
        assert fc.geometry_fidelity == "TESSELLATED_MESH"

    def test_ply_in_eligible_extensions(self):
        from backend.interoperability.file_format_capability import PARTIAL, get_format_by_id
        fc = get_format_by_id("PLY")
        assert fc.import_status in (PARTIAL, "SUPPORTED")

    @pytest.mark.parametrize("fname", ["sample_ply_2.ply"])
    def test_real_ply_ingest_file(self, fname):
        from backend.interoperability.adapters.ply import PLY_DESCRIPTOR, PlyAdapter
        from backend.interoperability.models import EngineeringSource
        p = SAMPLE_X_T_DIR / fname
        if not p.exists():
            pytest.skip(f"Real sample not found: {p}")
        adapter = PlyAdapter()
        source = EngineeringSource(
            source_id="test-ply-real",
            file_name=fname,
            source_format_id="PLY",
        )
        doc = adapter.ingest_file(source, PLY_DESCRIPTOR, p)
        assert doc is not None
        assert len(doc.entity_refs) == 1
        meta = doc.entity_refs[0].metadata
        assert meta["geometry_fidelity"] == "TESSELLATED_MESH"
        assert meta["brep_ready"] is False
        assert meta["vertex_count"] > 0
        assert meta["face_count"] > 0


# ---------------------------------------------------------------------------
# Phase X — Format Fidelity Gate
# ---------------------------------------------------------------------------

class TestFidelityGate:
    """FEATURE_RECOGNITION_FIDELITY_GATE_READY=YES"""

    def test_gate_ready_flag(self):
        from backend.interoperability.fidelity_gate import FEATURE_RECOGNITION_FIDELITY_GATE_READY
        assert FEATURE_RECOGNITION_FIDELITY_GATE_READY is True

    def test_exact_brep_full_behavior(self):
        from backend.interoperability.fidelity_gate import ManufacturingBehavior, assess_fidelity
        from backend.interoperability.geometry_fidelity import GeometryFidelity
        result = assess_fidelity(GeometryFidelity.EXACT_BREP)
        assert result.behavior == ManufacturingBehavior.FULL
        assert result.feature_recognition_eligible is True
        assert result.manufacturing_analysis_eligible is True
        assert result.cam_eligible is True

    def test_converted_brep_full_with_warning(self):
        from backend.interoperability.fidelity_gate import ManufacturingBehavior, assess_fidelity
        from backend.interoperability.geometry_fidelity import GeometryFidelity
        result = assess_fidelity(GeometryFidelity.CONVERTED_BREP)
        assert result.behavior == ManufacturingBehavior.FULL_WITH_WARNING
        assert result.manufacturing_analysis_eligible is True
        assert result.provenance_warning != ""
        # CONVERTED_BREP != EXACT_BREP
        assert "NOT equivalent" in result.provenance_warning

    def test_surface_brep_partial(self):
        from backend.interoperability.fidelity_gate import ManufacturingBehavior, assess_fidelity
        from backend.interoperability.geometry_fidelity import GeometryFidelity
        result = assess_fidelity(GeometryFidelity.SURFACE_BREP)
        assert result.behavior == ManufacturingBehavior.PARTIAL
        assert result.manufacturing_analysis_eligible is False
        warn_lower = result.provenance_warning.lower()
        assert "partial" in warn_lower or "surface" in warn_lower

    def test_tessellated_mesh_blocked(self):
        from backend.interoperability.fidelity_gate import ManufacturingBehavior, assess_fidelity
        from backend.interoperability.geometry_fidelity import GeometryFidelity
        result = assess_fidelity(GeometryFidelity.TESSELLATED_MESH)
        assert result.behavior == ManufacturingBehavior.MESH_ONLY
        assert result.feature_recognition_eligible is False
        assert result.cam_eligible is False
        assert result.viewer_type_hint == "VIEWER_MESH"

    def test_two_d_vector_drawing_workflow(self):
        from backend.interoperability.fidelity_gate import ManufacturingBehavior, assess_fidelity
        from backend.interoperability.geometry_fidelity import GeometryFidelity
        result = assess_fidelity(GeometryFidelity.TWO_D_VECTOR)
        assert result.behavior == ManufacturingBehavior.DRAWING
        assert result.viewer_type_hint == "VIEWER_2D"

    def test_document_only_document_behavior(self):
        from backend.interoperability.fidelity_gate import ManufacturingBehavior, assess_fidelity
        from backend.interoperability.geometry_fidelity import GeometryFidelity
        result = assess_fidelity(GeometryFidelity.DOCUMENT_ONLY)
        assert result.behavior == ManufacturingBehavior.DOCUMENT

    def test_not_verifiable_blocked(self):
        from backend.interoperability.fidelity_gate import ManufacturingBehavior, assess_fidelity
        from backend.interoperability.geometry_fidelity import GeometryFidelity
        result = assess_fidelity(GeometryFidelity.NOT_VERIFIABLE)
        assert result.behavior == ManufacturingBehavior.BLOCKED
        assert result.is_blocked() is True

    def test_all_fidelities_have_policy(self):
        from backend.interoperability.fidelity_gate import assess_fidelity
        from backend.interoperability.geometry_fidelity import GeometryFidelity
        for fidelity in GeometryFidelity:
            result = assess_fidelity(fidelity)
            assert result is not None
            assert result.fidelity == fidelity

    def test_to_dict_complete(self):
        from backend.interoperability.fidelity_gate import assess_fidelity
        from backend.interoperability.geometry_fidelity import GeometryFidelity
        result = assess_fidelity(GeometryFidelity.EXACT_BREP)
        d = result.to_dict()
        assert "fidelity" in d
        assert "behavior" in d
        assert "feature_recognition_eligible" in d
        assert "manufacturing_analysis_eligible" in d
        assert "cam_eligible" in d
        assert "viewer_type_hint" in d


# ---------------------------------------------------------------------------
# Phase Y — Manufacturing Analysis Gate
# ---------------------------------------------------------------------------

class TestManufacturingAnalysisGate:
    """MANUFACTURING_ANALYSIS_FIDELITY_GATE_READY=YES"""

    def test_gate_ready_flag(self):
        from backend.interoperability.manufacturing_analysis_gate import (
            MANUFACTURING_ANALYSIS_FIDELITY_GATE_READY,
        )
        assert MANUFACTURING_ANALYSIS_FIDELITY_GATE_READY is True

    def test_exact_brep_full(self):
        from backend.interoperability.geometry_fidelity import GeometryFidelity
        from backend.interoperability.manufacturing_analysis_gate import (
            AnalysisGateInput,
            AnalysisReadiness,
            assess_manufacturing_readiness,
        )
        gate_input = AnalysisGateInput(
            geometry_fidelity=GeometryFidelity.EXACT_BREP,
            is_solid_topology=True,
            has_brep=True,
            material_known=True,
            machine_defined=True,
            tool_defined=True,
        )
        result = assess_manufacturing_readiness(gate_input)
        assert result.readiness == AnalysisReadiness.FULL
        assert result.is_full() is True
        assert len(result.blockers) == 0

    def test_surface_brep_partial(self):
        from backend.interoperability.geometry_fidelity import GeometryFidelity
        from backend.interoperability.manufacturing_analysis_gate import (
            AnalysisGateInput,
            AnalysisReadiness,
            assess_manufacturing_readiness,
        )
        gate_input = AnalysisGateInput.from_fidelity(GeometryFidelity.SURFACE_BREP)
        result = assess_manufacturing_readiness(gate_input)
        assert result.readiness == AnalysisReadiness.PARTIAL

    def test_tessellated_mesh_blocked(self):
        from backend.interoperability.geometry_fidelity import GeometryFidelity
        from backend.interoperability.manufacturing_analysis_gate import (
            AnalysisGateInput,
            AnalysisReadiness,
            assess_manufacturing_readiness,
        )
        gate_input = AnalysisGateInput.from_fidelity(GeometryFidelity.TESSELLATED_MESH)
        result = assess_manufacturing_readiness(gate_input)
        assert result.readiness == AnalysisReadiness.BLOCKED
        assert result.is_blocked() is True
        assert len(result.blockers) > 0

    def test_two_d_vector_not_applicable(self):
        from backend.interoperability.geometry_fidelity import GeometryFidelity
        from backend.interoperability.manufacturing_analysis_gate import (
            AnalysisGateInput,
            AnalysisReadiness,
            assess_manufacturing_readiness,
        )
        gate_input = AnalysisGateInput.from_fidelity(GeometryFidelity.TWO_D_VECTOR)
        result = assess_manufacturing_readiness(gate_input)
        assert result.readiness == AnalysisReadiness.NOT_APPLICABLE

    def test_not_verifiable_blocked(self):
        from backend.interoperability.geometry_fidelity import GeometryFidelity
        from backend.interoperability.manufacturing_analysis_gate import (
            AnalysisGateInput,
            AnalysisReadiness,
            assess_manufacturing_readiness,
        )
        gate_input = AnalysisGateInput.from_fidelity(GeometryFidelity.NOT_VERIFIABLE)
        result = assess_manufacturing_readiness(gate_input)
        assert result.readiness == AnalysisReadiness.BLOCKED

    def test_exact_brep_missing_material_gives_warning(self):
        from backend.interoperability.geometry_fidelity import GeometryFidelity
        from backend.interoperability.manufacturing_analysis_gate import (
            AnalysisGateInput,
            AnalysisReadiness,
            assess_manufacturing_readiness,
        )
        gate_input = AnalysisGateInput(
            geometry_fidelity=GeometryFidelity.EXACT_BREP,
            is_solid_topology=True,
            has_brep=True,
            material_known=False,
        )
        result = assess_manufacturing_readiness(gate_input)
        assert result.readiness == AnalysisReadiness.FULL  # still FULL
        assert any("material" in w.lower() for w in result.warnings)

    def test_to_dict_complete(self):
        from backend.interoperability.geometry_fidelity import GeometryFidelity
        from backend.interoperability.manufacturing_analysis_gate import (
            AnalysisGateInput,
            assess_manufacturing_readiness,
        )
        gate_input = AnalysisGateInput.from_fidelity(GeometryFidelity.EXACT_BREP)
        result = assess_manufacturing_readiness(gate_input)
        d = result.to_dict()
        assert "readiness" in d
        assert "geometry_fidelity" in d
        assert "blockers" in d
        assert "eligible_operations" in d


# ---------------------------------------------------------------------------
# Phase Z — Universal Viewer Routing
# ---------------------------------------------------------------------------

class TestViewerRouting:
    """UNIVERSAL_VIEWER_ROUTING_READY=YES"""

    def test_routing_ready_flag(self):
        from backend.interoperability.viewer_routing import UNIVERSAL_VIEWER_ROUTING_READY
        assert UNIVERSAL_VIEWER_ROUTING_READY is True

    def test_exact_brep_routes_to_3d_brep_viewer(self):
        from backend.interoperability.geometry_fidelity import GeometryFidelity
        from backend.interoperability.viewer_routing import ViewerType, route_viewer
        result = route_viewer(GeometryFidelity.EXACT_BREP)
        assert result.viewer_type == ViewerType.VIEWER_3D_BREP
        assert result.is_viewable is True

    def test_surface_brep_routes_to_3d_viewer(self):
        from backend.interoperability.geometry_fidelity import GeometryFidelity
        from backend.interoperability.viewer_routing import ViewerType, route_viewer
        result = route_viewer(GeometryFidelity.SURFACE_BREP)
        assert result.viewer_type == ViewerType.VIEWER_3D_BREP

    def test_tessellated_mesh_routes_to_mesh_viewer(self):
        from backend.interoperability.geometry_fidelity import GeometryFidelity
        from backend.interoperability.viewer_routing import ViewerType, route_viewer
        result = route_viewer(GeometryFidelity.TESSELLATED_MESH)
        assert result.viewer_type == ViewerType.VIEWER_MESH
        assert result.is_viewable is True

    def test_two_d_vector_routes_to_2d_viewer(self):
        from backend.interoperability.geometry_fidelity import GeometryFidelity
        from backend.interoperability.viewer_routing import ViewerType, route_viewer
        result = route_viewer(GeometryFidelity.TWO_D_VECTOR)
        assert result.viewer_type == ViewerType.VIEWER_2D
        assert result.is_viewable is True

    def test_document_routes_to_document_viewer(self):
        from backend.interoperability.geometry_fidelity import GeometryFidelity
        from backend.interoperability.viewer_routing import ViewerType, route_viewer
        result = route_viewer(GeometryFidelity.DOCUMENT_ONLY)
        assert result.viewer_type == ViewerType.VIEWER_DOCUMENT

    def test_not_verifiable_routes_to_unsupported(self):
        from backend.interoperability.geometry_fidelity import GeometryFidelity
        from backend.interoperability.viewer_routing import ViewerType, route_viewer
        result = route_viewer(GeometryFidelity.NOT_VERIFIABLE)
        assert result.viewer_type == ViewerType.VIEWER_UNSUPPORTED
        assert result.is_viewable is False

    def test_no_coming_soon_for_supported_viewers(self):
        """Do not show 'Coming Soon' when a canonical supported viewer already exists."""
        from backend.interoperability.geometry_fidelity import GeometryFidelity
        from backend.interoperability.viewer_routing import route_viewer
        for fidelity in [
            GeometryFidelity.EXACT_BREP,
            GeometryFidelity.SURFACE_BREP,
            GeometryFidelity.TESSELLATED_MESH,
            GeometryFidelity.TWO_D_VECTOR,
        ]:
            result = route_viewer(fidelity)
            assert result.is_viewable is True
            assert "coming soon" not in result.user_message.lower()

    def test_all_fidelities_have_route(self):
        from backend.interoperability.geometry_fidelity import GeometryFidelity
        from backend.interoperability.viewer_routing import route_viewer
        for fidelity in GeometryFidelity:
            result = route_viewer(fidelity)
            assert result is not None
            assert result.geometry_fidelity == fidelity

    def test_route_to_dict(self):
        from backend.interoperability.geometry_fidelity import GeometryFidelity
        from backend.interoperability.viewer_routing import route_viewer
        result = route_viewer(GeometryFidelity.EXACT_BREP)
        d = result.to_dict()
        assert "viewer_type" in d
        assert "command_set" in d
        assert "is_viewable" in d


# ---------------------------------------------------------------------------
# Phase AA — Viewer Core Commands
# ---------------------------------------------------------------------------

class TestViewerCoreCommands:
    """VIEWER_CORE_COMMANDS_READY=YES"""

    def test_commands_ready_flag(self):
        from backend.interoperability.viewer_routing import VIEWER_CORE_COMMANDS_READY
        assert VIEWER_CORE_COMMANDS_READY is True

    def test_3d_viewer_has_all_commands(self):
        from backend.interoperability.viewer_routing import ViewerType, get_viewer_commands
        cmds = get_viewer_commands(ViewerType.VIEWER_3D_BREP).available_commands()
        assert "FIT" in cmds
        assert "ZOOM" in cmds
        assert "PAN" in cmds
        assert "ROTATE" in cmds
        assert "RESET" in cmds

    def test_mesh_viewer_has_3d_commands(self):
        from backend.interoperability.viewer_routing import ViewerType, get_viewer_commands
        cmds = get_viewer_commands(ViewerType.VIEWER_MESH).available_commands()
        assert "FIT" in cmds
        assert "ZOOM" in cmds
        assert "PAN" in cmds
        assert "ROTATE" in cmds
        assert "RESET" in cmds

    def test_2d_viewer_no_rotate(self):
        """2D viewer: FIT, ZOOM, PAN, RESET — no ROTATE."""
        from backend.interoperability.viewer_routing import ViewerType, get_viewer_commands
        cmds = get_viewer_commands(ViewerType.VIEWER_2D).available_commands()
        assert "FIT" in cmds
        assert "ZOOM" in cmds
        assert "PAN" in cmds
        assert "RESET" in cmds
        assert "ROTATE" not in cmds

    def test_unsupported_viewer_no_commands(self):
        from backend.interoperability.viewer_routing import ViewerType, get_viewer_commands
        cmds = get_viewer_commands(ViewerType.VIEWER_UNSUPPORTED).available_commands()
        assert len(cmds) == 0


# ---------------------------------------------------------------------------
# Phase AB — File Support UI API
# ---------------------------------------------------------------------------

class TestFileSupportUI:
    """FILE_SUPPORT_UI_READY=YES"""

    def test_all_formats_endpoint_exists(self):
        from backend.api.file_support import router
        paths = [r.path for r in router.routes]
        assert "/api/file-support/all" in paths

    def test_all_formats_returns_all_registered(self):
        from backend.api.file_support import file_support_all_formats
        from backend.interoperability.file_format_capability import get_all_formats
        result = file_support_all_formats()
        assert result["FILE_SUPPORT_UI_READY"] is True
        assert len(result["formats"]) == len(get_all_formats())

    def test_all_formats_per_record_has_required_fields(self):
        from backend.api.file_support import file_support_all_formats
        result = file_support_all_formats()
        required_fields = [
            "format_id", "display_name", "extensions",
            "import_mode", "geometry_fidelity",
            "view", "feature_recognition", "cam_eligible",
            "dependency_status", "license_requirement",
            "limitations",
        ]
        for fmt in result["formats"]:
            for field in required_fields:
                assert field in fmt, f"Missing field '{field}' in format {fmt.get('format_id')}"

    def test_ply_in_all_formats(self):
        from backend.api.file_support import file_support_all_formats
        result = file_support_all_formats()
        ids = {f["format_id"] for f in result["formats"]}
        assert "PLY" in ids

    def test_parasolid_in_all_formats(self):
        from backend.api.file_support import file_support_all_formats
        result = file_support_all_formats()
        ids = {f["format_id"] for f in result["formats"]}
        assert "PARASOLID-XT" in ids

    def test_jt_in_all_formats(self):
        from backend.api.file_support import file_support_all_formats
        result = file_support_all_formats()
        ids = {f["format_id"] for f in result["formats"]}
        assert "JT" in ids

    def test_catia_v4_in_all_formats(self):
        from backend.api.file_support import file_support_all_formats
        result = file_support_all_formats()
        ids = {f["format_id"] for f in result["formats"]}
        assert "CATIA_V4" in ids


# ---------------------------------------------------------------------------
# Phase AC — File Dialog Extension Sync
# ---------------------------------------------------------------------------

class TestFileDialogSync:
    """FILE_DIALOG_CAPABILITY_SYNC_READY=YES"""

    def test_eligible_extensions_endpoint_exists(self):
        from backend.api.file_support import router
        paths = [r.path for r in router.routes]
        assert "/api/file-support/eligible-extensions" in paths

    def test_eligible_extensions_returns_supported_and_partial(self):
        from backend.api.file_support import file_support_eligible_extensions
        result = file_support_eligible_extensions()
        assert result["FILE_DIALOG_CAPABILITY_SYNC_READY"] is True
        exts = result["eligible_extensions"]
        # Must include standard SUPPORTED formats
        assert ".step" in exts
        assert ".iges" in exts
        assert ".dxf" in exts
        assert ".stl" in exts
        # PLY is now PARTIAL — must be included
        assert ".ply" in exts

    def test_unsupported_formats_excluded(self):
        from backend.api.file_support import file_support_eligible_extensions
        result = file_support_eligible_extensions()
        exts = result["eligible_extensions"]
        # Proprietary unsupported/optional-dependency formats must NOT appear
        assert ".x_t" not in exts
        assert ".x_b" not in exts
        assert ".sat" not in exts
        assert ".jt" not in exts
        assert ".sldprt" not in exts
        assert ".model" not in exts
        assert ".skp" not in exts

    def test_accept_string_non_empty(self):
        from backend.api.file_support import file_support_eligible_extensions
        result = file_support_eligible_extensions()
        assert len(result["accept_string"]) > 0

    def test_ply_in_native_accept(self):
        """PLY must be in NATIVE_ACCEPT (Phase AC sync)."""
        # This tests the frontend constant indirectly via the backend eligible list
        from backend.api.file_support import file_support_eligible_extensions
        result = file_support_eligible_extensions()
        assert ".ply" in result["eligible_extensions"]


# ---------------------------------------------------------------------------
# Phase AD — Format Error UX Messages
# ---------------------------------------------------------------------------

class TestFormatErrorUX:
    """FORMAT_ERROR_UX_READY=YES"""

    def test_ux_messages_for_all_new_formats(self):
        from backend.interoperability.file_format_capability import get_import_error_ux
        new_formats = [
            "PARASOLID-XT", "ACIS-SAT", "JT", "SOLIDWORKS", "CATIA_V4", "SKETCHUP", "PLY"
        ]
        for fmt_id in new_formats:
            msg = get_import_error_ux(fmt_id)
            assert msg["what_read"] != "", f"Missing what_read for {fmt_id}"
            assert msg["suggestion"] != "", f"Missing suggestion for {fmt_id}"
            # No raw exception as primary message
            assert "Exception" not in msg["suggestion"]
            assert "Traceback" not in msg["suggestion"]

    def test_ply_ux_message_mentions_tessellated_mesh(self):
        from backend.interoperability.file_format_capability import get_import_error_ux
        msg = get_import_error_ux("PLY")
        combined = " ".join(msg.values()).upper()
        assert "TESSELLATED" in combined or "MESH" in combined

    def test_jt_ux_message_mentions_brep_unavailable(self):
        from backend.interoperability.file_format_capability import get_import_error_ux
        msg = get_import_error_ux("JT")
        combined = " ".join(msg.values()).upper()
        assert "BREP" in combined or "B-REP" in combined

    def test_solidworks_ux_message_mentions_step_export(self):
        from backend.interoperability.file_format_capability import get_import_error_ux
        msg = get_import_error_ux("SOLIDWORKS")
        combined = " ".join(msg.values()).upper()
        assert "STEP" in combined

    def test_parasolid_ux_message_mentions_optional_dependency(self):
        from backend.interoperability.file_format_capability import get_import_error_ux
        msg = get_import_error_ux("PARASOLID-XT")
        combined = " ".join(msg.values())
        assert "OPTIONAL_DEPENDENCY" in combined or "optional" in combined.lower()

    def test_viewer_route_endpoint_exists(self):
        from backend.api.file_support import router
        paths = [r.path for r in router.routes]
        assert "/api/file-support/viewer-route/{extension}" in paths

    def test_fidelity_gate_policies_endpoint_exists(self):
        from backend.api.file_support import router
        paths = [r.path for r in router.routes]
        assert "/api/file-support/fidelity-gate-policies" in paths

    def test_viewer_routes_endpoint_exists(self):
        from backend.api.file_support import router
        paths = [r.path for r in router.routes]
        assert "/api/file-support/viewer-routes" in paths


# ---------------------------------------------------------------------------
# Phase AE — Real Format Acceptance (integration)
# ---------------------------------------------------------------------------

class TestRealFormatAcceptance:
    """Real file acceptance across all Phase Q-W formats."""

    @pytest.mark.parametrize("fname,expected_fidelity", [
        ("sample_x_t_1.x_t", "NOT_VERIFIABLE"),
    ])
    def test_parasolid_acceptance(self, fname, expected_fidelity):
        from backend.interoperability.adapters.optional_cad import (
            PARASOLID_DESCRIPTOR,
            ParasolidAdapterStub,
        )
        from backend.interoperability.models import EngineeringSource
        p = SAMPLE_X_T_DIR / fname
        if not p.exists():
            pytest.skip(f"Real sample not found: {p}")
        stub = ParasolidAdapterStub()
        source = EngineeringSource(
            source_id="ae-xt", file_name=fname, source_format_id="PARASOLID-XT"
        )
        doc = stub.ingest_file(source, PARASOLID_DESCRIPTOR, p)
        assert doc is not None
        assert len(doc.entity_refs) >= 1
        # Geometry import blocked (header parsed; geometry requires Parasolid SDK)
        meta = doc.entity_refs[0].metadata
        # The stub records OPTIONAL_DEPENDENCY geometry_import_mode, not full geometry_fidelity
        assert meta.get("geometry_import_mode") == "OPTIONAL_DEPENDENCY"
        # Header must have been parsed (valid X_T file has **PARASOLID marker)
        assert meta.get("valid") is True

    @pytest.mark.parametrize("fname,expected_valid", [
        ("sample_sat_1.sat", True),
        ("sample_sat_2.sat", True),
    ])
    def test_acis_acceptance(self, fname, expected_valid):
        from backend.interoperability.adapters.optional_cad import ACIS_DESCRIPTOR, AcisAdapterStub
        from backend.interoperability.models import EngineeringSource
        p = SAMPLE_X_T_DIR / fname
        if not p.exists():
            pytest.skip(f"Real sample not found: {p}")
        stub = AcisAdapterStub()
        source = EngineeringSource(source_id="ae-sat", file_name=fname, source_format_id="ACIS-SAT")
        doc = stub.ingest_file(source, ACIS_DESCRIPTOR, p)
        assert doc is not None

    @pytest.mark.parametrize("fname", ["sample_jt_2.jt"])
    def test_jt_acceptance(self, fname):
        from backend.interoperability.adapters.optional_cad import JT_DESCRIPTOR, JtAdapterStub
        from backend.interoperability.models import EngineeringSource
        p = SAMPLE_X_T_DIR / fname
        if not p.exists():
            pytest.skip(f"Real sample not found: {p}")
        stub = JtAdapterStub()
        source = EngineeringSource(source_id="ae-jt", file_name=fname, source_format_id="JT")
        doc = stub.ingest_file(source, JT_DESCRIPTOR, p)
        assert doc is not None

    @pytest.mark.parametrize("fname", ["Battery Bracket.sldprt"])
    def test_sldprt_acceptance(self, fname):
        from backend.interoperability.adapters.optional_cad import (
            SOLIDWORKS_DESCRIPTOR,
            SolidWorksAdapterStub,
        )
        from backend.interoperability.models import EngineeringSource
        p = SAMPLE_X_T_DIR / fname
        if not p.exists():
            pytest.skip(f"Real sample not found: {p}")
        stub = SolidWorksAdapterStub()
        source = EngineeringSource(
            source_id="ae-sldprt", file_name=fname, source_format_id="SLDPRT"
        )
        doc = stub.ingest_file(source, SOLIDWORKS_DESCRIPTOR, p)
        assert doc is not None

    @pytest.mark.parametrize("fname", [
        "46792434-CS-FIANCATA-D-.model",
        "46795219-RINFORZO-MONTA.model",
    ])
    def test_catia_model_acceptance(self, fname):
        from backend.interoperability.adapters.optional_cad import (
            CATIA_V4_DESCRIPTOR,
            CatiaV4AdapterStub,
        )
        from backend.interoperability.models import EngineeringSource
        p = CATIA_SAMPLE_DIR / fname
        if not p.exists():
            pytest.skip(f"Real sample not found: {p}")
        stub = CatiaV4AdapterStub()
        source = EngineeringSource(
            source_id="ae-model", file_name=fname, source_format_id="CATIA-V4"
        )
        doc = stub.ingest_file(source, CATIA_V4_DESCRIPTOR, p)
        assert doc is not None

    @pytest.mark.parametrize("fname", ["sample_skp_1.skp"])
    def test_skp_acceptance(self, fname):
        from backend.interoperability.adapters.optional_cad import (
            SKETCHUP_DESCRIPTOR,
            SketchUpAdapterStub,
        )
        from backend.interoperability.models import EngineeringSource
        p = SAMPLE_X_T_DIR / fname
        if not p.exists():
            pytest.skip(f"Real sample not found: {p}")
        stub = SketchUpAdapterStub()
        source = EngineeringSource(source_id="ae-skp", file_name=fname, source_format_id="SKETCHUP")
        doc = stub.ingest_file(source, SKETCHUP_DESCRIPTOR, p)
        assert doc is not None

    @pytest.mark.parametrize("fname", ["sample_ply_2.ply"])
    def test_ply_acceptance(self, fname):
        from backend.interoperability.adapters.ply import PLY_DESCRIPTOR, PlyAdapter
        from backend.interoperability.models import EngineeringSource
        p = SAMPLE_X_T_DIR / fname
        if not p.exists():
            pytest.skip(f"Real sample not found: {p}")
        adapter = PlyAdapter()
        source = EngineeringSource(source_id="ae-ply", file_name=fname, source_format_id="PLY")
        doc = adapter.ingest_file(source, PLY_DESCRIPTOR, p)
        assert doc is not None
        meta = doc.entity_refs[0].metadata
        assert meta["geometry_fidelity"] == "TESSELLATED_MESH"
        assert meta["brep_ready"] is False
        assert meta["vertex_count"] == 75818
        assert meta["face_count"] == 151203
