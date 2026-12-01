"""
NC 3D Overlay View Model — backend data model for CAM-vs-NC 3D visualization.

Provides structured data for four visualization modes:
    CAM_ONLY         — render CAM toolpath segments only
    NC_ONLY          — render NC reconstructed path only
    CAM_VS_NC_OVERLAY — render both CAM and NC overlaid
    DIFFERENCE_ONLY  — render only segments with deviation > threshold

NC_3D_OVERLAY_READY=PARTIAL (beta.8) — backend data model only.
Frontend 3D rendering in CAD/CAM workspace is deferred to a future sprint.

HARD RULE: NC geometry in this model MUST originate from ParsedNCMotion/
ReconstructedNCSegment — never from CAM geometry relabeled as NC.

Safety:
    IS_DISPATCHABLE=ALWAYS_FALSE
    NC_RECONSTRUCTED_GEOMETRY_FROM_PARSED_NC_ONLY=YES
    NC_FILE_EXECUTED=NO
"""

from __future__ import annotations

from dataclasses import dataclass
from dataclasses import field as dc_field
from typing import Literal

from .diff import CamNcAlignmentDiff
from .reconstruct import ReconstructedNCSegment

__all__ = [
    "NcOverlayMode",
    "NcOverlaySegment",
    "NcOverlayViewModel",
    "build_nc_overlay",
]

NcOverlayMode = Literal[
    "CAM_ONLY",
    "NC_ONLY",
    "CAM_VS_NC_OVERLAY",
    "DIFFERENCE_ONLY",
]


@dataclass
class NcOverlaySegment:
    """One segment in the overlay view model (either CAM or NC origin)."""

    source: str             # "CAM" | "NC"
    sequence: int
    motion_code: str        # "G0"|"G1"|"G2"|"G3" or CAM motion type string
    is_rapid: bool
    is_arc: bool
    start: list[float]      # [x, y, z] in mm
    end: list[float]        # [x, y, z] in mm
    arc_center: list[float] | None = None   # [x, y, z] absolute mm; None for linear
    arc_radius: float | None = None
    arc_plane: str | None = None
    feed_mmpm: float | None = None
    tool_id_raw: str | None = None          # NC only; CAM uses catalog ID
    wcs: str | None = None
    # Deviation info (populated for overlay/diff modes)
    position_deviation_mm: float | None = None
    has_mismatch: bool = False
    # Safety
    provenance: str = "UNKNOWN"


@dataclass
class NcOverlayViewModel:
    """Backend data model for CAM-vs-NC 3D overlay visualization.

    NC_3D_OVERLAY_READY=PARTIAL (beta.8):
        Backend data model provided; frontend 3D rendering deferred.

    Available modes: CAM_ONLY, NC_ONLY, CAM_VS_NC_OVERLAY, DIFFERENCE_ONLY.

    Safety:
        NC_RECONSTRUCTED_GEOMETRY_FROM_PARSED_NC_ONLY=YES
        IS_DISPATCHABLE=ALWAYS_FALSE
        NC_FILE_EXECUTED=NO
    """

    cam_segments: list[NcOverlaySegment] = dc_field(default_factory=list)
    nc_segments: list[NcOverlaySegment] = dc_field(default_factory=list)
    diff: CamNcAlignmentDiff | None = None
    available_modes: list[str] = dc_field(
        default_factory=lambda: [
            "CAM_ONLY",
            "NC_ONLY",
            "CAM_VS_NC_OVERLAY",
            "DIFFERENCE_ONLY",
        ]
    )
    overlay_status: str = "PARTIAL"     # "PARTIAL" in beta.8
    overlay_note: str = (
        "NC_3D_OVERLAY_READY=PARTIAL — backend data model available; "
        "frontend 3D rendering in CAD/CAM workspace deferred."
    )
    # Immutable safety flags
    is_dispatchable: bool = False
    nc_reconstructed_geometry_from_parsed_nc_only: bool = True
    nc_file_executed: bool = False


def build_nc_overlay(
    ir_blocks: list,
    nc_reconstructed_segments: list[ReconstructedNCSegment],
    diff: CamNcAlignmentDiff | None = None,
) -> NcOverlayViewModel:
    """Build NcOverlayViewModel from CAM IR blocks and reconstructed NC segments.

    Extracts CAM motion geometry from IR blocks and wraps NC segments.
    NC geometry originates exclusively from reconstruct_nc_path() output.
    """
    # Build CAM overlay segments
    cam_segs: list[NcOverlaySegment] = []
    cam_seq = 0
    for block in ir_blocks:
        for elem in block.elements:
            if elem.get("kind") != "motion":
                continue
            data = elem.get("data", {})
            mt = data.get("motion_type", "")
            is_rapid = mt == "RAPID_LINEAR"
            is_arc = mt in ("ARC_CW", "ARC_CCW")
            cam_seq += 1

            cam_x = float(data.get("x") or 0.0)
            cam_y = float(data.get("y") or 0.0)
            cam_z = float(data.get("z") or 0.0)

            cam_segs.append(NcOverlaySegment(
                source="CAM",
                sequence=cam_seq,
                motion_code=mt,
                is_rapid=is_rapid,
                is_arc=is_arc,
                start=[0.0, 0.0, 0.0],  # CAM start resolved from prior context
                end=[cam_x, cam_y, cam_z],
                feed_mmpm=(
                    float(data.get("feed_rate"))
                    if data.get("feed_rate") is not None
                    else None
                ),
                provenance="CAM_IR_BLOCK",
            ))

    # Build NC overlay segments from reconstructed path
    nc_segs: list[NcOverlaySegment] = []
    for s in nc_reconstructed_segments:
        pos_dev: float | None = None
        has_mm = False
        if diff:
            for d in diff.deviations:
                if d.nc_index == s.sequence - 1:
                    pos_dev = d.position_deviation_mm
                    has_mm = (
                        not d.within_tolerance
                        or d.feed_mismatch
                        or d.tool_mismatch
                        or d.wcs_mismatch
                    )
                    break

        nc_segs.append(NcOverlaySegment(
            source="NC",
            sequence=s.sequence,
            motion_code=s.motion_code,
            is_rapid=s.is_rapid,
            is_arc=s.is_arc,
            start=list(s.start),
            end=list(s.end),
            arc_center=list(s.arc_center) if s.arc_center else None,
            arc_radius=s.arc_radius,
            arc_plane=s.arc_plane,
            feed_mmpm=s.feed_mmpm,
            tool_id_raw=s.tool_id_raw,
            wcs=s.wcs,
            position_deviation_mm=pos_dev,
            has_mismatch=has_mm,
            provenance="NC_RECONSTRUCTED_FROM_PARSED_TEXT",
        ))

    return NcOverlayViewModel(
        cam_segments=cam_segs,
        nc_segments=nc_segs,
        diff=diff,
    )
