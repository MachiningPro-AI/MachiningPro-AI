"""File format support capability API — Phase AW.

Provides a single canonical endpoint that the frontend uses to show
supported / partial / unsupported formats.  The backend registry is the
single source of truth; the frontend must not duplicate the table.

Phase AX import-error UX is also served here so that any consumer
(frontend, CLI, acceptance runner) gets the same user-facing messages.
"""

from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel

from backend.interoperability.file_format_capability import (
    get_capability_api_response,
    get_format_ux_summary,
)

router = APIRouter(prefix="/api/file-support", tags=["file-support"])


class FormatUxRequest(BaseModel):
    extension: str


@router.get("/capabilities")
def file_support_capabilities() -> dict:
    """Return the full format capability registry.

    Groups:
      supported  — formats with import_status=SUPPORTED
      partial    — formats with import_status=PARTIAL (not shown as SUPPORTED)
      unsupported — formats with explicit reasons and upgrade paths
    """
    return get_capability_api_response()


@router.get("/format/{extension}")
def format_ux_summary(extension: str) -> dict:
    """Return UX summary for a file extension.

    extension: URL-encoded extension without the dot, e.g. 'step', 'dxf', 'dwg'
    """
    ext = f".{extension.lower().lstrip('.')}"
    return get_format_ux_summary(ext)
