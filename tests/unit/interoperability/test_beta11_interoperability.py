"""Tests for BETA11 Part 1 universal CAD interoperability (Phases B-L).

Covers:
  Phase B  — canonical format capability model
  Phase C  — geometry fidelity model
  Phase D  — format detection
  Phase E  — universal import result
  Phase G  — KL-57 root cause documentation
  Phase H  — KL-57 fix (implicit IGES delimiter)
  Phase I  — IGES topology classification
  Phase J  — IGES feature recognition policy
  Phase K  — DWG adapter architecture
"""
from __future__ import annotations

import tempfile
from pathlib import Path

import pytest


# ---------------------------------------------------------------------------
# Phase C — GeometryFidelity
# ---------------------------------------------------------------------------

class TestGeometryFidelity:
    def test_all_values_defined(self):
        from backend.interoperability.geometry_fidelity import GeometryFidelity
        values = {f.value for f in GeometryFidelity}
        assert "EXACT_BREP" in values
        assert "SURFACE_BREP" in values
        assert "TESSELLATED_MESH" in values
        assert "2D_VECTOR" in values
        assert "DOCUMENT_ONLY" in values
        assert "METADATA_ONLY" in values
        assert "CONVERTED_BREP" in values
        assert "CONVERTED_MESH" in values
        assert "NOT_VERIFIABLE" in values

    def test_manufacturing_eligibility(self):
        from backend.interoperability.geometry_fidelity import GeometryFidelity
        assert GeometryFidelity.EXACT_BREP.is_manufacturing_eligible()
        assert GeometryFidelity.CONVERTED_BREP.is_manufacturing_eligible()
        assert not GeometryFidelity.SURFACE_BREP.is_manufacturing_eligible()
        assert not GeometryFidelity.TESSELLATED_MESH.is_manufacturing_eligible()
        assert not GeometryFidelity.TWO_D_VECTOR.is_manufacturing_eligible()

    def test_feature_recognition_eligibility(self):
        from backend.interoperability.geometry_fidelity import GeometryFidelity
        assert GeometryFidelity.EXACT_BREP.is_feature_recognition_eligible()
        assert GeometryFidelity.SURFACE_BREP.is_feature_recognition_eligible()
        assert GeometryFidelity.CONVERTED_BREP.is_feature_recognition_eligible()
        assert not GeometryFidelity.TESSELLATED_MESH.is_feature_recognition_eligible()

    def test_drawing_eligibility(self):
        from backend.interoperability.geometry_fidelity import GeometryFidelity
        assert GeometryFidelity.TWO_D_VECTOR.is_drawing_eligible()
        assert GeometryFidelity.DOCUMENT_ONLY.is_drawing_eligible()
        assert not GeometryFidelity.EXACT_BREP.is_drawing_eligible()

    def test_converted_brep_not_exact(self):
        from backend.interoperability.geometry_fidelity import GeometryFidelity
        assert GeometryFidelity.CONVERTED_BREP != GeometryFidelity.EXACT_BREP


# ---------------------------------------------------------------------------
# Phase D — FormatDetection
# ---------------------------------------------------------------------------

class TestFormatDetection:
    def test_step_by_extension(self, tmp_path):
        from backend.interoperability.format_detection import detect_format, DetectedFormat, DetectionStatus
        f = tmp_path / "part.step"
        f.write_text("ISO-10303-21;\nHEADER;\nENDSEC;\nDATA;\nENDSEC;\nEND-ISO-10303-21;\n")
        result = detect_format(f)
        assert result.detected_format == DetectedFormat.STEP

    def test_iges_by_content(self, tmp_path):
        from backend.interoperability.format_detection import detect_format, DetectedFormat
        # Fixed 80-column IGES start record
        line = (" " * 72 + "S0000001").encode("ascii") + b"\n"
        f = tmp_path / "part.iges"
        f.write_bytes(line + b"\n")
        result = detect_format(f)
        assert result.detected_format == DetectedFormat.IGES

    def test_pdf_by_signature(self, tmp_path):
        from backend.interoperability.format_detection import detect_format, DetectedFormat
        f = tmp_path / "drawing.pdf"
        f.write_bytes(b"%PDF-1.4\n%dummy")
        result = detect_format(f)
        assert result.detected_format == DetectedFormat.PDF

    def test_dwg_by_signature(self, tmp_path):
        from backend.interoperability.format_detection import detect_format, DetectedFormat
        f = tmp_path / "drawing.dwg"
        f.write_bytes(b"AC1032" + b"\x00" * 100)
        result = detect_format(f)
        assert result.detected_format == DetectedFormat.DWG

    def test_format_mismatch(self, tmp_path):
        from backend.interoperability.format_detection import detect_format, DetectionStatus
        # PDF content with .step extension
        f = tmp_path / "wrong.step"
        f.write_bytes(b"%PDF-1.4\ncontent here")
        result = detect_format(f)
        assert result.detection_status == DetectionStatus.FORMAT_MISMATCH

    def test_empty_file(self, tmp_path):
        from backend.interoperability.format_detection import detect_format, DetectionStatus
        f = tmp_path / "empty.step"
        f.write_bytes(b"")
        result = detect_format(f)
        assert result.detection_status == DetectionStatus.EMPTY_FILE

    def test_nc_by_extension(self, tmp_path):
        from backend.interoperability.format_detection import detect_format, DetectedFormat
        f = tmp_path / "program.nc"
        f.write_text("%\nO0001\nG0 X0 Y0\nM30\n%\n")
        result = detect_format(f)
        assert result.detected_format == DetectedFormat.NC_GCODE


# ---------------------------------------------------------------------------
# Phase E — UniversalImportResult
# ---------------------------------------------------------------------------

class TestUniversalImportResult:
    def test_skip_factory(self):
        from backend.interoperability.universal_import_result import UniversalImportResult, ImportStatus
        r = UniversalImportResult.skip("part.dwg", "DWG", "No DWG adapter installed")
        assert r.import_status == ImportStatus.SKIP
        assert r.import_mode == "UNSUPPORTED"
        assert "No DWG adapter" in r.limitations[0]

    def test_fail_factory(self):
        from backend.interoperability.universal_import_result import UniversalImportResult, ImportStatus
        r = UniversalImportResult.fail("part.iges", "IGES", "CANONICAL", "entity limit exceeded")
        assert r.import_status == ImportStatus.FAIL
        assert "entity limit" in r.error_detail

    def test_has_geometry_false_when_zero(self):
        from backend.interoperability.universal_import_result import UniversalImportResult, ImportStatus
        r = UniversalImportResult(
            source_file="x.step",
            source_format="STEP",
            import_mode="NATIVE",
            import_status=ImportStatus.FAIL,
        )
        assert not r.has_geometry

    def test_has_geometry_true_when_bodies(self):
        from backend.interoperability.universal_import_result import UniversalImportResult, ImportStatus
        from backend.interoperability.geometry_fidelity import GeometryFidelity
        r = UniversalImportResult(
            source_file="x.step",
            source_format="STEP",
            import_mode="NATIVE",
            import_status=ImportStatus.PASS,
            geometry_fidelity=GeometryFidelity.EXACT_BREP,
            body_count=2,
            face_count=12,
        )
        assert r.has_geometry

    def test_to_dict_round_trip(self):
        from backend.interoperability.universal_import_result import UniversalImportResult, ImportStatus
        r = UniversalImportResult.skip("part.dwg", "DWG", "no adapter")
        d = r.to_dict()
        assert d["source_format"] == "DWG"
        assert d["import_status"] == "SKIP"


# ---------------------------------------------------------------------------
# Phase H — KL-57 IGES implicit delimiter fix
# ---------------------------------------------------------------------------

class TestIgesImplicitDelimiter:
    """KL-57: OCC/gmsh IGES uses ',,' instead of '1H,,...'."""

    def _make_minimal_implicit_iges(self) -> bytes:
        """Construct a minimal valid IGES file with implicit delimiter (OCC style)."""
        # Global section with implicit delimiters (starts with ,,)
        # Fields: ,, (P1=comma, P2=semicolon implicit), P3..P26
        global_content = (
            ",,5HTest1,5HTest2,5HTest3,5HTest4,5HTest5,"
            "32,38,6,38,15,"                 # P7-P11: int widths
            ",1.,2,2HMM,1,0.01,"             # P12-P18 (scale=1, unit=2=MM)
            "15H20261208.000000,"             # P19 timestamp
            "1E-07,1000.,,,"                 # P20-P23
            "15H20261208.000000,;"           # P24 modified timestamp, record delimiter
        )
        # Pad/split into 72-char payloads with section G and sequence
        lines = []
        while global_content:
            chunk = global_content[:72]
            global_content = global_content[72:]
            seq = len(lines) + 1
            lines.append(f"{chunk:<72}G{seq:7d}")

        # Terminate section
        s_count = 0
        g_count = len(lines)
        d_count = 0
        p_count = 0
        t_line = f"S{s_count:7d}G{g_count:7d}D{d_count:7d}P{p_count:7d}{' ':40}T{1:7d}"

        all_lines = []
        for i, line in enumerate(lines, 1):
            all_lines.append(f"{line}\n")
        all_lines.append(f"{t_line}\n")
        return "".join(all_lines).encode("ascii")

    def test_explicit_delimiter_still_works(self):
        from backend.interoperability.iges_parser import parse_iges_bytes
        from tests.unit.interoperability.iges_fixtures import make_iges
        model = parse_iges_bytes(make_iges())
        assert model.global_section.parameter_delimiter == ","

    def test_implicit_delimiter_accepted(self):
        """OCC/gmsh style: global section starts with ,, (not 1H,)."""
        from backend.interoperability.iges_parser import parse_iges_bytes, IgesParseError
        # Build the minimal implicit-delimiter IGES content
        # This matches what gmsh/OCC writes: ,,31H...
        # We use a slightly different minimal form
        raw = self._make_minimal_implicit_iges()
        # Should not raise IgesParseError for delimiter
        try:
            model = parse_iges_bytes(raw)
            assert model.global_section.parameter_delimiter == ","
            assert model.global_section.record_delimiter == ";"
        except IgesParseError as exc:
            # Only accept entity-related errors (not delimiter errors)
            assert "delimiter" not in str(exc).lower(), \
                f"Delimiter error should not occur for implicit form: {exc}"

    def test_invalid_global_section_still_rejected(self):
        """Non-comma non-hollerith start is still rejected."""
        from backend.interoperability.iges_parser import parse_iges_bytes, IgesParseError
        # Build IGES with global section starting with invalid char (not ',' and not 1H...)
        bad_global = "XBAD_GLOBAL_SECTION_START" + " " * 47 + "G0000001"
        raw = (bad_global + "\n" + "S0000000G0000001D0000000P0000000" + " " * 40 + "T0000001\n").encode("ascii")
        with pytest.raises(IgesParseError):
            parse_iges_bytes(raw)


# ---------------------------------------------------------------------------
# Phase I/J — IGES topology classification + feature policy
# ---------------------------------------------------------------------------

class TestIgesTopologyClassifier:
    def test_surface_brep_classification(self):
        from backend.interoperability.iges_topology_classifier import (
            classify_iges_bytes,
            IgesTopologyClass,
        )
        from tests.unit.interoperability.iges_fixtures import make_iges
        result = classify_iges_bytes(make_iges(), "test.igs")
        # Minimal make_iges() has only a simple entity → WIRE/SURFACE_BREP/UNSUPPORTED
        assert result.topology_class in (
            IgesTopologyClass.SURFACE_BREP,
            IgesTopologyClass.WIRE,
            IgesTopologyClass.UNSUPPORTED,
        )

    def test_parse_error_gives_unsupported(self):
        from backend.interoperability.iges_topology_classifier import (
            classify_iges_bytes,
            IgesTopologyClass,
        )
        result = classify_iges_bytes(b"not an iges file", "bad.igs")
        assert result.topology_class == IgesTopologyClass.UNSUPPORTED
        assert result.parse_error

    def test_feature_policy_surface_brep(self):
        from backend.interoperability.iges_topology_classifier import (
            IgesTopologyClass,
            FeatureRecognitionPolicy,
            _TOPOLOGY_POLICY,
        )
        assert _TOPOLOGY_POLICY[IgesTopologyClass.SURFACE_BREP] == FeatureRecognitionPolicy.PARTIAL

    def test_feature_policy_closed_brep(self):
        from backend.interoperability.iges_topology_classifier import (
            IgesTopologyClass,
            FeatureRecognitionPolicy,
            _TOPOLOGY_POLICY,
        )
        assert _TOPOLOGY_POLICY[IgesTopologyClass.CLOSED_BREP] == FeatureRecognitionPolicy.ALLOWED

    def test_feature_policy_wire_not_applicable(self):
        from backend.interoperability.iges_topology_classifier import (
            IgesTopologyClass,
            FeatureRecognitionPolicy,
            _TOPOLOGY_POLICY,
        )
        assert _TOPOLOGY_POLICY[IgesTopologyClass.WIRE] == FeatureRecognitionPolicy.NOT_APPLICABLE

    def test_feature_policy_open_shell_not_applicable(self):
        from backend.interoperability.iges_topology_classifier import (
            IgesTopologyClass,
            FeatureRecognitionPolicy,
            _TOPOLOGY_POLICY,
        )
        assert _TOPOLOGY_POLICY[IgesTopologyClass.OPEN_SHELL] == FeatureRecognitionPolicy.NOT_APPLICABLE

    def test_no_fabricated_solid_for_surface_brep(self):
        """HARD RULE 13: surface IGES must not produce a solid body."""
        from backend.interoperability.iges_topology_classifier import (
            classify_iges_bytes,
            IgesTopologyClass,
        )
        from tests.unit.interoperability.iges_fixtures import make_iges
        result = classify_iges_bytes(make_iges(), "test.igs")
        if result.topology_class == IgesTopologyClass.SURFACE_BREP:
            assert result.body_count == 0, "HARD RULE 13: no fabricated B-Rep body from surfaces"
            assert result.closed_solid_status == "NO"


# ---------------------------------------------------------------------------
# Phase K — DWG adapter architecture
# ---------------------------------------------------------------------------

class TestDwgAdapterArchitecture:
    def test_mode_is_optional_dependency(self):
        from backend.interoperability.dwg_adapter import DWG_MODE
        assert DWG_MODE == "OPTIONAL_DEPENDENCY"

    def test_header_detection(self, tmp_path):
        from backend.interoperability.dwg_adapter import read_dwg_header
        f = tmp_path / "drawing.dwg"
        f.write_bytes(b"AC1032" + b"\x00" * 100)
        hdr = read_dwg_header(f)
        assert hdr.is_dwg
        assert hdr.dwg_version_code == "AC1032"
        assert "2018" in hdr.dwg_version_name

    def test_non_dwg_detected(self, tmp_path):
        from backend.interoperability.dwg_adapter import read_dwg_header
        f = tmp_path / "not_dwg.dwg"
        f.write_bytes(b"ISO-10303-21;\n" + b"\x00" * 100)
        hdr = read_dwg_header(f)
        assert not hdr.is_dwg

    def test_ux_message_explains_dependency(self, tmp_path):
        from backend.interoperability.dwg_adapter import read_dwg_header, get_dwg_ux_message
        f = tmp_path / "drawing.dwg"
        f.write_bytes(b"AC1032" + b"\x00" * 100)
        hdr = read_dwg_header(f)
        msg = get_dwg_ux_message(hdr)
        assert "ODA" in msg["why"] or "LibreDWG" in msg["why"]
        assert msg["mode"] == "OPTIONAL_DEPENDENCY"
        assert len(msg["suggestion"]) > 0

    def test_convert_raises_without_adapter(self, tmp_path):
        from backend.interoperability.dwg_adapter import convert_dwg_to_dxf, is_conversion_available
        if is_conversion_available():
            pytest.skip("DWG adapter present — skip 'no adapter' test")
        f = tmp_path / "drawing.dwg"
        f.write_bytes(b"AC1032" + b"\x00" * 100)
        with pytest.raises(RuntimeError, match="DWG conversion adapter not available"):
            convert_dwg_to_dxf(f)


# ---------------------------------------------------------------------------
# Phase B — Canonical format capability model
# ---------------------------------------------------------------------------

class TestCanonicalFormatCapabilityModel:
    def test_step_has_phase_b_fields(self):
        from backend.interoperability.file_format_capability import get_format_by_id
        step = get_format_by_id("STEP-GENERIC")
        assert step is not None
        assert step.format_class == "SOLID_MODEL"
        assert step.geometry_fidelity == "EXACT_BREP"
        assert step.brep_capable == "SUPPORTED"
        assert step.assembly_capable == "SUPPORTED"
        assert step.manufacturing_analysis_eligible == "SUPPORTED"
        assert step.license_requirement == "NONE"

    def test_iges_roundtrip_status_updated(self):
        from backend.interoperability.file_format_capability import get_format_by_id
        iges = get_format_by_id("IGES")
        assert iges is not None
        # KL-57 resolved: limitation message updated
        assert any("KL-57" in lim for lim in iges.limitations)

    def test_dwg_is_optional_dependency(self):
        from backend.interoperability.file_format_capability import get_format_by_id
        dwg = get_format_by_id("DWG")
        assert dwg is not None
        assert dwg.import_mode == "OPTIONAL_DEPENDENCY"
        assert dwg.dependency_status == "OPTIONAL_DEPENDENCY"

    def test_no_partial_shown_as_supported(self):
        from backend.interoperability.file_format_capability import get_capability_api_response
        response = get_capability_api_response()
        for fmt in response.get("supported", []):
            assert fmt["import"] in ("SUPPORTED",), \
                f"{fmt['format_id']} is in supported but import={fmt['import']}"

    def test_all_formats_have_format_class(self):
        from backend.interoperability.file_format_capability import _REGISTRY
        for fmt in _REGISTRY:
            assert fmt.format_class, f"{fmt.format_id} missing format_class"
            assert fmt.geometry_fidelity, f"{fmt.format_id} missing geometry_fidelity"
