"""Tests for NC line traceability model.

NC_LINE_TRACEABILITY_READY=YES
NC_TEXT_3D_BIDIRECTIONAL_LINK_READY=YES
"""
from __future__ import annotations

import pytest

from backend.nc.traceability import NcLineTrace, NcTraceabilityMap, build_traceability_map


# ---------------------------------------------------------------------------
# NcLineTrace
# ---------------------------------------------------------------------------

class TestNcLineTrace:
    def test_defaults(self):
        t = NcLineTrace(line_number=1, sequence=1, source_text="G0 X0 Y0")
        assert t.cam_operation_id == ""
        assert t.tool_id == ""
        assert t.motion_type == ""
        assert t.provenance == "NC_TEXT_PARSE"

    def test_fields(self):
        t = NcLineTrace(
            line_number=5,
            sequence=3,
            source_text="G1 X10 F200",
            cam_operation_id="OP_01",
            feature_id="F1",
            motion_type="FEED_LINEAR",
            provenance="CAM_MATCH",
        )
        assert t.line_number == 5
        assert t.cam_operation_id == "OP_01"
        assert t.motion_type == "FEED_LINEAR"


# ---------------------------------------------------------------------------
# NcTraceabilityMap.build_indices
# ---------------------------------------------------------------------------

class TestNcTraceabilityMapIndices:
    def _make_map(self):
        tmap = NcTraceabilityMap(nc_program_id="P1")
        tmap.lines = [
            NcLineTrace(1, 1, "G0 X0", cam_operation_id="OP_01", cam_segment_id="SEG_A", feature_id="F1"),
            NcLineTrace(2, 2, "G1 X10", cam_operation_id="OP_01", cam_segment_id="SEG_A", feature_id="F1"),
            NcLineTrace(3, 3, "G0 X20", cam_operation_id="OP_02", cam_segment_id="SEG_B", feature_id="F2"),
        ]
        tmap.build_indices()
        return tmap

    def test_cam_to_lines(self):
        tmap = self._make_map()
        assert tmap.cam_to_lines["SEG_A"] == [1, 2]
        assert tmap.cam_to_lines["SEG_B"] == [3]

    def test_feature_to_lines(self):
        tmap = self._make_map()
        assert tmap.feature_to_lines["F1"] == [1, 2]
        assert tmap.feature_to_lines["F2"] == [3]

    def test_operation_ranges(self):
        tmap = self._make_map()
        assert tmap.operation_nc_ranges["OP_01"] == (1, 2)
        assert tmap.operation_nc_ranges["OP_02"] == (3, 3)

    def test_lines_for_operation(self):
        tmap = self._make_map()
        assert tmap.lines_for_operation("OP_01") == (1, 2)
        assert tmap.lines_for_operation("MISSING") is None

    def test_lines_for_segment(self):
        tmap = self._make_map()
        assert tmap.lines_for_segment("SEG_A") == [1, 2]
        assert tmap.lines_for_segment("MISSING") == []

    def test_lines_for_feature(self):
        tmap = self._make_map()
        assert tmap.lines_for_feature("F1") == [1, 2]
        assert tmap.lines_for_feature("MISSING") == []

    def test_trace_at_line(self):
        tmap = self._make_map()
        t = tmap.trace_at_line(2)
        assert t is not None
        assert t.source_text == "G1 X10"
        assert tmap.trace_at_line(99) is None


# ---------------------------------------------------------------------------
# build_traceability_map
# ---------------------------------------------------------------------------

NC_SAMPLE = """\
( Program start )
G90 G94
G54
T1 M6
S3000 M3
G0 X0 Y0 Z5.0
G1 Z-2.0 F200
G1 X50.0 F500
G2 X60.0 Y10.0 I10.0 J0
G3 X70.0 Y0 I0 J-10.0
G0 Z5.0
M5
M30
%
"""

class TestBuildTraceabilityMap:
    def test_empty(self):
        tmap = build_traceability_map("")
        assert tmap.total_lines == 0
        assert tmap.motion_lines == 0
        assert tmap.lines == []

    def test_total_lines(self):
        tmap = build_traceability_map(NC_SAMPLE)
        assert tmap.total_lines == len(NC_SAMPLE.split("\n"))

    def test_motion_lines_counted(self):
        tmap = build_traceability_map(NC_SAMPLE)
        # G0, G1, G1, G2, G3, G0 = 6 motion lines
        assert tmap.motion_lines == 6

    def test_motion_types(self):
        tmap = build_traceability_map(NC_SAMPLE)
        types = {t.motion_type for t in tmap.lines if t.motion_type == "RAPID"}
        assert "RAPID" in types

    def test_feed_linear(self):
        tmap = build_traceability_map(NC_SAMPLE)
        feed_lines = [t for t in tmap.lines if t.motion_type == "FEED_LINEAR"]
        assert len(feed_lines) == 2

    def test_arc_types(self):
        tmap = build_traceability_map(NC_SAMPLE)
        cw = [t for t in tmap.lines if t.motion_type == "ARC_CW"]
        ccw = [t for t in tmap.lines if t.motion_type == "ARC_CCW"]
        assert len(cw) == 1
        assert len(ccw) == 1

    def test_comment_lines(self):
        tmap = build_traceability_map(NC_SAMPLE)
        comments = [t for t in tmap.lines if t.motion_type == "COMMENT"]
        assert len(comments) >= 1

    def test_no_cam_operations(self):
        tmap = build_traceability_map(NC_SAMPLE)
        for t in tmap.lines:
            assert t.cam_operation_id == ""

    def test_with_cam_operations(self):
        cam_ops = [
            {"operation_id": "OP_01", "segment_count": 3},
            {"operation_id": "OP_02", "segment_count": 2},
        ]
        tmap = build_traceability_map(NC_SAMPLE, cam_operations=cam_ops)
        # Motion lines with cam_match provenance should reference OP_01 or OP_02
        matched = [t for t in tmap.lines if t.cam_operation_id != ""]
        assert len(matched) > 0

    def test_provenance_cam_match(self):
        cam_ops = [{"operation_id": "OP_01", "segment_count": 10}]
        tmap = build_traceability_map(NC_SAMPLE, cam_operations=cam_ops)
        cam_matched = [t for t in tmap.lines if t.provenance == "CAM_MATCH"]
        assert len(cam_matched) > 0

    def test_provenance_nc_text_parse(self):
        tmap = build_traceability_map(NC_SAMPLE)
        for t in tmap.lines:
            assert t.provenance == "NC_TEXT_PARSE"

    def test_indices_built(self):
        cam_ops = [{"operation_id": "OP_01", "segment_count": 10}]
        tmap = build_traceability_map(NC_SAMPLE, cam_operations=cam_ops)
        # Should have operation ranges after build
        assert "OP_01" in tmap.operation_nc_ranges

    def test_sequence_numbers(self):
        tmap = build_traceability_map(NC_SAMPLE)
        motion_traces = [t for t in tmap.lines if t.sequence > 0]
        seqs = [t.sequence for t in motion_traces]
        assert seqs == sorted(seqs)
        assert seqs[0] == 1

    def test_non_motion_sequence_zero(self):
        tmap = build_traceability_map(NC_SAMPLE)
        for t in tmap.lines:
            if t.motion_type in ("COMMENT", "MODAL", "PROGRAM_MARKER"):
                assert t.sequence == 0

    def test_line_numbers_one_indexed(self):
        tmap = build_traceability_map(NC_SAMPLE)
        for t in tmap.lines:
            assert t.line_number >= 1
