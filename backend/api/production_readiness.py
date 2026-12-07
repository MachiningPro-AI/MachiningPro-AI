"""
Production Readiness Certification API for MachiningPro AI.

GET /api/production-readiness        — full certification report
GET /api/production-readiness/safety — safety invariants only

PRODUCTION_READY=NO — always enforced by policy.
NC_PROGRAM_CAN_DISPATCH_CNC=NO
REAL_MACHINE_WRITE_ENABLED=NO
"""
from __future__ import annotations

from fastapi import APIRouter

from backend.production_readiness.gate import run_production_readiness_gate
from backend.production_readiness.safety_invariants import run_safety_invariant_checks

router = APIRouter(prefix="/api/production-readiness", tags=["production-readiness"])

_SAFETY_HEADERS = {
    "X-Production-Ready": "false",
    "X-Dispatch-Allowed": "false",
    "X-Engineering-Preview": "true",
}


@router.get("")
async def get_production_readiness():
    """
    Return the full production readiness certification report.

    POLICY:
    - production_ready is always false — this endpoint cannot change it
    - nc_program_can_dispatch_cnc is always false
    - real_machine_write_enabled is always false
    - Gate status reflects check results only

    Requires no authentication — this is a public operational endpoint
    exposing no secrets.
    """
    report = run_production_readiness_gate()
    return report.as_dict()


@router.get("/safety")
async def get_safety_invariants():
    """
    Return safety invariant certification checks only.

    Returns the status of all 10 hard safety lock verifications.
    PRODUCTION_READY=NO, IS_DISPATCHABLE=NO are always enforced.
    """
    report = run_safety_invariant_checks()
    return {
        **report.as_dict(),
        # Hard policy constants always included
        "production_ready": False,
        "nc_program_can_dispatch_cnc": False,
        "real_machine_write_enabled": False,
        "is_dispatchable": False,
    }
