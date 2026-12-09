"""
Library Usage Traceability — Phase V.

LIBRARY_USAGE_TRACEABILITY_READY=YES

When Manufacturing Analysis uses library data, traceability records retain:
  LIBRARY_TYPE, RECORD_ID, REVISION, SOURCE, PROVENANCE
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any


@dataclass
class LibraryUsageTrace:
    trace_id: str
    workflow_id: str         # NC job / analysis session ID
    step: str                # e.g. "CUTTING_DATA_LOOKUP", "TOOL_SELECTION"

    library_type: str        # e.g. "CUTTING_DATA", "MACHINES"
    record_id: str
    revision: str            # version/revision of the record at time of use
    source: str
    provenance: str

    value_used: dict[str, Any] = field(default_factory=dict)
    timestamp: str = field(default_factory=lambda: datetime.utcnow().isoformat())
    metadata: dict[str, Any] = field(default_factory=dict)


_TRACE_STORE: dict[str, LibraryUsageTrace] = {}


def record_usage(
    *,
    workflow_id: str,
    step: str,
    library_type: str,
    record_id: str,
    revision: str,
    source: str,
    provenance: str,
    value_used: dict[str, Any] | None = None,
    metadata: dict[str, Any] | None = None,
) -> LibraryUsageTrace:
    trace_id = f"TRACE-{uuid.uuid4().hex[:10].upper()}"
    t = LibraryUsageTrace(
        trace_id=trace_id,
        workflow_id=workflow_id,
        step=step,
        library_type=library_type,
        record_id=record_id,
        revision=revision,
        source=source,
        provenance=provenance,
        value_used=value_used or {},
        metadata=metadata or {},
    )
    _TRACE_STORE[trace_id] = t
    return t


def get_traces_for_workflow(workflow_id: str) -> list[LibraryUsageTrace]:
    return [t for t in _TRACE_STORE.values() if t.workflow_id == workflow_id]


def get_trace(trace_id: str) -> LibraryUsageTrace | None:
    return _TRACE_STORE.get(trace_id)


def list_traces() -> list[LibraryUsageTrace]:
    return list(_TRACE_STORE.values())
