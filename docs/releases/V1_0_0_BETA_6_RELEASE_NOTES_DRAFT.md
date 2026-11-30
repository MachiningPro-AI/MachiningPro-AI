# MachiningPro AI v1.0.0-beta.6 — Production Fidelity & Machine Digital Twin Public Beta

**Release:** v1.0.0-beta.6 (DRAFT — NOT TAGGED, NOT RELEASED)
**Date:** 2026-11-30
**Status:** Public Beta — 3-axis / 4-axis focus

> **IMPORTANT:** This release is a Public Beta, qualified for 3-axis and 4-axis
> machining workflows. Full 5-axis production verification is NOT available in
> this release. See Known Limitations KL-28, KL-29, KL-30.

---

## What's New in beta.6

### Exact B-Rep Volume Measurement

- **B-Rep solid volume** via OpenCASCADE (OCC) `getMass` — machine-precision
  accuracy (≤ 3.2e-15 relative error on analytic primitives)
- **B-Rep Boolean stock removal** (`BREP_BOOLEAN_OCC`) — exact swept-volume
  subtraction for HIGH_FIDELITY mode
- **Remaining material volume** — `initial_volume − removed_volume` via B-Rep
- All volume results expose `volume_method` and `volume_fidelity` fields

### High-Fidelity Cutting Tool & Holder Geometry

- **Tool geometry** in HIGH_FIDELITY mode: `PARAMETRIC_BREP` solid built from
  catalog fields (diameter, length, type)
- **Holder geometry** in HIGH_FIDELITY mode: `PARAMETRIC_BREP` from catalog
- FAST/BALANCED modes retain `SIMPLIFIED` / `PARTIAL` fidelity (declared)
- Coverage: 63 cutting tools, 17 holders, all with parametric geometry

### Tool-Holder Assembly & Collision

- Stickout and gauge-length model: `stickout_mm` + `gauge_length_mm`
- Assembly collision per mode:
  - FAST: not enabled
  - BALANCED: enabled (SIMPLIFIED_CYLINDER fidelity)
  - HIGH_FIDELITY: enabled (PARAMETRIC_BREP fidelity)

### High-Fidelity Stock Removal Simulation

- Three quality modes with meaningfully different algorithms:

  | Mode | Stock Method | Volume Fidelity |
  |------|-------------|----------------|
  | FAST | Voxel approximation | APPROXIMATE_VOXEL |
  | BALANCED | Voxel + assembly collision | APPROXIMATE_VOXEL |
  | HIGH_FIDELITY | B-Rep Boolean (OCC) | BREP_EXACT |

- Every result now carries `QUALITY_MODE_PROVENANCE=CATALOG_PARAMETRIC`
- No HIGH_FIDELITY result silently falls back to approximate without disclosure

### Machine Digital Twin

- **Beta6Snapshot** model captures tool geometry, stock volume, and digital twin
  state in one canonical, immutable snapshot
- Three new Auto CAM report sections: 09a (Tool Geometry), 09b (Stock Volume),
  09c (Machine Digital Twin)
- All sections carry explicit safety declarations:
  `DIGITAL_TWIN_CAN_APPROVE_PRODUCTION=NO`
  `DIGITAL_TWIN_CAN_DISPATCH_CNC=NO`

### Machine Kinematic Verification

- Axis limit verification: linear (X/Y/Z) and rotary (A) axes
- Overtravel detection: `AxisViolation(axis, command_value, limit_min, limit_max, excess)`
- Three acceptance cases validated (reachable PASS, linear overtravel FAIL,
  rotary limit FAIL)
- Catalog coverage: 18/28 machines with linear limits, 5/28 with rotary (A)

### Machine Collision Framework

- 7 component check types: HEAD_PART, HEAD_STOCK, HEAD_FIXTURE, SPINDLE_PART,
  SPINDLE_FIXTURE, TABLE_TOOL, TABLE_HOLDER
- Returns `NOT_VERIFIABLE` without 3D body mesh (correctly fail-closed)

### Enhanced Reporting & Persistence

- Canonical report snapshot: all 5 export formats (PDF/DOCX/XLSX/JSON/ZIP)
  generated from a single `Beta6Snapshot` — no recalculation between formats
- Beta6 state survives backend restart: `AutoCamPlanStore._deserialise()` 
  re-enforces `_SAFETY_INVARIANTS` on every reload
- State immutability: reload/report/simulation never promotes engineering approval

---

## Known Limitations

### Critical / High

**KL-29 — SINGULARITY_CHECK=NOT_IMPLEMENTED**
5-axis kinematic singularity detection is not available. For 5-axis paths near
singularity configurations, axis limits are verified but singularity risk is
`NOT_CHECKED`. This is a known gap for 5-axis beta use.

**KL-30 — B/C axis limits not in machine catalog**
5-axis machines have architecture defined but no B/C rotary limits. 5-axis
kinematic verification returns `NOT_PERFORMED` for B/C axes.

### Medium

**KL-28 — 5-axis assembly collision at non-HOME orientation**
Assembly collision is verified at the HOME (zero) orientation. 5-axis head-tilt
and C-rotation interference is `NOT_PERFORMED`.

**KL-31 — Machine body mesh not in catalog**
Machine component geometry (column, saddle, table) is not seeded. All 7
component collision checks return `NOT_VERIFIABLE` without body mesh.
`MACHINE_MOTION_FIDELITY=TOOL_ONLY`.

### Existing (from beta.5 and earlier)

- **KL-26** — Gouge volume approximate (~0.42% error); geometry exact
- **KL-27** — Tool geometry parametric cylinder (not customer STEP)
- **KL-05** — Cutting parameters `NOT_AVAILABLE` for most materials
- **KL-21** — Holder collision uses SIMPLIFIED_CYLINDER fidelity
- Full list in `KNOWN_LIMITATIONS.md`

---

## Safety Declarations

The following safety locks are enforced in this release and cannot be bypassed:

- `DIGITAL_TWIN_CAN_APPROVE_PRODUCTION=NO`
- `DIGITAL_TWIN_CAN_RELEASE_PRODUCTION=NO`
- `DIGITAL_TWIN_CAN_DISPATCH_CNC=NO`
- `AUTO_CAM_CAN_DISPATCH_CNC=NO`
- `NC_PROGRAM_PRODUCTION_RELEASE=NO`
- `REAL_MACHINE_WRITE_FOUND=NO`
- `AUTO_APPROVAL_ADDED=NO`
- `REPORT_CAN_APPROVE_PRODUCTION=NO`
- `SIMULATION_CAN_APPROVE_PRODUCTION=NO`

---

## Regression Summary

4385 tests PASS / 0 failures / 22 pre-existing PDF skips.
TypeScript: 0 errors. Frontend build: CLEAN. Ruff: CLEAN (autocam + verification).

---

## Upgrade Notes

No database migration required from beta.5. Existing `AutoCamPlan` records
load with `beta6=None` (default). The `Beta6Snapshot` is populated only by
the beta.6 orchestrator path.

---

## Readiness

| Gate | Status |
|------|--------|
| Public Demo | YES |
| Closed Beta | YES |
| Public Beta (3-axis / 4-axis focus) | YES |
| Production | NO |

**Primary verified scope: 3-axis and 4-axis machining workflows.**
Full 5-axis production verification requires KL-28, KL-29, KL-30 resolution.
