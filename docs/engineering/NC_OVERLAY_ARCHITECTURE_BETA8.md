# NC 3D Overlay Architecture — beta.8

**Status:** NC_3D_OVERLAY_READY=PARTIAL  
**Backend data model available; frontend 3D rendering deferred.**  
**IS_DISPATCHABLE=ALWAYS_FALSE**

---

## Status

In beta.8 the NC overlay **backend data model** (`backend/nc/overlay.py`) is
complete and tested. The **frontend 3D visualization** in the CAD/CAM
workspace is deferred to a future sprint (see `KNOWN_LIMITATIONS.md` KL-38).

---

## Architecture

```
compute_cam_nc_diff()          → CamNcAlignmentDiff
reconstruct_nc_path()          → ReconstructedNCPath
         │
         └─ build_nc_overlay() → NcOverlayViewModel
                 │
                 ├─ cam_segments: NcOverlaySegment[]  (from CAM IR)
                 ├─ nc_segments:  NcOverlaySegment[]  (from NC reconstruction)
                 ├─ diff:         CamNcAlignmentDiff
                 └─ available_modes: ["CAM_ONLY","NC_ONLY",
                                      "CAM_VS_NC_OVERLAY","DIFFERENCE_ONLY"]
```

---

## Visualization Modes

| Mode | Description |
|------|-------------|
| `CAM_ONLY` | Render only CAM toolpath segments |
| `NC_ONLY` | Render only NC-reconstructed path segments |
| `CAM_VS_NC_OVERLAY` | Render both CAM and NC overlaid with deviation coloring |
| `DIFFERENCE_ONLY` | Render only segments where `has_mismatch=True` |

---

## NcOverlaySegment

Each segment carries:

- `source`: `"CAM"` or `"NC"` — identifies the data origin
- `start`, `end`: `[x, y, z]` in mm (absolute machine coordinates)
- `arc_center`, `arc_radius`, `arc_plane`: arc geometry (NC segments only;
  CAM arc geometry deferred — see limitations)
- `feed_mmpm`, `tool_id_raw`, `wcs`: motion context
- `position_deviation_mm`: deviation against the matched opposite segment
- `has_mismatch`: True if position, feed, tool, or WCS mismatch detected
- `provenance`: `"CAM_IR_BLOCK"` or `"NC_RECONSTRUCTED_FROM_PARSED_TEXT"`

---

## NC vs CAM Geometry Sources

| Segment type | Geometry source |
|-------------|-----------------|
| CAM segments | NCProgram IR motion elements (`x`, `y`, `z` endpoint from dict) |
| NC segments | `ReconstructedNCSegment.start` / `.end` from parsed NC text |

**HARD RULE**: NC segment geometry always originates from `reconstruct_nc_path()`.
CAM geometry is never relabeled as NC geometry.

---

## Frontend TypeScript Types

The overlay view model is fully typed in `frontend/app/src/services/nc_path.ts`:

- `NcOverlayModeValue` — union of mode strings
- `NcOverlaySegment` — per-segment data
- `NcSegmentDeviation` — per-pair diff detail
- `CamNcAlignmentDiff` — alignment result
- `NcOverlayViewModel` — full overlay response

---

## Limitations (beta.8)

- **CAM arc geometry in overlay**: CAM segments in `NcOverlayViewModel` report
  `arc_center=None` and `arc_radius=None`. CAM arc center computation from
  the IR `i/j/k` offsets is deferred to a future sprint. NC arc geometry is
  computed analytically.
- **CAM start positions**: CAM segments report `start=[0,0,0]` (the IR does
  not chain start positions). Full CAM path chaining deferred.
- **Frontend 3D rendering**: `overlay_status="PARTIAL"`. The backend data
  model is complete; 3D WebGL/Three.js rendering in the CAD/CAM workspace
  panel is out of scope for beta.8 (KL-38).

---

## Safety

```python
assert vm.is_dispatchable is False
assert vm.nc_reconstructed_geometry_from_parsed_nc_only is True
assert vm.nc_file_executed is False
```
