"""
Production Readiness Certification API for MachiningPro AI.

GET /api/production-readiness               — full certification report (cached)
GET /api/production-readiness?refresh=true  — force fresh evaluation
GET /api/production-readiness/safety        — safety invariants only

PRODUCTION_READY=NO — always enforced by policy.
NC_PROGRAM_CAN_DISPATCH_CNC=NO
REAL_MACHINE_WRITE_ENABLED=NO
PRODUCTION_READINESS_CAN_APPROVE_PRODUCTION=NO

Caching: GATE_CACHE_TTL_SECONDS=60 (configurable in gate.py)
"""
from __future__ import annotations

import logging
import time

from fastapi import APIRouter, Query
from fastapi.responses import JSONResponse

from backend.production_readiness.gate import (
    GATE_CACHE_TTL_SECONDS,
    get_cache_age_seconds,
    invalidate_gate_cache,
    run_production_readiness_gate,
)
from backend.production_readiness.safety_invariants import run_safety_invariant_checks

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/production-readiness", tags=["production-readiness"])

_SAFETY_HEADERS = {
    "X-Production-Ready": "false",
    "X-Dispatch-Allowed": "false",
    "X-Engineering-Preview": "true",
}


@router.get("")
async def get_production_readiness(
    refresh: bool = Query(default=False, description="Force fresh evaluation, bypass cache"),
):
    """
    Return the full production readiness certification report.

    POLICY:
    - production_ready is always false — this endpoint cannot change it
    - nc_program_can_dispatch_cnc is always false
    - real_machine_write_enabled is always false
    - production_readiness_can_approve_production is always false
    - Gate status reflects check results only

    Results are cached for 60 s. Pass ?refresh=true to bypass the cache.

    Requires no authentication — this is a public operational endpoint
    exposing no secrets.
    """
    t0 = time.monotonic()
    cache_age_before = get_cache_age_seconds()
    was_cache_hit = (
        cache_age_before is not None
        and cache_age_before < GATE_CACHE_TTL_SECONDS
        and not refresh
    )

    report = run_production_readiness_gate(force_refresh=refresh)

    elapsed_ms = round((time.monotonic() - t0) * 1000, 1)

    if was_cache_hit:
        logger.info(
            "READINESS_CACHE_HIT gate_status=%s elapsed_ms=%s cache_age_s=%.1f",
            report.gate_status,
            elapsed_ms,
            cache_age_before,
        )
    elif refresh:
        logger.info(
            "READINESS_FORCE_REFRESH gate_status=%s elapsed_ms=%s",
            report.gate_status,
            elapsed_ms,
        )
    else:
        logger.info(
            "READINESS_EVALUATED gate_status=%s elapsed_ms=%s",
            report.gate_status,
            elapsed_ms,
        )

    if report.gate_status in {"SAFETY_FAIL", "CONFIG_FAIL", "DEPLOYMENT_FAIL"}:
        logger.warning(
            "READINESS_BLOCKED gate_status=%s total_fail=%d",
            report.gate_status,
            report.total_fail,
        )

    if report.engineering_readiness == "REVIEW_REQUIRED":
        logger.info(
            "READINESS_REVIEW_REQUIRED total_warn=%d",
            report.total_warn,
        )

    body = {
        **report.as_dict(),
        "cache_hit": was_cache_hit,
        "cache_ttl_seconds": GATE_CACHE_TTL_SECONDS,
        "evaluation_ms": elapsed_ms,
    }

    return JSONResponse(content=body, headers=_SAFETY_HEADERS)


@router.get("/safety")
async def get_safety_invariants():
    """
    Return safety invariant certification checks only.

    Returns the status of all 10 hard safety lock verifications.
    PRODUCTION_READY=NO, IS_DISPATCHABLE=NO are always enforced.
    """
    report = run_safety_invariant_checks()
    body = {
        **report.as_dict(),
        # Hard policy constants always included
        "production_ready": False,
        "nc_program_can_dispatch_cnc": False,
        "real_machine_write_enabled": False,
        "is_dispatchable": False,
        "production_readiness_can_approve_production": False,
        "software_validation_can_set_production_certified": False,
    }
    return JSONResponse(content=body, headers=_SAFETY_HEADERS)


@router.post("/cache/invalidate")
async def invalidate_cache():
    """
    Invalidate the in-process production readiness cache.

    Call after any state transition that may affect readiness:
    machine selection, tool selection, WCS change, CAM plan commit,
    toolpath acceptance, post-processor selection, NC program generation,
    NC verification, engineering review state change.

    PRODUCTION_READY=NO is always enforced regardless.
    """
    invalidate_gate_cache()
    logger.info("READINESS_CACHE_INVALIDATED by explicit API call")
    return {
        "invalidated": True,
        "production_ready": False,
        "message": "Cache invalidated. Next GET will perform fresh evaluation.",
    }
