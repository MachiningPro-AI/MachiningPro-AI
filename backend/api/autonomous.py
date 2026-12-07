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
from fastapi.responses import Response as _Response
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


# ---------------------------------------------------------------------------
# Decision Package + NC Text + Export endpoints (Part 3)
# ---------------------------------------------------------------------------


@router.get("/{request_id}/nc-text")
def get_nc_text(request_id: str):
    """Return NC program text for a workflow result.

    NC_PROGRAM_CAN_DISPATCH_CNC=NO
    NC_PRODUCTION_RELEASE=NO
    NC_ENGINEERING_PREVIEW=YES
    """
    result = load_result(request_id)
    if result is None:
        raise HTTPException(status_code=404, detail=f"Workflow {request_id!r} not found.")

    nc_text = result.get("full_analysis_nc_program_text") or ""
    nc_lines = result.get("full_analysis_nc_line_count") or 0

    return {
        "request_id": request_id,
        "nc_program_text": nc_text,
        "nc_program_line_count": nc_lines,
        "nc_program_can_dispatch_cnc": False,
        "nc_production_release": False,
        "nc_engineering_preview": True,
        "nc_hash": result.get("full_analysis_nc_hash") or "",
    }


@router.get("/{request_id}/decision-package")
def get_decision_package(request_id: str):
    """Return the structured Engineering Decision Package for a workflow."""
    result = load_result(request_id)
    if result is None:
        raise HTTPException(status_code=404, detail=f"Workflow {request_id!r} not found.")

    # Reconstruct minimal result object from stored dict
    try:
        stored = dict(result)
        req_dict = stored.get("request") or {}
        # Build package from raw dict data directly
        pkg = {
            "package_id": stored.get("request_id", request_id),
            "file_ref": req_dict.get("file_ref", ""),
            "overall_status": stored.get("overall_status", "NOT_PERFORMED"),
            "input_completeness": stored.get("input_completeness"),
            "process_strategy": stored.get("process_strategy"),
            "machine_selection": stored.get("machine_selection"),
            "tool_assignments": stored.get("tool_assignments") or [],
            "cutting_parameters": stored.get("cutting_parameters") or [],
            "operation_plan": stored.get("operation_plan"),
            "cycle_time": stored.get("cycle_time"),
            "cost_analysis": stored.get("cost_analysis"),
            "confidence": stored.get("confidence"),
            "engineering_questions": stored.get("engineering_questions") or [],
            "alternatives": stored.get("alternatives") or [],
            "stages": stored.get("stages") or [],
            # NC summary
            "nc_generation_status": "NOT_PERFORMED",
            "nc_verification_status": "NOT_PERFORMED",
            "nc_program_line_count": stored.get("full_analysis_nc_line_count") or 0,
            "nc_program_can_dispatch_cnc": False,
            "nc_production_release": False,
            # Safety
            "autonomous_workflow_can_approve_production": False,
            "real_machine_write_enabled": False,
            "production_ready": False,
            "engineer_review_status": stored.get("engineer_review_status", "REVIEW_REQUIRED"),
        }
        # Populate NC statuses from stages
        for s in pkg["stages"]:
            st = s.get("stage", "")
            sv = s.get("status", "NOT_PERFORMED")
            if st == "S16_NC_GENERATION":
                pkg["nc_generation_status"] = sv
            elif st == "S17_NC_VERIFICATION":
                pkg["nc_verification_status"] = sv
        return pkg
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Decision package error: {exc}") from exc


@router.post("/{request_id}/review")
def set_review_status(request_id: str, body: dict):
    """Record engineer review state.

    Allowed states: REVIEW_REQUIRED | UNDER_REVIEW |
                    APPROVED_FOR_ENGINEERING_USE | REJECTED | BLOCKED

    Does NOT approve production. Does NOT dispatch NC.
    """
    allowed = {
        "REVIEW_REQUIRED", "UNDER_REVIEW",
        "APPROVED_FOR_ENGINEERING_USE", "REJECTED", "BLOCKED",
    }
    new_status = str(body.get("status", "")).upper()
    if new_status not in allowed:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid review status {new_status!r}. Allowed: {sorted(allowed)}",
        )

    result = load_result(request_id)
    if result is None:
        raise HTTPException(status_code=404, detail=f"Workflow {request_id!r} not found.")

    result["engineer_review_status"] = new_status
    result["engineer_review_note"] = str(body.get("note", ""))[:512]
    # Safety invariants: reviewing does NOT approve production
    result["autonomous_workflow_can_approve_production"] = False
    result["nc_program_can_dispatch_cnc"] = False
    result["production_ready"] = False

    import json
    import sqlite3
    from pathlib import Path
    db_path = Path("data/autonomous_workflows.db")
    if db_path.exists():
        with sqlite3.connect(str(db_path)) as conn:
            conn.execute(
                "UPDATE autonomous_workflow_results SET result_json = ? WHERE request_id = ?",
                (json.dumps(result), request_id),
            )

    return {
        "request_id": request_id,
        "engineer_review_status": new_status,
        "autonomous_workflow_can_approve_production": False,
        "nc_program_can_dispatch_cnc": False,
        "production_ready": False,
    }


@router.get("/{request_id}/export/{fmt}")
def export_decision_package(request_id: str, fmt: str):
    """Export Engineering Decision Package in the requested format.

    Supported formats: json | pdf | xlsx | zip
    DOCX: NOT_AVAILABLE (python-docx not installed)

    NC_PROGRAM_CAN_DISPATCH_CNC=NO embedded in every export.
    PRODUCTION_READY=NO embedded in every export.
    """
    _ALLOWED = {"json", "pdf", "xlsx", "zip"}
    fmt = fmt.lower()
    if fmt not in _ALLOWED:
        raise HTTPException(
            status_code=400,
            detail=f"Format {fmt!r} not supported. Supported: {sorted(_ALLOWED)}",
        )

    result = load_result(request_id)
    if result is None:
        raise HTTPException(status_code=404, detail=f"Workflow {request_id!r} not found.")

    nc_text: str = result.get("full_analysis_nc_program_text") or ""

    from backend.autonomous.decision_package_export import (
        export_json,
        export_pdf,
        export_xlsx,
        export_zip,
    )

    try:
        if fmt == "json":
            data = export_json(result, nc_text or None)
            return _Response(
                content=data,
                media_type="application/json",
                headers={
                    "Content-Disposition": (
                        f'attachment; filename="decision_package_{request_id}.json"'
                    ),
                },
            )

        elif fmt == "pdf":
            data = export_pdf(result, nc_text or None)
            return _Response(
                content=data,
                media_type="application/pdf",
                headers={
                    "Content-Disposition": (
                        f'attachment; filename="decision_package_{request_id}.pdf"'
                    ),
                },
            )

        elif fmt == "xlsx":
            data = export_xlsx(result)
            return _Response(
                content=data,
                media_type=(
                    "application/"
                    "vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                ),
                headers={
                    "Content-Disposition": (
                        f'attachment; filename="decision_package_{request_id}.xlsx"'
                    ),
                },
            )

        elif fmt == "zip":
            data = export_zip(result, nc_text or None)
            return _Response(
                content=data,
                media_type="application/zip",
                headers={
                    "Content-Disposition": (
                        f'attachment; filename="decision_package_{request_id}.zip"'
                    ),
                },
            )

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Export failed for format {fmt!r}: {exc}",
        ) from exc
