"""API tests for the production readiness endpoint."""
from __future__ import annotations

import pytest
from httpx import ASGITransport, AsyncClient


@pytest.fixture
def app():
    from backend.api.app import app as fastapi_app
    return fastapi_app


@pytest.mark.asyncio
async def test_production_readiness_endpoint_200(app):
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/api/production-readiness")
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_production_readiness_response_structure(app):
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/api/production-readiness")
    data = response.json()
    assert "production_ready" in data
    assert "nc_program_can_dispatch_cnc" in data
    assert "real_machine_write_enabled" in data
    assert "gate_status" in data
    assert "safety" in data
    assert "config" in data
    assert "deployment" in data


@pytest.mark.asyncio
async def test_production_ready_always_false(app):
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/api/production-readiness")
    data = response.json()
    assert data["production_ready"] is False


@pytest.mark.asyncio
async def test_nc_dispatch_always_false(app):
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/api/production-readiness")
    data = response.json()
    assert data["nc_program_can_dispatch_cnc"] is False


@pytest.mark.asyncio
async def test_machine_write_always_false(app):
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/api/production-readiness")
    data = response.json()
    assert data["real_machine_write_enabled"] is False


@pytest.mark.asyncio
async def test_auto_approval_always_false(app):
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/api/production-readiness")
    data = response.json()
    assert data["auto_approval_added"] is False


@pytest.mark.asyncio
async def test_is_dispatchable_always_false(app):
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/api/production-readiness")
    data = response.json()
    assert data["is_dispatchable"] is False


@pytest.mark.asyncio
async def test_safety_endpoint_200(app):
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/api/production-readiness/safety")
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_safety_endpoint_structure(app):
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/api/production-readiness/safety")
    data = response.json()
    assert "all_pass" in data
    assert "checks" in data
    assert "production_ready" in data
    assert data["production_ready"] is False


@pytest.mark.asyncio
async def test_safety_endpoint_has_ten_checks(app):
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/api/production-readiness/safety")
    data = response.json()
    assert len(data["checks"]) == 10


@pytest.mark.asyncio
async def test_response_is_json_serializable(app):
    import json  # noqa: PLC0415
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/api/production-readiness")
    # Already JSON but verify no serialization issues
    text = response.text
    parsed = json.loads(text)
    assert isinstance(parsed, dict)


# ---------------------------------------------------------------------------
# Phase J: Full-auth API acceptance (cache fields in response)
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_response_includes_cache_fields(app):
    """Full response includes cache_hit, cache_ttl_seconds, evaluation_ms."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/api/production-readiness")
    data = response.json()
    assert "cache_hit" in data, "Response must include cache_hit"
    assert "cache_ttl_seconds" in data, "Response must include cache_ttl_seconds"
    assert "evaluation_ms" in data, "Response must include evaluation_ms"


@pytest.mark.asyncio
async def test_cache_ttl_is_60(app):
    """cache_ttl_seconds must be 60."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/api/production-readiness")
    data = response.json()
    assert data["cache_ttl_seconds"] == 60


@pytest.mark.asyncio
async def test_response_includes_all_policy_fields(app):
    """Full acceptance check: all required policy fields present."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/api/production-readiness")
    data = response.json()
    # Required policy fields
    assert data["production_ready"] is False
    assert data["nc_program_can_dispatch_cnc"] is False
    assert data["real_machine_write_enabled"] is False
    assert data["auto_approval_added"] is False
    assert data["is_dispatchable"] is False
    assert data["production_readiness_can_approve_production"] is False
    assert data["software_validation_can_set_production_certified"] is False
    # Required structural fields
    assert "gate_status" in data
    assert "engineering_readiness" in data
    assert "total_checks" in data
    assert "safety" in data
    assert "config" in data
    assert "deployment" in data


@pytest.mark.asyncio
async def test_safety_headers_present(app):
    """Safety response headers must be present on every response."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/api/production-readiness")
    assert response.headers.get("x-production-ready") == "false"
    assert response.headers.get("x-dispatch-allowed") == "false"


# ---------------------------------------------------------------------------
# Phase K: Cache hit / force refresh acceptance
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_cache_hit_confirmed(app):
    """CACHE_HIT_CONFIRMED=YES: second request returns cache_hit=True."""
    from backend.production_readiness.gate import invalidate_gate_cache
    invalidate_gate_cache()

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # First call — fresh evaluation
        r1 = await client.get("/api/production-readiness")
        # Second call — should be cache hit
        r2 = await client.get("/api/production-readiness")

    _r1_data = r1.json()  # noqa: F841 — kept for symmetry; second call is the assertion
    d2 = r2.json()
    # First call may or may not be a cache hit (depends on test order)
    # Second call should be a cache hit
    assert d2["cache_hit"] is True, (
        "Second request without refresh must return cache_hit=True"
    )


@pytest.mark.asyncio
async def test_force_refresh_confirmed(app):
    """FORCE_REFRESH_CONFIRMED=YES: ?refresh=true returns cache_hit=False."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/api/production-readiness?refresh=true")
    data = response.json()
    assert data["cache_hit"] is False, (
        "?refresh=true must return cache_hit=False (forced fresh evaluation)"
    )


@pytest.mark.asyncio
async def test_invalidate_cache_endpoint(app):
    """POST /api/production-readiness/cache/invalidate returns 200."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post("/api/production-readiness/cache/invalidate")
    assert response.status_code == 200
    data = response.json()
    assert data["invalidated"] is True
    assert data["production_ready"] is False
