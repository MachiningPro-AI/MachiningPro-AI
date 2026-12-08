# MachiningPro AI v1.0.0-beta.10 — Release Notes Draft

**Status:** DRAFT — DO NOT PUBLISH  
**Version:** 1.0.0-beta.10  
**Date:** 2026-12-08  
**Safety:** PRODUCTION_READY=NO · NC_PROGRAM_CAN_DISPATCH_CNC=NO

---

## Overview

v1.0.0-beta.10 delivers the **Autonomous Manufacturing Engineering Orchestrator** —
a complete, reviewable end-to-end workflow from STEP file import to engineering
decision package export. The workflow runs entirely through the canonical beta.9
verification engines with no duplicated logic.

This release is a **public beta**. It is not approved for production use or CNC
machine dispatch. All generated NC programs carry engineering preview status and
require qualified engineer review before any machining.

---

## What's New

### Autonomous Engineering Orchestrator (22 Stages)

A one-click autonomous workflow that runs:

```
STEP FILE
→ CAD Import (gmsh OCC)
→ Feature Recognition (HOLE + PLANAR_FACE)
→ Input Completeness Check (6 engineering questions)
→ Process Strategy Selection (3-axis / 4-axis / 3+2 / drilling)
→ Machine Selection (28-entry catalog, axis + envelope filter)
→ Tool Selection (catalog tools, ±10% diameter tolerance)
→ Holder Selection (catalog holders, compatibility matrix)
→ Cutting Parameter Engine (reference-only, LOW confidence)
→ Operation Planning
→ Auto CAM (20-stage canonical engine)
→ Stock Removal Simulation
→ Digital Twin + Collision Matrix
→ Kinematics Verification
→ G-Code Generation (engineering preview)
→ NC Verification + Roundtrip
→ Cycle Time Estimation
→ Cost Analysis (requires commercial_rates input)
→ Production Readiness Gate (208 checks)
→ Engineering Decision Package
→ Engineer Review (PENDING)
```

### STEP-to-G-Code Pipeline

Five real STEP files tested end-to-end (4 known + 1 unseen):
- P10_S1 drilled block → 39 NC lines
- P10_S2 pocket slot → 33 NC lines  
- P10_S3 multi-feature → 27 NC lines
- P10_S4 shoulder block → 33 NC lines
- Unseen flange plate → 51 NC lines

All NC programs: `is_dispatchable=False`, `production_released=False`.

### G-Code Engineering Workspace

Professional engineering workspace for reviewing autonomous workflow results:

- **G-Code Tab** — line-numbered NC text, syntax colouring, search, download `.nc`
- **CAM/NC Diff Tab** — 10 diff categories (POSITION/FEED/TOOL/WCS/MOTION/ARC/SPINDLE×3/COOLANT)
- **Collision Tab** — 8-pair collision matrix + kinematic status
- **Readiness Tab** — PRODUCTION_READY=NO banner + 9 readiness categories
- **Decision Package Tab** — 24-section package + 5-state engineer review
- **Stages Tab** — 22-stage workflow overview with stale chips
- **Override Tab** — 16 sub-tabs with transitive stale closure and audit log
- **Operation Tree Tab** — SETUP→OPERATION→FEATURE/TOOL/HOLDER/NC-RANGE navigator
- **NC Playback Tab** — PLAY/PAUSE/STOP/STEP±, 0.25×–4× speed, timeline scrubber

### NC Playback and Modal State

- Interactive NC playback with speed control
- `computeModalAt` modal-state tracker: G20/21, G90/91, G17/18/19, G54–G59, motion, feed, spindle, coolant
- Active Tool Assembly panel: live tool/holder display, M6-triggered sync
- sessionStorage bridge: NC playback position synced to 3D viewport

### Engineering Override Engine

- Override 10 fields: machine_id, tool_id, holder_id, cutting_parameters, material_id, post_profile_id, quality_mode, fixture_ref, commercial_rates, quantity
- Transitive stale-stage closure: downstream stages automatically marked STALE
- Full audit trail: field, original_value, override_value, reason, actor, timestamp
- `/api/autonomous/{id}/recompute` endpoint to apply overrides
- Safety invariants re-enforced after every override (PRODUCTION_READY=NO always)

### NC Line Traceability

Bidirectional index linking every NC line to:
- CAM operation and segment
- Feature
- Tool / holder (tool number)
- WCS
- Motion type (RAPID / FEED_LINEAR / ARC / PLUNGE)
- 3D position (from reconstruction)

### Engineering Decision Package Exports

- **JSON** — full structured package with safety metadata
- **PDF** — human-readable engineering report (reportlab)
- **XLSX** — tabular data (openpyxl)
- **ZIP** — JSON + NC text + XLSX bundle
- Every export embeds: PRODUCTION_READY=NO, NC_PROGRAM_CAN_DISPATCH_CNC=NO

---

## Safety Invariants

All safety locks are hardcoded and re-enforced at every stage:

```
PRODUCTION_READY=NO
AUTONOMOUS_WORKFLOW_CAN_APPROVE_PRODUCTION=NO
GCODE_WORKSPACE_CAN_APPROVE_PRODUCTION=NO
ENGINEERING_OVERRIDE_CAN_APPROVE_PRODUCTION=NO
NC_PROGRAM_CAN_DISPATCH_CNC=NO
POST_PROCESSOR_CAN_DISPATCH_CNC=NO
REAL_MACHINE_WRITE_ENABLED=NO
```

---

## Resolved Known Limitations

| ID | Description |
|----|-------------|
| KL-50 | NC Playback Workspace — RESOLVED (interactive playback implemented) |
| KL-51 | Operation Tree Navigator — RESOLVED (OperationTreeTab with 18 sub-tabs) |
| KL-52 | Active Tool Assembly Panel — RESOLVED (M6-synchronised, NC-aware) |
| KL-53 | Override / Recompute Workflow — RESOLVED (OverrideTab + /recompute endpoint) |

---

## New Known Limitations

| ID | Description |
|----|-------------|
| KL-54 | DOCX_EXPORT=NOT_AVAILABLE in autonomous decision package (python-docx absent) |
| KL-55 | Manufacturing catalog test assertions reference superseded catalog state (4 pre-existing test failures) |

---

## Test Coverage

| Scope | Tests |
|-------|-------|
| Autonomous orchestrator | 203 collected, 198 pass, 5 skip |
| NC pipeline | 164 pass |
| Production readiness | 208 pass |
| Override engine | 53 pass |
| Decision package export | 31 pass |
| NC traceability | 24 pass |
| Full targeted regression | 4313+ pass, 0 fail, 16 pre-existing DXF errors |
| TypeScript | CLEAN (TSC_EXIT=0) |
| Frontend build | CLEAN (BUILD_EXIT=0) |

---

## Breaking Changes

None. This release is additive.

---

## Upgrade Notes

Existing beta.9 databases are forward-compatible. The autonomous workflow uses a
new SQLite store (`data/autonomous_workflows.db`). No migration is required.

---

## Not Included in This Release

- CNC machine dispatch (never; safety lock)
- Production approval (never; safety lock)
- 5-axis simultaneous verification (see KL-42)
- Machine motion 3D playback animation (see KL-43)
- Digital twin 3D rendering (see KL-44)
- DOCX export for autonomous decision package (see KL-54)

---

## Qualification

```
RELEASE_CANDIDATE_READY=YES
PUBLIC_BETA_BLOCKERS=0
CRITICAL_BLOCKERS=0
HIGH_BLOCKERS=0
MEDIUM_BLOCKERS=1 (KL-54 DOCX)
LOW_BLOCKERS=1 (KL-55 catalog test drift)

Qualification documents:
  docs/qualification/BETA10_PART1_AUTONOMOUS_ENGINEERING_01.md
  docs/qualification/BETA10_PART2_REAL_STEP_TO_GCODE_01.md
  docs/qualification/BETA10_PART3_GCODE_WORKSPACE_DECISION_PACKAGE_01.md
  (Part 4 — stored in memory)
  docs/qualification/BETA10_PART5_END_TO_END_ACCEPTANCE_01.md
```

---

*DRAFT — Do not tag, release, or push until RC qualification is formally signed off.*
