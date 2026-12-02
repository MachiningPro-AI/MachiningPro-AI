# NC Machine Limit Verification

**Module**: `backend/nc/machine_limits.py`  
**Status**: ENGINEERING_PREVIEW — beta.8 release

## Overview

Checks whether reconstructed NC path endpoints stay within the axis travel limits
declared by the selected machine catalog entry.

**Safety invariants (always enforced):**
- `IS_DISPATCHABLE=ALWAYS_FALSE`
- `NC_FILE_EXECUTED=NO`
- `NC_MACHINE_LIMIT_VERIFICATION_CAN_APPROVE_PRODUCTION=NO`

## Classes

### `NcAxisViolation`
One overtravel event on a single axis endpoint.

| Field | Type | Description |
|-------|------|-------------|
| `axis` | `str` | Axis name: `X`, `Y`, or `Z` |
| `command_value` | `float` | Commanded endpoint (mm) |
| `limit_min` | `float` | Declared minimum travel (mm) |
| `limit_max` | `float` | Declared maximum travel (mm) |
| `excess` | `float` | Distance beyond limit (always > 0) |
| `nc_line` | `int` | Line number in NC text |
| `sequence` | `int` | Segment sequence number |
| `source_text` | `str` | Raw NC block text |

### `NcMachineLimitResult`

| Field | Type | Default | Description |
|-------|------|---------|-------------|
| `machine_id` | `str \| None` | `None` | Machine catalog ID |
| `status` | `str` | — | `PASS` / `FAIL` / `NOT_PERFORMED` |
| `segments_checked` | `int` | — | Number of segments checked |
| `axes_checked` | `list[str]` | `[]` | Axes with declared limits |
| `violations` | `list[NcAxisViolation]` | `[]` | All overtravel events |
| `warnings` | `list[str]` | `[]` | Non-critical advisory messages |
| `limitations` | `list[str]` | `[]` | Reasons why check is NOT_PERFORMED |
| `is_dispatchable` | `bool` | `False` | **Always False** |
| `nc_file_executed` | `bool` | `False` | **Always False** |
| `nc_machine_limit_verification_can_approve_production` | `bool` | `False` | **Always False** |

## Function

```python
check_nc_machine_limits(
    segments: list[ReconstructedNCSegment],
    axis_limits: list[AxisLimit],
    machine_id: str | None = None,
) -> NcMachineLimitResult
```

### Fail-closed rules

| Condition | Status |
|-----------|--------|
| `segments` is empty | `NOT_PERFORMED` + `NO_NC_SEGMENTS` limitation |
| `axis_limits` is empty | `NOT_PERFORMED` + `NO_AXIS_LIMITS` limitation |
| No X/Y/Z limits in `axis_limits` | `NOT_PERFORMED` + `NO_XYZ_AXIS_LIMITS` limitation |
| Any endpoint exceeds a limit | `FAIL` with violation detail |
| All endpoints within limits | `PASS` |

### What is checked

Both `start` and `end` endpoints of each `ReconstructedNCSegment` are checked
against every declared `AxisLimit` whose axis is `X`, `Y`, or `Z`. Rotary axes
(A, B, C) are silently skipped.

Z limits use a standard machining convention: `Z_MAX=0.0` (tool at part surface),
`Z_MIN=-z_travel_mm` (full depth).

## Integration

Called from `backend/full_analysis/orchestrator._run_nc_reconstruction_pipeline()`
at Step 7. Axis limits are derived from `MachineResult.x_travel_mm`,
`y_travel_mm`, `z_travel_mm` using symmetric ±X, ±Y, 0/−Z convention.

Result is serialised into `FullAnalysisResult.nc_machine_limit_status` and
`nc_machine_limit_violations`.
