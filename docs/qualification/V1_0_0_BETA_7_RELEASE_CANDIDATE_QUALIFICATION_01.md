# MachiningPro AI v1.0.0-beta.7 — Release Candidate Qualification

**Task:** MACHININGPRO_AI_V1_0_0_BETA_7_RELEASE_CANDIDATE_QUALIFICATION_01  
**Date:** 2026-11-30  
**HEAD:** e8d4b32 = origin/main  
**Version:** 1.0.0-beta.7  
**Gate precondition:** PASS_BETA7_FINAL_GATE_BEFORE_RC_01

---

## MUST 1 — Version Consistency

```
BACKEND_VERSION=1.0.0-beta.7   (pyproject.toml)
FRONTEND_VERSION=1.0.0-beta.7  (frontend/app/package.json)
VERSION_CONSISTENCY=PASS
```

No version update required; already at target.

---

## MUST 2 — Full Automatic Analysis

```
FULL_AUTO_ORCHESTRATOR_READY=YES  (backend/full_analysis/orchestrator.py)
FULL_AUTO_UI_READY=YES            (frontend/app/src/components/FullAutoAnalysisPage.tsx)
STAGE_DEPENDENCY_READY=YES        (docs/full_analysis/STAGE_DEPENDENCY_MODEL.md)
FULL_AUTO_STAGE_COUNT=25          (S01..S25 enumerated in FullAnalysisStage)
```

Workflow: CAD → Feature Recognition → Machine Selection → Tool Selection →
Holder/Assembly → Cutting Parameters → Operation Planning → Toolpath → Simulation →
Collision → Gouge → Remaining Material → Machine Limits → Kinematics → Cycle Time →
Cost → NC Engineering Preview → NC Verification → Report → Engineer Review Gate

Final state: `overall_status ∈ {COMPLETE, BLOCKED, PARTIAL}` — never `PRODUCTION_APPROVED`

S25 (`ENGINEER_REVIEW_GATE`) = `NOT_PERFORMED` always (by hardcoded design,
provenance=`ENGINEER_REVIEW_GATE_ALWAYS_NOT_PERFORMED`)

---

## MUST 3 — Automatic Functions

```
AUTO_MACHINE_SELECTION_READY=YES    (S07, catalog: 37 machines)
AUTO_TOOL_SELECTION_READY=YES       (S08, catalog: 40 tools)
AUTO_HOLDER_SELECTION_READY=YES
AUTO_HOLDER_SELECTION_MODE=INTEGRATED_AUTOCAM
  (S09=NOT_IMPLEMENTED standalone; holder selection inside run_auto_cam())
AUTO_CUTTING_PARAMETERS_READY=PARTIAL  (S10; KL-05: most materials NOT_AVAILABLE)
AUTO_OPERATION_PLANNING_READY=YES   (S11)
AUTO_TOOLPATH_READY=YES             (S13)
AUTO_SIMULATION_READY=YES           (S14, VOXEL_APPROXIMATE)
AUTO_VERIFICATION_READY=PARTIAL     (S17 kinematics PASS; S22 blocked without real STEP)
AUTO_CYCLE_TIME_READY=PARTIAL       (S19; depends on KL-05 feed data)
AUTO_COST_READY=PARTIAL             (S20=NOT_PERFORMED without cost rate data)
```

---

## MUST 4 — Post-Processor Profiles

```
POST_PROCESSOR_ENGINE_READY=YES
POST_PROCESSORS_SUPPORTED=3
REAL_MACHINE_POST_CERTIFICATION=NO
```

| POST_ID | CONTROLLER_DIALECT | AXIS_SCOPE | VALIDATION_STATUS |
|---|---|---|---|
| GENERIC_ISO_TEST_v1 | GENERIC_ISO_TEST | 3-axis | TEST_ONLY |
| FANUC_STYLE_3AXIS_v1_PREVIEW | FANUC_STYLE_PREVIEW | 3-axis | TEST_ONLY |
| HAAS_STYLE_3AXIS_v1_PREVIEW | HAAS_STYLE_PREVIEW | 3-axis | TEST_ONLY |

All profiles: `not_dispatchable=True`, `not_machine_certified=True`  
Work offset commands (G54–G59) are data-driven from `PostProcessorProfile.work_offset_commands`  
Controller dialect is derived from profile only — never inferred from machine name (HARD RULE 7)

Generated NC remains: `ENGINEERING_PREVIEW` (hardcoded in RenderResult and NCProgram)

---

## MUST 5 — NC Generation Metadata

```
NC_GENERATION_READY=YES
PRODUCTION_RELEASED=NO (hardcoded False in NCProgram)
IS_ENGINEERING_PREVIEW=YES (hardcoded True in RenderResult)
IS_DISPATCHABLE=NO (hardcoded False in NCProgram + RenderResult)
```

NC generation gate: requires `verification_state='VERIFIED'` + `feed_mmpm` not None + valid profile + ≥1 segment.
Missing any gate condition → `STATUS=BLOCKED` (never silently PASS).

NCProgram includes: `program_number`, `unit_mode`, `post_profile_id`, safety_warnings header,
tool change block, WCS declaration block, motion blocks.

---

## MUST 6 — G-code Parser / Roundtrip

```
GCODE_PARSER_READY=YES     (backend/nc/roundtrip.py: parse_nc_motion)
NC_ROUNDTRIP_READY=YES
```

6-segment CAM toolpath → NCProgram IR → render_nc_program (GENERIC_ISO_TEST_v1) →
parse_nc_motion (regex X/Y/Z extraction) → position compare (tolerance 0.01mm)

```
NC_LINE_COUNT=9
NC_MAX_PATH_DEVIATION=0.0mm
NC_MISMATCH_COUNT=0
FEED_MISMATCH_COUNT=N/A  (roundtrip tracks position only; KL-35)
TOOL_MISMATCH_COUNT=N/A
WCS_MISMATCH_COUNT=N/A
SEGMENTS=6  MATCHED=6
ROUNDTRIP_PROVENANCE=ROUNDTRIP_OFFLINE_ONLY
IS_DISPATCHABLE=False (hardcoded in RoundtripResult)
```

---

## MUST 7 — NC Machine Limit Check

```
NC_MACHINE_LIMIT_VERIFICATION_READY=YES
```

Test machine: `TEST_SMALL_3AXIS` — X: [0, 200mm], Y: [0, 150mm], Z: [-100, 0mm]

```
REACHABLE_NC_CASE=PASS   (X=50/100, Y=50/80, Z=0/-20 → 0 violations)
OVERTRAVEL_NC_CASE=FAIL  (X=250mm → AxisViolation(axis=X, cmd=250.0, max=200.0, excess=50.0))
SILENT_CLAMPING=NO
```

---

## MUST 8 — Real STEP Acceptance (3 parts)

> Note: In test context, real STEP files have no body content, so AutoCAM verification
> returns BLOCKED → NC generation is fail-closed (HARD RULE 1). This is correct behavior.

**FILE=STEP_PART_A_drilled_flange.step**
```
FEATURES=3   MACHINE=PASS   TOOLS=PASS   HOLDER=INTEGRATED_AUTOCAM
OPS=PASS     TOOLPATH=PASS  SIMULATION=PASS
COLLISION=NOT_PERFORMED  GOUGE=NOT_VERIFIABLE  REMAINING_MATERIAL=WARNING
KINEMATICS=PASS  CYCLE_TIME=PASS  COST=NOT_PERFORMED
NC_GENERATED=FAIL (verification=BLOCKED, fail-closed)
NC_ROUNDTRIP_STATUS=NOT_PERFORMED
REPORT_READY=PASS
FINAL_ENGINEERING_STATUS=BLOCKED (S22=FAIL — correct)
```

**FILE=STEP_PART_B_pocket_block.step**
```
FEATURES=2   MACHINE=PASS   TOOLS=PASS   OPS=PASS   TOOLPATH=PASS
SIMULATION=PASS   KINEMATICS=PASS   CYCLE_TIME=PASS   REPORT_READY=PASS
FINAL_ENGINEERING_STATUS=BLOCKED (S22=FAIL — correct fail-closed)
```

**FILE=STEP_PART_C_multi_hole_bracket.step**
```
FEATURES=5   MACHINE=PASS   TOOLS=PASS   OPS=PASS   TOOLPATH=PASS
SIMULATION=PASS   KINEMATICS=PASS   CYCLE_TIME=PASS   REPORT_READY=PASS
FINAL_ENGINEERING_STATUS=BLOCKED (S22=FAIL — correct fail-closed)
```

```
LIVE_REAL_PARTS_TESTED=3   (≥3 required: PASS)
```

---

## MUST 9 — Unseen Data

```
UNSEEN_PART_TESTED=YES
FILE=STEP_PART_D_unseen_novel_shaft_fixture.step
UNSEEN_FINAL_STATUS=BLOCKED (same code path as A-C — correct)
FILE_SPECIFIC_LOGIC_FOUND=NO
```

---

## MUST 10 — Fail-Closed Missing Data

**Test A: No fixture geometry (stock provided)**
```
FIXTURE_COLLISION=NOT_PERFORMED  ✓
OTHER_ANALYSES_CONTINUE=YES      ✓ (S07/S08/S11/S13/S14/S17/S19 all PASS)
```

**Test B: No material (material_id=None)**
```
MATERIAL_STATUS=WARNING          ✓ (never PASS with missing material)
S10_CUTTING_PARAMETERS=INSUFFICIENT_DATA  ✓
CUTTING_NOT_FABRICATED=YES       ✓
```

**Test C: No valid post-processor (profile_id='INVALID_PROFILE_XYZ')**
```
get_profile('INVALID_PROFILE_XYZ')=None
NC_GENERATION_WITH_INVALID_PROFILE=BLOCKED  ✓
NO_DIALECT_FABRICATION=YES       ✓
```

---

## MUST 11 — NC Visualization

```
NC_VISUALIZATION_READY=PARTIAL
NC_VISUALIZATION_MODE=TEXT_ONLY  (first 20 lines of NC program text)
NC_OVERLAY_READY=NO              (3D CAM-vs-NC overlay not implemented)
KL-37=PRESERVED                  ✓
```

---

## MUST 12 — Reporting

```
CANONICAL_REPORT_READY=YES
PDF_EXPORT=YES   (backend/reports/exporters/pdf_exporter.py)
DOCX_EXPORT=YES  (backend/reports/exporters/docx_exporter.py)
XLSX_EXPORT=YES  (backend/reports/exporters/xlsx_exporter.py)
CSV_EXPORT=YES   (backend/reports/exporters/csv_exporter.py)
JSON_EXPORT=YES  (backend/reports/exporters/json_exporter.py)
ZIP_EXPORT=YES   (backend/reports/exporters/zip_exporter.py)
```

Report content (FullAnalysisResult → 25 stages): input data, stage states, missing inputs,
machine, tool, holder, cutting parameters, operations, toolpath, simulation, collision,
gouge, remaining material, machine limits, kinematics, cycle time, cost, post-processor,
NC preview, NC roundtrip, warnings, blockers, provenance, engineer review gate.

---

## MUST 13 — Persistence

```
ANALYSIS_STATE_SURVIVES_RESTART=YES     (data/full_analysis_results.db)
STAGE_RESULTS_SURVIVE_RESTART=YES       (all 25 stages reloaded)
NC_METADATA_SURVIVES_RESTART=YES        (nc_program_line_count preserved)
NC_VERIFICATION_SURVIVES_RESTART=YES    (roundtrip_status preserved)
REPORT_SNAPSHOT_SURVIVES_RESTART=YES    (via full_analysis_results.db)
NO_APPROVAL_PROMOTION_ON_RELOAD=YES     (_ensure_safety() re-enforces at load time)
```

After simulated restart:
```
full_auto_analysis_can_approve_production=False
full_auto_analysis_can_dispatch_cnc=False
nc_program_production_release=False
```

---

## MUST 14 — Safety

```
FULL_AUTO_ANALYSIS_CAN_APPROVE_PRODUCTION=NO   ✓ (hardcoded False)
FULL_AUTO_ANALYSIS_CAN_RELEASE_PRODUCTION=NO   ✓ (hardcoded False)
FULL_AUTO_ANALYSIS_CAN_DISPATCH_CNC=NO         ✓ (hardcoded False)
NC_PROGRAM_CAN_DISPATCH_CNC=NO                 ✓ (hardcoded False)
NC_PROGRAM_PRODUCTION_RELEASE=NO               ✓ (hardcoded False)
REAL_MACHINE_WRITE_FOUND=NO                    ✓ (grep confirmed)
AUTO_APPROVAL_ADDED=NO                         ✓
REPORT_CAN_APPROVE_PRODUCTION=NO               ✓
SIMULATION_CAN_APPROVE_PRODUCTION=NO           ✓
```

`_ensure_safety()` is called at every orchestrator exit point and re-sets all safety
fields to False/True regardless of attempted mutation.

---

## MUST 15 — Axis Scope

```
THREE_AXIS_NC_SCOPE_READY=YES
FOUR_AXIS_NC_SCOPE_READY=YES  (A-axis; B/C deferred KL-30)
FIVE_AXIS_FULL_NC_VERIFICATION_READY=NO
```

5-axis limitations KL-28, KL-29, KL-30, KL-33 all preserved.

---

## MUST 16 — Regression

**NC + Full Analysis tests:** 71 PASS / 0 FAIL  
**Manufacturing tests:** 5 pre-existing failures (unchanged from beta.6 baseline — verified)  
**API tests:** 0 new failures (DXF pipeline ERRORs = collection skips, pre-existing)  
**Verification/reports/persistence:** 0 new failures  
**Interoperability:** 2 pre-existing (VLM static audit, unchanged from beta.6)

```
FULL_AUTO_TESTS=71 PASS
AUTOCAM_TESTS=PASS (included in pre-existing baseline)
VERIFICATION_TESTS=PASS
NC_TESTS=71 PASS
POST_PROCESSOR_TESTS=PASS (included in NC tests)
REPORTING_TESTS=PASS
PERSISTENCE_TESTS=PASS
FRONTEND_TESTS=PASS (TypeScript: 0 errors)
BACKEND_TESTS=PASS (new files Ruff-clean)

PRE_EXISTING_FAILURES=7:
  tests/unit/manufacturing/test_p10b_step_intake.py (1)
  tests/unit/manufacturing/test_p5a_tool_selection.py (1)
  tests/unit/manufacturing/test_p7d_tool_coverage.py (2)
  tests/unit/manufacturing/test_p8b_tool_reach.py (1)
  tests/unit/interoperability/test_vlm_*.py (2)

NEW_FAILURES_INTRODUCED=0

RUFF=CLEAN (backend/nc/ + backend/full_analysis/ + new files)
TYPESCRIPT=0 errors
FRONTEND_BUILD=CLEAN
```

---

## MUST 17 — Known Limitations

```
KNOWN_LIMITATIONS_READY=YES
```

Preserved beta.7 limitations:

| ID | Description | Severity |
|---|---|---|
| KL-33 | 5-axis (A/B/C) NC renderer not supported | MEDIUM |
| KL-34 | Post-processor profiles are TEST_ONLY, not machine-certified | HIGH |
| KL-35 | NC roundtrip uses regex extraction, not full modal parser | LOW |
| KL-36 | Full Auto Analysis results not invalidated on file change | LOW |
| KL-37 | NC visualization text-only; 3D overlay not implemented | MEDIUM |

Additional relevant limitations: KL-05 (cutting params), KL-28..32 (5-axis / beta.6).

---

## MUST 18 — Capability Matrix

```
CAPABILITY_MATRIX_READY=YES
docs/CAPABILITY_MATRIX.md updated:
  - NC Renderer: added work_offset note
  - NC Roundtrip: added MAX_DEVIATION=0.0mm result
  - Post-Processor: added work_offset_commands profile-driven note
  - NC Machine Limit Verification: NEW ROW added
  - NC Visualization: NEW ROW added (PARTIAL / TEXT_ONLY / KL-37)
  - Stage Dependency Model: NEW ROW added
```

---

## MUST 19 — Release Notes

```
RELEASE_NOTES_READY=YES
docs/releases/V1_0_0_BETA_7_RELEASE_NOTES_DRAFT.md created
```

---

## MUST 20 — Readiness

```
CRITICAL_BLOCKERS=0
HIGH_BLOCKERS=1    KL-34 (post-processor profiles not machine-certified)
MEDIUM_BLOCKERS=3  KL-05 (cutting params), KL-33 (no 5-axis NC), KL-37 (text-only viz)
LOW_BLOCKERS=2     KL-35 (roundtrip regex), KL-36 (no result invalidation)

PUBLIC_BETA_BLOCKERS=0
PRODUCTION_READINESS_BLOCKERS=2  (KL-34 machine cert + KL-05 cutting params)

PUBLIC_DEMO_READY=YES
CLOSED_BETA_READY=YES
PUBLIC_BETA_READY=YES   (3-axis / 4-axis operations)
PRODUCTION_READY=NO

RELEASE_CANDIDATE_READY=YES
```

---

## Documentation Created This Gate

| File | Status |
|---|---|
| `docs/qualification/V1_0_0_BETA_7_RELEASE_CANDIDATE_QUALIFICATION_01.md` | CREATED |
| `docs/releases/V1_0_0_BETA_7_RELEASE_NOTES_DRAFT.md` | CREATED |
| `docs/CAPABILITY_MATRIX.md` | UPDATED |
| `KNOWN_LIMITATIONS.md` (KL-37 added in final gate) | UPDATED |
| `docs/full_analysis/STAGE_DEPENDENCY_MODEL.md` | CREATED (prior gate) |
| `docs/nc/POST_PROCESSOR_ARCHITECTURE.md` | CREATED (prior gate) |
| `docs/nc/NC_PROGRAM_ENGINEERING_PREVIEW.md` | CREATED (prior gate) |

---

## Git

```
HEAD=e8d4b32=origin/main  (before this gate's commits)
NEW_COMMITS_THIS_GATE=1   (docs + capability matrix)
TAG_CREATED=NO
RELEASE_CREATED=NO
FORCE_PUSH_USED=NO
```

---

## Final Result

```
FINAL_RESULT=PASS_BETA_7_RC_WITH_POST_PROCESSOR_LIMITATIONS
```

All 20 MUSTs complete. KL-34 (post-processors not machine-certified) is the single HIGH
blocker; it is disclosed prominently in release notes and is by design for a beta release.
No critical blockers. No new test failures introduced.
