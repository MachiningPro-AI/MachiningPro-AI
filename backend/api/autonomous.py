"""
Autonomous Manufacturing Engineering Orchestrator API.

POST /api/autonomous/run
GET  /api/autonomous/
GET  /api/autonomous/{request_id}
POST /api/autonomous/{request_id}/override

AUTONOMOUS_WORKFLOW_CAN_APPROVE_PRODUCTION=NO
NC_PROGRAM_CAN_DISPATCH_CNC=NO
REAL_MACHINE_WRITE_ENABLED=NO
"""

from __future__ import annotations

import dataclasses
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from backend.autonomous.models import AutonomousWorkflowRequest
from backend.autonomous.orchestrator import run_autonomous_workflow
from backend.autonomous.store import list_results, load_result, save_result

router = APIRouter(prefix="/api/autonomous", tags=["autonomous"])

_SAFETY_HEADERS = {
    "X-Engineering-Preview": "true",
    "X-Dispatch-Allowed": "false",
    "X-Production-Released": "false",
    "X-Autonomous-Workflow-Can-Approve-Production": "false",
}


class AutonomousRunRequest(BaseModel):
    file_ref: str = Field(..., min_length=1, max_length=256)
    material_id: str | None = None
    machine_id: str | None = None
    quantity: int | None = Field(default=None, ge=1)
    quality_mode: str = "BALANCED"
    post_profile_id: str = "GENERIC_ISO_TEST_v1"
    stock_bbox: dict[str, float] | None = None
    fixture_ref: str | None = None
    commercial_rates: dict[str, float] | None = None
    engineer_constraints: dict[str, Any] | None = None


class OverrideRequest(BaseModel):
    field: str = Field(..., min_length=1, max_length=64)
    value: Any
    reason: str = Field(default="", max_length=512)


def _result_to_dict(result: object) -> dict:
    if dataclasses.is_dataclass(result) and not isinstance(result, type):
        return dataclasses.asdict(result)  # type: ignore[arg-type]
    if isinstance(result, dict):
        return result
    return {}


@router.post("/run")
def run_workflow(body: AutonomousRunRequest):
    req = AutonomousWorkflowRequest(
        file_ref=body.file_ref,
        material_id=body.material_id,
        machine_id=body.machine_id,
        quantity=body.quantity,
        quality_mode=body.quality_mode,
        post_profile_id=body.post_profile_id,
        stock_bbox=body.stock_bbox,
        fixture_ref=body.fixture_ref,
        commercial_rates=body.commercial_rates,
        engineer_constraints=body.engineer_constraints,
    )
    result = run_autonomous_workflow(req)
    save_result(result)
    return _result_to_dict(result), _SAFETY_HEADERS


@router.get("/")
def list_workflows():
    return list_results(50)


@router.get("/{request_id}")
def get_workflow(request_id: str):
    result = load_result(request_id)
    if result is None:
        raise HTTPException(status_code=404, detail=f"Workflow {request_id!r} not found.")
    return result


@router.post("/{request_id}/override")
def apply_override(request_id: str, body: OverrideRequest):
    """
    Record an engineer override on a specific field.

    Override retains audit trail and marks dependent stages STALE.
    Does NOT automatically re-run downstream stages — requires explicit re-run.
    """
    result = load_result(request_id)
    if result is None:
        raise HTTPException(status_code=404, detail=f"Workflow {request_id!r} not found.")

    # Allowed override fields — never production authority or safety flags
    _OVERRIDABLE = frozenset({
        "machine_id", "material_id", "quantity", "fixture_ref",
        "post_profile_id", "quality_mode", "commercial_rates",
    })
    if body.field not in _OVERRIDABLE:
        raise HTTPException(
            status_code=400,
            detail=f"Field {body.field!r} is not overridable. "
                   f"Overridable fields: {sorted(_OVERRIDABLE)}",
        )

    override_entry = {
        "field": body.field,
        "old_value": result.get("request", {}).get(body.field),
        "new_value": body.value,
        "reason": body.reason,
        "stale_stages": f"stages dependent on {body.field} are now STALE",
        "action_required": "re-run workflow to apply override",
    }

    override_log = result.get("override_log", [])
    override_log.append(override_entry)
    result["override_log"] = override_log

    # Mark dependent stages as STALE (informational — no code re-run here)
    from backend.autonomous.dependency import stages_stale_after_change
    stale_stages = [str(s) for s in stages_stale_after_change(body.field)]
    for sr in result.get("stages", []):
        if sr.get("stage") in stale_stages:
            sr["status"] = "STALE"

    # Safety invariants — never overridable
    result["autonomous_workflow_can_approve_production"] = False
    result["nc_program_can_dispatch_cnc"] = False
    result["real_machine_write_enabled"] = False
    result["production_ready"] = False

    # Persist updated result
    import json
    import sqlite3
    from pathlib import Path
    db_path = Path("data/autonomous_workflows.db")
    with sqlite3.connect(str(db_path)) as conn:
        conn.execute(
            "UPDATE autonomous_workflow_results SET result_json = ? WHERE request_id = ?",
            (json.dumps(result), request_id),
        )

    return {
        "override_applied": True,
        "field": body.field,
        "stale_stages": stale_stages,
        "action_required": "re-run workflow to apply changes",
        "autonomous_workflow_can_approve_production": False,
    }
