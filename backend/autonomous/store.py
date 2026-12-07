"""
Autonomous Workflow persistence — SQLite-backed store.

AUTONOMOUS_WORKFLOW_SURVIVES_RESTART=YES
Safety invariants are re-enforced on every load.
"""

from __future__ import annotations

import dataclasses
import json
import sqlite3
from pathlib import Path

from .models import AutonomousWorkflowResult

_DB_PATH = Path("data/autonomous_workflows.db")

_DDL = """
CREATE TABLE IF NOT EXISTS autonomous_workflow_results (
    request_id TEXT PRIMARY KEY,
    result_json TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
"""


def _get_conn() -> sqlite3.Connection:
    _DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(_DB_PATH))
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute(_DDL)
    conn.commit()
    return conn


def _enforce_safety(d: dict) -> dict:
    """Re-enforce safety invariants on deserialised result — never overridable."""
    d["autonomous_workflow_can_approve_production"] = False
    d["nc_program_can_dispatch_cnc"] = False
    d["real_machine_write_enabled"] = False
    d["production_ready"] = False
    if "decision_package" in d and d["decision_package"]:
        dp = d["decision_package"]
        dp["autonomous_workflow_can_approve_production"] = False
        dp["nc_program_can_dispatch_cnc"] = False
        dp["real_machine_write_enabled"] = False
        dp["production_ready"] = False
    return d


def save_result(result: AutonomousWorkflowResult) -> None:
    d = dataclasses.asdict(result)
    _enforce_safety(d)
    with _get_conn() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO autonomous_workflow_results (request_id, result_json) "
            "VALUES (?, ?)",
            (result.request_id, json.dumps(d)),
        )


def load_result(request_id: str) -> dict | None:
    with _get_conn() as conn:
        row = conn.execute(
            "SELECT result_json FROM autonomous_workflow_results WHERE request_id = ?",
            (request_id,),
        ).fetchone()
    if row is None:
        return None
    d = json.loads(row[0])
    return _enforce_safety(d)


def list_results(limit: int = 50) -> list[dict]:
    with _get_conn() as conn:
        rows = conn.execute(
            "SELECT result_json FROM autonomous_workflow_results "
            "ORDER BY created_at DESC LIMIT ?",
            (limit,),
        ).fetchall()
    return [_enforce_safety(json.loads(r[0])) for r in rows]
