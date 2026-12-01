# NC 3D Path Reconstruction — beta.8

**Status:** ENGINEERING_PREVIEW  
**NC_3D_RECONSTRUCTION_FROM_PARSED_NC_ONLY=YES**  
**IS_DISPATCHABLE=ALWAYS_FALSE**  
**NC_FILE_EXECUTED=NO**

---

## Overview

`backend/nc/reconstruct.py` converts `ParsedNCMotion` records (produced by
the modal-state NC parser) into `ReconstructedNCSegment` records — each
carrying a 3D start/end position pair, arc geometry (when analytically
determinable from IJK offsets), and provenance metadata.

**HARD RULE**: NC geometry in reconstructed segments originates exclusively
from parsed NC commands (`ParsedNCMotion`). CAM IR geometry is never
relabeled as reconstructed NC geometry.

---

## Pipeline Position

```
NCProgram IR
    └─ render_nc_program()           → G-code text
            └─ parse_nc_to_motions()  → ParsedNCMotion[]
                    └─ reconstruct_nc_path()  → ReconstructedNCPath
                            └─ compute_cam_nc_diff()  → CamNcAlignmentDiff
```

---

## Data Model

### `ReconstructedNCSegment`

| Field | Type | Description |
|-------|------|-------------|
| `sequence` | `int` | 1-based sequence number matching ParsedNCMotion |
| `nc_line` | `int` | 1-indexed line number in rendered NC text |
| `source_text` | `str` | The G-code line this segment came from |
| `motion_code` | `str` | `"G0"`, `"G1"`, `"G2"`, or `"G3"` |
| `is_rapid` | `bool` | True when motion_code is `"G0"` |
| `is_arc` | `bool` | True when motion_code is `"G2"` or `"G3"` |
| `start` | `tuple[float,float,float]` | Absolute start position (mm) |
| `end` | `tuple[float,float,float]` | Absolute end position (mm) |
| `arc_center` | `tuple[float,float,float] \| None` | Absolute arc center (mm); `None` for linear |
| `arc_radius` | `float \| None` | Arc radius in mm; `None` for linear or indeterminate |
| `arc_plane` | `str \| None` | `"G17"`, `"G18"`, or `"G19"` |
| `arc_fidelity` | `str \| None` | `"EXACT"` when analytically computed from IJK |
| `feed_mmpm` | `float \| None` | Programmed feed rate (mm/min); `None` for rapid |
| `tool_id_raw` | `str \| None` | Raw tool ID from NC text (e.g. `"T1"`); NOT catalog-mapped |
| `wcs` | `str \| None` | Work coordinate system code (e.g. `"G54"`) |
| `provenance` | `str` | Always `"NC_RECONSTRUCTED_FROM_PARSED_TEXT"` |
| `nc_file_executed` | `bool` | Always `False` |
| `arc_chord_approximation_used` | `bool` | Always `False` — no chord approximation |

### `ReconstructedNCPath`

| Field | Type | Description |
|-------|------|-------------|
| `segments` | `list[ReconstructedNCSegment]` | All reconstructed segments |
| `total_linear_distance_mm` | `float` | Sum of linear segment Euclidean distances |
| `total_arc_count` | `int` | Number of arc segments with computed center |
| `arc_chord_approximation_used` | `bool` | Always `False` |
| `nc_file_executed` | `bool` | Always `False` |
| `provenance` | `str` | Always `"NC_RECONSTRUCTED_FROM_PARSED_TEXT"` |

---

## Arc Geometry

Arc center is computed from IJK offsets relative to the motion start:

```
arc_center = (start_x + I, start_y + J, start_z + K)
arc_radius  = distance(start, arc_center) in active plane
```

This is analytically exact (no interpolation, no chord approximation).
`arc_fidelity = "EXACT"` when the center was computed this way.

**ARC_FALLBACK_TO_CHORD=NO** — if IJK offsets are absent, `arc_center` and
`arc_radius` are `None` and `arc_fidelity` is `None`. The segment is still
recorded with start/end positions; only the arc geometry fields are absent.

---

## Limitations

- **R-format arcs** (`G2 R10`) are not reconstructed. The parser marks these
  as `"R_FORMAT_ARC_SKIPPED"` in `unsupported_features` and they appear in
  `ReconstructedNCPath.segments` with `arc_center=None`.
- **5-axis arcs** (G17/G18/G19 switching mid-path) are tracked modally but
  the arc geometry formulas apply to the active plane only.
- **Tool catalog mapping**: `tool_id_raw` is the raw T-word from the NC text
  (`"T1"`, `"T2"` etc.). It is NOT resolved against the CAM tool catalog.

---

## Safety

```python
assert seg.nc_file_executed is False          # for every segment
assert seg.arc_chord_approximation_used is False
assert seg.provenance == "NC_RECONSTRUCTED_FROM_PARSED_TEXT"
```

See also: `docs/engineering/NC_PARSER_BETA8.md` (parser),
`docs/engineering/CAM_NC_ALIGNMENT_DIFF_BETA8.md` (diff).
