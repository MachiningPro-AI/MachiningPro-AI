"""
Full Analysis SQLite persistence store.

Saves FullAnalysisResult as JSON in data/full_analysis_results.db.
Uses same data directory pattern as AutoCam store.

PERSISTENCE_FAILURE_POLICY=FAIL_CLOSED
ARBITRARY_OBJECT_DESERIALIZATION=NO
SAFETY_INVARIANTS_PRESERVED_ON_RELOAD=YES
"""

from __future__ import annotations

import dataclasses
import json
import logging
import os
import sqlite3
import threading
from datetime import UTC, datetime
from pathlib import Path

from .models import (
    FullAnalysisRequest,
    FullAnalysisResult,
    FullAnalysisStage,
    StageResult,
    StageStatus,
)

logger = logging.getLogger(__name__)

_DATA_DIR = Path(os.getenv("MACHININGPRO_DATA_DIR", "data"))

_SCHEMA = """
    CREATE TABLE IF NOT EXISTS full_analysis_results (
        request_id  TEXT PRIMARY KEY,
        created_at  TEXT NOT NULL,
        overall_status TEXT NOT NULL,
        result_json TEXT NOT NULL
    );
    CREATE INDEX IF NOT EXISTS idx_fa_created
        ON full_analysis_results(created_at);
"""

_lock = threading.Lock()
_conn: sqlite3.Connection | None = None


def _get_conn() -> sqlite3.Connection:
    global _conn
    if _conn is None:
        db_path = _DATA_DIR / "full_analysis_results.db"
        db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(db_path), check_same_thread=False)
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA synchronous=NORMAL")
        conn.executescript(_SCHEMA)
        conn.commit()
        _conn = conn
        logger.info("FullAnalysisStore initialised at %s", db_path)
    return _conn


def _set_conn(conn: sqlite3.Connection) -> None:
    """Inject a test connection — used only in tests."""
    global _conn
    _conn = conn
    conn.executescript(_SCHEMA)
    conn.commit()


def _result_to_json(result: FullAnalysisResult) -> str:
    def default(obj: object) -> object:
        if dataclasses.is_dataclass(obj) and not isinstance(obj, type):
            return dataclasses.asdict(obj)  # type: ignore[arg-type]
        return str(obj)

    return json.dumps(dataclasses.asdict(result), default=default)


def _result_from_json(data: str) -> FullAnalysisResult:
    raw = json.loads(data)

    # Reconstruct request
    req_raw = raw.get("request", {})
    request = FullAnalysisRequest(
        file_ref=req_raw.get("file_ref", ""),
        material_id=req_raw.get("material_id"),
        machine_id=req_raw.get("machine_id"),
        quality_mode=req_raw.get("quality_mode", "BALANCED"),
        post_profile_id=req_raw.get("post_profile_id", "GENERIC_ISO_TEST_v1"),
        features=req_raw.get("features", []),
        stock_bbox=req_raw.get("stock_bbox"),
        request_id=req_raw.get("request_id", ""),
    )

    # Reconstruct stages
    stages: list[StageResult] = []
    for s in raw.get("stages", []):
        try:
            stages.append(StageResult(
                stage=FullAnalysisStage(s["stage"]),
                status=StageStatus(s["status"]),
                duration_ms=s.get("duration_ms", 0.0),
                inputs=s.get("inputs", {}),
                outputs=s.get("outputs", {}),
                warnings=s.get("warnings", []),
                errors=s.get("errors", []),
                missing_inputs=s.get("missing_inputs", []),
                blockers=s.get("blockers", []),
                method=s.get("method", ""),
                fidelity=s.get("fidelity", ""),
                provenance=s.get("provenance", ""),
            ))
        except (KeyError, ValueError):
            pass

    result = FullAnalysisResult(
        request_id=raw.get("request_id", ""),
        request=request,
        stages=stages,
        overall_status=raw.get("overall_status", "PENDING"),
        total_duration_ms=raw.get("total_duration_ms", 0.0),
        nc_program_text=raw.get("nc_program_text"),
        nc_program_line_count=raw.get("nc_program_line_count", 0),
        roundtrip_status=raw.get("roundtrip_status", "NOT_PERFORMED"),
        roundtrip_max_deviation_mm=raw.get("roundtrip_max_deviation_mm"),
        roundtrip_mean_deviation_mm=raw.get("roundtrip_mean_deviation_mm"),
        roundtrip_rms_deviation_mm=raw.get("roundtrip_rms_deviation_mm"),
        roundtrip_feed_mismatch_count=raw.get("roundtrip_feed_mismatch_count", 0),
        roundtrip_tool_mismatch_count=raw.get("roundtrip_tool_mismatch_count", 0),
        roundtrip_wcs_mismatch_count=raw.get("roundtrip_wcs_mismatch_count", 0),
        roundtrip_motion_type_mismatch_count=raw.get("roundtrip_motion_type_mismatch_count", 0),
        roundtrip_arc_mismatch_count=raw.get("roundtrip_arc_mismatch_count", 0),
        roundtrip_parser_status=raw.get("roundtrip_parser_status", "NOT_PERFORMED"),
        blockers=raw.get("blockers", []),
        warnings=raw.get("warnings", []),
    )
    # Re-enforce safety invariants on reload
    result.full_auto_analysis_can_approve_production = False
    result.full_auto_analysis_can_release_production = False
    result.full_auto_analysis_can_dispatch_cnc = False
    result.nc_program_can_dispatch_cnc = False
    result.nc_program_production_release = False
    result.real_machine_write_enabled = False
    result.auto_approval_added = False
    result.is_engineering_preview = True
    return result


def save_result(result: FullAnalysisResult) -> None:
    with _lock:
        conn = _get_conn()
        payload = _result_to_json(result)
        created_at = datetime.now(UTC).isoformat()
        conn.execute(
            """
            INSERT OR REPLACE INTO full_analysis_results
                (request_id, created_at, overall_status, result_json)
            VALUES (?, ?, ?, ?)
            """,
            (result.request_id, created_at, result.overall_status, payload),
        )
        conn.commit()


def load_result(request_id: str) -> FullAnalysisResult | None:
    with _lock:
        conn = _get_conn()
        row = conn.execute(
            "SELECT result_json FROM full_analysis_results WHERE request_id = ?",
            (request_id,),
        ).fetchone()
    if row is None:
        return None
    try:
        return _result_from_json(row[0])
    except Exception as exc:
        logger.error("Failed to deserialise FullAnalysisResult %s: %s", request_id, exc)
        return None


def list_results(limit: int = 20) -> list[dict]:
    with _lock:
        conn = _get_conn()
        rows = conn.execute(
            """
            SELECT request_id, created_at, overall_status
            FROM full_analysis_results
            ORDER BY created_at DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
    return [
        {"request_id": r[0], "created_at": r[1], "overall_status": r[2]}
        for r in rows
    ]
