# NC Renderer Architecture

**Version:** beta.7  
**Status:** ENGINEERING_PREVIEW  
**Safety:** `is_dispatchable=False` hardcoded; `production_released=False` hardcoded

## Overview

`backend/nc/renderer.py` converts an `NCProgram` IR to G-code text using a `PostProcessorProfile`. Output is always marked ENGINEERING_PREVIEW and never production-released.

## Safety Invariants (Hardcoded)

```
is_dispatchable        = False  (always, cannot be overridden)
is_engineering_preview = True   (always)
production_released    = False  (always)
```

These are set in `RenderResult.__post_init__` and enforced by `_ensure_safety()` before return.

## RenderResult

| Field                | Type    | Description                          |
|---------------------|---------|--------------------------------------|
| `text`              | str     | Rendered G-code text                 |
| `line_count`        | int     | Number of lines in `text`            |
| `errors`            | list    | Render errors (empty = clean)        |
| `warnings`          | list    | Non-fatal warnings                   |
| `is_dispatchable`   | bool    | **Always False**                     |
| `is_engineering_preview` | bool | **Always True**                 |
| `production_released` | bool  | **Always False**                     |
| `profile_id`        | str     | Post-processor profile used          |

## Supported Element Kinds

| Kind                          | G-code output             |
|------------------------------|---------------------------|
| `comment`                     | `( ... )`                 |
| `unit_declaration`            | `G21` (MM) / `G20` (INCH) |
| `plane_declaration`           | `G17/G18/G19`             |
| `coordinate_mode_declaration` | `G90/G91`                 |
| `feed_mode_declaration`       | `G94/G93`                 |
| `spindle_command`             | `S{rpm} M03/M04/M05`      |
| `coolant_command`             | `M08/M09`                 |
| `tool_change`                 | `T{n}M06`                 |
| `work_offset_declaration`     | `G54–G59`                 |
| `motion` (RAPID_LINEAR)       | `G0 X Y Z`                |
| `motion` (FEED_LINEAR)        | `G1 X Y Z F`              |
| `motion` (ARC_CW)             | `G2 X Y Z I J K F`        |
| `motion` (ARC_CCW)            | `G3 X Y Z I J K F`        |
| `drill_cycle`                 | `G81/G83 R Z F`           |
| `program_end`                 | `M30`                     |

## Safety Banner

Every rendered program includes a safety banner as G-code comments:

```
( ENGINEERING PREVIEW - OFFLINE VALIDATION REQUIRED )
( NC_PROGRAM_CAN_DISPATCH_CNC=NO )
( IS_DISPATCHABLE=FALSE )
( MACHINE_REVIEW_REQUIRED_BEFORE_USE )
```

## Known Limitations (beta.7)

- KL-33: 5-axis (A/B/C axes) not rendered; only X/Y/Z supported
- KL-34: Post-processor profiles are PREVIEW status; no machine-specific certification
- Subroutine / subprogram calls not supported
- Parametric variables not supported
