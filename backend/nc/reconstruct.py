"""
NC 3D Path Reconstruction — builds ReconstructedNCSegment list from ParsedNCMotion.

Computes absolute arc center coordinates from (start + IJK offsets) for arc motions.
All geometry originates exclusively from parsed NC text.

HARD RULE: NC_RECONSTRUCTED_GEOMETRY_FROM_PARSED_NC_ONLY=YES
  — no CAM geometry is reused and labeled as reconstructed NC.

Safety constants:
    NC_FILE_EXECUTED=NO
    ARC_FALLBACK_TO_CHORD=NO
    NC_RECONSTRUCTED_GEOMETRY_FROM_PARSED_NC_ONLY=YES
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from dataclasses import field as dc_field

from .parser import ParsedNCMotion

__all__ = [
    "ReconstructedNCSegment",
    "ReconstructedNCPath",
    "reconstruct_nc_path",
]


@dataclass
class ReconstructedNCSegment:
    """One motion segment reconstructed from parsed NC G-code.

    Geometry computed analytically — no CAM geometry reused.
    arc_fidelity="EXACT" means arc center was analytically derived from IJK.

    Safety:
        NC_RECONSTRUCTED_GEOMETRY_FROM_PARSED_NC_ONLY=YES
        ARC_FALLBACK_TO_CHORD=NO
        NC_FILE_EXECUTED=NO
    """

    sequence: int
    nc_line: int
    source_text: str
    motion_code: str    # "G0"|"G1"|"G2"|"G3"
    is_rapid: bool
    is_arc: bool

    start: tuple[float, float, float]   # absolute mm — from modal state at time of motion
    end: tuple[float, float, float]     # absolute mm — commanded endpoint

    # Arc geometry in absolute coordinates (None for linear segments)
    arc_center: tuple[float, float, float] | None = None
    arc_radius: float | None = None
    arc_plane: str | None = None        # "G17"|"G18"|"G19"
    arc_fidelity: str | None = None     # "EXACT" when analytically computed from IJK

    # Motion attributes
    feed_mmpm: float | None = None
    tool_id_raw: str | None = None      # NC T-word; NOT catalog-mapped
    wcs: str | None = None              # "G54"|"G55"|... or None

    # Immutable safety flags
    provenance: str = "NC_RECONSTRUCTED_FROM_PARSED_TEXT"
    nc_file_executed: bool = False
    arc_chord_approximation_used: bool = False


@dataclass
class ReconstructedNCPath:
    """Full 3D reconstruction of an NC program from parsed motion records.

    Provenance: NC_RECONSTRUCTED_FROM_PARSED_TEXT — all geometry from parsed NC only.
    """

    segments: list[ReconstructedNCSegment] = dc_field(default_factory=list)
    arc_skipped_count: int = 0          # arcs without computable center (e.g., missing IJK)
    limitations: list[str] = dc_field(default_factory=list)
    # Immutable safety flags
    provenance: str = "NC_RECONSTRUCTED_FROM_PARSED_TEXT"
    nc_file_executed: bool = False
    arc_chord_approximation_used: bool = False


def _arc_center_abs(
    sx: float,
    sy: float,
    sz: float,
    arc_i: float | None,
    arc_j: float | None,
    arc_k: float | None,
    plane: str,
) -> tuple[float, float, float] | None:
    """Compute absolute arc center from start position and IJK offsets.

    Returns absolute (cx, cy, cz) in mm, or None if IJK is insufficient for the plane.
    ARC_FALLBACK_TO_CHORD=NO — no approximation if IJK is missing.
    """
    i = arc_i if arc_i is not None else 0.0
    j = arc_j if arc_j is not None else 0.0
    k = arc_k if arc_k is not None else 0.0

    if plane == "G17":  # XY plane
        if arc_i is None and arc_j is None:
            return None
        return (sx + i, sy + j, sz + k)
    elif plane == "G18":  # XZ plane
        if arc_i is None and arc_k is None:
            return None
        return (sx + i, sy + j, sz + k)
    else:  # G19 — YZ plane
        if arc_j is None and arc_k is None:
            return None
        return (sx + i, sy + j, sz + k)


def _planar_radius(
    start: tuple[float, float, float],
    center: tuple[float, float, float],
    plane: str,
) -> float:
    """Radius from start to arc center in the active plane (mm)."""
    sx, sy, sz = start
    cx, cy, cz = center
    if plane == "G17":
        return math.sqrt((sx - cx) ** 2 + (sy - cy) ** 2)
    elif plane == "G18":
        return math.sqrt((sx - cx) ** 2 + (sz - cz) ** 2)
    else:  # G19
        return math.sqrt((sy - cy) ** 2 + (sz - cz) ** 2)


def reconstruct_nc_path(motions: list[ParsedNCMotion]) -> ReconstructedNCPath:
    """Build ReconstructedNCSegment list from ParsedNCMotion list.

    For arcs: arc_center computed analytically from start + IJK.
    For linear moves: arc_center=None, arc_radius=None, arc_fidelity=None.

    Safety: NC_RECONSTRUCTED_GEOMETRY_FROM_PARSED_NC_ONLY=YES
    """
    segments: list[ReconstructedNCSegment] = []
    arc_skipped = 0
    limitations: list[str] = []

    for m in motions:
        sx = m.start_x if m.start_x is not None else 0.0
        sy = m.start_y if m.start_y is not None else 0.0
        sz = m.start_z if m.start_z is not None else 0.0
        ex = m.end_x if m.end_x is not None else sx
        ey = m.end_y if m.end_y is not None else sy
        ez = m.end_z if m.end_z is not None else sz

        arc_center: tuple[float, float, float] | None = None
        arc_radius: float | None = None
        arc_fidelity: str | None = None

        if m.is_arc:
            arc_center = _arc_center_abs(
                sx, sy, sz, m.arc_i, m.arc_j, m.arc_k, m.plane
            )
            if arc_center is None:
                arc_skipped += 1
                lim = f"ARC_CENTER_INDETERMINATE_LINE_{m.nc_line}"
                if lim not in limitations:
                    limitations.append(lim)
            else:
                arc_radius = _planar_radius((sx, sy, sz), arc_center, m.plane)
                arc_fidelity = "EXACT"

        segments.append(ReconstructedNCSegment(
            sequence=m.sequence,
            nc_line=m.nc_line,
            source_text=m.source_text,
            motion_code=m.motion_code,
            is_rapid=m.is_rapid,
            is_arc=m.is_arc,
            start=(sx, sy, sz),
            end=(ex, ey, ez),
            arc_center=arc_center,
            arc_radius=arc_radius,
            arc_plane=m.plane if m.is_arc else None,
            arc_fidelity=arc_fidelity,
            feed_mmpm=m.feed_mmpm,
            tool_id_raw=m.tool_id_raw,
            wcs=m.wcs,
        ))

    if arc_skipped:
        limitations.append(
            f"ARC_CENTER_INDETERMINATE_COUNT={arc_skipped} — arcs missing IJK "
            "could not have center computed. ARC_FALLBACK_TO_CHORD=NO."
        )

    return ReconstructedNCPath(
        segments=segments,
        arc_skipped_count=arc_skipped,
        limitations=limitations,
    )
