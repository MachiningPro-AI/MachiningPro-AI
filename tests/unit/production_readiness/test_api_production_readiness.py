"""API tests for the production readiness endpoint."""
from __future__ import annotations

import pytest
from httpx import AsyncClient, ASGITransport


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
