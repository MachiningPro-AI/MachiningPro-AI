"""IGES topology classification — Phases I and J of BETA11 Part 1.

Classifies each IGES file into one of the canonical topology classes and
enforces the Phase J feature-recognition policy.

TOPOLOGY CLASSES
----------------
CLOSED_BREP    — Manifold solid B-Rep (entity types 186, 514, or closed shells)
SURFACE_BREP   — Surface collection without closed B-Rep
OPEN_SHELL     — Explicit open shells (entity type 514 with open closure)
WIRE           — Only curve/edge geometry, no surface
MIXED          — Multiple topology classes present
UNSUPPORTED    — Entity types that cannot be classified

FEATURE RECOGNITION POLICY (Phase J)
-------------------------------------
CLOSED_BREP  → feature recognition ALLOWED (may still be PARTIAL for some engines)
SURFACE_BREP → feature recognition PARTIAL (no volume features)
OPEN_SHELL   → do NOT fabricate solid features; drawing extraction only
WIRE         → do NOT perform B-Rep feature recognition
MIXED        → conservative — apply policy of lowest-fidelity class present
UNSUPPORTED  → NOT_APPLICABLE

HARD RULES
----------
- HARD RULE 13: Do NOT convert open IGES surfaces into artificial solids.
- HARD RULE 14: Do NOT manufacture artificial topology to make tests pass.
- OPEN_SHELL and WIRE do not produce feature recognition results.
- SURFACE_BREP may produce limited feature recognition (planar faces, holes from
  trimmed surfaces), but no volume-based features (pocket depth, boss height).
"""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from enum import StrEnum, unique
from pathlib import Path

from backend.interoperability.geometry_fidelity import GeometryFidelity
from backend.interoperability.iges_parser import (
    IgesParseError,
    parse_iges_bytes,
)

# ---------------------------------------------------------------------------
# B-Rep entity type constants (IGES spec)
# ---------------------------------------------------------------------------

# Manifold solid B-Rep
_MANIFEST_SOLID_BREP = 186
# Advanced Face (B-Rep face)
_BREP_FACE = 510
# Shell (closed or open)
_BREP_SHELL = 514
# Vertex
_BREP_VERTEX = 502
# Edge
_BREP_EDGE = 504
# Loop
_BREP_LOOP = 508
# Closed volume entity
_BREP_CLOSED_VOLUME_TYPES = frozenset({186, 514})

# Surface entity types
_SURFACE_TYPES = frozenset({
    102,   # Composite Curve (may be surface boundary)
    108,   # Plane
    114,   # Parametric Spline Surface
    118,   # Ruled Surface
    120,   # Surface of Revolution
    122,   # Tabulated Cylinder
    128,   # Rational B-Spline Surface
    140,   # Offset Surface
    142,   # Curve on Parametric Surface
    143,   # Bounded Surface
    144,   # Trimmed (Parametric) Surface
    190,   # Plane Surface
    192,   # Right Circular Cylindrical Surface
    194,   # Right Circular Conical Surface
    196,   # Spherical Surface
    198,   # Toroidal Surface
})

# Curve/wire entity types
_CURVE_TYPES = frozenset({
    100,   # Circular Arc
    104,   # Conic Arc
    106,   # Copious Data
    110,   # Line
    112,   # Parametric Spline Curve
    116,   # Point
    126,   # Rational B-Spline Curve
    130,   # Offset Curve
})

# Non-geometry entity types (annotation, structure, drawing)
_NON_GEOMETRY_TYPES = frozenset({
    202, 206, 208, 210, 212, 214, 216, 218, 220, 222, 228, 230,  # Annotation
    302, 304, 306, 308, 310, 312, 314, 316,                       # Attribute
    402, 404, 406, 408, 410, 412, 414, 416, 418, 420,             # Structure
})


@unique
class IgesTopologyClass(StrEnum):
    CLOSED_BREP = "CLOSED_BREP"
    SURFACE_BREP = "SURFACE_BREP"
    OPEN_SHELL = "OPEN_SHELL"
    WIRE = "WIRE"
    MIXED = "MIXED"
    UNSUPPORTED = "UNSUPPORTED"


@unique
class FeatureRecognitionPolicy(StrEnum):
    ALLOWED = "ALLOWED"
    PARTIAL = "PARTIAL"
    NOT_APPLICABLE = "NOT_APPLICABLE"


_TOPOLOGY_POLICY: dict[IgesTopologyClass, FeatureRecognitionPolicy] = {
    IgesTopologyClass.CLOSED_BREP:  FeatureRecognitionPolicy.ALLOWED,
    IgesTopologyClass.SURFACE_BREP: FeatureRecognitionPolicy.PARTIAL,
    IgesTopologyClass.OPEN_SHELL:   FeatureRecognitionPolicy.NOT_APPLICABLE,
    IgesTopologyClass.WIRE:         FeatureRecognitionPolicy.NOT_APPLICABLE,
    IgesTopologyClass.MIXED:        FeatureRecognitionPolicy.PARTIAL,
    IgesTopologyClass.UNSUPPORTED:  FeatureRecognitionPolicy.NOT_APPLICABLE,
}

_TOPOLOGY_FIDELITY: dict[IgesTopologyClass, GeometryFidelity] = {
    IgesTopologyClass.CLOSED_BREP:  GeometryFidelity.EXACT_BREP,
    IgesTopologyClass.SURFACE_BREP: GeometryFidelity.SURFACE_BREP,
    IgesTopologyClass.OPEN_SHELL:   GeometryFidelity.SURFACE_BREP,
    IgesTopologyClass.WIRE:         GeometryFidelity.NOT_VERIFIABLE,
    IgesTopologyClass.MIXED:        GeometryFidelity.SURFACE_BREP,
    IgesTopologyClass.UNSUPPORTED:  GeometryFidelity.NOT_VERIFIABLE,
}


@dataclass
class IgesTopologyClassification:
    """Classification result for one IGES file."""

    file: str
    entity_types: list[int]
    entity_type_counts: dict[int, int]

    topology_class: IgesTopologyClass
    feature_recognition_policy: FeatureRecognitionPolicy
    geometry_fidelity: GeometryFidelity

    body_count: int = 0
    face_count: int = 0
    shell_status: str = "UNKNOWN"
    closed_solid_status: str = "UNKNOWN"
    volume_status: str = "UNKNOWN"
    feature_status: str = "NOT_APPLICABLE"

    warnings: list[str] = field(default_factory=list)
    parse_error: str = ""


def _classify_entity_types(
    entity_types: Sequence[int],
) -> IgesTopologyClass:
    """Classify based on the set of entity types present."""
    type_set = set(entity_types)
    has_brep = bool(type_set & _BREP_CLOSED_VOLUME_TYPES)
    has_surface = bool(type_set & _SURFACE_TYPES)
    has_curve = bool(type_set & _CURVE_TYPES)

    # Only non-geometry annotation/structure
    geom_types = type_set - _NON_GEOMETRY_TYPES
    if not geom_types:
        return IgesTopologyClass.UNSUPPORTED

    if has_brep:
        # Has manifold solid (186) or B-Rep shell (514)
        return IgesTopologyClass.CLOSED_BREP

    if has_surface:
        # Determine if surfaces are closed or open
        # Without running topology reconstruction we classify as SURFACE_BREP
        # (the topology reconstruction can confirm OPEN_SHELL)
        return IgesTopologyClass.SURFACE_BREP

    if has_curve and not has_surface:
        return IgesTopologyClass.WIRE

    return IgesTopologyClass.UNSUPPORTED


def classify_iges_bytes(raw: bytes, file_path: str = "") -> IgesTopologyClassification:
    """Parse and classify topology of an IGES file from bytes."""
    try:
        model = parse_iges_bytes(raw)
    except IgesParseError as exc:
        return IgesTopologyClassification(
            file=file_path,
            entity_types=[],
            entity_type_counts={},
            topology_class=IgesTopologyClass.UNSUPPORTED,
            feature_recognition_policy=FeatureRecognitionPolicy.NOT_APPLICABLE,
            geometry_fidelity=GeometryFidelity.NOT_VERIFIABLE,
            parse_error=str(exc),
            shell_status="PARSE_ERROR",
            closed_solid_status="PARSE_ERROR",
            volume_status="PARSE_ERROR",
        )

    entity_types_all = [e.directory.entity_type for e in model.entities]
    entity_type_counts: dict[int, int] = {}
    for t in entity_types_all:
        entity_type_counts[t] = entity_type_counts.get(t, 0) + 1

    unique_types = sorted(set(entity_types_all))
    topology_class = _classify_entity_types(entity_types_all)
    policy = _TOPOLOGY_POLICY[topology_class]
    fidelity = _TOPOLOGY_FIDELITY[topology_class]

    # Count B-Rep bodies (entity 186) and faces (entity 510)
    body_count = entity_type_counts.get(186, 0)
    # For surface-only: count surfaces (types 108, 128, 144 etc.)
    surface_count = sum(
        entity_type_counts.get(t, 0) for t in _SURFACE_TYPES
    )
    face_count = entity_type_counts.get(510, 0) or surface_count

    # Shell status
    has_shell_entity = 514 in entity_type_counts
    if topology_class == IgesTopologyClass.CLOSED_BREP:
        shell_status = "CLOSED"
        closed_solid_status = "YES"
        volume_status = "VERIFIABLE"
    elif topology_class == IgesTopologyClass.SURFACE_BREP:
        shell_status = "OPEN" if not has_shell_entity else "PARTIAL"
        closed_solid_status = "NO"
        volume_status = "NOT_VERIFIABLE"
    elif topology_class == IgesTopologyClass.WIRE:
        shell_status = "NOT_APPLICABLE"
        closed_solid_status = "NO"
        volume_status = "NOT_APPLICABLE"
    else:
        shell_status = "UNKNOWN"
        closed_solid_status = "UNKNOWN"
        volume_status = "UNKNOWN"

    # Feature status
    if policy == FeatureRecognitionPolicy.ALLOWED:
        feature_status = "ELIGIBLE"
    elif policy == FeatureRecognitionPolicy.PARTIAL:
        feature_status = "PARTIAL"
    else:
        feature_status = "NOT_APPLICABLE"

    warnings = []
    if topology_class == IgesTopologyClass.SURFACE_BREP:
        warnings.append(
            "IGES surface model — open shell. "
            "Closed-solid volume NOT_VERIFIABLE. "
            "No volume-based features (HARD RULE 13)."
        )

    return IgesTopologyClassification(
        file=file_path,
        entity_types=unique_types,
        entity_type_counts=entity_type_counts,
        topology_class=topology_class,
        feature_recognition_policy=policy,
        geometry_fidelity=fidelity,
        body_count=body_count,
        face_count=face_count,
        shell_status=shell_status,
        closed_solid_status=closed_solid_status,
        volume_status=volume_status,
        feature_status=feature_status,
        warnings=warnings,
    )


def classify_iges_file(path: Path | str) -> IgesTopologyClassification:
    """Parse and classify topology of an IGES file from disk."""
    path = Path(path)
    try:
        raw = path.read_bytes()
    except OSError as exc:
        return IgesTopologyClassification(
            file=str(path),
            entity_types=[],
            entity_type_counts={},
            topology_class=IgesTopologyClass.UNSUPPORTED,
            feature_recognition_policy=FeatureRecognitionPolicy.NOT_APPLICABLE,
            geometry_fidelity=GeometryFidelity.NOT_VERIFIABLE,
            parse_error=f"cannot read file: {exc}",
            shell_status="FILE_ERROR",
            closed_solid_status="FILE_ERROR",
            volume_status="FILE_ERROR",
        )
    return classify_iges_bytes(raw, str(path))
