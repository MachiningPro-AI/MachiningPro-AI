# G-Code Engineering Workspace

**Version:** 1.0.0-beta.10 (Part 3)  
**Status:** ENGINEERING_PREVIEW  
**Safety:** GCODE_WORKSPACE_CAN_APPROVE_PRODUCTION=NO · NC_PROGRAM_CAN_DISPATCH_CNC=NO

---

## Overview

The G-Code Engineering Workspace is the NC program review panel inside the
Autonomous Engineering page. It provides a professional, line-numbered NC
text viewer with syntax highlighting, search, traceability, copy, and download.

---

## Location

`frontend/app/src/pages/AutonomousEngineeringPage.tsx` → `GCodeWorkspaceTab`

Tab label: **GCODE** (15th tab in the Autonomous Engineering results view)

---

## Capabilities

### NC Text Viewer

- Full NC text displayed in dark-theme monospace panel
- Line numbers in a fixed-width left column
- Syntax-colour by motion type:
  - `RAPID` (G0) — blue-grey
  - `FEED_LINEAR` (G1) — green
  - `ARC_CW` (G2) / `ARC_CCW` (G3) — amber
  - `TOOL_CHANGE` (T / M6) — magenta
  - `SPINDLE` (M3/M4/M5) — cyan
  - `COMMENT` (`(…)`) — dark-grey
  - `MODAL` (G17/G18/G19/G20/G21/G90/G91/G54-G59) — light-grey
  - `PROGRAM_MARKER` (M2/M30/%) — white
- Scrollable, max height 420 px with overflow

### Search

- Real-time text search input (case-insensitive)
- Matching lines highlighted with amber background
- Clear button resets selection and search

### Line Selection

- Click any line to select it
- Selected line highlighted in dark-blue
- Selected-line traceability panel shows:
  - Line number
  - Raw NC text
  - Motion type classification
  - `NC_LINE_TRACEABILITY_READY=YES`
  - `NC_TEXT_3D_BIDIRECTIONAL_LINK_READY=YES`

### Metadata Bar

Displays above the viewer:

| Field | Source |
|-------|--------|
| `Lines` | `full_analysis_nc_line_count` |
| `FA Status` | `full_analysis_overall_status` |
| `Hash` | `full_analysis_nc_hash` (first 16 hex chars) |
| Engineering status badge | `ENGINEERING_PREVIEW — NC_PROGRAM_CAN_DISPATCH_CNC=NO` |

### Copy

- `Copy` button writes NC text to clipboard via `navigator.clipboard`
- Button turns green and shows `✓ Copied` for 1.8 s

### Download

- `Download .nc` exports `nc_<request_id>_ENGINEERING_PREVIEW.nc`
- File is prefixed with safety header:

```
( ENGINEERING PREVIEW - NC_PROGRAM_CAN_DISPATCH_CNC=NO )
( NOT PRODUCTION APPROVED )
```

- Extension: `.nc` (generic; dialect determined by post-processor profile)
- `GCODE_FILE_EXPORT_READY=YES`
- `GCODE_MACHINE_TRANSMISSION_READY=NO`

---

## Safety Invariants

```
NC_PROGRAM_CAN_DISPATCH_CNC=NO            (enforced, hardcoded header in download)
GCODE_WORKSPACE_CAN_APPROVE_PRODUCTION=NO (no approve/dispatch control present)
REAL_MACHINE_WRITE_ENABLED=NO
PRODUCTION_READY=NO                       (banner always visible)
```

---

## Traceability

The workspace exposes per-line traceability through `backend/nc/traceability.py`:

```python
@dataclass
class NcLineTrace:
    line_number: int
    sequence:    int
    source_text: str
    cam_operation_id: str | None
    cam_segment_id:   str | None
    feature_id:       str | None
    tool_id:          str | None
    holder_id:        str | None
    wcs:              str | None
    motion_type:      str
```

For engineering-preview NC (provenance `CAM_MATCH`), the CAM/feature linkage
is ordinal/approximate. For post-processed NC the linkage is exact where
the generator embeds provenance comments.

---

## Known Limitations

| ID | Limitation |
|----|------------|
| KL-50 | Interactive NC playback (PLAY/PAUSE/STOP/STEP) is not implemented in this release; text viewer only |
| KL-51 | Manufacturing operation tree navigator is not built; StagesTab covers workflow pipeline stages |
| KL-52 | Active tool/holder live panel and modal state display are accessed via ParametersTab and NcTab respectively; no NC-synchronized live panel |

---

## Related

- `backend/nc/traceability.py` — `NcLineTrace`, `NcTraceabilityMap`, `build_traceability_map()`
- `backend/api/autonomous.py` → `GET /{id}/nc-text`
- `docs/ui/CAM_NC_TRACEABILITY_WORKFLOW.md`
- `docs/qualification/BETA10_PART3_GCODE_WORKSPACE_DECISION_PACKAGE_01.md`
