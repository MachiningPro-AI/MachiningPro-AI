# CAM–NC Traceability Workflow

**Version:** 1.0.0-beta.10 (Part 3)  
**Status:** ENGINEERING_PREVIEW  
**Safety:** NC_PROGRAM_CAN_DISPATCH_CNC=NO

---

## Purpose

Traceability links every reconstructable NC line back to the CAM operation,
feature, tool, holder, and WCS that generated it.  This enables:

- **Bidirectional navigation:** select NC line → see CAM origin; select CAM
  operation → see NC range
- **Difference attribution:** CAM/NC position/feed/tool mismatches are anchored
  to specific NC line numbers
- **Audit trail:** engineer review and decision-package exports carry line-level
  provenance

---

## Data Model

```
NcLineTrace (per NC line)
├── line_number          int    — 1-indexed position in NC text
├── sequence             int    — G-code sequence counter (Nxxx or ordinal)
├── source_text          str    — raw NC line text
│
├── cam_operation_id     str?   — originating CAM operation ID
├── cam_segment_id       str?   — originating CAM path segment ID
├── feature_id           str?   — part feature this operation machines
│
├── tool_id              str?   — active tool at this line
├── holder_id            str?   — active holder at this line
├── wcs                  str?   — work-coordinate system (G54–G59)
│
└── motion_type          str    — RAPID / FEED_LINEAR / ARC_CW / ARC_CCW /
                                   TOOL_CHANGE / SPINDLE / MODAL / COMMENT /
                                   PROGRAM_MARKER / UNKNOWN

NcTraceabilityMap (index)
├── lines[]              NcLineTrace[]
├── by_line_number       {int → NcLineTrace}
├── by_cam_operation     {str → NcLineTrace[]}
└── by_feature           {str → NcLineTrace[]}
```

---

## Builder

`backend/nc/traceability.py` → `build_traceability_map(nc_text, cam_operations)`

- Parses NC text line by line
- Classifies each line's motion type via regex
- Matches to CAM operations by ordinal position (engineering preview)
  or by embedded provenance comment (post-processed NC)
- Returns `NcTraceabilityMap` with both forward and reverse indexes

---

## Provenance Modes

| Mode | Match Method | Accuracy |
|------|-------------|---------|
| `CAM_MATCH` (engineering preview) | Ordinal segment alignment | Approximate |
| `POST_COMMENT` | Embedded `(CAM_OP=…)` comment | Exact |

Engineering-preview NC produced by `backend/nc/generator.py` uses `CAM_MATCH`.

---

## UI Workflow

### NC Text → CAM Origin

1. User opens **GCODE** tab on the Autonomous Engineering page
2. User clicks an NC line
3. The traceability panel below the viewer shows:
   - Line number, raw text, motion type
   - CAM operation ID and segment ID (if available)
   - Feature ID, tool ID, holder ID, WCS
4. The sessionStorage key `machiningpro_nc_selected_line` is updated, allowing
   the CAD/CAM Workspace viewer to highlight the corresponding 3D segment on
   navigation

### CAM Operation → NC Range

The **STAGES** tab expands each pipeline stage's output JSON, which includes
the CAM operation list. Cross-referencing with the traceability map gives the
NC line range for that operation.

### Difference → NC Line

The **DIFF** tab (CamNcDiffTab) shows per-category mismatch counts. Each
mismatch references the NC line index (1-indexed) so the engineer can jump
to the **GCODE** tab and locate the deviating line.

---

## API

```
GET /api/autonomous/{id}/nc-text
```

Returns:

```json
{
  "nc_text":                   "O0001\nG21G17G90...",
  "nc_line_count":             39,
  "nc_hash":                   "sha256:…",
  "post_processor":            "HAAS_STYLE_3AXIS",
  "controller_dialect":        "HAAS_NGC",
  "engineering_status":        "ENGINEERING_PREVIEW",
  "nc_program_can_dispatch_cnc": false,
  "is_dispatchable":           false,
  "generated_at":              "2026-12-07T22:40:00Z"
}
```

`nc_program_can_dispatch_cnc` is **always `false`**. The backend sets this
unconditionally; no caller can override it.

---

## Known Limitations

| ID | Limitation |
|----|------------|
| KL-35 | Arc-centre reconstruction uses IJ(K) form; R-format arcs produce `ARC_FALLBACK_TO_CHORD=NO` (R arcs skipped in diff) |
| KL-50 | No interactive NC playback; traceability is static text-based only |
| KL-52 | Traceability map is built in the browser from result data; no server-side streaming for large NC programs |

---

## Related

- `backend/nc/traceability.py` — model and builder
- `backend/nc/diff.py` — 10 difference categories
- `docs/ui/GCODE_ENGINEERING_WORKSPACE.md`
- `docs/nc/NC_ROUNDTRIP_VERIFICATION.md`
- `docs/qualification/BETA10_PART3_GCODE_WORKSPACE_DECISION_PACKAGE_01.md`
