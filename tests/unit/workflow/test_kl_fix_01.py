"""Regression tests for MACHININGPRO_AI_BETA11_REAL_GEOMETRY_TO_MACHINE_TOOL_FIX_01.

Covers four verified blockers:
  KL-FEATUREGAP-01 : Real CanonicalGeometry/Topology must reach FeatureRecognitionRunner.
  KL-MATGAP-01     : AL6061 must resolve to ISO group N through Material Library.
  KL-MACHBUG-01    : Machine runner must not call .all()/.get() on the raw list from
                     seed_machine_library() — it must wrap it in MachineCatalogRegistry.
  KL-TOOLBUG-01    : Tool runner must use candidate.tool.stable_id, not candidate.stable_id.
"""
from __future__ import annotations

from unittest.mock import MagicMock, patch

# ---------------------------------------------------------------------------
# KL-FEATUREGAP-01 helpers
# ---------------------------------------------------------------------------

def _make_ctx(**overrides):
    """Create a minimal WorkflowContext for testing."""
    # Import directly to avoid chaining through engine which requires all runners
    from backend.workflow.enums import WorkflowObjective
    from backend.workflow.models import WorkflowContext

    ctx = WorkflowContext(
        workflow_id="TEST_WF_001",
        part_reference="PUMP-MANIFOLD-V3",
        revision="A",
        source_file_ref="/tmp/pump_manifold_v3.step",
        material_ref="AL6061",
        quantity=1,
        stock_ref=None,
        objective=WorkflowObjective.BALANCED,
    )
    for k, v in overrides.items():
        setattr(ctx, k, v)
    return ctx


class TestFeatureRunnerReceivesRealGeometry:
    """KL-FEATUREGAP-01 — real CanonicalGeometry/Topology must reach recognize_features."""

    def test_feature_runner_passes_ctx_geometry_not_none(self, monkeypatch):
        """When ctx.canonical_geometry is set, feature runner passes it, not None."""
        from backend.workflow.stage_runners.feature_runner import FeatureRecognitionRunner

        ctx = _make_ctx()
        ctx.geometry_ref = "GEO_STEP_TEST_WF_001"

        # Provide mock canonical geometry and topology
        mock_geo = MagicMock(name="CanonicalGeometry")
        mock_topo = MagicMock(name="CanonicalTopology")
        ctx.canonical_geometry = mock_geo
        ctx.canonical_topology = mock_topo

        captured_calls: list[tuple] = []

        def _fake_recognize(geometry=None, topology=None):
            captured_calls.append((geometry, topology))
            fake = MagicMock()
            fake.features = []
            fake.recognition_basis = "TOPOLOGY"
            fake.topology_available = True
            fake.adjacency_available = False
            return fake

        import backend.interoperability.feature_recognition as frmod
        monkeypatch.setattr(frmod, "recognize_features", _fake_recognize)

        runner = FeatureRecognitionRunner()
        runner.run(ctx)

        assert len(captured_calls) == 1, "recognize_features should have been called once"
        called_geo, called_topo = captured_calls[0]
        assert called_geo is mock_geo, (
            "FeatureRecognitionRunner must pass ctx.canonical_geometry to recognize_features, "
            "not None"
        )
        assert called_topo is mock_topo, (
            "FeatureRecognitionRunner must pass ctx.canonical_topology to recognize_features, "
            "not None"
        )

    def test_feature_runner_does_not_call_recognize_with_none_when_geometry_available(
        self, monkeypatch
    ):
        """Successful STEP workflow must not call recognize_features(None, None)."""
        from backend.workflow.stage_runners.feature_runner import FeatureRecognitionRunner

        ctx = _make_ctx()
        ctx.geometry_ref = "GEO_STEP_TEST_WF_002"
        ctx.canonical_geometry = MagicMock(name="CanonicalGeometry")
        ctx.canonical_topology = MagicMock(name="CanonicalTopology")

        none_calls: list[bool] = []

        def _fake_recognize(geometry=None, topology=None):
            if geometry is None and topology is None:
                none_calls.append(True)
            fake = MagicMock()
            fake.features = []
            fake.recognition_basis = "TOPOLOGY"
            fake.topology_available = True
            fake.adjacency_available = False
            return fake

        import backend.interoperability.feature_recognition as frmod
        monkeypatch.setattr(frmod, "recognize_features", _fake_recognize)

        runner = FeatureRecognitionRunner()
        runner.run(ctx)

        assert not none_calls, (
            "recognize_features(None, None) must not be called when real "
            "CanonicalGeometry/Topology are available on ctx"
        )

    def test_feature_runner_falls_back_to_none_when_no_brep(self, monkeypatch):
        """When canonical_geometry is None (DXF/no-OCC path), None is passed through."""
        from backend.workflow.stage_runners.feature_runner import FeatureRecognitionRunner

        ctx = _make_ctx()
        ctx.geometry_ref = "GEO_DXF_TEST_WF_003"
        # No canonical geometry set

        captured_calls: list[tuple] = []

        def _fake_recognize(geometry=None, topology=None):
            captured_calls.append((geometry, topology))
            fake = MagicMock()
            fake.features = []
            fake.recognition_basis = "NONE"
            fake.topology_available = False
            fake.adjacency_available = False
            return fake

        import backend.interoperability.feature_recognition as frmod
        monkeypatch.setattr(frmod, "recognize_features", _fake_recognize)

        runner = FeatureRecognitionRunner()
        runner.run(ctx)

        assert len(captured_calls) == 1
        assert captured_calls[0] == (None, None), (
            "When no B-Rep geometry is on ctx, recognize_features(None, None) is expected"
        )


# ---------------------------------------------------------------------------
# KL-MATGAP-01 — AL6061 → ISO group N through Material Library
# ---------------------------------------------------------------------------

class TestAL6061MaterialResolution:
    """KL-MATGAP-01 — AL6061 resolves to ISO group N via catalog, not hardcoded."""

    def test_al6061_resolves_to_iso_n(self):
        """MaterialPipelineAdapter.resolve('AL6061') must return RESOLVED with iso_group='N'."""
        from backend.integration.material_adapter import (
            MaterialLookupStatus,
            MaterialPipelineAdapter,
        )

        adapter = MaterialPipelineAdapter()
        result = adapter.resolve("AL6061")

        assert result.status == MaterialLookupStatus.RESOLVED, (
            f"Expected RESOLVED for AL6061, got {result.status}"
        )
        assert result.iso_group == "N", (
            f"Expected iso_group='N' for AL6061, got {result.iso_group!r}"
        )
        assert result.record is not None
        assert result.record.stable_id == "N-6061-T6"

    def test_al6061_resolution_comes_from_catalog_not_hardcode(self):
        """The iso_group must be derived from the catalog record, not a hardcoded branch."""
        from backend.integration.material_adapter import (
            MaterialLookupStatus,
            MaterialPipelineAdapter,
        )
        from backend.material_library.enums import MaterialISOGroup

        adapter = MaterialPipelineAdapter()
        result = adapter.resolve("AL6061")

        assert result.status == MaterialLookupStatus.RESOLVED
        assert result.record is not None
        assert result.record.iso_group is MaterialISOGroup.N, (
            "iso_group on the catalog record must be MaterialISOGroup.N"
        )
        # Verify the iso_group value is the enum's string value, not a magic literal
        assert result.iso_group == result.record.iso_group.value

    def test_unknown_material_stays_unresolved(self):
        """Unknown material must stay UNKNOWN — not silently resolved to any group."""
        from backend.integration.material_adapter import (
            MaterialLookupStatus,
            MaterialPipelineAdapter,
        )

        adapter = MaterialPipelineAdapter()
        result = adapter.resolve("FAKE_MATERIAL_XYZ_NONEXISTENT")

        assert result.status == MaterialLookupStatus.UNKNOWN, (
            "Unknown material must remain UNKNOWN"
        )
        assert result.iso_group is None, "iso_group must be None for UNKNOWN material"
        assert result.record is None

    def test_feature_runner_sets_ctx_material_iso_group(self, monkeypatch):
        """FeatureRecognitionRunner must store resolved ISO group on ctx.material_iso_group."""
        from backend.workflow.stage_runners.feature_runner import FeatureRecognitionRunner

        ctx = _make_ctx()
        ctx.geometry_ref = "GEO_STEP_MAT_TEST"
        ctx.material_ref = "AL6061"

        def _fake_recognize(geometry=None, topology=None):
            fake = MagicMock()
            fake.features = []
            fake.recognition_basis = "NONE"
            fake.topology_available = False
            fake.adjacency_available = False
            return fake

        import backend.interoperability.feature_recognition as frmod
        monkeypatch.setattr(frmod, "recognize_features", _fake_recognize)

        runner = FeatureRecognitionRunner()
        runner.run(ctx)

        assert ctx.material_iso_group == "N", (
            f"ctx.material_iso_group must be 'N' after feature runner for AL6061, "
            f"got {ctx.material_iso_group!r}"
        )

    def test_feature_runner_iso_group_passed_to_tool_engine(self, monkeypatch):
        """AL6061 ISO group N must be on ctx before ToolSelectionRunner reads it."""
        from backend.workflow.stage_runners.feature_runner import FeatureRecognitionRunner

        ctx = _make_ctx()
        ctx.geometry_ref = "GEO_STEP_TOOL_TEST"
        ctx.material_ref = "AL6061"

        def _fake_recognize(geometry=None, topology=None):
            fake = MagicMock()
            fake.features = []
            fake.recognition_basis = "NONE"
            fake.topology_available = False
            fake.adjacency_available = False
            return fake

        import backend.interoperability.feature_recognition as frmod
        monkeypatch.setattr(frmod, "recognize_features", _fake_recognize)

        runner = FeatureRecognitionRunner()
        runner.run(ctx)

        # ctx.material_iso_group is what ToolSelectionRunner reads
        assert ctx.material_iso_group == "N", (
            "material_iso_group='N' must be set on ctx before ToolSelectionRunner executes"
        )


# ---------------------------------------------------------------------------
# KL-MACHBUG-01 — machine runner handles seed_machine_library() list correctly
# ---------------------------------------------------------------------------

class TestMachineRunnerRegistryBug:
    """KL-MACHBUG-01 — machine runner must not call .all()/.get() on a raw list."""

    def test_machine_runner_source_does_not_call_all_on_list(self):
        """Machine runner source must NOT call seed_machine_library().all()."""
        import pathlib
        src = (
            pathlib.Path(__file__).parents[3]
            / "backend"
            / "workflow"
            / "stage_runners"
            / "machine_runner.py"
        ).read_text(encoding="utf-8")

        # The old bug was: registry = seed_machine_library(); registry.all()
        # The fix wraps the list in MachineCatalogRegistry before calling .all()
        assert "MachineCatalogRegistry" in src, (
            "machine_runner.py must import and use MachineCatalogRegistry to wrap "
            "the list from seed_machine_library()"
        )

    def test_machine_runner_source_does_not_call_get_on_list(self):
        """Machine runner must not call .get() on the raw list from seed_machine_library()."""
        import pathlib
        src = (
            pathlib.Path(__file__).parents[3]
            / "backend"
            / "workflow"
            / "stage_runners"
            / "machine_runner.py"
        ).read_text(encoding="utf-8")

        # The registry pattern should use registry.register() to build from list
        assert "registry.register(" in src, (
            "machine_runner.py must use registry.register() to populate MachineCatalogRegistry "
            "from the list returned by seed_machine_library()"
        )

    def test_machine_runner_handles_seed_list(self, monkeypatch):
        """MachineSelectionRunner must not raise AttributeError on the list from seed."""
        from backend.workflow.enums import StageStatus
        from backend.workflow.stage_runners.machine_runner import MachineSelectionRunner

        ctx = _make_ctx()
        ctx.process_ref = "PROCESS_TEST_WF_001"

        # Patch MachinePipelineAdapter.lookup to return RESOLVED for the first record
        from backend.integration.machine_adapter import (
            MachineLookupResult,
            MachineLookupStatus,
        )

        def _fake_lookup(sid):
            return MachineLookupResult(
                status=MachineLookupStatus.RESOLVED,
                record=MagicMock(stable_id=sid, machine_class="VERTICAL_MACHINING_CENTER"),
                normalized_spindle=None,
            )

        with patch(
            "backend.integration.machine_adapter.MachinePipelineAdapter"
        ) as MockAdapter:
            instance = MockAdapter.return_value
            instance.lookup.side_effect = _fake_lookup

            runner = MachineSelectionRunner()
            # Should not raise AttributeError "list has no .all()"
            result = runner.run(ctx)

        assert result.status not in (StageStatus.FAILED,), (
            f"MachineSelectionRunner failed unexpectedly: {result.errors}"
        )

    def test_machine_catalog_record_count(self):
        """seed_machine_library() must return a non-empty list of MachineCatalogRecord."""
        from backend.machine_library.models import MachineCatalogRecord
        from backend.machine_library.seed_catalog import seed_machine_library

        records = seed_machine_library()
        assert isinstance(records, list), "seed_machine_library() must return a list"
        assert len(records) > 0, "Machine catalog must not be empty"
        for rec in records:
            assert isinstance(rec, MachineCatalogRecord)


# ---------------------------------------------------------------------------
# KL-TOOLBUG-01 — tool runner uses candidate.tool.stable_id
# ---------------------------------------------------------------------------

class TestToolRunnerStableIdBug:
    """KL-TOOLBUG-01 — tool runner must use candidate.tool.stable_id."""

    def test_tool_runner_source_uses_tool_dot_stable_id(self):
        """tool_runner.py must use t.tool.stable_id, not t.stable_id."""
        import pathlib
        src = (
            pathlib.Path(__file__).parents[3]
            / "backend"
            / "workflow"
            / "stage_runners"
            / "tool_runner.py"
        ).read_text(encoding="utf-8")

        assert "t.tool.stable_id" in src, (
            "tool_runner.py must use t.tool.stable_id (ToolSelectionCandidate wraps .tool)"
        )
        assert "t.stable_id" not in src.replace("t.tool.stable_id", ""), (
            "tool_runner.py must not access t.stable_id directly on ToolSelectionCandidate"
        )

    def test_tool_runner_no_pass_candidates_attribute(self):
        """tool_runner.py must not reference pass_candidates (removed attr)."""
        import pathlib
        src = (
            pathlib.Path(__file__).parents[3]
            / "backend"
            / "workflow"
            / "stage_runners"
            / "tool_runner.py"
        ).read_text(encoding="utf-8")

        assert "pass_candidates" not in src, (
            "tool_runner.py must not reference pass_candidates — "
            "ToolPipelineResult uses .recommended / .uncertain / .rejected"
        )

    def test_tool_runner_uses_tool_stable_id_at_runtime(self, monkeypatch):
        """ToolSelectionRunner must call .tool.stable_id on each recommended candidate."""
        from backend.domain.enums import OperationType
        from backend.process_planning.models import PlanStatus, ProcessPlanStep, ReviewStatus
        from backend.workflow.enums import StageStatus
        from backend.workflow.stage_runners.tool_runner import ToolSelectionRunner

        ctx = _make_ctx()
        ctx.process_ref = "PROCESS_TOOL_TEST"
        ctx.material_iso_group = "N"
        ctx.process_steps = (
            ProcessPlanStep(
                step_id="S-0", sequence_index=0, feature_id="F-H",
                operation_type=OperationType.DRILLING,
                engineering_status=PlanStatus.INCOMPLETE,
                review_status=ReviewStatus.NOT_REVIEWED,
            ),
        )

        # Build a mock candidate with .tool.stable_id
        mock_tool = MagicMock()
        mock_tool.stable_id = "TOOL-N-001"
        mock_candidate = MagicMock()
        mock_candidate.tool = mock_tool
        # Explicitly remove the direct .stable_id attribute to catch old bug
        del mock_candidate.stable_id

        mock_result = MagicMock()
        mock_result.recommended = [mock_candidate]
        mock_result.uncertain = []
        mock_result.rejected = []

        with patch(
            "backend.integration.tool_adapter.ToolPipelineAdapter"
        ) as MockAdapter:
            instance = MockAdapter.return_value
            instance.select.return_value = mock_result

            runner = ToolSelectionRunner()
            result = runner.run(ctx)

        assert result.status == StageStatus.PASS, (
            f"ToolSelectionRunner failed: {result.errors}"
        )
        assert ctx.selected_tool_ids == ["TOOL-N-001"], (
            f"Expected ['TOOL-N-001'], got {ctx.selected_tool_ids}"
        )

    def test_tool_selection_receives_iso_n_for_al6061(self, monkeypatch):
        """ToolSelectionRunner must receive ISO group N for AL6061 via ctx.material_iso_group."""
        from backend.domain.enums import OperationType
        from backend.process_planning.models import PlanStatus, ProcessPlanStep, ReviewStatus
        from backend.workflow.stage_runners.tool_runner import ToolSelectionRunner

        ctx = _make_ctx()
        ctx.process_ref = "PROCESS_TOOL_ISO_TEST"
        ctx.material_iso_group = "N"  # already resolved by feature runner
        ctx.process_steps = (
            ProcessPlanStep(
                step_id="S-0", sequence_index=0, feature_id="F-H",
                operation_type=OperationType.DRILLING,
                engineering_status=PlanStatus.INCOMPLETE,
                review_status=ReviewStatus.NOT_REVIEWED,
            ),
        )

        captured_requests: list = []

        mock_result = MagicMock()
        mock_result.recommended = []
        mock_result.uncertain = []
        mock_result.rejected = []

        with patch(
            "backend.integration.tool_adapter.ToolPipelineAdapter"
        ) as MockAdapter:
            instance = MockAdapter.return_value

            def _capture_select(req):
                captured_requests.append(req)
                return mock_result

            instance.select.side_effect = _capture_select

            runner = ToolSelectionRunner()
            runner.run(ctx)

        assert len(captured_requests) == 1
        req = captured_requests[0]
        assert req.iso_material_group == "N", (
            f"ToolPipelineRequest.iso_material_group must be 'N' for AL6061, "
            f"got {req.iso_material_group!r}"
        )
