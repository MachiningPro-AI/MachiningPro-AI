# NC Roundtrip Verification

**Version:** beta.7  
**Status:** OFFLINE_ONLY  
**Purpose:** Geometric fidelity check: IR → G-code → re-parsed positions ≈ original IR positions

## Overview

`backend/nc/roundtrip.py` verifies that positions in an `NCProgram` IR are preserved when rendered to G-code text and re-parsed. This is an **offline** check only — it does not involve a real CNC controller.

## Safety Invariants

```
is_dispatchable = False  (always, roundtrip passing does NOT authorize dispatch)
provenance      = "ROUNDTRIP_OFFLINE_ONLY"
```

A PASS status means the geometric fidelity of the NC text has been verified offline. It does **not** mean the program is safe for a real machine.

## RoundtripResult

| Field                       | Type            | Description                              |
|----------------------------|-----------------|------------------------------------------|
| `status`                   | str             | PASS / FAIL / PARTIAL / NOT_PERFORMED    |
| `max_position_deviation_mm`| float           | Worst-case XYZ deviation across segments |
| `mismatch_count`           | int             | Segments with deviation > 0.01mm        |
| `segment_count`            | int             | Total motion segments in IR              |
| `matched_count`            | int             | Segments successfully matched            |
| `deviations`               | list            | Per-segment deviation details            |
| `nc_text_line_count`       | int             | Lines in rendered G-code                 |
| `is_dispatchable`          | bool            | **Always False**                         |
| `provenance`               | str             | "ROUNDTRIP_OFFLINE_ONLY"                 |
| `errors`                   | list            | Errors that prevented comparison         |
| `warnings`                 | list            | Non-blocking issues                      |

## Status Definitions

| Status         | Condition                                             |
|---------------|-------------------------------------------------------|
| `NOT_PERFORMED`| No motion segments in IR (empty program)             |
| `PASS`         | All segments matched; mismatch_count == 0            |
| `PARTIAL`      | Some segments matched; mismatch_count > 0            |
| `FAIL`         | Render error or zero positions extracted              |

## Tolerance

Position deviation tolerance: **0.01 mm**. Any segment with `deviation > 0.01mm` counts as a mismatch.

## Position Extraction

IR positions come from `ToolpathGroupFE.points` (flat `[x0,y0,z0,...]`). Text positions are extracted by scanning G-code lines for `X`, `Y`, `Z` words via regex, tracking the current machine position through each motion command.

## Limitations (beta.7)

- KL-35: Position extraction uses regex; modal G-code state not fully tracked
- Arc midpoints not verified (only endpoint)
- Feed/speed deviation tracking present but tolerance threshold not enforced for this beta
