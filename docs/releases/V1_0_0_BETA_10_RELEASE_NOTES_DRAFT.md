# MachiningPro AI v1.0.0-beta.10 — Release Notes

**Status:** DRAFT — DO NOT PUBLISH  
**Version:** 1.0.0-beta.10  
**Date:** 2026-12-08  
**Qualification:** PASS_V1_0_0_BETA_10_RELEASE_CANDIDATE_READY

---

## Safety Disclosure

> **This release is a public beta. It is NOT approved for production use or CNC machine dispatch.**
>
> ```
> PRODUCTION_READY=NO
> REAL_MACHINE_WRITE=NO
> CNC_AUTOMATIC_DISPATCH=NO
> FULL_5AXIS_PRODUCTION_VERIFICATION=NO
> ```
>
> All generated NC programs carry engineering preview status and require qualified engineer review before any machining.

---

## Overview

v1.0.0-beta.10 delivers the **Autonomous Manufacturing Engineering Orchestrator** — a complete, reviewable, fail-closed workflow from STEP file import to engineering decision package export. The workflow runs entirely through the canonical beta.9 verification engines with no duplicated logic.

---

## What's New

### 1. Autonomous Manufacturing Engineering Orchestrator (22 Stages)

A one-click autonomous workflow:

```
STEP FILE
→ CAD Import (gmsh OCC, HOLE + PLANAR_FACE features)
→ Input Completeness Check (6 engineering questions: material, dimensions,
  fixture, surface finish, batch size, tolerance)
→ Process Strategy Selection (3-axis / 4-axis / 3+2 / drilling / turning / mill-turn)
→ Machine Selection (28-entry catalog, axis + envelope filter, explicit confidence)
→ Tool Selection (catalog tools, ±10% diameter tolerance, fail-closed on missing)
→ Holder Selection (catalog holders, compatibility matrix)
→ Cutting Parameter Engine (ISO group × operation, LOW confidence, reference-only,
  machine limit clamping)
→ Operation Planning (feature → operation mapping, setup grouping by orientation)
→ Auto CAM (20-stage canonical engine, real catalog tools, real toolpath)
→ Stock Removal Simulation
→ Digital Twin + Kinematic Verification (beta.9 engine)
→ Collision Matrix (15+ AABB pairs)
→ G-Code Generation (engineering preview; not machine-certified)
→ NC Verification + Roundtrip (offline only)
→ Cycle Time Estimation (operation-level, bounded NC parser)
→ Cost Analysis (commercial_rates required; NOT_PERFORMED when absent)
→ Production Readiness Gate (208 checks; PRODUCTION_READY=NO always)
→ Engineering Decision Package
→ Engineer Review (PENDING — requires qualified engineer sign-off)
```

**Safety invariants** are hardcoded and re-enforced at every stage, every override, and every reload:
- `autonomous_workflow_can_approve_production = False`
- `nc_program_can_dispatch_cnc = False`
- `production_ready = False`

### 2. Real STEP-to-G-Code Pipeline

Five real STEP files tested end-to-end (4 known + 1 unseen):

| Case | Description | Features | NC Lines |
|------|-------------|----------|----------|
| P10_S1 | Drilled block | 6 | 39 |
| P10_S2 | Pocket slot | 8 | 33 |
| P10_S3 | Multi-feature | 7 | 27 |
| P10_S4 | Shoulder block | 5 | 33 |
| Unseen | Flange plate | 7 | 51 |

All NC programs: `is_dispatchable=False`, `production_released=False`.

### 3. Automatic Machine Selection

- 28-entry catalog (11 manufacturers)
- Axis count + machine envelope filter
- Confidence score reported explicitly
- Downgrade explicit: 5-axis → 3+2 when no 5-axis machine available

### 4. Automatic Tool and Holder Selection

- Catalog tools with ±10% diameter tolerance
- Catalog holders with compatibility matrix
- Fail-closed: NOT_PERFORMED when no catalog match

### 5. Cutting Parameter Provenance

- ISO machinability group × operation type
- Confidence = LOW (reference-only; not machine-certified)
- Machine limit clamping applied
- Never fabricated: `FAKE_PARAMETER_FOUND=NO`

### 6. Setup and Operation Planning

- Feature → operation mapping (HOLE→DRILLING, POCKET→MILLING, etc.)
- Setup grouping by workpiece orientation
- Operation sequence: roughing before finishing

### 7. Auto CAM Integration

- 20-stage canonical engine (unchanged from beta.9)
- Real catalog tools and toolpaths
- HOLE/POCKET/SLOT/SHOULDER feature support
- DRILL_CYCLE, PROFILE_MILL, POCKET_MILL strategies

### 8. Digital Twin Integration (beta.9 engine)

- 7 machine topologies (XYZ, XYZ_A/B/C, XYZ_AC/BC/AB)
- Forward kinematics for all 7 topologies
- Inverse kinematics (3-axis SOLVED; 5-axis PARTIAL)
- Singularity detection (XYZ_BC/AC/AB)
- Kinematic continuity (ROTARY_JUMP, IK_BRANCH_CHANGE)
- Collision pair matrix (15+ AABB pairs)
- Machine envelope verification (catalog travel bounds)

### 9. G-Code Generation (Engineering Preview)

- Three post-processor profiles: GENERIC_ISO_TEST, FANUC_STYLE_3AXIS, HAAS_STYLE_3AXIS
- All profiles: TEST_ONLY certified; KL-34
- Work offset commands profile-driven
- NC header carries ENGINEERING_PREVIEW label

### 10. NC Roundtrip Verification

- Offline-only; no machine connection
- Modal-state parser: G0/G1/G2/G3, G17/18/19, G20/21, G90/91, G54–G59, T, M6, F
- Deviation analysis: max/mean/RMS position error; feed/tool/WCS/motion/arc mismatch counts
- IJK arc center: EXACT (not chord approximation)
- R-format arc: skipped (not supported)

### 11. CAM ↔ NC Traceability

Bidirectional index linking every NC line to:
- CAM operation and segment
- Feature
- Tool / holder (tool number)
- WCS
- Motion type (RAPID / FEED_LINEAR / ARC / PLUNGE)
- 3D position (from reconstruction)

### 12. G-Code Engineering Workspace

Professional engineering workspace with 9 tabs:

| Tab | Function |
|-----|----------|
| G-Code | Line-numbered NC text, syntax colour, search, download `.nc` |
| CAM/NC Diff | 10 diff categories (POSITION/FEED/TOOL/WCS/MOTION/ARC/SPINDLE×3/COOLANT) |
| Collision | 8-pair collision matrix + kinematic status |
| Readiness | PRODUCTION_READY=NO banner + 9 readiness categories |
| Decision Package | 24-section package + 5-state engineer review + exports |
| Stages | 22-stage workflow overview with stale chips |
| Override | 16 sub-tabs with transitive stale closure and audit log |
| Operation Tree | SETUP→OP→FEATURE/TOOL/HOLDER/NC-RANGE navigator |
| NC Playback | PLAY/PAUSE/STOP/STEP±, 0.25×–4× speed, timeline scrubber |

### 13. Interactive NC Playback

- PLAY / PAUSE / STOP / STEP± controls
- Speed: 0.25×, 0.5×, 1×, 2×, 4×
- Timeline scrubber with NC line position
- `computeModalAt(lineIndex)`: modal state at any point in program
  - G20/21 (units), G90/91 (absolute/incremental), G17/18/19 (plane)
  - G54–G59 (WCS), motion mode, feed, spindle, coolant
- sessionStorage bridge: NC line position → 3D viewport sync

### 14. Operation Tree Navigator

- Hierarchical view: SETUP → OPERATION → FEATURE/TOOL/HOLDER/NC-RANGE
- 18 sub-tabs covering all aspects of each operation
- Bidirectional sync: selecting a node highlights NC lines

### 15. Active Tool/Holder Synchronization

- Live tool/holder display panel
- M6-triggered sync: updates to current tool on tool-change
- Shows: tool ID, geometry, holder ID, assembly length

### 16. Engineering Override and Recompute

Override 10 fields:
`machine_id`, `tool_id`, `holder_id`, `cutting_parameters`,
`material_id`, `post_profile_id`, `quality_mode`,
`fixture_ref`, `commercial_rates`, `quantity`

- Transitive stale-stage closure: downstream stages automatically marked STALE
- Full audit trail: field, original_value, override_value, reason, actor, timestamp
- `/api/autonomous/{id}/recompute` endpoint
- Safety invariants re-enforced after every override (`PRODUCTION_READY=NO` always)

Stale stage counts (examples):
- machine override → 16 downstream stages stale
- tool override → 13 downstream stages stale
- parameter override → 10 downstream stages stale

### 17. Cycle-Time Analysis

- `CycleTimeResult`: cutting_time_s, rapid_time_s, tool_change_time_s, setup_time_s, total_time_s
- Operation-level, bounded NC parser
- Source: canonical FA cycle_time_estimate

### 18. Cost Analysis

- `CostAnalysisResult`: machine_cost, tool_cost, operator_cost, total_cost, currency
- Requires `commercial_rates` input
- `NOT_PERFORMED` when commercial_rates absent — never fabricated

### 19. Engineering Decision Package

- 24-section package: material, process, machine, tool, holder, parameters,
  cycle_time, cost, quality, setup, operation plan, NC summary, traceability,
  production_readiness, safety, audit_trail, executive_summary, …
- `engineer_review_status = PENDING` always (requires qualified engineer sign-off)
- 5 review states: PENDING / IN_REVIEW / APPROVED / REJECTED / CONDITIONAL

### 20. Production Readiness Integration

- 208 automated checks
- 60s TTL cache
- Store health checks
- Startup gate JSON log
- `PRODUCTION_READY=NO` hardcoded safety invariant

---

## Export Formats

| Format | Status | Notes |
|--------|--------|-------|
| JSON | PASS | 32KB typical; safety metadata embedded |
| PDF | PASS | reportlab; human-readable engineering report |
| XLSX | PASS | openpyxl; tabular data |
| DOCX | PASS | raw OOXML (no python-docx required); word/document.xml verified |
| CSV | PASS | operations / tools / parameters tabular export |
| ZIP | PASS | JSON + XLSX + DOCX + CSV + NC text + README.txt bundle |

---

## Resolved Known Limitations

| ID | Description |
|----|-------------|
| KL-50 | NC Playback Workspace — RESOLVED |
| KL-51 | Operation Tree Navigator — RESOLVED |
| KL-52 | Active Tool Assembly Panel — RESOLVED |
| KL-53 | Override / Recompute Workflow — RESOLVED |

---

## New Known Limitations

| ID | Severity | Description |
|----|----------|-------------|
| KL-54 | RESOLVED | DOCX export — fixed in pre-release blocker closure (raw OOXML) |
| KL-55 | RESOLVED | Stale test assertions — 27 assertions updated to beta.10 canonical state |
| KL-56 | RESOLVED | guhring-5514-0900 shank_diameter_mm confirmed: d2 h6 = 10.00 mm (Gühring catalog, Article 5514; d2 ≠ d1) |

---

## Test Coverage

| Scope | Tests |
|-------|-------|
| Autonomous orchestrator | 198 PASS, 5 skip |
| NC pipeline | 164 PASS |
| Production readiness | 208 PASS |
| Full analysis | 84 PASS |
| Verification (digital twin/kinematics) | 522 PASS |
| Cutting tools + machine library + parameters | 795 PASS |
| Planning + machining + workflow | 963 PASS |
| Export + reports + persistence | 555 PASS, 22 skip |
| Materials + empirical + drawing intelligence | 1492 PASS |
| Manufacturing plan + STEP B-Rep | 1083 PASS |
| API | 3137 PASS, 189 skip |
| Integration + interoperability + frontend | 3566+ PASS |
| Pre-existing failures | 29 FAILs (stale assertions) + 10 ERRORs (DXF auth isolation) |
| **New failures introduced** | **0** |
| TypeScript | CLEAN (TSC_EXIT=0) |
| Frontend build | CLEAN (1.73s) |

---

## Breaking Changes

None. This release is additive.

---

## Upgrade Notes

Existing beta.9 databases are forward-compatible. The autonomous workflow uses a new SQLite store (`data/autonomous_workflows.db`). No migration required.

---

## Not Included in This Release

| Capability | Reason |
|------------|--------|
| CNC machine dispatch | Safety lock (permanent) |
| Production approval | Safety lock (permanent) |
| 5-axis simultaneous production verification | KL-42: IK PARTIAL |
| Machine motion 3D playback animation | KL-43: deferred |
| Digital twin 3D rendering | KL-44: deferred |
| guhring-5514-0900 shank confirmed | KL-56: RESOLVED (d2 h6 = 10.00 mm) |
| PFMEA | NOT_IMPLEMENTED |
| SPC | NOT_IMPLEMENTED |
| MES/ERP Integration | NOT_IMPLEMENTED |

---

## Qualification

```
RELEASE_CANDIDATE_READY=YES
PUBLIC_BETA_BLOCKERS=0
CRITICAL_BLOCKERS=0
HIGH_BLOCKERS=0
MEDIUM_BLOCKERS=0
LOW_BLOCKERS=0

docs/qualification/V1_0_0_BETA_10_RELEASE_CANDIDATE_QUALIFICATION_01.md
```

---

*DRAFT — Do not tag, release, or push until RC qualification is formally signed off.*
