# Engineering Decision Package — UI Reference

**Version:** 1.0.0-beta.10 (Part 3)  
**Status:** ENGINEERING_PREVIEW  
**Safety:** GCODE_WORKSPACE_CAN_APPROVE_PRODUCTION=NO · AUTONOMOUS_WORKFLOW_CAN_APPROVE_PRODUCTION=NO

---

## Overview

The Engineering Decision Package tab is the final, consolidated review panel
in the Autonomous Engineering page. It aggregates all 24 engineering sections
into one scrollable view, provides an executive summary, an engineer review
workflow, and one-click export to JSON / PDF / XLSX / ZIP.

---

## Location

`frontend/app/src/pages/AutonomousEngineeringPage.tsx` → `DecisionPackageTab`

Tab label: **DECISION** (last tab in the Autonomous Engineering results view)

---

## Panel Structure

### Executive Summary (Phase R)

9 KPI tiles derived from live result data — no fabricated values:

| Tile | Source field |
|------|-------------|
| Part / Reference | `request_id` |
| Strategy | `process_strategy.recommended` |
| Machine | `machine_selection.selected.machine_id` |
| Tools | count of `tool_selections` |
| Setups | `input_completeness.setup_count` |
| Operations | `input_completeness.operation_count` |
| NC Status | `full_analysis_overall_status` |
| Cycle Time | `cycle_time.total_estimated_time_s` |
| Readiness | `readiness.overall_status` |

When a field is absent the tile shows `N/A` or `NOT_PERFORMED`. No value
is ever invented.

### 24-Section Decision Package (Phase Q)

The backend `GET /{id}/decision-package` endpoint returns all 24 sections
(see `backend/autonomous/decision_package.py`). The UI renders each section
as a collapsible table row with key–value pairs.

Required sections:

1. Part / Input Summary
2. Missing Engineering Inputs
3. Feature Analysis
4. Manufacturing Strategy
5. Machine Selection
6. Alternative Machines
7. Tool Selection
8. Holder / Assembly
9. Cutting Parameters
10. Setup Plan
11. Operation Plan
12. CAM Summary
13. Simulation Summary
14. Digital Twin
15. Collision Verification
16. G-Code / NC Summary
17. CAM-vs-NC Verification
18. Cycle Time
19. Cost
20. Production Readiness
21. Blockers / Warnings
22. Confidence / Fidelity
23. Engineering Review
24. Traceability / Audit

### Engineer Review (Phase S)

5-state review workflow:

| State | Meaning |
|-------|---------|
| `REVIEW_REQUIRED` | default; engineer has not reviewed |
| `UNDER_REVIEW` | engineer is actively reviewing |
| `APPROVED_FOR_ENGINEERING_USE` | approved for engineering use only — NOT production |
| `REJECTED` | rejected; needs rework |
| `BLOCKED` | blocked on missing inputs |

The UI shows a dropdown, a free-text note field, and a prominent disclaimer:

> APPROVED_FOR_ENGINEERING_USE does NOT authorise production or CNC dispatch.

Automatic production approval is not possible:  
`GCODE_WORKSPACE_CAN_APPROVE_PRODUCTION=NO`

### Export Panel (Phase W)

| Button | Format | Library | Safety |
|--------|--------|---------|--------|
| JSON | `.json` | stdlib | `_SAFETY_META` block forced |
| PDF | `.pdf` | reportlab | `_SAFETY_FOOTER` on every page |
| XLSX | `.xlsx` | openpyxl | Safety sheet included |
| ZIP | `.zip` | stdlib | JSON + XLSX + NC text + README |
| DOCX | — | NOT_AVAILABLE | python-docx not installed |

Every export format embeds these invariants:

```
PRODUCTION_READY=NO
NC_PROGRAM_CAN_DISPATCH_CNC=NO
GCODE_WORKSPACE_CAN_APPROVE_PRODUCTION=NO
AUTONOMOUS_WORKFLOW_CAN_APPROVE_PRODUCTION=NO
REAL_MACHINE_WRITE_ENABLED=NO
```

---

## Backend Endpoints

```
GET  /api/autonomous/{id}/decision-package   — 24-section package (JSON)
POST /api/autonomous/{id}/review             — set engineer review state
GET  /api/autonomous/{id}/export/{fmt}       — download (json|pdf|xlsx|zip)
GET  /api/autonomous/{id}/nc-text            — NC program text + metadata
```

---

## Safety Invariants

The backend enforces these in every code path that returns or exports a package:

```python
_SAFETY_META = {
    "PRODUCTION_READY": "NO",
    "GCODE_WORKSPACE_CAN_APPROVE_PRODUCTION": "NO",
    "AUTONOMOUS_WORKFLOW_CAN_APPROVE_PRODUCTION": "NO",
    "NC_PROGRAM_CAN_DISPATCH_CNC": "NO",
    "POST_PROCESSOR_CAN_DISPATCH_CNC": "NO",
    "REAL_MACHINE_WRITE_ENABLED": "NO",
    "NC_FILE_EXECUTED": "NO",
}
```

These are injected at the Python layer, not derived from result data, so
no result-data anomaly can promote a package to production status.

---

## Persistence

Decision package data is derived from the full-analysis result which is
persisted in SQLite (`data/full_analysis_results.db`). Safety invariants are
re-enforced on every load:

```
DECISION_PACKAGE_SURVIVES_RESTART=YES
GCODE_WORKSPACE_STATE_SURVIVES_RESTART=YES  (data; UI state is session-only)
```

---

## Known Limitations

| ID | Limitation |
|----|------------|
| KL-50 | NC playback controls (PLAY/PAUSE/STEP) not implemented; NC text viewer only |
| KL-53 | Override/recompute workflow (Phase T) not implemented in this release |
| KL-DOCX | DOCX export not available; python-docx is not installed in the runtime environment |

---

## Related

- `backend/autonomous/decision_package.py` — 24-section model
- `backend/autonomous/decision_package_export.py` — export engines
- `backend/api/autonomous.py` — HTTP endpoints
- `docs/ui/GCODE_ENGINEERING_WORKSPACE.md`
- `docs/ui/CAM_NC_TRACEABILITY_WORKFLOW.md`
- `docs/qualification/BETA10_PART3_GCODE_WORKSPACE_DECISION_PACKAGE_01.md`
