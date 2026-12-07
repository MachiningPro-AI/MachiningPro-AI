"""Tests for Autonomous Workflow Persistence — Phase (Persistence)."""
import pytest
from backend.autonomous.models import AutonomousWorkflowRequest
from backend.autonomous.orchestrator import run_autonomous_workflow
from backend.autonomous.store import save_result, load_result, list_results


class TestPersistence:
    def test_save_and_load(self):
        req = AutonomousWorkflowRequest(file_ref="persist_test.step")
        result = run_autonomous_workflow(req)
        save_result(result)
        loaded = load_result(result.request_id)
        assert loaded is not None

    def test_loaded_has_request_id(self):
        req = AutonomousWorkflowRequest(file_ref="persist_id.step")
        result = run_autonomous_workflow(req)
        save_result(result)
        loaded = load_result(result.request_id)
        assert loaded is not None
        # load_result returns dict
        if isinstance(loaded, dict):
            assert loaded.get("request_id") == result.request_id
        else:
            assert loaded.request_id == result.request_id

    def test_safety_invariants_survive_load(self):
        req = AutonomousWorkflowRequest(file_ref="safety_persist.step")
        result = run_autonomous_workflow(req)
        save_result(result)
        loaded = load_result(result.request_id)
        assert loaded is not None
        if isinstance(loaded, dict):
            assert loaded.get("production_ready") is False
            assert loaded.get("autonomous_workflow_can_approve_production") is False
            assert loaded.get("nc_program_can_dispatch_cnc") is False
            assert loaded.get("real_machine_write_enabled") is False
        else:
            assert loaded.production_ready is False
            assert loaded.autonomous_workflow_can_approve_production is False

    def test_load_nonexistent_returns_none(self):
        result = load_result("nonexistent-id-does-not-exist-9999")
        assert result is None

    def test_list_results_returns_list(self):
        req = AutonomousWorkflowRequest(file_ref="list_test.step")
        result = run_autonomous_workflow(req)
        save_result(result)
        all_results = list_results(limit=100)
        assert isinstance(all_results, list)
        assert len(all_results) >= 1

    def test_saved_result_in_list(self):
        req = AutonomousWorkflowRequest(file_ref="list_check.step")
        result = run_autonomous_workflow(req)
        save_result(result)
        all_results = list_results(limit=100)
        ids = [
            r.get("request_id") if isinstance(r, dict) else r.request_id
            for r in all_results
        ]
        assert result.request_id in ids

    def test_decision_package_survives_load(self):
        req = AutonomousWorkflowRequest(file_ref="dp_persist.step")
        result = run_autonomous_workflow(req)
        assert result.decision_package is not None
        save_result(result)
        loaded = load_result(result.request_id)
        assert loaded is not None
        if isinstance(loaded, dict):
            dp = loaded.get("decision_package")
            assert dp is not None
            if isinstance(dp, dict):
                assert dp.get("engineer_review_status") == "PENDING"
        else:
            assert loaded.decision_package is not None

    def test_stages_survive_load(self):
        req = AutonomousWorkflowRequest(file_ref="stages_persist.step")
        result = run_autonomous_workflow(req)
        save_result(result)
        loaded = load_result(result.request_id)
        assert loaded is not None
        if isinstance(loaded, dict):
            stages = loaded.get("stages", [])
            assert len(stages) > 0
        else:
            assert len(loaded.stages) > 0
