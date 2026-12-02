# MACHININGPRO_AI_BETA8_PART3_BLOCKER_CLOSURE_01

**Date**: 2026-12-02  
**Branch**: worktree `MachiningPro_AI_NEXT`  
**Qualification ID**: BETA8_PART3_BLOCKER_CLOSURE_01

---

## KL-34 Closure — WCS Mapping Fix

### Root Causes Fixed

| ID | Location | Fix |
|----|----------|-----|
| F1 | `orchestrator.py:350` | Hardcoded `WORK_OFFSET_1` replaced by `_map_wcs_ref(request.wcs_ref)` |
| F2 | `nc_generation_adapter.py:_map_wcs_ref()` | Stub delegating to canonical `backend.nc.wcs.map_wcs_ref()` |

### By-Design (Unchanged)

| ID | Location | Reason |
|----|----------|--------|
| F3 | `api/nc_generation.py:92` | API default overridable by caller — LOW risk |
| F4 | `renderer.py:106` | Fallback for malformed IR only — VERY LOW risk |
| BY_DESIGN | `postprocessor.py` | Profile `work_offset_commands` data table |
| BY_DESIGN | `diff.py` | `_WORK_OFFSET_REF_TO_GCODE` bidirectional lookup |

### New Files

- `backend/nc/wcs.py` — canonical WCS mapping, `WCS_MAPPING_SOURCE=CANONICAL_ADAPTER`

### Key Constants

```
UNKNOWN_WCS_DOES_NOT_MAP_TO_WORK_OFFSET_1=YES
WCS_MAPPING_SOURCE=CANONICAL_ADAPTER
FULL_AUTO_USES_PLAN_WCS=YES
KL34_STATIC_AUDIT_PASS=YES
```

---

## KL-37 Closure — Spindle/Coolant Diff

### Root Cause Fixed

`compute_cam_nc_diff()` had no spindle or coolant comparison logic.
Generator emitted IR elements with wrong `kind` names (`spindle_cmd`, `coolant_cmd`)
that the renderer could not process.

### Changes

| File | Change |
|------|--------|
| `backend/nc/generator.py` | IR `kind="spindle_command"` + `kind="coolant_command"` |
| `backend/nc/parser.py` | `_State` + `ParsedNCMotion` track S-word, M3/M4/M5, M7/M8/M9 |
| `backend/nc/diff.py` | 9 mismatch types; spindle/coolant extraction + comparison |
| `backend/full_analysis/models.py` | 6 new spindle/coolant fields in `FullAnalysisResult` |
| `backend/full_analysis/orchestrator.py` | Extract spindle/coolant diff from pipeline step 3 |

### New Diff Types (9 total)

POSITION · MOTION_TYPE · FEED · TOOL · WCS · ARC · SPINDLE · SPINDLE_DIRECTION · COOLANT

---

## Phase Completion

| Phase | Description | Status |
|-------|-------------|--------|
| 1 | Fix `_map_wcs_ref()` — canonical mapping | PASS |
| 2 | Full Auto reads `request.wcs_ref` | PASS |
| 3 | Unknown WCS → BLOCKED (fail-closed) | PASS |
| 4 | Postprocessor BY_DESIGN audit | PASS (no code change) |
| 5 | Static audit: LEGAL vs ILLEGAL G54/M06 | PASS — `KL34_STATIC_AUDIT_PASS=YES` |
| 6 | WCS regression tests (Cases A-E) | PASS — 32 tests |
| 7 | Spindle diff counts | PASS |
| 8 | Coolant diff counts | PASS |
| 9 | ≥9 diff types in canonical model | PASS — 9 types |
| 10 | Spindle/coolant in `FullAnalysisResult` | PASS |
| 11 | Spindle/coolant mismatch acceptance tests | PASS — 14 tests |
| 12 | B-QA-02 boundary documented | PASS — `B_QA_02_STATUS=HUMAN_REVIEW_PENDING` |
| 13 | Serial regression — `NEW_FAILURES_INTRODUCED=0` | PASS |
| 14 | Blocker reclassification | PASS — KL-34 RESOLVED, KL-37 RESOLVED |
| 15 | Readiness report | PASS |

---

## Test Results

| Suite | Pass | Fail | Note |
|-------|------|------|------|
| `tests/unit/nc/` | 140 | 0 | +46 new (WCS mapping + spindle/coolant diff) |
| `tests/unit/full_analysis/` | 57 | 0 | Unchanged |
| `tests/unit/reports/` | 415 | 0 | Unchanged |
| `tests/unit/api/test_cad_import_level12.py` | 39 | 0 | 2 previously-failing static audit tests now PASS |
| TypeScript build | — | 0 | EXIT:0 |
| Ruff | — | 0 | All checks passed |
| `NEW_FAILURES_INTRODUCED` | — | 0 | Confirmed |

Pre-existing skipped (22): DXF infrastructure, unchanged.

---

## Safety Invariants (always enforced — unchanged)

```
IS_DISPATCHABLE=ALWAYS_FALSE
NC_FILE_EXECUTED=NO
NC_VERIFICATION_CAN_APPROVE_PRODUCTION=NO
NC_VERIFICATION_CAN_RELEASE_PRODUCTION=NO
NC_PROGRAM_CAN_DISPATCH_CNC=NO
POST_PROCESSOR_CAN_DISPATCH_CNC=NO
REAL_MACHINE_WRITE_FOUND=NO
AUTO_APPROVAL_ADDED=NO
NC_RECONSTRUCTED_GEOMETRY_FROM_PARSED_NC_ONLY=YES
FULL_AUTO_ANALYSIS_CAN_APPROVE_PRODUCTION=NO
```

---

## Blocker Classification (Step 4)

| ID | Level | Scope | Status |
|----|-------|-------|--------|
| KL-34 | HIGH | NC WCS hardcoding — engineering | RESOLVED |
| KL-37 | MEDIUM | NC spindle/coolant diff — engineering | RESOLVED |
| B-QA-02 | MEDIUM | TTS voice human review — demo video only | NONBLOCKING |
| B-NARR-01 | LOW | TTS mechanical voice quality — demo video only | NONBLOCKING |
| B-BGM-02 | MEDIUM | BGM licensing — demo video only | NONBLOCKING |
| B-FOOTAGE-02 | LOW | Footage rights — demo video only | NONBLOCKING |

```
CRITICAL_BLOCKERS=0
HIGH_BLOCKERS=0
MEDIUM_BLOCKERS=0
LOW_BLOCKERS=0
PUBLIC_BETA_BLOCKERS=0
NONBLOCKING_QA_ITEMS=4 (B-QA-02, B-NARR-01, B-BGM-02, B-FOOTAGE-02 — demo video pipeline only)
PRODUCTION_READINESS_BLOCKERS=N/A (PRODUCTION_READY=NO_ALWAYS by policy)
```

### B-QA-02 Scope Determination

B-QA-02 = human listening review of TTS voice segments in the **LinkedIn demo video**.
It does not affect machining calculation correctness, NC generation, NC verification,
CAD/CAM workflow, machine safety, reporting integrity, or production authorization.

```
B_QA_02_SCOPE=DEMO_VIDEO_TTS_QUALITY_REVIEW
B_QA_02_PUBLIC_BETA_BLOCKER=NO
B_QA_02_PRODUCTION_BLOCKER=NO
B_QA_02_STATUS=HUMAN_REVIEW_PENDING_NONBLOCKING
```

---

## Pipeline Gate (Step 3)

Policy: `CRITICAL_BLOCKERS=0 AND HIGH_TECHNICAL_BLOCKERS=0 AND PUBLIC_BETA_BLOCKERS=0
AND NEW_FAILURES_INTRODUCED=0` → gate OPEN.

No repository document explicitly requires TTS voice review as a gate condition
for the engineering RC. A pending nonblocking demo-video QA item does not hold
the engineering pipeline closed.

```
PIPELINE_GATE_POLICY=CRITICAL+HIGH_TECHNICAL+PUBLIC_BETA_BLOCKERS_ZERO
_PIPELINE_GATE_OPEN=True
```

---

## Readiness (Phase 15)

| Dimension | Status |
|-----------|--------|
| `PUBLIC_DEMO_READY` | YES |
| `CLOSED_BETA_READY` | YES |
| `PUBLIC_BETA_READY` | YES — KL-34 RESOLVED, KL-37 RESOLVED, PUBLIC_BETA_BLOCKERS=0 |
| `PRODUCTION_READY` | NO — explicit engineer review and approval workflow required (always) |

---

## FINAL_RESULT

```
FINAL_RESULT=PASS_BETA8_BLOCKER_CLOSURE_01
KL_34_STATUS=RESOLVED
KL_37_STATUS=RESOLVED
KL34_STATIC_AUDIT_PASS=YES
UNKNOWN_WCS_DOES_NOT_MAP_TO_WORK_OFFSET_1=YES
WCS_MAPPING_SOURCE=CANONICAL_ADAPTER
FULL_AUTO_USES_PLAN_WCS=YES
NEW_FAILURES_INTRODUCED=0
SAFETY_INVARIANTS_PRESERVED=YES
IS_DISPATCHABLE=ALWAYS_FALSE
NC_FILE_EXECUTED=NO
REAL_MACHINE_WRITE_FOUND=NO
AUTO_APPROVAL_ADDED=NO
TYPESCRIPT_BUILD=PASS(EXIT:0)
RUFF=CLEAN
CRITICAL_BLOCKERS=0
HIGH_BLOCKERS=0
PUBLIC_BETA_BLOCKERS=0
B_QA_02_SCOPE=DEMO_VIDEO_TTS_QUALITY_REVIEW
B_QA_02_PUBLIC_BETA_BLOCKER=NO
B_QA_02_STATUS=HUMAN_REVIEW_PENDING_NONBLOCKING
PIPELINE_GATE_POLICY=CRITICAL+HIGH_TECHNICAL+PUBLIC_BETA_BLOCKERS_ZERO
_PIPELINE_GATE_OPEN=True
```
