"""
Autonomous Manufacturing Engineering Orchestrator API.

POST /api/autonomous/run
GET  /api/autonomous/
GET  /api/autonomous/{request_id}
POST /api/autonomous/{request_id}/override
POST /api/autonomous/{request_id}/recompute
GET  /api/autonomous/{request_id}/nc-text
GET  /api/autonomous/{request_id}/decision-package
POST /api/autonomous/{request_id}/review
GET  /api/autonomous/{request_id}/export/{fmt}

AUTONOMOUS_WORKFLOW_CAN_APPROVE_PRODUCTION=NO
ENGINEERING_OVERRIDE_CAN_APPROVE_PRODUCTION=NO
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


def _persist_result(request_id: str, result: dict) -> None:
    """Persist an updated result dict back to the SQLite store."""
    import json
    import sqlite3
    from pathlib import Path
    db_path = Path("data/autonomous_workflows.db")
    if db_path.exists():
        with sqlite3.connect(str(db_path)) as conn:
            conn.execute(
                "UPDATE autonomous_workflow_results SET result_json = ? "
                "WHERE request_id = ?",
                (json.dumps(result), request_id),
            )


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
    """Record an engineer override on a specific field.

    - Retains full audit trail (original_value, override_value, reason, timestamp).
    - Marks dependent stages STALE via transitive dependency closure.
    - Does NOT automatically re-run stages — call /recompute to apply.
    - ENGINEERING_OVERRIDE_CAN_APPROVE_PRODUCTION=NO (enforced, never changed).

    Supported fields: machine_id, tool_id, holder_id, cutting_parameters,
                      material_id, post_profile_id, quality_mode, fixture_ref,
                      commercial_rates, quantity.

    For cutting_parameters: value should be
      {"param_field": "<vc|rpm|fz|feed|ap|ae>", "value": <number>}
    """
    from backend.autonomous.override import (
        OVERRIDABLE_FIELDS,
        PARAM_FIELDS,
        apply_override_to_result,
        validate_parameter_override,
    )

    result = load_result(request_id)
    if result is None:
        raise HTTPException(status_code=404, detail=f"Workflow {request_id!r} not found.")

    if body.field not in OVERRIDABLE_FIELDS:
        raise HTTPException(
            status_code=400,
            detail=f"Field {body.field!r} is not overridable. "
                   f"Overridable fields: {sorted(OVERRIDABLE_FIELDS)}",
        )

    # Validate cutting parameter overrides
    if body.field == "cutting_parameters":
        val = body.value
        if not isinstance(val, dict):
            raise HTTPException(
                status_code=400,
                detail="cutting_parameters value must be "
                       '{"param_field": "<vc|rpm|fz|feed|ap|ae>", "value": <number>}',
            )
        param_field = str(val.get("param_field", ""))
        param_value = val.get("value")
        if param_field not in PARAM_FIELDS:
            raise HTTPException(
                status_code=400,
                detail=f"param_field {param_field!r} not in {sorted(PARAM_FIELDS)}",
            )
        # Extract machine RPM limit from stored result if available
        max_rpm: int | None = None
        machine_sel = result.get("machine_selection") or {}
        if isinstance(machine_sel, dict):
            sel = machine_sel.get("selected") or {}
            if isinstance(sel, dict):
                max_rpm = sel.get("max_spindle_speed")

        vr = validate_parameter_override(param_field, param_value, max_rpm=max_rpm)
        if not vr.valid:
            raise HTTPException(
                status_code=422,
                detail={
                    "error": vr.error,
                    "clamped": vr.clamped,
                    "clamped_value": vr.clamped_value,
                    "provenance": vr.provenance,
                    "param_field": param_field,
                    "rejected_value": param_value,
                },
            )

    result, stale_names = apply_override_to_result(
        result, body.field, body.value, body.reason
    )

    _persist_result(request_id, result)

    return {
        "override_applied": True,
        "field": body.field,
        "stale_stages": stale_names,
        "action_required": "re-run workflow via /recompute to apply changes",
        "engineering_override_can_approve_production": False,
        "autonomous_workflow_can_approve_production": False,
        "nc_program_can_dispatch_cnc": False,
    }


@router.post("/{request_id}/recompute")
def recompute_workflow(request_id: str):
    """Re-run the autonomous workflow with all recorded overrides applied.

    Merges override_log entries (latest wins per field) into the original
    request, then runs run_autonomous_workflow() with the merged params.
    The result replaces the stored record for this request_id.

    ENGINEERING_OVERRIDE_CAN_APPROVE_PRODUCTION=NO
    NC_PROGRAM_CAN_DISPATCH_CNC=NO
    """
    from backend.autonomous.override import build_recompute_request

    stored = load_result(request_id)
    if stored is None:
        raise HTTPException(status_code=404, detail=f"Workflow {request_id!r} not found.")

    merged = build_recompute_request(stored)

    req = AutonomousWorkflowRequest(
        file_ref=str(merged.get("file_ref", "")),
        material_id=merged.get("material_id"),
        machine_id=merged.get("machine_id"),
        quantity=merged.get("quantity"),
        quality_mode=str(merged.get("quality_mode", "BALANCED")),
        post_profile_id=str(merged.get("post_profile_id", "GENERIC_ISO_TEST_v1")),
        stock_bbox=merged.get("stock_bbox"),
        fixture_ref=merged.get("fixture_ref"),
        commercial_rates=merged.get("commercial_rates"),
        engineer_constraints=merged.get("engineer_constraints"),
    )

    # Carry forward override_log so history is preserved
    prior_override_log = stored.get("override_log", [])

    new_result = run_autonomous_workflow(req)
    result_dict = _result_to_dict(new_result)

    # Restore override history and re-enforce safety invariants
    result_dict["override_log"] = prior_override_log
    result_dict["autonomous_workflow_can_approve_production"] = False
    result_dict["nc_program_can_dispatch_cnc"] = False
    result_dict["real_machine_write_enabled"] = False
    result_dict["production_ready"] = False
    result_dict["engineering_override_can_approve_production"] = False

    _persist_result(request_id, result_dict)
    save_result(new_result)

    return {
        **result_dict,
        **_SAFETY_HEADERS,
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

    Supported formats: json | pdf | xlsx | docx | csv | zip

    NC_PROGRAM_CAN_DISPATCH_CNC=NO embedded in every export.
    PRODUCTION_READY=NO embedded in every export.
    """
    _ALLOWED = {"json", "pdf", "xlsx", "docx", "csv", "zip"}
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
        export_csv,
        export_docx,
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

        elif fmt == "docx":
            data = export_docx(result, nc_text or None)
            return _Response(
                content=data,
                media_type=(
                    "application/"
                    "vnd.openxmlformats-officedocument.wordprocessingml.document"
                ),
                headers={
                    "Content-Disposition": (
                        f'attachment; filename="decision_package_{request_id}.docx"'
                    ),
                },
            )

        elif fmt == "csv":
            data = export_csv(result)
            return _Response(
                content=data,
                media_type="text/csv; charset=utf-8",
                headers={
                    "Content-Disposition": (
                        f'attachment; filename="decision_package_{request_id}.csv"'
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
