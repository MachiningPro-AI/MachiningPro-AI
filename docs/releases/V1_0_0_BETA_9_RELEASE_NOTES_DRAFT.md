# MachiningPro AI — v1.0.0-beta.9 Release Notes (Draft)

**Version:** 1.0.0-beta.9  
**Date:** 2026-12-07  
**RC Qualification:** PASS_BETA9_RC_WITH_PARTIAL_5AXIS  
**Commit:** 30f390b7863386e1b211bb3aa01f6a350bbe7be7

---

> **PRODUCTION_READY=NO**  
> **REAL_MACHINE_POST_CERTIFICATION=NO**  
> **FULL_5AXIS_PRODUCTION_VERIFICATION=NO**  
> **REAL_MACHINE_WRITE_ENABLED=NO**  
> **NC_PROGRAM_CAN_DISPATCH_CNC=NO**
>
> This is a pre-release beta. Generated NC programs must not be loaded onto a CNC
> controller without qualified engineer review and machine-specific post-processor
> validation. No automatic production approval, no CNC dispatch, no real machine write.

---

## Summary

Beta.9 is the largest capability release since beta.7's Full Auto Analysis. It delivers
a complete manufacturing verification fidelity upgrade: a machine digital twin foundation,
tool/holder assembly geometry, fixture-aware multi-component collision verification,
kinematic chain analysis, singularity detection, 3+2 indexed machining support, and
full integration into the production readiness gate and engineering reports.

---

## What's New

### 1. Production Readiness Foundation (Part 1 + 2)

A systematic production readiness infrastructure was introduced:

- **Post-processor validation and certification evidence model**  
  Post-processor profiles carry explicit certification status (`ENGINEERING_PREVIEW`).
  Post-validation is scoped to version + controller; changing either invalidates prior certification.

- **Engineering approval workflow**  
  `production_approved` requires explicit engineer action — it is never set automatically.
  `ENGINEERING_APPROVAL_AUTOMATIC=NO` is enforced in every code path.

- **Audit trail and traceability**  
  Every readiness evaluation emits structured audit events:
  `READINESS_EVALUATED / CACHE_HIT / FORCE_REFRESH / BLOCKED`.
  `traceability_fingerprint` and `TraceabilityChain` link all analysis results end-to-end.

- **Dependency invalidation**  
  `invalidate_gate_cache()` triggers on: machine change, tool/holder change, WCS change,
  post-processor change, NC content hash mismatch.

- **60-second in-process readiness cache**  
  Reduces gate evaluation overhead for concurrent requests. `READINESS_FORCE_REFRESH=YES`
  bypasses cache on demand.

- **Workflow + artifact store health checks integrated in gate**  
  Gate now reports `WORKFLOW_STORE_HEALTH` and `ARTIFACT_STORE_HEALTH` as blocking checks.

- **Startup gate with structured JSON log**  
  All 17 readiness checks run at startup; result is emitted as structured JSON for
  external monitoring integration.

- **Config audit is now environment-aware (CA-01)**  
  `MACHININGPRO_ENV=development` → WARN for missing auth config.  
  `MACHININGPRO_ENV=production` → FAIL closed.  
  PILOT mode → PASS in all environments.

### 2. Machine Digital Twin Foundation (Part 3)

- **Canonical machine model**  
  `create_machine_digital_twin()` creates a typed machine model with:
  machine_id, manufacturer, model, controller, axis_count, linear_axes, rotary_axes,
  travel_limits, rotary_limits, spindle_axis, table_configuration,
  kinematic_chain, geometry_fidelity, provenance.

- **Geometry fidelity classification** (always disclosed):  
  `CATALOG_BREP / SUPPLIER_MODEL / PARAMETRIC / SIMPLIFIED / BOUNDING_VOLUME / NOT_AVAILABLE`

- **Kinematic topology** (7 topologies):  
  `XYZ / XYZ_A / XYZ_B / XYZ_C / XYZ_AC / XYZ_BC / XYZ_AB / UNKNOWN`

- **Forward kinematics** for all 7 topologies  
  UNKNOWN topology → `NOT_VERIFIABLE` (fail-closed, no fake CLEAR)

- **Inverse kinematics foundation** (PARTIAL):  
  3-axis = SOLVED; 4-axis B = SOLVED; 4-axis A/C and 5-axis = PARTIAL

- **Rotary axis limits** per axis: AXIS / VALUE / LIMIT_MIN / LIMIT_MAX / EXCESS / SOURCE

- **Singularity detection** per topology:  
  XYZ_BC / XYZ_AB: metric = |sin(B)|, SINGULAR at B = 0°  
  XYZ_AC: metric = |sin(A)|, SINGULAR at A = 0°  
  UNKNOWN: `NOT_VERIFIABLE` (fail-closed)

- **Kinematic continuity** (rotary jump and branch detection):  
  `ROTARY_JUMP_COUNT / MAX_ROTARY_JUMP_DEG / IK_BRANCH_CHANGE_COUNT`

- **Tool geometry model**:  
  CUTTER + SHANK + NECK + TIP with `PARAMETRIC_BREP` fidelity when all dims present

- **Holder geometry model** (separate from cutter):  
  Holder body, taper/interface, gauge length. Fidelity: PARAMETRIC_BREP / SIMPLIFIED / NOT_AVAILABLE

- **Tool assembly geometry**:  
  TOTAL_ASSEMBLY_LENGTH / MAX_ASSEMBLY_DIAMETER / GAUGE_LENGTH  
  (gauge_length from holder catalog only — never inferred)

### 3. High-Fidelity Collision + Multi-Axis Verification (Part 4)

- **15+ collision pair matrix** (all pairs independent, fidelity-classified):  
  TOOL↔PART/STOCK/FIXTURE · HOLDER↔PART/STOCK/FIXTURE  
  SPINDLE_HEAD↔PART/STOCK/FIXTURE · TABLE↔TOOL/HOLDER/SPINDLE_HEAD  
  MACHINE_COMPONENT↔MACHINE_COMPONENT (pairwise)

- **Hard rules enforced by design**:  
  Fixture geometry missing → `NOT_PERFORMED` (never PASS)  
  Machine component geometry missing → `NOT_VERIFIABLE`  
  Tool and holder collision always independently classified

- **Machine motion verification**:  
  Per-segment FK + linear limits + rotary limits + singularity + continuity over path sequence

- **Machine envelope verification**:  
  Part / stock / tool assembly checked against catalog travel bounds

- **Multi-axis verification orchestrator**:  
  Full workflow: PART+STOCK+FIXTURE+TOOL+HOLDER+MACHINE → KINEMATICS → MOTION →
  COLLISION → LIMITS → SINGULARITY → CONTINUITY → ENVELOPE → ENGINEERING_REPORT

### 4. Real Part Acceptance + Full Auto Integration (Part 5)

- **4 real STEP cases validated** (3-axis drilled block / pocket-slot / multi-feature / unseen flange):  
  `REAL_STEP_PARTS_TESTED=4 · UNSEEN_STEP_TESTED=YES · FILE_SPECIFIC_LOGIC_FOUND=NO`

- **Full Auto Analysis (S17) integration**:  
  Multi-axis verification runs between S16 (NC) and S18 (reports).
  28 `mav_*` fields added to `FullAnalysisResult`.
  Collision / overtravel / singularity → S17=FAIL → `overall_status=PARTIAL`.

- **Full Auto UI** (`FullAutoAnalysisPage.tsx`):  
  Machine identity, axis configuration, fidelity chips, 8-item kinematic status grid,
  10-item count grid, 15+ collision pair matrix (color-coded), safety banner.

- **Production readiness integration**:  
  Collision detected → readiness does not remain ENGINEERING_READY.  
  Fixture/machine geometry limitation → fidelity disclosed in report.

- **High-fidelity engineering report** (`_s_machine_verification()`):  
  Full manufacturing report now includes machine digital twin section with collision matrix,
  singularity, continuity, axis limits, envelope, 3+2 / 5-axis status, and
  `PRODUCTION_AUTHORITY=NONE` banner.

### 5. 3+2 Indexed Machining Support

- Multi-segment indexed paths with safe-retract, index-to-orientation, target-orientation
  verification, axis limits after index, and re-index are supported in the motion verifier.
- `THREE_PLUS_TWO_VERIFICATION_READY=PARTIAL`  
  (full re-index motion simulation is deferred — no 4-axis machine with verified index path
  in the current test catalog)

---

## Capability State

| Capability | Status |
|---|---|
| Full Auto Analysis (3-axis) | PRODUCTION_PREVIEW |
| Machine Digital Twin | FOUNDATION |
| Kinematic Chain (3-axis XYZ) | VERIFIED |
| Kinematic Chain (4-axis A/B) | VERIFIED |
| Kinematic Chain (5-axis) | PARTIAL |
| Forward Kinematics | YES (all 7 topologies) |
| Inverse Kinematics | PARTIAL |
| Singularity Detection | YES (XYZ_BC/XYZ_AC/XYZ_AB) |
| Kinematic Continuity | YES |
| Collision Verification | YES (AABB/SIMPLIFIED_BBOX) |
| Tool Geometry (parametric) | YES |
| Holder Geometry (parametric) | YES |
| Tool Assembly | YES |
| Machine Envelope | YES (static catalog) |
| 3+2 Indexed Verification | PARTIAL |
| Simultaneous 5-axis | NO |
| NC 3D Overlay (backend) | YES |
| NC 3D Overlay (frontend 3D) | DEFERRED |
| Engineering Reporting | YES |
| PDF/DOCX/XLSX/CSV/JSON/ZIP Export | YES |
| Production Readiness Gate | YES (208 checks) |

---

## Important Disclosures

- **`FULL_5AXIS_PRODUCTION_VERIFICATION=NO`**  
  Partial IK only. No demonstrated synchronized X/Y/Z+A/B/C+TCP path.
  5-axis programs must be verified by qualified engineers using certified post-processors.

- **`MACHINE_GEOMETRY_FIDELITY=BOUNDING_VOLUME`** (default catalog machines)  
  Machine body meshes (column, saddle, table, spindle housing) are not in the catalog.
  Component collision (HEAD_PART, HEAD_STOCK) returns `NOT_VERIFIABLE` without component geometry.

- **`POST_PROCESSOR_CERTIFICATION=ENGINEERING_PREVIEW`**  
  All post-processor profiles carry `TEST_ONLY` certification status.
  Generated NC is not certified for any specific machine controller or firmware.

- **`REAL_MACHINE_WRITE_ENABLED=NO`**  
  No CNC communication is possible. MachiningPro has no pyserial / machine network connection.

- **`NC_3D_OVERLAY_READY=PARTIAL`**  
  Backend model (NcOverlayViewModel) is complete. Frontend 3D WebGL rendering is deferred.

- **DXF optional dependency**  
  `ezdxf` is optional. DXF tests SKIP cleanly when not installed (`KL-40 RESOLVED`).

---

## Known Limitations Added in Beta.9

**KL-42 — SIMULTANEOUS_5AXIS_VERIFICATION_READY=NO**  
Simultaneous 5-axis kinematic verification requires synchronized X/Y/Z+A/B/C+TCP path
demonstration. Partial IK is implemented; no full demonstration path exists.
Deferred to a future beta.

**KL-43 — MACHINE_MOTION_PLAYBACK_READY=NO**  
Synchronized 3D axis-by-axis machine motion playback is not implemented.
Kinematic results are reported as summary (topology, segments_checked, limit violations).
Deferred to a future sprint.

**KL-44 — DIGITAL_TWIN_VIEWER 3D RENDERING DEFERRED**  
The digital twin viewer exposes machine verification data in the Full Auto Analysis
result panel. Full 3D geometric rendering of PART/STOCK/FIXTURE/TOOL/HOLDER/SPINDLE/TABLE
in the CAD/CAM workspace is deferred.

---

## Upgrade Notes

- No database migrations required.
- Backend version must match frontend version (`1.0.0-beta.9`).
- Run `python -m pytest tests/unit/production_readiness/` to confirm gate PASS after deployment.
- DXF tests now SKIP cleanly without `ezdxf` — no action needed.

---

## Test Summary

| Suite | Count |
|---|---|
| Production readiness | 208 PASS |
| Verification (kinematic/collision/motion) | 522 PASS |
| Full analysis | 84 PASS |
| Reports + persistence + NC | 673 PASS |
| NC + WCS + post_processor (API) | 645 PASS |
| Full auto + workflow + planning | 852 PASS |
| Library + parameters + tools + materials | 1927 PASS |
| Export | 22 PASS |
| API (all, exc. DXF) | 3127 PASS |
| **Total PASS** | **~8086** |
| Pre-existing failures | 26 (manufacturing catalog + frontend version) |
| New failures introduced | **0** |
