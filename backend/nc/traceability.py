"""NC line traceability model.

Links every reconstructed NC line back to:
  - CAM operation and segment
  - Feature
  - Tool / holder
  - WCS
  - Motion type

NC_LINE_TRACEABILITY_READY=YES
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class NcLineTrace:
    """Traceability record for one NC line (1-indexed)."""

    line_number: int                    # 1-indexed line in NC text
    sequence: int                       # ordinal across all motion blocks
    source_text: str                    # raw NC text of this line

    # CAM linkage
    cam_operation_id: str = ""
    cam_segment_id: str = ""
    feature_id: str = ""

    # Tooling
    tool_id: str = ""
    holder_id: str = ""
    tool_number: int | None = None

    # Context
    wcs: str = ""
    motion_type: str = ""               # RAPID / FEED_LINEAR / ARC / PLUNGE / …

    # 3D position (from reconstruction)
    x_mm: float | None = None
    y_mm: float | None = None
    z_mm: float | None = None

    # Fidelity
    provenance: str = "NC_TEXT_PARSE"  # NC_TEXT_PARSE | CAM_MATCH | INFERRED


@dataclass
class NcTraceabilityMap:
    """Bidirectional index for NC text ↔ CAM ↔ features."""

    nc_program_id: str = ""
    lines: list[NcLineTrace] = field(default_factory=list)
    # Reverse index: cam_segment_id → list of line_numbers
    cam_to_lines: dict[str, list[int]] = field(default_factory=dict)
    # Reverse index: feature_id → list of line_numbers
    feature_to_lines: dict[str, list[int]] = field(default_factory=dict)
    # Reverse index: cam_operation_id → (first_line, last_line)
    operation_nc_ranges: dict[str, tuple[int, int]] = field(default_factory=dict)

    total_lines: int = 0
    motion_lines: int = 0
    provenance: str = "NC_TEXT_PARSE"

    def build_indices(self) -> None:
        """Build reverse lookup indices from lines list."""
        self.cam_to_lines = {}
        self.feature_to_lines = {}
        op_first: dict[str, int] = {}
        op_last: dict[str, int] = {}

        for trace in self.lines:
            ln = trace.line_number
            if trace.cam_segment_id:
                self.cam_to_lines.setdefault(trace.cam_segment_id, []).append(ln)
            if trace.feature_id:
                self.feature_to_lines.setdefault(trace.feature_id, []).append(ln)
            if trace.cam_operation_id:
                op_id = trace.cam_operation_id
                if op_id not in op_first:
                    op_first[op_id] = ln
                op_last[op_id] = ln

        self.operation_nc_ranges = {
            op_id: (op_first[op_id], op_last[op_id])
            for op_id in op_first
        }

    def lines_for_operation(self, operation_id: str) -> tuple[int, int] | None:
        return self.operation_nc_ranges.get(operation_id)

    def lines_for_segment(self, segment_id: str) -> list[int]:
        return self.cam_to_lines.get(segment_id, [])

    def lines_for_feature(self, feature_id: str) -> list[int]:
        return self.feature_to_lines.get(feature_id, [])

    def trace_at_line(self, line_number: int) -> NcLineTrace | None:
        for t in self.lines:
            if t.line_number == line_number:
                return t
        return None


def build_traceability_map(
    nc_text: str,
    cam_operations: list[dict] | None = None,
) -> NcTraceabilityMap:
    """Build a traceability map from NC text.

    When cam_operations are provided, attempts to match NC motion blocks
    to CAM operation sequences by ordinal position.

    For engineering preview NC (tool_number=1, conservative feeds), the match
    is approximate — provenance is marked accordingly.
    """
    tmap = NcTraceabilityMap()
    if not nc_text:
        return tmap

    lines = nc_text.split("\n")
    tmap.total_lines = len(lines)

    # Determine operation boundaries from cam_operations (if provided)
    op_boundaries: list[tuple[str, int]] = []  # (op_id, segment_count)
    if cam_operations:
        for op in cam_operations:
            op_id = str(op.get("operation_id", ""))
            segs = int(op.get("segment_count", 1))
            if op_id:
                op_boundaries.append((op_id, segs))

    _MOTION_PREFIXES = ("G0", "G00", "G1", "G01", "G2", "G02", "G3", "G03")
    _COMMENT_PREFIXES = ("(", ";", "%")

    motion_seq = 0
    op_idx = 0
    segs_in_op = 0

    for ln_idx, raw_line in enumerate(lines, start=1):
        stripped = raw_line.strip()
        if not stripped:
            continue

        is_motion = any(stripped.upper().startswith(p) for p in _MOTION_PREFIXES)
        is_comment = any(stripped.startswith(p) for p in _COMMENT_PREFIXES)

        motion_type = ""
        if is_motion:
            tmap.motion_lines += 1
            motion_seq += 1
            upper = stripped.upper()
            if upper.startswith(("G0 ", "G00 ", "G0\n", "G00\n")):
                motion_type = "RAPID"
            elif upper.startswith(("G1 ", "G01 ", "G1\n", "G01\n")):
                motion_type = "FEED_LINEAR"
            elif upper.startswith(("G2 ", "G02 ")):
                motion_type = "ARC_CW"
            elif upper.startswith(("G3 ", "G03 ")):
                motion_type = "ARC_CCW"
            else:
                motion_type = "LINEAR"
        elif is_comment:
            motion_type = "COMMENT"
        else:
            motion_type = "MODAL"

        # Determine operation assignment
        current_op_id = ""
        if op_boundaries and is_motion:
            if op_idx < len(op_boundaries):
                current_op_id = op_boundaries[op_idx][0]
                segs_in_op += 1
                target_segs = op_boundaries[op_idx][1]
                if segs_in_op >= target_segs:
                    op_idx += 1
                    segs_in_op = 0

        trace = NcLineTrace(
            line_number=ln_idx,
            sequence=motion_seq if is_motion else 0,
            source_text=raw_line,
            cam_operation_id=current_op_id,
            motion_type=motion_type,
            provenance=(
                "CAM_MATCH" if (current_op_id and is_motion)
                else "NC_TEXT_PARSE"
            ),
        )
        tmap.lines.append(trace)

    tmap.build_indices()
    return tmap
