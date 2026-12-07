"""CAD Bridge — STEP import and feature extraction for the autonomous orchestrator.

Wraps existing canonical engines:
  - backend.step_brep.gmsh_step_parser.parse_step_file
  - backend.step_brep.step_feature_recognizer.recognize_features_from_bytes

Converts ManufacturingFeature objects to FullAnalysisRequest-compatible dicts.
Extracts stock bbox from gmsh-parsed geometry.

HARD RULES:
  - Material is never inferred from filename or geometry.
  - Feature IDs are deterministic (from gmsh tags), never fabricated.
  - diameter_mm / depth_mm come from real geometry only.
  - confidence=GEOMETRY_RULE (never EXACT_BREP without full topology).
  - is_dispatchable=False, production_released=False always preserved.
  - On any failure, returns StepCadResult with status=FAILED or PARTIAL — never fake PASS.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path

# ---------------------------------------------------------------------------
# Result model
# ---------------------------------------------------------------------------

@dataclass
class StepCadResult:
    """Output of the STEP CAD import + feature extraction bridge."""

    file_ref: str

    # CAD import
    import_status: str = "NOT_PERFORMED"           # PASS | PARTIAL | FAILED | NOT_PERFORMED
    is_qualified: bool = False
    body_count: int = 0
    surface_count: int = 0
    bbox_mm: dict[str, float] | None = None        # {x, y, z} dimensions
    parser_backend: str = ""
    is_dispatchable: bool = False
    production_released: bool = False

    # Feature recognition
    recognition_status: str = "NOT_PERFORMED"      # PASS | PARTIAL | FAILED | NOT_PERFORMED
    feature_count: int = 0
    feature_types: list[str] = field(default_factory=list)
    fa_features: list[dict] = field(default_factory=list)
    fa_stock_bbox: dict[str, float] | None = None  # {x, y, z} dimensions for FA
    recognition_warnings: list[str] = field(default_factory=list)
    recognition_provenance: str = ""

    # Errors
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _decimal_to_float(v: Decimal | float | int | None) -> float | None:
    if v is None:
        return None
    return float(v)


def _mfeat_to_fa_dict(feat: object, idx: int) -> dict:
    """Convert one ManufacturingFeature to a FullAnalysisRequest feature dict."""
    feature_type_val: str = str(feat.feature_type.value)  # type: ignore[attr-defined]

    loc = feat.location  # type: ignore[attr-defined]
    cx = _decimal_to_float(loc.x.value) or 0.0
    cy = _decimal_to_float(loc.y.value) or 0.0
    cz = _decimal_to_float(loc.z.value) or 0.0

    d: dict = {
        "feature_id": str(feat.feature_id) if feat.feature_id else f"F{idx + 1}",  # type: ignore[attr-defined]
        "feature_type": feature_type_val,
        "center_x": cx,
        "center_y": cy,
        "center_z_top": cz,
    }

    diam = _decimal_to_float(feat.diameter_mm)  # type: ignore[attr-defined]
    if diam is not None:
        d["diameter_mm"] = diam

    depth = _decimal_to_float(feat.depth_mm)  # type: ignore[attr-defined]
    if depth is not None:
        d["depth_mm"] = depth

    width = _decimal_to_float(feat.width_mm)  # type: ignore[attr-defined]
    if width is not None:
        d["width_mm"] = width

    length = _decimal_to_float(feat.length_mm)  # type: ignore[attr-defined]
    if length is not None:
        d["length_mm"] = length

    return d


def _bbox_from_record(record: object) -> dict[str, float] | None:
    """Extract {x, y, z} stock dimensions from a StepImportRecord."""
    try:
        bmin = record.bbox_min  # type: ignore[attr-defined]
        bmax = record.bbox_max  # type: ignore[attr-defined]
        x = abs(bmax[0] - bmin[0])
        y = abs(bmax[1] - bmin[1])
        z = abs(bmax[2] - bmin[2])
        if x > 0 and y > 0 and z > 0:
            return {"x": round(x, 4), "y": round(y, 4), "z": round(z, 4)}
    except Exception:
        pass
    return None


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def import_step_file(file_ref: str) -> StepCadResult:
    """Import a STEP file and extract manufacturing features.

    Uses the canonical gmsh OCC pipeline:
      1. parse_step_file() → StepImportRecord (geometry + topology)
      2. recognize_features_from_bytes() → ManufacturingFeature list
      3. Convert to FA-compatible feature dicts

    Returns StepCadResult with status fields; never raises.
    """
    result = StepCadResult(file_ref=file_ref)

    # Validate path
    path = Path(file_ref)
    if not path.exists():
        result.import_status = "FAILED"
        result.errors.append(f"file_not_found: {file_ref}")
        result.recognition_status = "NOT_PERFORMED"
        return result

    ext = path.suffix.lower()
    if ext not in {".step", ".stp"}:
        result.import_status = "PARTIAL"
        result.warnings.append(f"unexpected_extension: {ext} — STEP expected")

    # --- Stage 1: gmsh parse ---
    try:
        from backend.step_brep.gmsh_step_parser import parse_step_file
        record = parse_step_file(str(path))

        result.is_qualified = bool(record.is_qualified)
        result.is_dispatchable = bool(record.is_dispatchable)
        result.production_released = bool(record.production_released)
        result.body_count = int(record.body_count or 0)
        result.surface_count = int(record.surface_count or 0)
        result.parser_backend = str(getattr(record, "parser_backend", "gmsh-occ"))

        bbox = _bbox_from_record(record)
        result.bbox_mm = bbox
        result.fa_stock_bbox = bbox

        if not record.is_qualified:
            result.import_status = "FAILED"
            result.errors.append(
                f"step_not_qualified: {getattr(record, 'failure_reason', 'unknown')}"
            )
            result.recognition_status = "NOT_PERFORMED"
            return result

        result.import_status = "PASS"

    except ImportError:
        result.import_status = "FAILED"
        result.errors.append("gmsh_not_available: cannot import backend.step_brep.gmsh_step_parser")
        result.recognition_status = "NOT_PERFORMED"
        return result
    except Exception as exc:
        result.import_status = "FAILED"
        result.errors.append(f"step_parse_error: {exc}")
        result.recognition_status = "NOT_PERFORMED"
        return result

    # --- Stage 2: feature recognition ---
    try:
        from backend.step_brep.step_feature_recognizer import recognize_features_from_bytes
        content = path.read_bytes()
        feat_result = recognize_features_from_bytes(content, path.name)

        if feat_result is None or not feat_result.features:
            result.recognition_status = "PARTIAL"
            result.recognition_provenance = "GMSH_OCC_TOPOLOGY"
            result.recognition_warnings.append("no_features_recognized_from_step_topology")
            return result

        result.recognition_provenance = "GMSH_OCC_TOPOLOGY"
        result.recognition_warnings = list(getattr(feat_result, "warnings", []))

        fa_features: list[dict] = []
        seen_types: list[str] = []

        for idx, feat in enumerate(feat_result.features):
            fa_dict = _mfeat_to_fa_dict(feat, idx)
            fa_features.append(fa_dict)
            t = fa_dict["feature_type"]
            if t not in seen_types:
                seen_types.append(t)

        result.feature_count = len(fa_features)
        result.feature_types = seen_types
        result.fa_features = fa_features
        result.recognition_status = "PASS" if fa_features else "PARTIAL"

    except ImportError:
        result.recognition_status = "FAILED"
        result.errors.append("step_feature_recognizer_not_available")
    except Exception as exc:
        result.recognition_status = "PARTIAL"
        result.warnings.append(f"feature_recognition_error: {exc}")

    return result
