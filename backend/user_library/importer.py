"""
Structured Library Import — Phase S/T.

LIBRARY_STRUCTURED_IMPORT_READY=YES
LIBRARY_IMPORT_VALIDATION_READY=YES

Workflow: UPLOAD → PARSE → VALIDATE → PREVIEW → ERROR REPORT → COMMIT

Supported formats: CSV, XLSX (optional), JSON
Invalid data is never committed.
"""

from __future__ import annotations

import csv
import io
import json
from dataclasses import dataclass, field
from typing import Any

from backend.user_library.store import SUPPORTED_CATEGORIES, _validate, create_record


@dataclass
class ImportRow:
    row_index: int
    raw: dict[str, Any]
    errors: list[str] = field(default_factory=list)
    valid: bool = True


@dataclass
class ImportPreview:
    total_rows: int
    valid_rows: int
    invalid_rows: int
    rows: list[ImportRow]
    committed: bool = False
    committed_ids: list[str] = field(default_factory=list)
    parse_error: str | None = None


def _parse_csv(content: str) -> list[dict[str, Any]]:
    reader = csv.DictReader(io.StringIO(content))
    return [dict(row) for row in reader]


def _parse_json(content: str) -> list[dict[str, Any]]:
    data = json.loads(content)
    if isinstance(data, list):
        return data
    if isinstance(data, dict) and "records" in data:
        return data["records"]
    raise ValueError("JSON must be a list or {'records': [...]}.")


def _parse_xlsx(content: bytes) -> list[dict[str, Any]]:
    try:
        import openpyxl  # optional dependency
        wb = openpyxl.load_workbook(io.BytesIO(content))
        ws = wb.active
        headers = [str(c.value) for c in next(ws.iter_rows(max_row=1))]
        rows = []
        for row in ws.iter_rows(min_row=2, values_only=True):
            rows.append(dict(zip(headers, row, strict=False)))
        return rows
    except ImportError as exc:
        raise ImportError(
            "openpyxl is required for XLSX import. "
            "Install it with: pip install openpyxl"
        ) from exc


def _validate_row(category: str, raw: dict, row_index: int) -> ImportRow:
    errors = _validate(category, raw)
    # Extra cross-field checks
    if "rate" in raw and "unit" not in raw:
        errors.append("'unit' is required when 'rate' is provided.")
    # Duplicate ID check within this batch is handled at preview level
    return ImportRow(row_index=row_index, raw=raw, errors=errors, valid=not bool(errors))


def parse_and_validate(
    *,
    content: str | bytes,
    fmt: str,
    category: str,
    owner: str,
) -> ImportPreview:
    """Parse and validate without committing."""
    cat_lower = category.lower()
    if cat_lower not in SUPPORTED_CATEGORIES:
        return ImportPreview(
            total_rows=0,
            valid_rows=0,
            invalid_rows=0,
            rows=[],
            parse_error=f"Unsupported category '{category}'.",
        )
    try:
        if fmt.lower() == "csv":
            raw_rows = _parse_csv(content if isinstance(content, str) else content.decode())
        elif fmt.lower() == "json":
            raw_rows = _parse_json(content if isinstance(content, str) else content.decode())
        elif fmt.lower() == "xlsx":
            raw_rows = _parse_xlsx(content if isinstance(content, bytes) else content.encode())
        else:
            return ImportPreview(
                total_rows=0,
                valid_rows=0,
                invalid_rows=0,
                rows=[],
                parse_error=f"Unsupported format '{fmt}'. Use csv, json, or xlsx.",
            )
    except Exception as exc:  # noqa: BLE001
        return ImportPreview(
            total_rows=0,
            valid_rows=0,
            invalid_rows=0,
            rows=[],
            parse_error=str(exc),
        )

    # Check for duplicate IDs within the batch
    seen_names: set[str] = set()
    rows: list[ImportRow] = []
    for idx, raw in enumerate(raw_rows):
        row = _validate_row(cat_lower, raw, row_index=idx + 1)
        name = str(raw.get("name", ""))
        if name and name in seen_names:
            row.errors.append(f"Duplicate name '{name}' in import batch (row {idx + 1}).")
            row.valid = False
        elif name:
            seen_names.add(name)
        rows.append(row)

    valid = [r for r in rows if r.valid]
    invalid = [r for r in rows if not r.valid]
    return ImportPreview(
        total_rows=len(rows),
        valid_rows=len(valid),
        invalid_rows=len(invalid),
        rows=rows,
    )


def commit_import(
    preview: ImportPreview,
    *,
    category: str,
    owner: str,
) -> ImportPreview:
    """Commit only valid rows from a preview. Invalid rows are never stored."""
    if preview.parse_error:
        raise ValueError(f"Cannot commit: parse error: {preview.parse_error}")
    committed_ids: list[str] = []
    for row in preview.rows:
        if row.valid:
            rec = create_record(
                owner=owner,
                category=category,
                name=str(row.raw.get("name", f"imported-row-{row.row_index}")),
                data=row.raw,
                provenance=f"IMPORTED_{owner.upper()}",
            )
            committed_ids.append(rec.record_id)
    preview.committed = True
    preview.committed_ids = committed_ids
    return preview
