# CAM/NC Alignment Diff — beta.8

**Status:** ENGINEERING_PREVIEW  
**CAM_NC_DIFF_EQUALS_MACHINE_VERIFICATION=NO**  
**IS_DISPATCHABLE=ALWAYS_FALSE**

---

## Overview

`backend/nc/diff.py` computes a structured deviation report comparing
the CAM IR toolpath against the NC-reconstructed path:

- **Position deviation** per segment (Euclidean, endpoint-to-endpoint)
- **Feed mismatch** (CAM programmed feed vs NC parsed feed)
- **Tool mismatch** (CAM tool number vs NC raw tool ID)
- **WCS mismatch** (CAM work offset ref vs NC G54–G59 code)
- **Motion type mismatch** (G0/G1 vs G2/G3)
- **Arc radius mismatch** (computed radius deviation > threshold)

This is an **offline engineering metric** only. It does not constitute
machine verification or approval for production use.

---

## Tolerances

| Parameter | Value | Source |
|-----------|-------|--------|
| `POSITION_TOLERANCE_MM` | `0.01` mm | `ROUNDTRIP_ENGINEERING_SPEC_0.01mm` |
| `FEED_TOLERANCE_MMPM` | `1.0` mm/min | Engineering judgment |
| `ARC_RADIUS_TOLERANCE_MM` | `0.05` mm | Engineering judgment |

These tolerances are soft thresholds for classification only. They do NOT
imply any machine accuracy guarantee.

---

## CAM Motion Extraction

`_extract_cam_motions_with_context(ir_blocks)` iterates NCProgram IR blocks
sequentially, tracking:

- **Active tool** — updated when a block sets `tool_number`
- **Active WCS ref** — updated when a block sets `wcs_ref`
- **Motion elements** — extracted from `elem["kind"] == "motion"` entries

The function returns a list of `(data_dict, tool_number, wcs_ref)` tuples.
CAM block dict keys: `x`, `y`, `z`, `feed_rate`, `motion_type`, `i`, `j`, `k`.

---

## Comparison Strategy

**Ordered (index-aligned) matching** — cam[i] is compared against nc[i].
If counts differ, comparison is limited to `min(cam_count, nc_count)` pairs.
A count difference is recorded as a warning but does not prevent comparison
of the common prefix.

For each pair:
1. Position deviation = Euclidean distance between CAM endpoint and NC endpoint
2. `within_tolerance = position_deviation <= POSITION_TOLERANCE_MM`
3. Feed mismatch = `|cam_feed - nc_feed| > FEED_TOLERANCE_MMPM`
4. Tool mismatch = CAM `tool_number` as `"T{n}"` ≠ NC `tool_id_raw`
5. WCS mismatch = `WORK_OFFSET_REF_TO_GCODE[cam_wcs_ref]` ≠ NC `wcs`
6. Motion type mismatch = `MOTION_TYPE_TO_GCODE[cam_type]` ∩ `{nc_code}` = ∅
7. Arc mismatch = both arcs, `|cam_radius - nc_radius| > ARC_RADIUS_TOLERANCE_MM`

---

## CamNcAlignmentDiff Fields

| Field | Description |
|-------|-------------|
| `max_position_deviation_mm` | Maximum per-segment Euclidean deviation |
| `mean_position_deviation_mm` | Mean over compared segments |
| `rms_position_deviation_mm` | RMS over compared segments |
| `position_mismatch_count` | Segments exceeding `POSITION_TOLERANCE_MM` |
| `feed_mismatch_count` | Segments with feed outside tolerance |
| `tool_mismatch_count` | Segments with tool ID mismatch |
| `wcs_mismatch_count` | Segments with WCS mismatch |
| `motion_type_mismatch_count` | Segments with motion type mismatch |
| `arc_mismatch_count` | Arc segments with radius outside tolerance |
| `deviations` | Per-segment `SegmentDeviation` detail list |
| `is_dispatchable` | **Always `False`** — immutable safety flag |
| `cam_nc_diff_equals_machine_verification` | **Always `False`** |

---

## WCS Mapping

```python
WORK_OFFSET_1 → G54
WORK_OFFSET_2 → G55
WORK_OFFSET_3 → G56
WORK_OFFSET_4 → G57
WORK_OFFSET_5 → G58
WORK_OFFSET_6 → G59
```

---

## Limitations

- **Ordered matching only** — does not perform sequence alignment. If the NC
  preamble inserts extra lines before the first cutting move, matched pairs
  will be offset. The count mismatch warning flags this.
- **R-format arcs** are not reconstructed by the parser; NC arc segments
  with skipped R-format arcs will show position deviation against the
  corresponding CAM arc segment.
- **Tool catalog** — comparison uses raw T-word (`"T1"`) vs CAM `tool_number`
  as `"T{n}"`. Complex tool change sequences (e.g. M6 without T) may cause
  spurious tool mismatches.
- **Multi-axis kinematics** — position deviation is Euclidean endpoint-to-
  endpoint in machine coordinates. It does not account for TCP/rotary
  kinematics on 5-axis machines.

---

## Safety

```python
assert diff.is_dispatchable is False
assert diff.cam_nc_diff_equals_machine_verification is False
assert diff.nc_file_executed is False
```

A passing diff (all deviations within tolerance, no mismatches) does NOT
mean the NC program is safe to run. Human engineer review and machine-
specific commissioning remain mandatory.
