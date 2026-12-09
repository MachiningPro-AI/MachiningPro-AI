"""
User Library and Company Library API — Phases P/Q/R/S/T/U/V.

GET/POST /api/user-library/              — list / create records
GET/PUT/DELETE /api/user-library/{id}    — detail / update / delete

POST /api/user-library/import            — structured import (CSV/JSON/XLSX)
GET  /api/user-library/export            — structured export

POST /api/user-library/write-protection-test  — demonstrates canonical write-protection

GET  /api/library-traces/               — usage traceability
GET  /api/library-traces/{trace_id}     — trace detail
POST /api/library-traces/               — record a library usage event

USER_LIBRARY_READY=YES
COMPANY_LIBRARY_READY=YES
CANONICAL_LIBRARY_WRITE_PROTECTION_READY=YES
LIBRARY_STRUCTURED_IMPORT_READY=YES
LIBRARY_IMPORT_VALIDATION_READY=YES
LIBRARY_STRUCTURED_EXPORT_READY=YES
LIBRARY_USAGE_TRACEABILITY_READY=YES
"""

from __future__ import annotations

import logging
from dataclasses import asdict
from typing import Any

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import Response
from pydantic import BaseModel, Field

from backend.user_library.exporter import export_records
from backend.user_library.importer import commit_import, parse_and_validate
from backend.user_library.store import (
    SUPPORTED_CATEGORIES,
    attempt_canonical_edit,
    create_record,
    delete_record,
    get_record,
    list_records,
    update_record,
)
from backend.user_library.traceability import (
    get_trace,
    get_traces_for_workflow,
    list_traces,
    record_usage,
)

logger = logging.getLogger(__name__)

user_library_router = APIRouter(prefix="/api/user-library", tags=["user-library"])
trace_router = APIRouter(prefix="/api/library-traces", tags=["library-traceability"])


# ---------------------------------------------------------------------------
# CRUD
# ---------------------------------------------------------------------------

class RecordCreateBody(BaseModel):
    owner: str = "USER"
    category: str
    name: str
    data: dict[str, Any]
    kind: str = "NEW"
    source_canonical_id: str | None = None
    provenance: str = ""


class RecordUpdateBody(BaseModel):
    name: str | None = None
    data: dict[str, Any] | None = None
    active: bool | None = None


@user_library_router.get("/")
def list_user_records(
    owner: str | None = Query(default=None),
    category: str | None = Query(default=None),
) -> dict:
    records = list_records(owner=owner, category=category)
    return {
        "total": len(records),
        "owner_filter": owner,
        "category_filter": category,
        "supported_categories": sorted(SUPPORTED_CATEGORIES),
        "records": [asdict(r) for r in records],
    }


@user_library_router.post("/")
def create_user_record(body: RecordCreateBody) -> dict:
    try:
        r = create_record(
            owner=body.owner,
            category=body.category,
            name=body.name,
            data=body.data,
            kind=body.kind,
            source_canonical_id=body.source_canonical_id,
            provenance=body.provenance,
        )
        return asdict(r)
    except (ValueError, PermissionError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@user_library_router.get("/supported-categories")
def get_supported_categories() -> dict:
    return {"supported_categories": sorted(SUPPORTED_CATEGORIES)}


@user_library_router.post("/write-protection-test")
def write_protection_test(canonical_record_id: str = Query(...)) -> dict:
    """Demonstrate canonical write-protection — always returns REJECTED."""
    return attempt_canonical_edit(canonical_record_id)


@user_library_router.get("/{record_id}")
def get_user_record(record_id: str) -> dict:
    r = get_record(record_id)
    if r is None:
        raise HTTPException(status_code=404, detail=f"Record '{record_id}' not found.")
    return asdict(r)


@user_library_router.put("/{record_id}")
def update_user_record(record_id: str, body: RecordUpdateBody) -> dict:
    updates = {k: v for k, v in body.model_dump().items() if v is not None}
    try:
        r = update_record(record_id, **updates)
        return asdict(r)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@user_library_router.delete("/{record_id}")
def delete_user_record(record_id: str) -> dict:
    ok = delete_record(record_id)
    if not ok:
        raise HTTPException(status_code=404, detail=f"Record '{record_id}' not found.")
    return {"deleted": True, "record_id": record_id}


# ---------------------------------------------------------------------------
# Structured import
# ---------------------------------------------------------------------------

class ImportBody(BaseModel):
    content: str
    fmt: str = "json"
    category: str
    owner: str = "USER"
    commit: bool = False


@user_library_router.post("/import")
def import_records(body: ImportBody) -> dict:
    preview = parse_and_validate(
        content=body.content,
        fmt=body.fmt,
        category=body.category,
        owner=body.owner,
    )
    result = {
        "total_rows": preview.total_rows,
        "valid_rows": preview.valid_rows,
        "invalid_rows": preview.invalid_rows,
        "parse_error": preview.parse_error,
        "rows": [
            {
                "row_index": r.row_index,
                "valid": r.valid,
                "errors": r.errors,
                "name": r.raw.get("name", ""),
            }
            for r in preview.rows
        ],
        "committed": False,
        "committed_ids": [],
    }
    if body.commit:
        if preview.parse_error:
            raise HTTPException(
                status_code=400,
                detail=f"Cannot commit: parse error: {preview.parse_error}",
            )
        if preview.invalid_rows > 0 and preview.valid_rows == 0:
            raise HTTPException(
                status_code=422,
                detail="No valid rows to commit.",
            )
        committed = commit_import(preview, category=body.category, owner=body.owner)
        result["committed"] = True
        result["committed_ids"] = committed.committed_ids
    return result


# ---------------------------------------------------------------------------
# Structured export
# ---------------------------------------------------------------------------

@user_library_router.get("/export")
def export_user_records(
    fmt: str = Query(default="json"),
    owner: str | None = Query(default=None),
    category: str | None = Query(default=None),
    only_valid: bool = Query(default=True),
) -> Response:
    try:
        content = export_records(
            fmt=fmt, owner=owner, category=category, only_valid=only_valid
        )
    except (ValueError, ImportError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    media_map = {
        "json": "application/json",
        "csv": "text/csv",
        "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    }
    media_type = media_map.get(fmt.lower(), "application/octet-stream")
    return Response(content=content, media_type=media_type)


# ---------------------------------------------------------------------------
# Traceability
# ---------------------------------------------------------------------------

class TraceCreateBody(BaseModel):
    workflow_id: str
    step: str
    library_type: str
    record_id: str
    revision: str
    source: str
    provenance: str
    value_used: dict[str, Any] = Field(default_factory=dict)
    metadata: dict[str, Any] = Field(default_factory=dict)


@trace_router.post("/")
def create_trace(body: TraceCreateBody) -> dict:
    t = record_usage(**body.model_dump())
    return asdict(t)


@trace_router.get("/")
def list_all_traces(workflow_id: str | None = Query(default=None)) -> dict:
    if workflow_id:
        traces = get_traces_for_workflow(workflow_id)
    else:
        traces = list_traces()
    return {
        "total": len(traces),
        "workflow_id_filter": workflow_id,
        "traces": [asdict(t) for t in traces],
    }


@trace_router.get("/{trace_id}")
def get_trace_detail(trace_id: str) -> dict:
    t = get_trace(trace_id)
    if t is None:
        raise HTTPException(status_code=404, detail=f"Trace '{trace_id}' not found.")
    return asdict(t)
