# MachiningPro AI v1.0.0-beta.7 — Full Automatic Analysis & NC Verification Public Beta

**Version:** 1.0.0-beta.7  
**Date:** 2026-11-30  
**Status:** PUBLIC_BETA_READY · PRODUCTION_READY=NO  
**Qualification:** PASS_BETA7_FINAL_GATE_BEFORE_RC_01 · PASS_V1_0_0_BETA_7_RC_01  

---

## What's New in beta.7

### Full Automatic Analysis — One-Command CAD-to-Engineering-Review

Beta.7 introduces the **Full Automatic Analysis** pipeline: a single API call (`POST /api/full-analysis/run`) that executes a 25-stage engineering workflow from CAD input to a complete engineering preview ready for review.

**Supported workflow stages:**

| Stage | Capability |
|---|---|
| S01 | Input resolution and validation |
| S02 | CAD import (STEP/IGES/DXF/STL) |
| S03 | Geometry validation |
| S04 | Automatic feature recognition |
| S05 | Material resolution |
| S06 | Stock resolution |
| S07 | **Automatic machine selection** (from 37-machine catalog) |
| S08 | **Automatic tool selection** (from 40-tool catalog) |
| S09 | Holder/tool assembly (integrated AutoCAM) |
| S10 | **Automatic cutting parameters** (material + tool catalog lookup) |
| S11 | **Automatic operation planning** |
| S12 | Auto CAM orchestration |
| S13 | **Automatic toolpath generation** |
| S14 | **Stock removal simulation** (VOXEL_APPROXIMATE) |
| S15 | Gouge check (BREP_EXACT geometry; APPROXIMATE volume) |
| S16 | Collision check (fixture/holder) |
| S17 | Kinematics verification |
| S18 | Remaining material estimation |
| S19 | **Automatic cycle time estimation** |
| S20 | **Automatic cost estimation** |
| S21 | **Report generation** (6 export formats) |
| S22 | **NC engineering-preview generation** |
| S23 | Post-processor rendering |
| S24 | **NC roundtrip verification** (offline, 0.01mm tolerance) |
| S25 | Engineer review gate (always NOT_PERFORMED — by design) |

### Post-Processor Architecture

Three post-processor profiles are included as **engineering preview** references:

| Profile | Dialect | Certification |
|---|---|---|
| `GENERIC_ISO_TEST_v1` | GENERIC_ISO_TEST | TEST_ONLY |
| `FANUC_STYLE_3AXIS_v1_PREVIEW` | FANUC_STYLE_PREVIEW | TEST_ONLY |
| `HAAS_STYLE_3AXIS_v1_PREVIEW` | HAAS_STYLE_PREVIEW | TEST_ONLY |

Work offset commands (G54–G59) are data-driven from `PostProcessorProfile.work_offset_commands` — not hardcoded in the renderer.

### G-code Parser and NC Roundtrip Verification

- `render_nc_program()` converts NCProgram IR → G-code text using the active profile
- `parse_nc_motion()` reconstructs X/Y/Z positions from rendered text via regex
- `run_nc_roundtrip()` compares IR motions vs reconstructed positions (tolerance: 0.01mm)
- Validated: 6-segment test, MAX_DEVIATION=0.0mm, MISMATCH_COUNT=0

### NC Machine Limit Validation

- `verify_machine_limits()` checks all rendered G-code positions against machine axis limits
- Returns `AxisViolation(axis, command_value, limit_min, limit_max, excess)` per violation
- REACHABLE paths → PASS with 0 violations
- OVERTRAVEL paths → FAIL with explicit violation detail
- **No silent axis clamping**

### Stage Dependency Model

Fail-closed cascade throughout the pipeline:
- Missing input data → `NOT_PROVIDED` / `NOT_PERFORMED` / `BLOCKED` (never fabricated PASS)
- S22 (NC generation) only proceeds when AutoCAM verification state = `VERIFIED` and feed data is present
- S25 (Engineer Review Gate) is always `NOT_PERFORMED` by hardcoded design

### Full Auto Analysis Persistence

Results persist in `data/full_analysis_results.db` (SQLite) across backend restarts. Safety invariants are re-enforced on every reload — no result can be promoted to production-approved via persistence.

### Reporting

Full Auto Analysis reports include all 25 stage results, engineering inputs, NC preview, roundtrip status, warnings, blockers, and provenance. Available export formats: **PDF, DOCX, XLSX, CSV, JSON, ZIP**.

---

## Important Limitations and Disclosures

### NC Program Status: ENGINEERING_PREVIEW

```
NC_PROGRAM_CAN_DISPATCH_CNC=NO
NC_PROGRAM_PRODUCTION_RELEASE=NO
IS_ENGINEERING_PREVIEW=YES
```

Generated NC programs are engineering previews intended for qualified engineer review only. They **must not** be loaded onto any CNC controller without:
1. Qualified engineer review of the full 25-stage report
2. Machine-specific post-processor qualification
3. Simulation on a known-good, controller-matched CNC simulator
4. Test cut sign-off and authorized dispatch

### Post-Processors: Not Machine-Certified

```
POST_PROCESSORS_MACHINE_CERTIFIED=NO
REAL_MACHINE_POST_CERTIFICATION=NO
```

All beta.7 post-processor profiles carry `TEST_ONLY` certification. They are not certified for any specific machine model, controller firmware version, or installation. (KL-34)

### NC 3D Visualization: Not Implemented

```
NC_3D_OVERLAY=NO
NC_VISUALIZATION_MODE=TEXT_ONLY
```

The Full Auto Analysis page renders the first 20 lines of generated NC as text. A 3D graphical overlay comparing CAM toolpath geometry with reconstructed NC motion path is not implemented in this release. (KL-37)

### 5-Axis NC: Not Supported

```
FIVE_AXIS_FULL_NC_VERIFICATION_READY=NO
```

The NC renderer emits X/Y/Z coordinates only. Rotary axis words (A, B, C) are not generated. 5-axis simultaneous paths produce geometrically incomplete NC text. (KL-33)

### Production System Safety Locks (by design, not removable)

```
FULL_AUTO_ANALYSIS_CAN_APPROVE_PRODUCTION=NO
FULL_AUTO_ANALYSIS_CAN_RELEASE_PRODUCTION=NO
FULL_AUTO_ANALYSIS_CAN_DISPATCH_CNC=NO
REPORT_CAN_APPROVE_PRODUCTION=NO
SIMULATION_CAN_APPROVE_PRODUCTION=NO
```

These flags are hardcoded in `FullAnalysisResult` and re-enforced by `_ensure_safety()` at every exit point. They cannot be overridden at runtime.

### Other Known Limitations

| ID | Description |
|---|---|
| KL-05 | Cutting parameters NOT_AVAILABLE for most materials (registry gap) |
| KL-33 | 5-axis (A/B/C) NC renderer not supported |
| KL-34 | Post-processor profiles are TEST_ONLY, not machine-certified |
| KL-35 | NC roundtrip uses regex-based position extraction, not full modal G-code parser |
| KL-36 | Full Auto Analysis results not invalidated on file change |
| KL-37 | NC visualization text-only; 3D CAM-vs-NC overlay not implemented |

---

## Scope

**PRIMARY SCOPE (beta.7):** 3-axis and 4-axis (A-axis) operations  
**NOT SUPPORTED:** Full 5-axis simultaneous NC generation/verification  

```
PRODUCTION_READY=NO
PUBLIC_BETA_READY=YES (3-axis / 4-axis)
```

---

## Previous Releases

- beta.6: Machine digital twin, 5-axis kinematics framework, quality modes, B-Rep volume
- beta.5: Exact gouge detection (BREP_BOOLEAN_OCC), HIGH_FIDELITY simulation mode
- beta.4: DOCX export, holder assembly, fixture collision
- beta.3: Stock removal simulation, Auto CAM persistence
- beta.2: GD&T intelligence, drawing semantic extraction

---

## Qualification

Full gate report: `docs/qualification/V1_0_0_BETA_7_RELEASE_CANDIDATE_QUALIFICATION_01.md`  
Final gate result: `PASS_BETA7_FINAL_GATE_BEFORE_RC_01` (HEAD=e8d4b32)
