"""Universal Engineering Import API (UNIVERSAL_IMPORT_02).

Single authenticated POST endpoint that accepts any supported engineering file,
runs the built-in universal adapter registry (created in UNIVERSAL_IMPORT_01),
and returns structured format metadata as JSON.

No cloud conversion. No paid API. All processing local. Fail-closed.

Endpoint: POST /api/import
Returns:  200 with ImportResponse JSON on any recognized/parseable file.
          422 if the file is empty or exceeds MAX_IMPORT_BYTES.

The endpoint deliberately does NOT replicate the drawing-analysis pipeline
(/api/drawings). PDF files that need full drawing analysis should still be
submitted to /api/drawings. This endpoint provides format detection and
Level 0–1 metadata for ALL supported formats.
"""

from __future__ import annotations

import math
import os
import re
import tempfile
import threading
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, File, Header, HTTPException, UploadFile
from fastapi.responses import Response

from backend.api.auth import verify_token
from backend.api.dxf_render import png_to_single_page_pdf, render_dxf_to_png
from backend.interoperability.adapters._base import ContentSniffer
from backend.interoperability.adapters.registry_helpers import build_default_adapter_registry
from backend.interoperability.enums import FormatFamily, NormalizationStatus
from backend.interoperability.models import EngineeringSource, FormatDescriptor

router = APIRouter(prefix="/api/import", tags=["engineering-import"])

MAX_IMPORT_BYTES = 64 * 1024 * 1024  # 64 MB

# ---------------------------------------------------------------------------
# Extension → (format_id, family) mapping – mirrors the backend registry
# ---------------------------------------------------------------------------

_EXT_TO_FORMAT: dict[str, tuple[str, str]] = {
    "pdf":    ("PDF", "DOCUMENT"),
    "png":    ("RASTER-IMAGE", "IMAGE"),
    "jpg":    ("RASTER-IMAGE", "IMAGE"),
    "jpeg":   ("RASTER-IMAGE", "IMAGE"),
    "tif":    ("RASTER-IMAGE", "IMAGE"),
    "tiff":   ("RASTER-IMAGE", "IMAGE"),
    "bmp":    ("RASTER-IMAGE", "IMAGE"),
    "svg":    ("SVG",          "IMAGE"),
    "dxf":    ("DXF",          "DRAWING"),
    "step":   ("STEP-GENERIC", "NEUTRAL_EXCHANGE"),
    "stp":    ("STEP-GENERIC", "NEUTRAL_EXCHANGE"),
    "iges":   ("IGES",         "NEUTRAL_EXCHANGE"),
    "igs":    ("IGES",         "NEUTRAL_EXCHANGE"),
    "stl":    ("STL",          "MESH"),
    "obj":    ("OBJ",          "MESH"),
    "3mf":    ("3MF",          "MESH"),
    "nc":     ("NC-GCODE",     "NC"),
    "gcode":  ("NC-GCODE",     "NC"),
    "tap":    ("NC-GCODE",     "NC"),
    "g":      ("NC-GCODE",     "NC"),
    "cnc":    ("NC-GCODE",     "NC"),
    "ngc":    ("NC-GCODE",     "NC"),
    "mpf":    ("NC-GCODE",     "NC"),
}

_FAMILY_LABELS: dict[str, str] = {
    "NEUTRAL_EXCHANGE": "CAD Neutral Exchange",
    "CAD":              "CAD Geometry",
    "NATIVE_CAD":       "Native CAD (proprietary)",
    "MESH":             "Mesh Geometry",
    "NC":               "NC / G-code Program",
    "DRAWING":          "2D Engineering Drawing",
    "IMAGE":            "Raster / Vector Image",
    "DOCUMENT":         "Engineering Document",
    "UNKNOWN":          "Unknown",
}

# ---------------------------------------------------------------------------
# STEP tessellation (gmsh) — local only, no cloud, no paid API (HARD RULE 03)
# ---------------------------------------------------------------------------

# Serialize all gmsh calls: gmsh has global process state.  Concurrent callers
# (e.g. two simultaneous /api/import requests) must not interleave gmsh calls.
_GMSH_TESSELLATE_LOCK = threading.Lock()

# Sentinel returned by _tessellate_brep when gmsh/OCC produces non-finite coordinates.
# Not a valid mesh dict; callers must check "_nonfinite_coordinates" and treat as a
# structured failure rather than a successful tessellation.
_NONFINITE_MESH_SENTINEL: dict[str, Any] = {"_nonfinite_coordinates": True}


def _tessellate_brep(data: bytes, suffix: str) -> dict[str, Any] | None:
    """Tessellate B-Rep geometry (STEP or IGES) with gmsh + OpenCASCADE.

    Returns a browser-safe preview_mesh dict, or None on any failure.
    TEMP_FILE_UNIQUE=YES, TEMP_FILE_CLEANUP=YES.
    Node tags are NOT assumed contiguous/zero-based.
    Only triangle elements (element type 2) are promoted to indices.

    ``suffix`` must be ".step"/".stp" for STEP or ".igs"/".iges" for IGES.
    gmsh derives the CAD kernel from the file extension.

    face_groups: list of {entity_tag, tri_start, tri_count} mapping OCC 2-D
    entity tags (real B-Rep face IDs from the CAD kernel) to triangle ranges in
    the flat indices array.  PROVENANCE=OCC_ENTITY_TAG.

    Thread-safety: acquires _GMSH_TESSELLATE_LOCK for the entire gmsh session.
    Cleanup uses gmsh.clear(), NOT gmsh.finalize()/initialize().  On Linux,
    gmsh.finalize() called from a uvicorn worker thread raises a BaseException
    (e.g. SystemExit from gmsh's C++ atexit handlers), which propagates past
    ``except Exception`` and crashes the worker process, causing Render to return
    plain-text 500 for all subsequent requests.  gmsh.clear() resets model state
    safely from any thread — the same pattern used by gmsh_step_parser (KL-69).
    """
    try:
        import gmsh  # noqa: PLC0415
    except (ImportError, OSError):
        # OSError: gmsh's C library (libGLU.so.1 etc.) is not installed on this host.
        return None

    tmp_path: str | None = None
    with _GMSH_TESSELLATE_LOCK:
        try:
            with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as f:
                f.write(data)
                tmp_path = f.name

            if not gmsh.isInitialized():
                gmsh.initialize(["-v", "0"], interruptible=False)
            try:
                gmsh.clear()
                gmsh.option.setNumber("General.Verbosity", 0)
                gmsh.open(tmp_path)
                gmsh.model.mesh.generate(2)

                node_tags, coords, _ = gmsh.model.mesh.getNodes()
                if len(node_tags) == 0:
                    return None

                tag_to_idx: dict[int, int] = {int(t): i for i, t in enumerate(node_tags)}

                # Build indices per OCC 2-D entity so we can emit face_groups.
                # Iterating per-entity preserves the entity→triangle mapping.
                indices: list[int] = []
                face_groups: list[dict[str, int]] = []
                entities_2d = gmsh.model.getEntities(dim=2)
                if entities_2d:
                    for _dim, entity_tag in entities_2d:
                        tri_start = len(indices) // 3
                        try:
                            etypes, _etags, enodes_list = gmsh.model.mesh.getElements(
                                dim=2, tag=entity_tag
                            )
                        except Exception:  # noqa: BLE001
                            continue
                        for _etype, enodes in zip(etypes, enodes_list):  # noqa: B905
                            nodes_per = len(enodes) // max(len(enodes) // 3, 1)
                            if nodes_per == 3:
                                count = len(enodes) // 3
                                for i in range(count):
                                    t = enodes[i * 3 : (i + 1) * 3]
                                    indices.extend([
                                        tag_to_idx[int(t[0])],
                                        tag_to_idx[int(t[1])],
                                        tag_to_idx[int(t[2])],
                                    ])
                        tri_end = len(indices) // 3
                        if tri_end > tri_start:
                            face_groups.append({
                                "entity_tag": int(entity_tag),
                                "tri_start": tri_start,
                                "tri_count": tri_end - tri_start,
                            })
                else:
                    # Fallback: global element fetch (no entity grouping)
                    elem_types, elem_tags_list, elem_node_tags = gmsh.model.mesh.getElements(dim=2)
                    for _etype, etags, enodes in zip(  # noqa: B905
                        elem_types, elem_tags_list, elem_node_tags
                    ):
                        nodes_per = len(enodes) // max(len(etags), 1)
                        if nodes_per == 3:
                            for i in range(len(etags)):
                                t = enodes[i * 3 : (i + 1) * 3]
                                indices.extend([
                                    tag_to_idx[int(t[0])],
                                    tag_to_idx[int(t[1])],
                                    tag_to_idx[int(t[2])],
                                ])

                if not indices:
                    return None

                xs = coords[0::3]
                ys = coords[1::3]
                zs = coords[2::3]

                # Non-finite coordinate guard: gmsh/OCC tessellation of degenerate
                # IGES surface geometry can produce NaN or Inf.  JSONResponse with
                # allow_nan=False would raise ValueError and return HTTP 500.
                # Return the sentinel so the caller can record a structured warning
                # and serve preview_mesh=None without crashing.
                if not all(math.isfinite(c) for c in coords):
                    return _NONFINITE_MESH_SENTINEL

                return {
                    "positions": [float(c) for c in coords],
                    "indices": indices,
                    "bounding_box": {
                        "min": [float(min(xs)), float(min(ys)), float(min(zs))],
                        "max": [float(max(xs)), float(max(ys)), float(max(zs))],
                    },
                    "vertex_count": len(node_tags),
                    "triangle_count": len(indices) // 3,
                    "face_groups": face_groups,  # OCC entity tag → triangle range
                }
            finally:
                # gmsh.clear() resets model state safely from any thread.
                # Do NOT call gmsh.finalize() here: on Linux it raises a
                # BaseException from worker threads, crashing the uvicorn worker.
                try:
                    gmsh.clear()
                except BaseException:  # noqa: BLE001
                    pass
        except BaseException:  # noqa: BLE001
            return None
        finally:
            if tmp_path:
                try:
                    os.unlink(tmp_path)
                except OSError:
                    pass


def _tessellate_step(data: bytes) -> dict[str, Any] | None:
    return _tessellate_brep(data, ".step")


def _tessellate_iges(data: bytes) -> dict[str, Any] | None:
    return _tessellate_brep(data, ".igs")


# ---------------------------------------------------------------------------
# Auth helper (same pattern as drawing_analysis.py)
# ---------------------------------------------------------------------------

def require_user(authorization: str | None = Header(default=None)) -> dict[str, Any]:
    """Bearer token from the existing login; fails closed with 401."""
    scheme, _, token = (authorization or "").partition(" ")
    payload = (
        verify_token(token.strip())
        if scheme.lower() == "bearer" and token.strip()
        else None
    )
    if payload is None:
        raise HTTPException(401, detail={"error_code": "UNAUTHENTICATED"})
    return payload


# ---------------------------------------------------------------------------
# Lazily built registry (one instance per process lifetime)
# ---------------------------------------------------------------------------

_registry = None


def _get_registry():
    global _registry  # noqa: PLW0603
    if _registry is None:
        _registry = build_default_adapter_registry()
    return _registry


# ---------------------------------------------------------------------------
# Format detection helpers
# ---------------------------------------------------------------------------

def _ext(filename: str | None) -> str:
    """Return lowercase extension without the leading dot, or empty string."""
    if not filename:
        return ""
    return filename.rsplit(".", 1)[-1].lower() if "." in filename else ""


def _detect_format_id(header: bytes, filename: str | None) -> tuple[str, str]:
    """Return (format_id, family_str) using ContentSniffer then extension."""
    sniffed = ContentSniffer.sniff(header)
    if sniffed:
        if sniffed.startswith("STEP-"):
            return sniffed, "NEUTRAL_EXCHANGE"
        if sniffed in ("DXF", "DXF-BINARY"):
            return sniffed, "DRAWING"
        if sniffed == "IGES":
            return "IGES", "NEUTRAL_EXCHANGE"
        return sniffed, "UNKNOWN"
    ext = _ext(filename)
    if ext in _EXT_TO_FORMAT:
        return _EXT_TO_FORMAT[ext]
    return "UNKNOWN", "UNKNOWN"


def _minimal_descriptor(format_id: str, family_str: str) -> FormatDescriptor:
    """Build a minimal FormatDescriptor sufficient for ingest."""
    try:
        family = FormatFamily(family_str)
    except ValueError:
        family = FormatFamily.UNKNOWN
    return FormatDescriptor(
        format_id=format_id,
        canonical_name=format_id,
        family=family,
    )


# ---------------------------------------------------------------------------
# Endpoint
# ---------------------------------------------------------------------------

@router.post("")
def import_file(
    file: UploadFile = File(...),  # noqa: B008
    _user: dict[str, Any] = Depends(require_user),  # noqa: B008
) -> dict[str, Any]:
    """Detect format and parse an engineering file to Level 0–1.

    Returns structured JSON with format_id, format_family, import_status,
    capability_level, entity_count, and format-specific metadata extracted
    by the universal adapter registry.

    Never returns raw parser errors or file content to the caller.
    """
    data = file.file.read(MAX_IMPORT_BYTES + 1)
    if not data:
        raise HTTPException(422, detail={"error_code": "EMPTY_FILE"})
    if len(data) > MAX_IMPORT_BYTES:
        raise HTTPException(413, detail={"error_code": "FILE_TOO_LARGE"})

    filename = file.filename or "upload"
    format_id, family_str = _detect_format_id(data[:512], filename)

    # Look up an adapter from the registry
    registry = _get_registry()
    source = EngineeringSource(
        source_id=f"import::{filename}",
        source_format_id=format_id if format_id != "UNKNOWN" else None,
        file_name=filename,
    )
    descriptor = _minimal_descriptor(format_id, family_str)
    adapters = registry.find_by_format(format_id)

    if not adapters:
        # Format not in registry — return a recognized-but-unsupported response
        return {
            "file_name": filename,
            "format_id": format_id,
            "format_family": family_str,
            "format_family_label": _FAMILY_LABELS.get(family_str, family_str),
            "import_status": "UNRECOGNIZED",
            "capability_level": "LEVEL_0_RECOGNIZED",
            "entity_count": 0,
            "metadata": {},
        }

    adapter = adapters[0]

    # Write bytes to a temp file so ingest_file can read them
    try:
        with tempfile.NamedTemporaryFile(
            delete=False,
            suffix=f".{_ext(filename) or 'bin'}",
        ) as tmp:
            tmp.write(data)
            tmp_path = Path(tmp.name)
        document = adapter.ingest_file(source, descriptor, tmp_path)
    except Exception:  # noqa: BLE001
        return {
            "file_name": filename,
            "format_id": format_id,
            "format_family": family_str,
            "format_family_label": _FAMILY_LABELS.get(family_str, family_str),
            "import_status": "PARSE_ERROR",
            "capability_level": "LEVEL_0_RECOGNIZED",
            "entity_count": 0,
            "metadata": {},
        }
    finally:
        try:
            tmp_path.unlink(missing_ok=True)
        except Exception:  # noqa: BLE001
            pass

    # Map NormalizationStatus → import_status string
    status_map = {
        NormalizationStatus.SUCCESS: "SUCCESS",
        NormalizationStatus.PARTIAL: "PARTIAL_SUCCESS",
        NormalizationStatus.FAILED: "FAILED",
        NormalizationStatus.UNSUPPORTED: "UNSUPPORTED",
        NormalizationStatus.INSUFFICIENT_DATA: "RECOGNIZED_ONLY",
    }
    import_status = status_map.get(document.normalization_status, "UNKNOWN")

    # Collect entity metadata from the first (header) entity ref
    entity_meta: dict[str, Any] = {}
    if document.entity_refs:
        raw = document.entity_refs[0].metadata or {}
        # Convert all values to JSON-safe types; Decimal → float; dicts/lists skipped.
        for k, v in raw.items():
            if isinstance(v, (str, int, float, bool)) or v is None:
                entity_meta[k] = v
            else:
                # Try numeric coercion (handles Decimal)
                try:
                    entity_meta[k] = float(v)  # type: ignore[arg-type]
                except (TypeError, ValueError):
                    entity_meta[k] = str(v)

    # Promote format-reported entity count to top-level
    fidelity_src_count = (
        document.fidelity_report.source_entity_count
        if document.fidelity_report
        else None
    )
    display_entity_count = fidelity_src_count or len(document.entity_refs)
    if "entity_count" in entity_meta and isinstance(entity_meta["entity_count"], int):
        display_entity_count = int(entity_meta.pop("entity_count"))

    # --- Build CAD Import common response fields ---

    # units: scalar string in metadata
    units: str | None = entity_meta.pop("units", None) or entity_meta.pop("source_unit", None)

    # bounds: DXF stores xmin/xmax/ymin/ymax as scalars; IGES bounds not yet computed
    bounds: dict[str, float] | None = None
    if all(k in entity_meta for k in ("xmin", "xmax", "ymin", "ymax")):
        bounds = {
            "xmin": float(entity_meta.pop("xmin")),
            "xmax": float(entity_meta.pop("xmax")),
            "ymin": float(entity_meta.pop("ymin")),
            "ymax": float(entity_meta.pop("ymax")),
            "zmin": float(entity_meta.pop("zmin", 0.0)),
            "zmax": float(entity_meta.pop("zmax", 0.0)),
        }

    # entity_types: collect entity_* metadata keys (produced by DXF and IGES adapters)
    entity_types: dict[str, int] = {}
    for k in list(entity_meta.keys()):
        if k.startswith("entity_"):
            label = k[len("entity_"):].replace("_", " ").title()
            val = entity_meta.pop(k)
            if isinstance(val, (int, float)) and val > 0:
                entity_types[label] = int(val)

    # source_file_name: may appear in IGES metadata
    source_file_name: str | None = entity_meta.pop("source_file_name", None) or filename

    # unsupported_entities: comma-separated string in metadata → list
    unsupported_raw: str | None = entity_meta.pop("unsupported_entity_types", None) or \
        entity_meta.pop("unsupported_entities", None)
    unsupported_entities: list[str] = (
        [s.strip() for s in unsupported_raw.split(",") if s.strip()]
        if unsupported_raw
        else []
    )

    # warnings and errors from fidelity events
    fidelity_events_raw = document.fidelity_report.events if document.fidelity_report else []
    fidelity_events: list[dict[str, str]] = []
    warnings: list[str] = []
    errors: list[str] = []
    for e in fidelity_events_raw:
        cls = e.fidelity_class.value if hasattr(e, "fidelity_class") else str(e)
        desc = (
            (e.description[:300] if e.description else "")
            if hasattr(e, "description")
            else str(e)
        )
        fidelity_events.append({"class": cls, "description": desc})
        if cls in ("LOST", "UNSUPPORTED"):
            errors.append(desc)
        elif cls in ("PARTIALLY_PRESERVED", "INFERRED", "RECONSTRUCTED", "DOWNGRADED"):
            warnings.append(desc)

    from backend.interoperability.geometry import (
        CanonicalCurveType,
        CanonicalGeometry,
    )

    geom = document.geometry
    has_renderable_geometry = (
        isinstance(geom, CanonicalGeometry)
        and (len(geom.curves) > 0 or len(geom.surfaces) > 0)
    ) or (
        document.format_descriptor.family == FormatFamily.MESH
        and int(entity_meta.get("triangle_count") or 0) > 0
    )

    # geometry_summary: populate from CanonicalGeometry when present
    geometry_summary: dict[str, Any] = {}
    if isinstance(geom, CanonicalGeometry):
        standalone_pts = geom.metadata.get("standalone_points") or ()
        pt_count = len(standalone_pts)
        lines_count = sum(1 for c in geom.curves if c.curve_type == CanonicalCurveType.LINE)
        arcs_count = sum(1 for c in geom.curves if c.curve_type == CanonicalCurveType.ARC)
        circles_count = sum(1 for c in geom.curves if c.curve_type == CanonicalCurveType.CIRCLE)
        ellipses_count = sum(1 for c in geom.curves if c.curve_type == CanonicalCurveType.ELLIPSE)
        polylines_count = sum(1 for c in geom.curves if c.curve_type == CanonicalCurveType.POLYLINE)
        bsplines_count = sum(
            1 for c in geom.curves
            if c.curve_type in (CanonicalCurveType.BSPLINE, CanonicalCurveType.NURBS)
        )
        from backend.interoperability.geometry import CanonicalSurfaceType
        planes_count = sum(
            1 for s in geom.surfaces
            if s.surface_type == CanonicalSurfaceType.PLANE
        )
        parsed_count = len(geom.curves) + len(geom.surfaces) + pt_count
        unsupported_count = sum(1 for ev in fidelity_events if ev.get("class") == "UNSUPPORTED")
        total_for_ratio = parsed_count + unsupported_count
        parse_ratio = round(parsed_count / total_for_ratio, 4) if total_for_ratio > 0 else 1.0
        bb = geom.bounding_box
        if bb is not None:
            bounds_status = "PARTIAL" if unsupported_count > 0 else "COMPLETE"
        else:
            bounds_status = "UNAVAILABLE"
        dimensionality = "3D" if (
            bb is not None and (bb.min_point.z.value != 0 or bb.max_point.z.value != 0)
        ) else "2D"
        geometry_summary = {
            "parsed_geometry_count": parsed_count,
            "partial_geometry_count": 0,
            "unsupported_geometry_count": unsupported_count,
            "points": pt_count,
            "lines": lines_count,
            "arcs": arcs_count,
            "circles": circles_count,
            "ellipses": ellipses_count,
            "polylines": polylines_count,
            "bspline_curves": bsplines_count,
            "planes": planes_count,
            "surfaces": len(geom.surfaces),
            "bounds_status": bounds_status,
            "dimensionality": dimensionality,
            "geometry_parse_ratio": parse_ratio,
        }
        # Populate IGES bounds from bounding box when not already set from metadata.
        # Guard against non-finite values: IGES surfaces with degenerate geometry
        # can produce NaN/Inf bounding box coordinates that would crash JSONResponse.
        if bounds is None and bb is not None:
            _bb_candidate = {
                "xmin": float(bb.min_point.x.value),
                "xmax": float(bb.max_point.x.value),
                "ymin": float(bb.min_point.y.value),
                "ymax": float(bb.max_point.y.value),
                "zmin": float(bb.min_point.z.value),
                "zmax": float(bb.max_point.z.value),
            }
            if all(math.isfinite(v) for v in _bb_candidate.values()):
                bounds = _bb_candidate

    # B-Rep preview: local gmsh tessellation (STEP and IGES).
    # Attempted whenever the file reached at least Level 1 parsing (header
    # recognised + DATA section found).  The token adapter returns
    # "PARTIAL_SUCCESS" when pythonocc-core is absent; gmsh tessellates
    # directly from the raw bytes without a geometry kernel, so the condition
    # is relaxed to "not an outright parse failure."
    preview_mesh: dict[str, Any] | None = None
    _tess_nonfinite = False  # True when tessellation produced non-finite coordinates
    _can_tessellate = import_status not in ("FAILED", "UNRECOGNIZED", "PARSE_ERROR")
    if (
        document.format_descriptor.family == FormatFamily.NEUTRAL_EXCHANGE
        and _can_tessellate
    ):
        if format_id.startswith("STEP"):
            _raw_mesh = _tessellate_step(data)
        elif format_id == "IGES":
            _raw_mesh = _tessellate_iges(data)
        else:
            _raw_mesh = None

        if isinstance(_raw_mesh, dict) and _raw_mesh.get("_nonfinite_coordinates"):
            # Tessellation ran but produced NaN/Inf coords — discard the invalid mesh
            # and record a structured warning.  Valid B-Rep metadata is preserved.
            _tess_nonfinite = True
            fidelity_events.append({
                "class": "PREVIEW_MESH_NONFINITE_COORDINATES",
                "description": (
                    "PREVIEW_MESH_NONFINITE_COORDINATES: IGES geometry was imported, "
                    "but a reliable preview mesh could not be generated for part of the "
                    "surface geometry. B-Rep metadata and topology are preserved."
                ),
            })
        else:
            preview_mesh = _raw_mesh

        if preview_mesh is not None:
            has_renderable_geometry = True
        elif not _tess_nonfinite:
            fidelity_events.append({
                "class": "OPTIONAL_DEPENDENCY",
                "description": (
                    "3D preview mesh unavailable: gmsh/OpenGL system library not installed "
                    "on this host. B-Rep analysis metadata is still returned. "
                    "For full tessellation, deploy with libglu1-mesa installed."
                ),
            })

    # IGES-specific entity diagnostics (MUST 10, 11 — IGES robustness spec).
    iges_diagnostics: dict[str, Any] | None = None
    if format_id == "IGES":
        _skipped_pres = sum(
            1 for ev in fidelity_events
            if ev.get("class") in ("UNSUPPORTED", "PARTIALLY_PRESERVED")
            and any(kw in ev.get("description", "").lower()
                    for kw in ("presentation", "color", "annotation"))
        )
        _skipped_ann = sum(
            1 for ev in fidelity_events
            if ev.get("class") in ("UNSUPPORTED", "PARTIALLY_PRESERVED")
            and "annotation" in ev.get("description", "").lower()
        )
        _skipped_meta = sum(
            1 for ev in fidelity_events
            if ev.get("class") in ("UNSUPPORTED", "PARTIALLY_PRESERVED")
            and any(kw in ev.get("description", "").lower()
                    for kw in ("metadata", "property", "view", "associativity",
                               "subfigure", "drawing", "structural"))
        )
        _unsup_geom = sum(
            1 for ev in fidelity_events
            if ev.get("class") in ("UNSUPPORTED", "LOST")
            and not any(kw in ev.get("description", "").lower()
                        for kw in ("presentation", "annotation", "metadata", "color",
                                   "property", "view", "associativity",
                                   "subfigure", "drawing"))
        )
        _total_non_geom = _skipped_pres + _skipped_meta
        # Has ANY geometry: adapter-level (canonical curves/surfaces) OR tessellation mesh.
        # Files with parse errors may have no adapter geometry but still tessellate via gmsh.
        _adapter_has_geom = (
            isinstance(geom, CanonicalGeometry)
            and (len(geom.curves) + len(geom.surfaces)) > 0
        )
        _has_iges_mesh = preview_mesh is not None
        _any_geometry = _adapter_has_geom or _has_iges_mesh
        if not _any_geometry:
            _iges_status = "NO_RENDERABLE_GEOMETRY"
        elif _total_non_geom > 0 or _unsup_geom > 0:
            _iges_status = "PARTIAL"
        else:
            _iges_status = "COMPLETE"
        # Cyclic reference diagnostics derived from LOST fidelity events.
        _cyclic_events = [
            ev for ev in fidelity_events
            if ev.get("class") == "LOST"
            and "cyclic iges entity reference" in ev.get("description", "").lower()
        ]
        _cyclic_des: list[int] = []
        for _ev in _cyclic_events:
            for _m in re.findall(r"\bDE\s+(\d+)", _ev.get("description", "")):
                _de = int(_m)
                if _de not in _cyclic_des:
                    _cyclic_des.append(_de)
        _parser_status = "PARTIAL" if _cyclic_events else "SUCCESS"
        # Tessellation outcome derived from mesh presence, tessellate flag, and
        # whether the tessellation produced non-finite coordinates.
        if not _can_tessellate:
            _tess_status = "NOT_ATTEMPTED"
        elif _tess_nonfinite:
            _tess_status = "NOT_VERIFIABLE"
        elif _has_iges_mesh:
            _tess_status = "SUCCESS"
        else:
            _tess_status = "FAILED"
        iges_diagnostics = {
            "renderable_geometry": _has_iges_mesh,
            "iges_import_status": _iges_status,
            "skipped_presentation_count": _skipped_pres,
            "skipped_annotation_count": _skipped_ann,
            "skipped_metadata_count": _skipped_meta,
            "unsupported_geometric_count": _unsup_geom,
            "total_skipped_non_geometric": _total_non_geom,
            "parser_status": _parser_status,
            "cyclic_reference_count": len(_cyclic_events),
            "cyclic_reference_des": _cyclic_des,
            "tessellation_status": _tess_status,
            "vertex_count": preview_mesh["vertex_count"] if preview_mesh else 0,
            "triangle_count": preview_mesh["triangle_count"] if preview_mesh else 0,
        }

    # Separated status model: individual concern statuses preserved for
    # backward compatibility alongside the existing import_status field.
    from backend.interoperability.enums import CapabilityLevel as _CL
    file_parse_status = (
        "SUCCESS"
        if document.capability_level not in (
            _CL.LEVEL_0_RECOGNIZED,
        )
        else "FAILED"
    )
    if isinstance(geom, CanonicalGeometry) and (len(geom.curves) + len(geom.surfaces) > 0):
        _geom_lost = sum(1 for ev in fidelity_events if ev.get("class") == "LOST")
        _geom_unsup = sum(
            1 for ev in fidelity_events
            if ev.get("class") == "UNSUPPORTED"
            and "metadata" not in ev.get("description", "").lower()
            and "presentation" not in ev.get("description", "").lower()
            and "annotation" not in ev.get("description", "").lower()
            and "color" not in ev.get("description", "").lower()
            and "property" not in ev.get("description", "").lower()
            and "view" not in ev.get("description", "").lower()
            and "associativity" not in ev.get("description", "").lower()
        )
        geometry_status = "COMPLETE" if (_geom_lost == 0 and _geom_unsup == 0) else "PARTIAL"
    elif isinstance(geom, CanonicalGeometry):
        geometry_status = "FAILED"
    else:
        geometry_status = "NONE"

    _meta_kws = (
        "metadata", "presentation", "annotation", "color", "property", "view", "associativity"
    )
    _meta_unsup = sum(
        1 for ev in fidelity_events
        if ev.get("class") == "UNSUPPORTED"
        and any(kw in ev.get("description", "").lower() for kw in _meta_kws)
    )
    metadata_status = "PARTIAL" if _meta_unsup > 0 else "NONE"
    topology_status = "PRESENT" if document.topology is not None else "NONE"
    feature_status = "PRESENT" if document.features is not None else "NONE"

    manufacturing_intelligence: dict | None = None
    if document.process_intelligence is not None:
        pi = document.process_intelligence
        manufacturing_intelligence = {
            "status": pi.status.value,
            "dfm_observation_count": len(pi.dfm_observations),
            "process_candidate_count": len(pi.process_candidates),
            "setup_candidate_count": len(pi.setups),
            "machine_requirement_count": len(pi.machine_requirements),
            "tool_requirement_count": len(pi.tool_requirements),
            "operation_plan_count": len(pi.operation_plan),
            "turning_indicator": pi.turning_indicator.value,
            "missing_input_count": len(pi.missing_inputs),
            "missing_inputs": list(pi.missing_inputs),
            "warnings": list(pi.warnings),
        }

    machine_intelligence_status = (
        "PRESENT" if document.machine_tool_intelligence is not None else "NONE"
    )
    machine_tool_intelligence: dict | None = None
    if document.machine_tool_intelligence is not None:
        mti = document.machine_tool_intelligence
        machine_tool_intelligence = {
            "status": mti.status.value,
            "machine_capability_requirement_count": len(mti.machine_capability_requirements),
            "machine_candidate_count": len(mti.machine_candidates),
            "tool_capability_requirement_count": len(mti.tool_capability_requirements),
            "tool_candidate_count": len(mti.tool_candidates),
            "holder_requirement_count": len(mti.holder_requirements),
            "compatibility_result_count": len(mti.compatibility_results),
            "compatible_machine_count": mti.compatible_machine_count,
            "compatible_tool_count": mti.compatible_tool_count,
            "source_process_candidate_count": mti.source_process_candidate_count,
            "missing_input_count": len(mti.missing_inputs),
            "missing_inputs": list(mti.missing_inputs),
            "warnings": list(mti.warnings),
        }

    cutting_data_intelligence_status = (
        "PRESENT" if document.cutting_data_intelligence is not None else "NONE"
    )
    cutting_data_summary: dict | None = None
    cutting_data_candidates_out: list | None = None
    if document.cutting_data_intelligence is not None:
        cdi = document.cutting_data_intelligence
        cutting_data_summary = {
            "status": cdi.status.value,
            "plan_id": cdi.plan_id,
            "recognition_basis": cdi.recognition_basis,
            "material_group": cdi.material_record.material_group,
            "candidate_count": cdi.candidate_count,
            "has_cutting_data": cdi.has_cutting_data,
            "has_verified_candidates": cdi.has_verified_candidates,
            "source_mti_candidate_count": cdi.source_mti_candidate_count,
            "missing_input_count": len(cdi.missing_inputs),
            "missing_inputs": list(cdi.missing_inputs),
            "warnings": list(cdi.warnings),
        }
        cutting_data_candidates_out = []
        for cd in cdi.cutting_data_candidates:
            entry: dict = {
                "candidate_id": cd.candidate_id,
                "operation": cd.operation.value,
                "tool_family": cd.tool_family,
                "material_group": cd.material_record.material_group,
                "status": cd.status.value,
                "coolant": cd.coolant.value,
                "source_type": cd.source.source_type.value,
                "source_name": cd.source.source_name,
                "warnings": list(cd.warnings),
                "evidence_notes": cd.evidence_notes,
            }
            if cd.vc_range.is_known:
                entry["vc_range"] = {
                    "min": cd.vc_range.min_val,
                    "nominal": cd.vc_range.nominal_val,
                    "max": cd.vc_range.max_val,
                    "unit": cd.vc_range.unit,
                }
            if cd.feed_range.is_known:
                entry["feed_range"] = {
                    "min": cd.feed_range.min_val,
                    "nominal": cd.feed_range.nominal_val,
                    "max": cd.feed_range.max_val,
                    "unit": cd.feed_range.unit,
                }
            if cd.rpm_result.is_calculable:
                entry["rpm_nominal"] = cd.rpm_result.n_nominal
                entry["rpm_formula"] = cd.rpm_result.formula
            entry["machine_constraint_status"] = cd.machine_constraint.status.value
            cutting_data_candidates_out.append(entry)

    # Level-7: cycle time intelligence
    cycle_time_intelligence_status = (
        "PRESENT" if document.cycle_time_intelligence is not None else "NONE"
    )
    cycle_time_summary: dict | None = None
    operation_time_results_out: list | None = None
    if document.cycle_time_intelligence is not None:
        cti = document.cycle_time_intelligence
        pct = cti.part_cycle_time
        cycle_time_summary = {
            "status": cti.status.value,
            "plan_id": cti.plan_id,
            "recognition_basis": cti.recognition_basis,
            "operation_count": cti.operation_count,
            "known_operation_count": cti.known_operation_count,
            "has_any_known_time": cti.has_any_known_time,
            "source_cdi_candidate_count": cti.source_cdi_candidate_count,
            "fidelity": cti.fidelity.value,
            "cycle_time_fidelity": pct.cycle_time_fidelity.value,
            "cycle_time_status": pct.cycle_time_status.value,
            "known_cutting_time_min": pct.known_cutting_time_min,
            "known_non_cutting_time_min": pct.known_non_cutting_time_min,
            "known_total_time_min": pct.known_total_time_min,
            "unknown_components": list(pct.unknown_components),
            "oee_status": cti.oee_foundation.status,
            "spindle_utilization_status": cti.spindle_cutting_utilization.status,
            "spindle_utilization": cti.spindle_cutting_utilization.utilization,
            "missing_input_count": len(cti.missing_inputs),
            "missing_inputs": list(cti.missing_inputs),
            "warnings": list(cti.warnings),
        }
        operation_time_results_out = []
        for op in cti.operation_time_results:
            entry: dict = {
                "operation_ref": op.operation_ref,
                "operation_type": op.operation_type,
                "status": op.status.value,
                "path_fidelity": op.path_fidelity.value,
                "unknown_components": list(op.unknown_components),
                "warnings": list(op.warnings),
            }
            if op.cutting_time.is_known:
                entry["cutting_time_min"] = op.cutting_time.value
                entry["cutting_time_source"] = op.cutting_time.source_type.value
            else:
                entry["cutting_time_min"] = None
                entry["cutting_time_source"] = "UNKNOWN"
            if op.mrr_based_time.is_known:
                entry["mrr_based_time_min"] = op.mrr_based_time.value
            else:
                entry["mrr_based_time_min"] = None
            entry["method_comparison_status"] = op.method_comparison.status
            operation_time_results_out.append(entry)

    # Level-8: manufacturing cost and RFQ intelligence
    cost_intelligence_status = (
        "PRESENT" if document.manufacturing_cost_intelligence is not None else "NONE"
    )
    cost_summary: dict | None = None
    cost_components_out: dict | None = None
    cost_drivers_out: list | None = None
    cost_reduction_opps_out: list | None = None
    rfq_summary_out: dict | None = None
    quote_candidate_out: dict | None = None
    quote_completeness_out: dict | None = None
    if document.manufacturing_cost_intelligence is not None:
        mci = document.manufacturing_cost_intelligence
        ucr = mci.unit_cost_result
        cost_summary = {
            "status": mci.status.value,
            "fidelity": mci.fidelity.value,
            "has_any_known_cost": mci.has_any_known_cost,
            "plan_id": mci.plan_id,
            "recognition_basis": mci.recognition_basis,
            "known_cost_subtotal": ucr.known_cost_subtotal,
            "known_cost_currency": ucr.known_cost_currency,
            "unknown_cost_components": list(ucr.unknown_cost_components),
            "quantity_scenario_count": len(mci.quantity_scenarios),
            "cost_driver_count": len(mci.cost_drivers),
            "cost_reduction_opportunity_count": len(mci.cost_reduction_opportunities),
            "missing_input_count": len(mci.missing_inputs),
            "missing_inputs": list(mci.missing_inputs),
            "warnings": list(mci.warnings),
        }

        def _ev_to_dict(ev: object) -> dict:
            from backend.interoperability.cost_intelligence import CostEvidence
            if not isinstance(ev, CostEvidence):
                return {"status": "UNKNOWN"}
            return {
                "value": ev.value,
                "currency": ev.currency,
                "unit_basis": ev.unit_basis,
                "source_type": ev.source_type.value,
                "source_name": ev.source_name,
                "evidence": ev.evidence,
                "status": ev.status,
                "warnings": list(ev.warnings),
            }

        cost_components_out = {
            "material_cost": _ev_to_dict(ucr.material_cost),
            "machine_cost": _ev_to_dict(ucr.machine_cost),
            "labor_cost": _ev_to_dict(ucr.labor_cost),
            "setup_cost": _ev_to_dict(ucr.setup_cost),
            "programming_cost": _ev_to_dict(ucr.programming_cost),
            "tooling_cost": _ev_to_dict(ucr.tooling_cost),
            "inspection_cost": _ev_to_dict(ucr.inspection_cost),
            "subcontract_cost": _ev_to_dict(ucr.subcontract_cost),
            "overhead_cost": _ev_to_dict(ucr.overhead_cost),
        }

        cost_drivers_out = []
        for d in mci.cost_drivers:
            cost_drivers_out.append({
                "driver_type": d.driver_type.value,
                "component_ref": d.component_ref,
                "share_pct": d.share_pct,
                "description": d.description,
                "evidence": d.evidence,
            })

        cost_reduction_opps_out = []
        for opp in mci.cost_reduction_opportunities:
            cost_reduction_opps_out.append({
                "opportunity_type": opp.opportunity_type.value,
                "description": opp.description,
                "affected_component": opp.affected_component,
                "candidate_only": opp.candidate_only,
            })

        rfq = mci.rfq
        rfq_summary_out = {
            "rfq_id": rfq.rfq_id,
            "status": rfq.status.value,
            "quantity": rfq.quantity,
            "currency": rfq.currency,
            "material": rfq.material,
        }

        qc = mci.quote_candidate
        quote_candidate_out = {
            "rfq_ref": qc.rfq_ref,
            "quantity": qc.quantity,
            "quote_status": qc.quote_status.value,
            "fidelity": qc.fidelity.value,
            "currency": qc.currency,
            "manufacturing_cost_known_subtotal": qc.manufacturing_cost.known_cost_subtotal,
            "selling_price": (
                qc.selling_price.selling_price.value
                if qc.selling_price.selling_price.is_known
                else None
            ),
            "selling_price_status": (
                "KNOWN" if qc.selling_price.is_known else "UNKNOWN"
            ),
            "engineering_warnings": list(qc.engineering_warnings),
            "commercial_warnings": list(qc.commercial_warnings),
        }

        comp = mci.quote_completeness
        quote_completeness_out = {
            "quantity_known": comp.quantity_known,
            "currency_known": comp.currency_known,
            "material_status_known": comp.material_status_known,
            "cycle_time_acceptable": comp.cycle_time_acceptable,
            "machine_rate_supplied": comp.machine_rate_supplied,
            "labor_policy_known": comp.labor_policy_known,
            "setup_cost_acknowledged": comp.setup_cost_acknowledged,
            "unknown_subcontract_reviewed": comp.unknown_subcontract_reviewed,
            "missing_inputs": list(comp.missing_inputs),
            "is_complete": comp.is_complete,
        }

    return {
        # Legacy fields (preserved for backward compatibility)
        "file_name": filename,
        "format_id": document.format_descriptor.format_id,
        "format_family": document.format_descriptor.family.value,
        "format_family_label": _FAMILY_LABELS.get(
            document.format_descriptor.family.value,
            document.format_descriptor.family.value,
        ),
        "import_status": import_status,
        "capability_level": document.capability_level.value,
        "entity_count": display_entity_count,
        "has_renderable_geometry": has_renderable_geometry,
        "preview_mesh": preview_mesh,
        "iges_diagnostics": iges_diagnostics,
        "metadata": entity_meta,
        "fidelity_events": fidelity_events[:10],
        "adapter_id": document.adapter_id,
        # CAD Import Level-1 common fields
        "status": import_status,
        "format": document.format_descriptor.format_id,
        "source_file_name": source_file_name,
        "file_size_bytes": len(data),
        "units": units,
        "bounds": bounds,
        "entity_types": entity_types,
        "geometry_summary": geometry_summary,
        "unsupported_entities": unsupported_entities,
        "warnings": warnings[:20],
        "errors": errors[:20],
        # Separated status model (backward-compatible additions)
        "file_parse_status": file_parse_status,
        "geometry_status": geometry_status,
        "metadata_status": metadata_status,
        "topology_status": topology_status,
        "feature_status": feature_status,
        "manufacturing_intelligence": manufacturing_intelligence,
        "machine_intelligence_status": machine_intelligence_status,
        "machine_tool_intelligence": machine_tool_intelligence,
        "cutting_data_intelligence_status": cutting_data_intelligence_status,
        "cutting_data_summary": cutting_data_summary,
        "cutting_data_candidates": cutting_data_candidates_out,
        # Level-7 cycle time intelligence
        "cycle_time_intelligence_status": cycle_time_intelligence_status,
        "cycle_time_summary": cycle_time_summary,
        "operation_time_results": operation_time_results_out,
        # Level-8 manufacturing cost and RFQ intelligence
        "cost_intelligence_status": cost_intelligence_status,
        "cost_summary": cost_summary,
        "cost_components": cost_components_out,
        "cost_drivers": cost_drivers_out,
        "cost_reduction_opportunities": cost_reduction_opps_out,
        "rfq_summary": rfq_summary_out,
        "quote_candidate": quote_candidate_out,
        "quote_completeness": quote_completeness_out,
    }


@router.post("/dxf-as-pdf")
def dxf_as_pdf(
    file: UploadFile = File(...),  # noqa: B008
    _user: dict[str, Any] = Depends(require_user),  # noqa: B008
) -> Response:
    """Render a DXF file to a raster image and return it wrapped in a single-page PDF.

    The returned PDF is accepted by POST /api/drawings (passes %PDF- magic-bytes
    check, parseable by pdfplumber) so the DXF geometry can flow through the
    existing drawing-analysis + Ollama AI pipeline.

    LOCAL_ONLY: uses Pillow only.  No ezdxf, no cloud, no paid API.
    AI_AUTHORITY=ADVISORY: the rendered image is advisory VLM input only.
    SOURCE_DXF_OVERWRITE_ALLOWED=NO: input bytes are never mutated.
    """
    data = file.file.read(MAX_IMPORT_BYTES + 1)
    if not data:
        raise HTTPException(422, detail={"error_code": "EMPTY_FILE"})
    if len(data) > MAX_IMPORT_BYTES:
        raise HTTPException(413, detail={"error_code": "FILE_TOO_LARGE"})

    try:
        text = data.decode("utf-8", errors="replace")
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(422, detail={"error_code": "DECODE_FAILED"}) from exc

    png_bytes = render_dxf_to_png(text)
    if png_bytes is None:
        raise HTTPException(
            422,
            detail={"error_code": "RENDER_FAILED",
                    "message": "DXF contains no renderable geometry (LINE/CIRCLE/ARC/LWPOLYLINE)"},
        )

    pdf_bytes = png_to_single_page_pdf(png_bytes)
    return Response(content=pdf_bytes, media_type="application/pdf")
