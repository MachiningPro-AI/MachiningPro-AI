# Full Auto Analysis Architecture

**Version:** beta.7  
**Status:** ENGINEERING_PREVIEW  
**Safety:** `FULL_AUTO_ANALYSIS_CAN_APPROVE_PRODUCTION=NO`

## Overview

The Full Auto Analysis module (`backend/full_analysis/`) provides a 25-stage one-command manufacturing analysis pipeline. It wraps the existing AutoCAM engine (`run_auto_cam()`) and extends it with NC generation, NC validation, NC roundtrip verification, and an engineer review gate stage.

## Module Structure

```
backend/full_analysis/
├── __init__.py
├── models.py       — FullAnalysisRequest, FullAnalysisResult, StageResult, enums
├── orchestrator.py — run_full_analysis() — 25-stage pipeline
└── store.py        — SQLite persistence (data/full_analysis_results.db)

backend/api/
└── full_analysis.py — FastAPI router (/api/full-analysis/*)

frontend/app/src/pages/
└── FullAutoAnalysisPage.tsx — 25-stage tracker UI
```

## 25 Stages

| Stage | ID                          | Source          |
|------|-----------------------------|-----------------|
| S01  | INPUT_RESOLUTION            | AutoCAM S01     |
| S02  | CAD_IMPORT                  | AutoCAM S13     |
| S03  | GEOMETRY_VALIDATION         | AutoCAM S05     |
| S04  | FEATURE_RECOGNITION         | AutoCAM S04     |
| S05  | MATERIAL_RESOLUTION         | AutoCAM S03     |
| S06  | STOCK_RESOLUTION            | AutoCAM S02     |
| S07  | MACHINE_SELECTION           | AutoCAM S06     |
| S08  | TOOL_SELECTION              | AutoCAM S07     |
| S09  | HOLDER_SELECTION            | Not in AutoCAM  |
| S10  | CUTTING_PARAMETERS          | AutoCAM S08     |
| S11  | OPERATION_PLANNING          | AutoCAM S09     |
| S12  | AUTO_CAM                    | AutoCAM S19     |
| S13  | TOOLPATH_GENERATION         | AutoCAM S10     |
| S14  | STOCK_REMOVAL_SIMULATION    | AutoCAM S14     |
| S15  | GOUGE_CHECK                 | AutoCAM S16     |
| S16  | COLLISION_CHECK             | AutoCAM S15     |
| S17  | KINEMATICS_VERIFICATION     | AutoCAM S12     |
| S18  | REMAINING_MATERIAL          | AutoCAM S18     |
| S19  | CYCLE_TIME_ESTIMATION       | AutoCAM S11     |
| S20  | COST_ESTIMATION             | AutoCAM S17     |
| S21  | REPORT_GENERATION           | AutoCAM S20     |
| S22  | NC_GENERATION               | render_nc_program() |
| S23  | NC_VERIFICATION             | validate_nc_program() |
| S24  | NC_ROUNDTRIP                | run_nc_roundtrip()  |
| S25  | ENGINEER_REVIEW_GATE        | Always NOT_PERFORMED |

## Data Flow

```
FullAnalysisRequest
        ↓
run_auto_cam(AutoCamRequest)
        ↓
AutoCamPlan (stages + toolpath_groups)
        ↓
_map_autocam_stages()  → StageResult list (S01–S21)
        ↓
_build_nc_segments()   → duck-typed segments from toolpath_groups.points
        ↓
generate_nc()          → NCProgram IR  → S22
        ↓
validate_nc_program()  → ValidationResult → S23
        ↓
run_nc_roundtrip()     → RoundtripResult → S24
        ↓
S25 NOT_PERFORMED  (engineer review gate, never auto-completed)
        ↓
_ensure_safety()  (hardcode all safety=False)
        ↓
FullAnalysisResult
```

## API Endpoints

| Method | Path                               | Description             |
|--------|-----------------------------------|-------------------------|
| POST   | `/api/full-analysis/run`          | Execute pipeline        |
| GET    | `/api/full-analysis/`             | List results            |
| GET    | `/api/full-analysis/{id}`         | Load specific result    |
| GET    | `/api/full-analysis/{id}/nc-text` | Download NC text        |

All responses include headers:
- `X-Engineering-Preview: true`
- `X-Dispatch-Allowed: false`
- `X-Production-Released: false`

## Persistence

Results stored in `data/full_analysis_results.db` (SQLite). The `_DATA_DIR` is controlled by `MACHININGPRO_DATA_DIR` env var (default: `data/`). Safety invariants are re-enforced on every deserialization in `_result_from_json()`.
