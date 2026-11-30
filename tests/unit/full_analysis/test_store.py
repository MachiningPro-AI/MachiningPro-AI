"""Tests for backend/full_analysis/store.py — SQLite persistence."""
import sqlite3
import pytest

from backend.full_analysis.models import FullAnalysisRequest, FullAnalysisResult, FullAnalysisStage
from backend.full_analysis.orchestrator import run_full_analysis
import backend.full_analysis.store as _store_module
from backend.full_analysis.store import list_results, load_result, save_result


@pytest.fixture(autouse=True)
def isolated_db():
    """Each test gets its own in-memory DB."""
    conn = sqlite3.connect(":memory:", check_same_thread=False)
    _store_module._set_conn(conn)
    yield
    _store_module._conn = None
    conn.close()


def _make_result(file_ref="store_test.step") -> FullAnalysisResult:
    req = FullAnalysisRequest(
        file_ref=file_ref,
        material_id=None,
        machine_id=None,
        quality_mode="BALANCED",
        post_profile_id="GENERIC_ISO_TEST_v1",
        features=[],
        stock_bbox=None,
    )
    return run_full_analysis(req)


# ============================================================================
# Save + load roundtrip
# ============================================================================

def test_save_and_load_result():
    r = _make_result()
    save_result(r)
    loaded = load_result(r.request_id)
    assert loaded is not None
    assert loaded.request_id == r.request_id


def test_load_nonexistent_returns_none():
    result = load_result("nonexistent-id-xyz")
    assert result is None


def test_save_multiple_results():
    r1 = _make_result("part_a.step")
    r2 = _make_result("part_b.step")
    save_result(r1)
    save_result(r2)
    items = list_results(limit=10)
    assert len(items) >= 2


# ============================================================================
# Safety invariants re-enforced on reload
# ============================================================================

def test_reload_safety_can_approve_production_false():
    r = _make_result()
    save_result(r)
    loaded = load_result(r.request_id)
    assert loaded.full_auto_analysis_can_approve_production is False


def test_reload_safety_can_dispatch_cnc_false():
    r = _make_result()
    save_result(r)
    loaded = load_result(r.request_id)
    assert loaded.full_auto_analysis_can_dispatch_cnc is False


def test_reload_safety_nc_program_can_dispatch_false():
    r = _make_result()
    save_result(r)
    loaded = load_result(r.request_id)
    assert loaded.nc_program_can_dispatch_cnc is False


def test_reload_safety_real_machine_write_false():
    r = _make_result()
    save_result(r)
    loaded = load_result(r.request_id)
    assert loaded.real_machine_write_enabled is False


def test_reload_is_engineering_preview_true():
    r = _make_result()
    save_result(r)
    loaded = load_result(r.request_id)
    assert loaded.is_engineering_preview is True


# ============================================================================
# list_results
# ============================================================================

def test_list_results_empty_initially():
    items = list_results()
    assert items == []


def test_list_results_respects_limit():
    for i in range(5):
        save_result(_make_result(f"part_{i}.step"))
    items = list_results(limit=3)
    assert len(items) <= 3
