# NC Reconstruction Pipeline (beta.8)

**Integrated in**: `backend/full_analysis/orchestrator._run_nc_reconstruction_pipeline()`  
**Status**: ENGINEERING_PREVIEW

## Purpose

After Full Auto Analysis generates an NC program, the reconstruction pipeline
verifies that the NC text round-trips back to geometry that matches the original
CAM toolpath. This is an independent geometry check — it never substitutes for
engineer review.

**Hard rule**: `NC_RECONSTRUCTED_GEOMETRY_FROM_PARSED_NC_ONLY=YES`  
The 3D overlay always uses parsed-NC geometry, never CAM geometry as a proxy.

## Pipeline stages

```
NC text
  │
  ▼ Step 1: parse_nc_to_motions()
  │   ParsedNCParserResult + list[ParsedNCMotion]
  │
  ▼ Step 2: reconstruct_nc_path()
  │   ReconstructedNCPath (segments with start/end XYZ)
  │
  ▼ Step 3: compute_cam_nc_diff()
  │   CamNcDiff (position/feed/tool/wcs/arc deviations)
  │
  ▼ Step 4: build_nc_overlay()
  │   NcOverlayData (up to 2000 segments serialised as dicts)
  │
  ▼ Step 5: Modal state summary
  │   unit mode from ParsedNCParserResult.units_declared
  │
  ▼ Step 6: Rapid count
  │   count segments with is_rapid=True
  │
  ▼ Step 7: check_nc_machine_limits()
      NcMachineLimitResult
```

## FullAnalysisResult fields populated

| Field | Source |
|-------|--------|
| `nc_reconstruction_status` | Step 2 |
| `nc_segment_count` | Step 2 |
| `nc_cam_segment_count` | Step 3 |
| `nc_matched_segment_count` | Step 3 |
| `nc_max/mean/rms_position_deviation_mm` | Step 3 |
| `nc_feed_mismatch_count` | Step 3 |
| `nc_tool_mismatch_count` | Step 3 |
| `nc_wcs_mismatch_count` | Step 3 |
| `nc_arc_mismatch_count` | Step 3 |
| `nc_position/feed/tool/wcs/arc_status` | Step 3 |
| `nc_overlay_segments` | Step 4 (NC geometry) |
| `nc_cam_overlay_segments` | Step 4 (CAM geometry) |
| `nc_modal_status` | Step 5 |
| `nc_unit_status` | Step 5 |
| `nc_rapid_count` | Step 6 |
| `nc_rapid_safety_status` | Step 6 |
| `nc_machine_limit_status` | Step 7 |
| `nc_machine_limit_violations` | Step 7 |
| `nc_overall_status` | Derived from all steps |

## Fail-closed behaviour

- If NC generation was blocked (no `nc_text`), the pipeline is skipped entirely
  and all NC fields remain `NOT_PERFORMED`/`0`/`[]`.
- If any step raises an unhandled exception, that step's status is set to
  `NOT_PERFORMED` or `ERROR` and the pipeline continues to the next step.
- An exception string (Traceback, AttributeError, etc.) is **never stored** in
  a status field.

## Safety invariants

The pipeline never sets:
- `full_auto_analysis_can_approve_production=True`
- `nc_program_can_dispatch_cnc=True`
- `real_machine_write_enabled=True`
- `auto_approval_added=True`
- `is_dispatchable=True`

These are hard-coded `False` in `FullAnalysisResult` and cannot be overridden
by pipeline output.
