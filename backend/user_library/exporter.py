"""
Structured Library Export — Phase U.

LIBRARY_STRUCTURED_EXPORT_READY=YES

Supported formats: CSV, JSON, XLSX (optional)
Supports filtered export by owner, category, validation_status.
"""

from __future__ import annotations

import csv
import io
import json
from dataclasses import asdict
from typing import Any

from backend.user_library.store import list_records


def export_records(
    *,
    fmt: str,
    owner: str | None = None,
    category: str | None = None,
    only_valid: bool = True,
) -> bytes:
    records = list_records(owner=owner, category=category)
    if only_valid:
        records = [r for r in records if r.validation_status == "VALIDATED"]

    rows: list[dict[str, Any]] = []
    for r in records:
        d = asdict(r)
        # Flatten data dict fields to top-level for tabular formats
        d.update(d.pop("data", {}))
        d.pop("validation_errors", None)
        rows.append(d)

    fmt_lower = fmt.lower()
    if fmt_lower == "json":
        return json.dumps({"total": len(rows), "records": rows}, indent=2).encode()
    elif fmt_lower == "csv":
        if not rows:
            return b""
        buf = io.StringIO()
        writer = csv.DictWriter(buf, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
        return buf.getvalue().encode()
    elif fmt_lower == "xlsx":
        try:
            import openpyxl
            wb = openpyxl.Workbook()
            ws = wb.active
            if rows:
                ws.append(list(rows[0].keys()))
                for row in rows:
                    ws.append(list(row.values()))
            buf = io.BytesIO()
            wb.save(buf)
            return buf.getvalue()
        except ImportError as exc:
            raise ImportError(
                "openpyxl is required for XLSX export. "
                "Install it with: pip install openpyxl"
            ) from exc
    else:
        raise ValueError(f"Unsupported format '{fmt}'. Use csv, json, or xlsx.")
