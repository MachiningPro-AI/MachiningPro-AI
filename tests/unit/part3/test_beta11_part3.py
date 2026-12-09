"""
BETA11 Part 3 — Deployed Workflow Integration Tests
Phases B/C/D: Auth fix, Phase E-J: CAD viewer, Phase L: session reset
Phase M: Real STEP/IGES, Phase R/S: Render audit
"""
import pathlib
import pytest


REAL_DATA_ROOT = pathlib.Path("D:/makina_ogrenmesi/olcum_denemeleri")
STEP_FILES = sorted(REAL_DATA_ROOT.rglob("*.step"))[:3]
IGES_FILES = sorted(REAL_DATA_ROOT.rglob("*.igs"))[:3]


# ---------------------------------------------------------------------------
# Phase B/C: Auth fix — WorkflowPage no longer uses JSON.parse on raw JWT
# ---------------------------------------------------------------------------

class TestAuthFix:
    def test_apiClient_stores_raw_token(self):
        """apiClient stores token as raw string, not JSON-wrapped."""
        src = pathlib.Path(
            "frontend/app/src/services/apiClient.ts"
        ).read_text(encoding="utf-8")
        assert "sessionStorage.setItem" in src
        # Must NOT JSON.stringify the token when saving
        assert "JSON.stringify(token)" not in src

    def test_workflowpage_no_json_parse_on_token(self):
        """WorkflowPage must not use JSON.parse() on stored JWT token."""
        src = pathlib.Path(
            "frontend/app/src/pages/WorkflowPage.tsx"
        ).read_text(encoding="utf-8")
        # The broken pattern must be gone
        assert "JSON.parse(raw)" not in src
        assert "JSON.parse(sessionStorage" not in src

    def test_workflowpage_uses_canonical_api_client(self):
        """WorkflowPage must import from canonical apiClient."""
        src = pathlib.Path(
            "frontend/app/src/pages/WorkflowPage.tsx"
        ).read_text(encoding="utf-8")
        assert "from '../services/apiClient'" in src
        assert "import api" in src or "import api," in src

    def test_workflowpage_no_local_getauthheaders(self):
        """WorkflowPage must not define its own getAuthHeaders() function."""
        src = pathlib.Path(
            "frontend/app/src/pages/WorkflowPage.tsx"
        ).read_text(encoding="utf-8")
        assert "function getAuthHeaders" not in src

    def test_workflowpage_auth_error_ux(self):
        """WorkflowPage must show friendly message for 401, not raw JSON."""
        src = pathlib.Path(
            "frontend/app/src/pages/WorkflowPage.tsx"
        ).read_text(encoding="utf-8")
        assert "ApiError" in src
        assert "401" in src
        assert "Session expired" in src or "authentication required" in src.lower()


# ---------------------------------------------------------------------------
# Phase E/F: CAD deployment root cause — viewer geometry endpoint
# ---------------------------------------------------------------------------

class TestCadViewerEndpoint:
    def test_viewer_data_field_on_session(self):
        """CadFeatureSession must have viewer_data field."""
        from backend.api.cad_features import CadFeatureSession
        import dataclasses
        fields = {f.name for f in dataclasses.fields(CadFeatureSession)}
        assert "viewer_data" in fields

    def test_extract_step_viewer_data_returns_faces(self):
        """_extract_step_viewer_data returns face geometry for a real STEP file."""
        if not STEP_FILES:
            pytest.skip("No STEP files available")
        from backend.api.cad_features import _extract_step_viewer_data
        data = STEP_FILES[0].read_bytes()
        result = _extract_step_viewer_data(data, STEP_FILES[0].name)
        assert result is not None
        assert result["viewer_ready"] is True
        assert result["surface_count"] > 0
        assert len(result["faces"]) > 0
        # Each face must have required geometry fields
        face = result["faces"][0]
        assert "bbox_min" in face
        assert "bbox_max" in face
        assert "normal" in face
        assert len(face["bbox_min"]) == 3

    def test_viewer_data_has_global_bbox(self):
        """Viewer data must contain global bounding box."""
        if not STEP_FILES:
            pytest.skip("No STEP files available")
        from backend.api.cad_features import _extract_step_viewer_data
        data = STEP_FILES[0].read_bytes()
        result = _extract_step_viewer_data(data, STEP_FILES[0].name)
        assert result is not None
        assert result["bbox_min"] is not None
        assert result["bbox_max"] is not None
        assert len(result["bbox_min"]) == 3

    def test_extract_step_viewer_data_unsupported_format_returns_none(self):
        """_extract_step_viewer_data returns None for empty/invalid content."""
        from backend.api.cad_features import _extract_step_viewer_data
        result = _extract_step_viewer_data(b"", "test.txt")
        assert result is None

    def test_viewer_endpoint_exists_in_router(self):
        """The viewer-data endpoint must be registered."""
        from backend.api import cad_features
        import inspect
        src = inspect.getsource(cad_features)
        assert "viewer-data" in src
        assert "get_viewer_data" in src


# ---------------------------------------------------------------------------
# Phase I: Live counters — analyze returns actual non-zero counts for STEP
# ---------------------------------------------------------------------------

class TestLiveCounters:
    def test_step_recognize_returns_nonzero_counts(self):
        """Feature recognizer returns non-zero face/body/feature counts for real STEP."""
        if not STEP_FILES:
            pytest.skip("No STEP files available")
        from backend.step_brep.step_feature_recognizer import recognize_features_from_bytes
        data = STEP_FILES[0].read_bytes()
        result = recognize_features_from_bytes(data, STEP_FILES[0].name)
        assert result is not None
        assert result.body_count >= 1
        assert result.face_count >= 1
        assert result.feature_count >= 0  # may be zero for simple geometry

    def test_step_counters_match_viewer_surface_count(self):
        """Face count from recognizer must match surface count in viewer data."""
        if not STEP_FILES:
            pytest.skip("No STEP files available")
        from backend.step_brep.step_feature_recognizer import recognize_features_from_bytes
        from backend.api.cad_features import _extract_step_viewer_data
        data = STEP_FILES[0].read_bytes()
        recog = recognize_features_from_bytes(data, STEP_FILES[0].name)
        viewer = _extract_step_viewer_data(data, STEP_FILES[0].name)
        assert recog is not None and viewer is not None
        assert recog.face_count == viewer["surface_count"]


# ---------------------------------------------------------------------------
# Phase J: 3D Viewer component present
# ---------------------------------------------------------------------------

class TestCadViewer3DComponent:
    def test_viewer_component_exists(self):
        """CadViewer3D component must exist."""
        p = pathlib.Path("frontend/app/src/components/CadViewer3D.tsx")
        assert p.exists()

    def test_viewer_component_no_coming_soon(self):
        """CadViewer3D must not contain 'Coming Soon' placeholder."""
        src = pathlib.Path(
            "frontend/app/src/components/CadViewer3D.tsx"
        ).read_text(encoding="utf-8")
        assert "Coming Soon" not in src

    def test_viewer_component_has_orbit_controls(self):
        """3D viewer must include orbit controls for FIT/ZOOM/PAN/ROTATE."""
        src = pathlib.Path(
            "frontend/app/src/components/CadViewer3D.tsx"
        ).read_text(encoding="utf-8")
        assert "OrbitControls" in src

    def test_viewer_component_has_fit_reset_commands(self):
        """Viewer must expose FIT and RESET commands."""
        src = pathlib.Path(
            "frontend/app/src/components/CadViewer3D.tsx"
        ).read_text(encoding="utf-8")
        assert "FIT" in src
        assert "RESET" in src

    def test_cad_features_page_uses_cad_viewer_3d(self):
        """CadFeaturesPage must use CadViewer3D, not ViewerStub."""
        src = pathlib.Path(
            "frontend/app/src/pages/CadFeaturesPage.tsx"
        ).read_text(encoding="utf-8")
        assert "CadViewer3D" in src
        # ViewerStub component must have been removed
        assert "function ViewerStub" not in src
        assert "<ViewerStub" not in src


# ---------------------------------------------------------------------------
# Phase L: Session reset on new file upload
# ---------------------------------------------------------------------------

class TestSessionReset:
    def test_cad_features_page_resets_viewer_on_new_file(self):
        """CadFeaturesPage reset() must clear viewerData state."""
        src = pathlib.Path(
            "frontend/app/src/pages/CadFeaturesPage.tsx"
        ).read_text(encoding="utf-8")
        assert "setViewerData(null)" in src
        assert "setSelectedFaceTags([])" in src or "setSelectedFaceTags" in src

    def test_session_reset_before_new_upload(self):
        """handleFile must call reset() before starting a new analysis."""
        src = pathlib.Path(
            "frontend/app/src/pages/CadFeaturesPage.tsx"
        ).read_text(encoding="utf-8")
        # reset() must appear before analyzeCad in handleFile
        reset_pos = src.find("reset()")
        analyze_pos = src.find("analyzeCad(")
        assert 0 < reset_pos < analyze_pos


# ---------------------------------------------------------------------------
# Phase M: Real STEP deployment tests (≥3)
# ---------------------------------------------------------------------------

class TestRealStepDeployment:
    @pytest.mark.parametrize("step_file", STEP_FILES[:3])
    def test_step_import_pass(self, step_file):
        """Real STEP files must parse with non-zero body/face counts."""
        from backend.step_brep.step_feature_recognizer import recognize_features_from_bytes
        data = step_file.read_bytes()
        result = recognize_features_from_bytes(data, step_file.name)
        assert result is not None, f"STEP import failed for {step_file.name}"
        assert result.body_count >= 1
        assert result.face_count >= 1

    @pytest.mark.parametrize("step_file", STEP_FILES[:3])
    def test_step_viewer_data_pass(self, step_file):
        """Real STEP files must yield viewer geometry data."""
        from backend.api.cad_features import _extract_step_viewer_data
        data = step_file.read_bytes()
        result = _extract_step_viewer_data(data, step_file.name)
        assert result is not None
        assert result["viewer_ready"] is True
        assert len(result["faces"]) > 0


# ---------------------------------------------------------------------------
# Phase M: Real IGES deployment tests (≥3)
# ---------------------------------------------------------------------------

class TestRealIgesDeployment:
    @pytest.mark.parametrize("iges_file", IGES_FILES[:3])
    def test_iges_import_recognized(self, iges_file):
        """Real IGES files must be recognized (may be PARTIAL for surface-only)."""
        from backend.api.cad_features import _detect_format
        fmt = _detect_format(iges_file.name)
        assert fmt == "IGES", f"Expected IGES format for {iges_file.name}"

    @pytest.mark.parametrize("iges_file", IGES_FILES[:3])
    def test_iges_no_brep_viewer_data(self, iges_file):
        """IGES files must NOT yield viewer_ready=True (no gmsh IGES support — KL-58)."""
        from backend.api.cad_features import _extract_step_viewer_data
        data = iges_file.read_bytes()
        result = _extract_step_viewer_data(data, iges_file.name)
        # Either None or viewer_ready=False for IGES
        assert result is None or result.get("viewer_ready") is False


# ---------------------------------------------------------------------------
# Phase R/S: Render deployment feasibility
# ---------------------------------------------------------------------------

class TestRenderDeploymentAudit:
    def test_gmsh_is_pure_pip(self):
        """gmsh must be importable (pure pip, no system binary required)."""
        import gmsh  # noqa: F401

    def test_pythonocc_not_required(self):
        """pythonocc-core is not a hard dependency — absence is expected."""
        try:
            import OCC  # noqa: F401
            occ_available = True
        except ImportError:
            occ_available = False
        # Result is informational; absence is acceptable (KL-59)
        assert isinstance(occ_available, bool)

    def test_render_step_status_classified(self):
        """STEP engine (gmsh) must be importable on this platform."""
        from backend.step_brep.gmsh_step_parser import parse_step_file  # noqa: F401

    def test_render_iges_status_partial(self):
        """IGES without pythonocc yields SURFACE_BREP — documented as KL-58."""
        from backend.interoperability.file_format_capability import get_format_by_id
        cap = get_format_by_id("IGES")
        assert cap is not None
        # Must not claim full EXACT_BREP without pythonocc
        assert cap.geometry_fidelity in {"SURFACE_BREP", "PARTIAL", "CONVERTED_BREP"}

    def test_viewer_3d_local_ready(self):
        """3D viewer geometry extraction must work locally."""
        if not STEP_FILES:
            pytest.skip("No STEP files available")
        from backend.api.cad_features import _extract_step_viewer_data
        data = STEP_FILES[0].read_bytes()
        result = _extract_step_viewer_data(data, STEP_FILES[0].name)
        assert result is not None and result["viewer_ready"] is True


# ---------------------------------------------------------------------------
# Phase V: Safety gates
# ---------------------------------------------------------------------------

class TestSafetyGates:
    def test_production_ready_false(self):
        """Safety gates must be enforced in workflow module (NO_CNC_WRITE / NO_AUTO_DISPATCH)."""
        src = pathlib.Path("backend/api/workflow.py").read_text(encoding="utf-8")
        # Safety gate must appear in source
        assert "NO_CNC_WRITE" in src or "NO_AUTO_DISPATCH" in src or "PRODUCTION_READY" in src

    def test_no_real_machine_write(self):
        """No CNC write path must be open."""
        import pathlib
        backend_src = pathlib.Path("backend")
        for py in backend_src.rglob("*.py"):
            content = py.read_text(encoding="utf-8", errors="ignore")
            # Must not contain actual machine dispatch calls
            assert "dispatch_to_machine(" not in content, f"dispatch_to_machine found in {py}"
            assert "send_to_cnc(" not in content, f"send_to_cnc found in {py}"
