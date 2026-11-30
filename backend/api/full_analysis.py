"""
Full Auto Analysis API endpoints.

POST /api/full-analysis/run
GET  /api/full-analysis/
GET  /api/full-analysis/{request_id}
GET  /api/full-analysis/{request_id}/nc-text

FULL_AUTO_ANALYSIS_CAN_APPROVE_PRODUCTION=NO
FULL_AUTO_ANALYSIS_CAN_DISPATCH_CNC=NO
NC_PROGRAM_CAN_DISPATCH_CNC=NO
REAL_MACHINE_WRITE_ENABLED=NO
"""

from __future__ import annotations

import dataclasses
from typing import Any

from fastapi import APIRouter, HTTPException
from fastapi.responses import PlainTextResponse, Response
from pydantic import BaseModel, Field

from backend.full_analysis.models import FullAnalysisRequest
from backend.full_analysis.orchestrator import run_full_analysis
from backend.full_analysis.store import list_results, load_result, save_result

router = APIRouter(prefix="/api/full-analysis", tags=["full-analysis"])

_SAFETY_HEADERS = {
    "X-Engineering-Preview": "true",
    "X-Dispatch-Allowed": "false",
    "X-Production-Released": "false",
    "X-Auto-Approval-Added": "false",
}


class FullAnalysisRunRequest(BaseModel):
    file_ref: str = Field(..., min_length=1, max_length=256)
    material_id: str | None = None
    machine_id: str | None = None
    quality_mode: str = "BALANCED"
    post_profile_id: str = "GENERIC_ISO_TEST_v1"
    features: list[dict[str, Any]] = Field(default_factory=list)
    stock_bbox: dict[str, float] | None = None


def _result_to_dict(result: object) -> dict:
    if dataclasses.is_dataclass(result) and not isinstance(result, type):
        return dataclasses.asdict(result)  # type: ignore[arg-type]
    return {}


@router.post("/run")
async def run_analysis(body: FullAnalysisRunRequest) -> Response:
    """Execute the 25-stage Full Auto Analysis pipeline.

    FULL_AUTO_ANALYSIS_CAN_APPROVE_PRODUCTION=NO
    FULL_AUTO_ANALYSIS_CAN_DISPATCH_CNC=NO
    NC_PROGRAM_CAN_DISPATCH_CNC=NO
    """
    import json

    request = FullAnalysisRequest(
        file_ref=body.file_ref,
        material_id=body.material_id,
        machine_id=body.machine_id,
        quality_mode=body.quality_mode,
        post_profile_id=body.post_profile_id,
        features=list(body.features),
        stock_bbox=body.stock_bbox,
    )

    result = run_full_analysis(request)

    # Persist
    try:
        save_result(result)
    except Exception:
        pass  # persistence failure is non-blocking

    payload = _result_to_dict(result)
    # Ensure safety invariants are visible in response
    payload["FULL_AUTO_ANALYSIS_CAN_APPROVE_PRODUCTION"] = False
    payload["FULL_AUTO_ANALYSIS_CAN_DISPATCH_CNC"] = False
    payload["NC_PROGRAM_CAN_DISPATCH_CNC"] = False
    payload["is_dispatchable"] = False

    content = json.dumps(payload, default=str)
    return Response(
        content=content,
        media_type="application/json",
        headers=_SAFETY_HEADERS,
    )


@router.get("/")
async def list_analyses(limit: int = 20) -> Response:
    """List recent full analysis results."""
    import json
    items = list_results(limit=min(limit, 100))
    content = json.dumps({
        "results": items,
        "is_dispatchable": False,
        "FULL_AUTO_ANALYSIS_CAN_APPROVE_PRODUCTION": False,
    })
    return Response(content=content, media_type="application/json", headers=_SAFETY_HEADERS)


@router.get("/{request_id}/nc-text")
async def get_nc_text(request_id: str) -> PlainTextResponse:
    """Return rendered NC text for a completed analysis.

    Returns ENGINEERING_PREVIEW text only.
    NC_PROGRAM_CAN_DISPATCH_CNC=NO
    """
    result = load_result(request_id)
    if result is None:
        raise HTTPException(status_code=404, detail=f"Analysis {request_id} not found")
    if not result.nc_program_text:
        raise HTTPException(status_code=404, detail="No NC text available for this analysis")

    safety_header = (
        "( ENGINEERING PREVIEW ONLY )\n"
        "( NC_PROGRAM_CAN_DISPATCH_CNC=NO )\n"
        "( FULL_AUTO_ANALYSIS_CAN_APPROVE_PRODUCTION=NO )\n"
        "( MACHINE_REVIEW_REQUIRED_BEFORE_USE )\n"
        "( DO NOT RUN ON MACHINE WITHOUT QUALIFIED ENGINEER REVIEW )\n\n"
    )
    text = safety_header + result.nc_program_text

    disposition = f'attachment; filename="engineering_preview_{request_id}.nc"'
    return PlainTextResponse(
        content=text,
        headers={**_SAFETY_HEADERS, "Content-Disposition": disposition},
    )


@router.get("/{request_id}")
async def get_analysis(request_id: str) -> Response:
    """Load a specific full analysis result by request ID."""
    import json
    result = load_result(request_id)
    if result is None:
        raise HTTPException(status_code=404, detail=f"Analysis {request_id} not found")
    payload = _result_to_dict(result)
    payload["is_dispatchable"] = False
    payload["FULL_AUTO_ANALYSIS_CAN_APPROVE_PRODUCTION"] = False
    content = json.dumps(payload, default=str)
    return Response(content=content, media_type="application/json", headers=_SAFETY_HEADERS)
