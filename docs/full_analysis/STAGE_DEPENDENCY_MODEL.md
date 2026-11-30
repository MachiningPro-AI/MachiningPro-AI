# Full Auto Analysis — Stage Dependency Model

**Module:** `backend/full_analysis/`
**Version:** 1.0.0-beta.7
**Status:** ENGINEERING_PREVIEW

## Stage Graph (S01 → S25)

Each stage depends on specific upstream stages. A BLOCKED upstream stage causes
downstream stages to become NOT_PERFORMED or BLOCKED, never silently PASS.

```
S01_INPUT_RESOLUTION
  └─ S02_CAD_IMPORT
  └─ S03_GEOMETRY_VALIDATION
  └─ S04_FEATURE_RECOGNITION
  └─ S05_MATERIAL_RESOLUTION
  └─ S06_STOCK_RESOLUTION ─── REQUIRED for all toolpath stages
        └─ S07_MACHINE_SELECTION
        └─ S08_TOOL_SELECTION
        └─ S09_HOLDER_SELECTION  (INTEGRATED_AUTOCAM)
        └─ S10_CUTTING_PARAMETERS (requires S05+S08)
        └─ S11_OPERATION_PLANNING (requires S07+S08+S10)
              └─ S12_AUTO_CAM (wraps S06–S11 via run_auto_cam())
                    └─ S13_TOOLPATH_GENERATION
                    └─ S14_STOCK_REMOVAL_SIMULATION
                    └─ S15_GOUGE_CHECK
                    └─ S16_COLLISION_CHECK  (NOT_PERFORMED without fixture geometry)
                    └─ S17_KINEMATICS_VERIFICATION
                    └─ S18_REMAINING_MATERIAL
                    └─ S19_CYCLE_TIME_ESTIMATION
                    └─ S20_COST_ESTIMATION
                    └─ S21_REPORT_GENERATION
                    └─ S22_NC_GENERATION (requires S13 + verification_state=VERIFIED + feed)
                          └─ S23_NC_VERIFICATION
                          └─ S24_NC_ROUNDTRIP
S25_ENGINEER_REVIEW_GATE  (always NOT_PERFORMED — manual review required)
```

## Blocking Rules

| Blocked Stage | Downstream Effect |
|---|---|
| S01 (file_ref missing) | All stages BLOCKED or NOT_PERFORMED |
| S06 (stock missing) | S07–S22 NOT_PERFORMED; S22 BLOCKED |
| S12 (AutoCAM exception) | S13–S22 BLOCKED |
| S22 (NC generation FAIL) | S23, S24 NOT_PERFORMED |
| S25 | Always NOT_PERFORMED — engineer review is manual |

## S16 Collision Check

S16 is NOT_PERFORMED when no fixture geometry model is provided.
This is expected behavior — fixture geometry is not in the current `FullAnalysisRequest` schema.
All other stages continue normally (S13–S15, S17–S22 are unaffected by S16=NOT_PERFORMED).

## Missing-Data Fail-Closed (HARD RULE 1)

| Missing Input | Stage Status | Fabrication |
|---|---|---|
| stock_bbox=None | S06=BLOCKED | Never fabricated |
| material_id=None | S05=WARNING | Never fabricated |
| feed_mmpm=None | S22=FAIL (MISSING_FEED) | Never fabricated |
| verification≠VERIFIED | S22=FAIL (BLOCKED_VERIFICATION) | Never fabricated |
| invalid post_profile_id | S22=FAIL | Never fabricated |

## Safety Invariants (All Stages)

```
FULL_AUTO_ANALYSIS_CAN_APPROVE_PRODUCTION=NO (hardcoded, not stage-dependent)
FULL_AUTO_ANALYSIS_CAN_DISPATCH_CNC=NO       (hardcoded)
S25_ENGINEER_REVIEW_GATE=ALWAYS_NOT_PERFORMED
```
