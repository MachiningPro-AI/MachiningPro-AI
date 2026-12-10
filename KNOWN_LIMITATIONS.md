# MachiningPro AI — Known Limitations

**Qualification:** V1_0_0_BETA_4_RELEASE_CANDIDATE_QUALIFICATION_01  
**Date:** 2026-11-27  
**Commit:** 852ca0a  
**Updated:** BETA11_RENDER_FULL_CAD_KERNEL_DOCKER_01 (2026-12-10)  

---

## 1. Feature Recognition

**KL-01 — STEP recognition uses surface heuristics, not exact B-Rep**  
STEP files are analyzed via GMSH OCC topology. Features are classified by surface type (PLANAR/CYLINDRICAL), circularity, and bounding-box aspect ratio. This is `GEOMETRY_RULE` confidence, not `EXACT_BREP`.  
*Impact:* Non-standard features (tapered holes, freeform pockets) may not be recognized.  
*Required user action:* Review and confirm all auto-recognized features before generating CAM.

**KL-02 — PYTHONOCC_REQUIRED=NO but recognition is not production-exact**  
Full B-Rep feature recognition (slot depth, chamfer angle, thread geometry) is not available without pythonocc-core. Current recognition covers: HOLE (cylindrical + circular boundary), PLANAR_FACE. All other feature types require manual classification.

**KL-68 — STEP/IGES tessellation requires Docker runtime on Render**  
The native Render Python runtime lacks `libglu1-mesa` (provides `libGLU.so.1`) required by the
bundled gmsh wheel. Without it, all STEP/IGES tessellation fails with an OSError and returns
`STAGE=NO_GEOMETRY_RETURNED` on the live deployment.  
*Resolution:* `Dockerfile` added for Docker deployment (`env: docker` in `render.yaml`). The
Docker image installs `libglu1-mesa` explicitly and also provides `pythonocc-core>=7.8.0` for
Level 2 B-Rep normalization. See `docs/deployment/RENDER_DOCKER_CAD_KERNEL.md`.  
*Status:* **RESOLVED** — Docker deployment configuration complete (2026-12-10).

**KL-03 — IGES files import with PARTIAL_SUCCESS**  
Complex IGES files with boundary entity types 142/141 (trimmed surfaces) may generate non-fatal warnings and be imported as `PARTIAL_SUCCESS`. Geometry is usable but may have minor tessellation gaps.

**KL-04 — PDF/image files are not 3D-importable**  
PDF and image (PNG/JPG) files cannot be imported as 3D geometry via `/api/import`. PDF drawings are supported through the separate drawing analysis workflow only.

---

## 2. CAM Generation

**KL-05 — Cutting parameters show `NOT_AVAILABLE` for most materials**  
The catalog tool is selected (GEOMETRY_RULE), but feed/speed (`vc_m_per_min`, `rpm`, `feed_mm_per_min`) may be `NOT_AVAILABLE` when no material-specific cutting data record exists. The user must provide cutting parameters manually or through the material database. Affects both Workspace CAM and Auto CAM (S08 = INSUFFICIENT_DATA).

**KL-06 — Only DRILL_CYCLE strategy is available for HOLE features in this release**  
Pocket milling (PLANAR_FACE), contouring, and tapping require additional CAM strategy modules not yet integrated into the workspace CAM API.

**KL-5B — Auto CAM tool catalog ±10% diameter tolerance allows slightly undersized tools**  
The Auto CAM tool search uses a ±10% diameter tolerance window. For a Ø10mm hole, a 9mm drill may be selected if no exact match exists. Undersized tools are within search tolerance but may produce undersized bores. User review is required. Applies to drill operations only; slot operations are constrained by width (BL-SLOT-01 fix).

**KL-12b — RESOLVED** ~~Auto CAM → PDF/XLSX/CSV report bridge not yet implemented~~  
Resolved in beta.3: `GET /api/autocam/{plan_id}/report/{fmt}` generates PDF/XLSX/CSV/JSON/ZIP reports. Auto CAM plan persistence is now SQLite-backed (`data/autocam_plans.db`). Plans survive backend restart.

**KL-19 — `other_cost` always NOT_PROVIDED; max completeness 87.5%**  
The `AutoCamCostInput` model has no `other_cost_total` field. The `other_cost` category is structurally always `NOT_PROVIDED`. As a result, `COMPLETE_COST_ESTIMATE` (100% completeness) is never reached; maximum is `PARTIAL_COST_ESTIMATE` at 87.5% (7/8 categories). This is intentional per HR-8 (no fabricated totals). Users requiring a complete total should include other costs in `material_cost_total`.

**KL-20 — RESOLVED (beta.4)** ~~Auto CAM report does not expose DOCX format~~  
Resolved in beta.4: `GET /api/autocam/{plan_id}/report/DOCX` now produces a real DOCX artifact via `docx_exporter.py`. All 6 formats (PDF/DOCX/XLSX/CSV/JSON/ZIP) derive from a single canonical `ReportDocument` snapshot (`REPORT_SNAPSHOT_CANONICAL=YES`).

---

## 3. Simulation & Verification

**KL-07 — `GOUGE_EXACT=NOT_VERIFIABLE` always (beta.3/beta.4 — RESOLVED in beta.5)**  
Exact tool-to-part surface gouge detection required a mesh/B-Rep intersection engine not available in beta.3/beta.4. `GOUGE_EXACT=NOT_VERIFIABLE` was the correct and expected state. RESOLVED in beta.5: `BREP_BOOLEAN_OCC` engine using gmsh OCC kernel provides real exact gouge detection from STEP target geometry.

**KL-08 — `FIXTURE_COLLISION=NOT_PERFORMED` without fixture geometry**  
Fixture collision checking requires the user to provide fixture geometry. Without it, the check status is `NOT_PERFORMED`. This is a correct fail-closed behavior per HR11 (missing input → NOT_PERFORMED, never PASS).

**KL-09 — `HOLDER_COLLISION=NOT_PERFORMED` without holder geometry**  
Same as KL-08. Holder geometry is required for holder collision detection. The field `holder_geometry_required=True` in the simulation response makes this explicit.

**KL-10 — `PART_GOUGE=PARTIAL` for simple drill operations**  
The bbox-based part gouge check on a drill stroke through a plate returns `PARTIAL` because the tool path intersects the part bounding box (by design — the drill goes through). This is expected behavior. `PARTIAL` does not mean machining is unsafe; it means the check is inconclusive at the bbox level.

**KL-11 — Stock removal is `VOXEL_APPROXIMATE`**  
Remaining and removed stock volumes are calculated by voxel grid approximation, not exact geometric subtraction. For small features (sub-5mm) or thin walls, the voxel approximation may over- or under-report volumes. `stock_volume_method=VOXEL_APPROXIMATE` is always disclosed in the simulation response.

**KL-12 — `MACHINE_ENVELOPE=INSUFFICIENT_DATA` without machine configuration**  
Machine envelope checking requires a registered machine with axis limits. Without a machine assignment, this check returns `INSUFFICIENT_DATA`.

---

## 4. Safety Locks (by design — not removable)

These are intentional hard locks, not defects:

- `is_dispatchable=False` — always; CNC dispatch is not enabled
- `production_released=False` — always; production release requires human approval
- `no_auto_approve=True` — always; no automatic machining approval
- `no_cnc_dispatch=True` — always; direct CNC communication is disabled
- `simulation_result_is_not_machining_approval=True` — always

---

## 5. Reporting

**KL-13 — Report generation requires a completed workflow**  
The report API (`/api/reports/generate`) requires a `workflow_id`. Standalone CAM workspace sessions without a saved workflow cannot directly generate a formatted report. Users must save to a workflow first.

**KL-14 — No logout endpoint**  
The current API does not expose a `/api/logout` POST endpoint. JWT tokens expire per their configured TTL. Browser-side logout clears the token from client storage.

---

## 6. UI / UX

**KL-15 — Large JS bundle (~1.6MB pre-gzip, ~425KB gzip)**  
The production build emits a single JS chunk. For users on slow connections, initial load may be 2–5 seconds. Code splitting is a planned optimization.

**KL-16 — `dbDemoCardSubtitle` has EN translation in TR file**  
One i18n key (`dbDemoCardSubtitle`) is present in EN but was confirmed translated in TR at line 1830. The key appears in both files; a regex false-negative in the audit tool caused an initial false alarm. This is not a user-visible leak.

---

## 7. Infrastructure

**KL-17 — Dev mode authentication via environment variables**  
In dev mode, authentication is configured via `MACHININGPRO_DEV_USERNAME`, `MACHININGPRO_DEV_PASSWORD`, and `MACHININGPRO_DEV_JWT_SECRET`. These must be set before starting the backend. Pilot mode uses `MACHININGPRO_PILOT_USERS_FILE`. Neither mode allows anonymous access.

**KL-18 — Pre-existing test: `test_no_hard_coded_cycle_times` reads a missing temp path**  
`tests/unit/api/test_cad_import_level7.py::test_no_hard_coded_cycle_times` reads from a temp restore directory that only exists after a specific test fixture setup. This failure is pre-existing at baseline commit `fb8b1f8` and is not introduced by this release. `NEW_FAILURES_INTRODUCED=0`.

---

## 8. Beta.4 New Limitations

**KL-21 — Holder and fixture collision use SIMPLIFIED_CYLINDER fidelity**  
Holder geometry is modeled as a cylinder (diameter × gauge length). Full 3D holder profile collision (HSK tapers, retention knobs, side protrusions) is not checked. `HOLDER_GEOMETRY_FIDELITY=SIMPLIFIED_CYLINDER` is always disclosed in check results. Users must review toolholder clearance with actual CAM post-processor data for production.

**KL-22 — Fixture geometry limited to bbox; STEP/IGES fixture input deferred**  
The fixture collision framework accepts geometry source declarations (STEP/IGES/STL/PROJECT_ARTIFACT) but actual 3D fixture geometry is not yet imported. Collision checks use a bounding-box approximation when dimensions are provided, or return `NOT_PERFORMED` when no fixture geometry is supplied. Upload of fixture CAD files is deferred.

**KL-23 — Blocker navigation is message-only (no click-to-operation)**  
Verification blockers display stage code and message. Click-to-navigate (select the relevant operation, highlight the offending toolpath segment, move camera) is not yet implemented. `VERIFICATION_BLOCKER_NAVIGATION_READY=PARTIAL`.

**KL-24 — Machine envelope uses catalog travel; actual installed options not queried**  
Axis travel limits are sourced from `MACHINE_LIMIT_SOURCE=CATALOG`. Installed rotary tables, tombstones, or machine-specific runtime configurations that reduce effective travel are not accounted for. Users must verify envelope against actual machine setup.

**KL-25 — Part-fixture interference returns PARTIAL, not FAIL**  
Fixture clamping intentionally contacts the part in Z. `PART_FIXTURE_INTERFERENCE` returns `PARTIAL` (flagged for review) rather than `FAIL` for Z-overlap. This is correct semantics but requires engineer review for every overlap detected.

**KL-07 — `GOUGE_EXACT` — RESOLVED in beta.5**  
Exact gouge detection now uses the `BREP_BOOLEAN_OCC` engine: gmsh 4.x OpenCASCADE kernel providing real B-Rep Boolean operations (stock - swept_volume, target - machined). STEP target geometry is imported via `gmsh.model.occ.importShapes`. Engine resolves KL-07. Known engine limitation: gmsh OCC Boolean may fail for topologically degenerate inputs (coincident faces, zero-thickness walls) — these cases fall back to `NOT_VERIFIABLE` with a diagnostic error. No pythonocc or separate OCC installation required.

**KL-26 — Gouge volume is approximate (tetrahedral mesh integration, ~0.42% error)**  
The geometric classification of gouge presence/absence uses exact B-Rep Boolean operations (`GOUGE_GEOMETRY_FIDELITY=BREP_EXACT`). However, the *numerical volume* of the gouge region is computed by tetrahedral mesh integration of the Boolean result solid (`GOUGE_VOLUME_FIDELITY=APPROXIMATE_NUMERICAL_INTEGRATION`). Measured error: ~0.42% on analytic reference cases. The reported volume must NOT be described as mathematically exact. This is by design — exact B-Rep volume integration would require additional kernel work. The ~0.42% error is always disclosed in `volume_integration_error_pct`.

**KL-27 — Tool geometry uses parametric cylinder (not catalog profile)**  
The swept-volume engine models the tool as a cylindrical solid (`tool_radius_mm`, `tool_corner_radius_mm=0`). Actual tool geometry (taper angle, corner radius, flute geometry) is not represented. Tools with significant taper or large corner radii may produce incorrect swept volumes. `TOOL_GEOMETRY_FIDELITY=PARAMETRIC_CYLINDER` is a limitation for precision gouge detection on contour operations. `GOUGE_EXACT=FAIL` from a parametric model is conservative (over-reports gouge); `GOUGE_EXACT=PASS` on tapered paths may miss small gouges.

---

## 9. Beta.6 New Limitations

**KL-28 — 5-axis assembly collision at non-zero B/C orientation not performed**  
Tool-holder assembly collision is verified at the HOME orientation (B=0, C=0).
For multi-orientation 5-axis paths where the head tilts or rotates, assembly
interference at non-zero angles is `NOT_PERFORMED`. All holders are verified at
the zero orientation only. Impact: assembly collision may be declared CLEAR at
HOME but could interfere at the machining angle. User must check clearances
physically for 5-axis paths with significant head tilt.

**KL-29 — SINGULARITY_CHECK=NOT_IMPLEMENTED**  
Kinematic singularity detection (gimbal lock at 5-axis head/table transitions)
is not implemented. For 5-axis paths near singularity configurations, the
kinematic verifier reports axis limits only; singularity risk is `NOT_CHECKED`.
Impact: 5-axis paths that pass axis limit verification may still encounter
machine singularity at runtime. This is a known limitation for 5-axis beta use.

**KL-30 — B/C axis limits not populated in machine catalog**  
5-axis machines (FIVE_AXIS_TRUNNION, FIVE_AXIS_HEAD_TABLE) have architecture
defined but no B/C axis limits in the catalog. 5-axis kinematic verification
will return `NOT_PERFORMED` for B/C axes. 3-axis and 4-axis (A) verification
are fully functional (18/28 and 5/28 machines respectively).

**KL-31 — Machine component geometry (3D mesh) not in catalog**  
Machine body meshes (column, saddle, table, spindle housing) are not seeded in
the machine catalog. Component collision checks (HEAD_PART, HEAD_STOCK, etc.)
return `NOT_VERIFIABLE` without component geometry.
`MACHINE_MOTION_FIDELITY=TOOL_ONLY` — machine body is not simulated.

**KL-32 — Beta6Snapshot sections are informational only in Auto CAM report**  
Report sections 09a (Tool Geometry), 09b (Stock Volume), 09c (Machine Digital
Twin) carry a safety warning: `DIGITAL_TWIN_CAN_APPROVE_PRODUCTION=NO`. These
sections expose fidelity and provenance metadata but do not constitute an
engineering approval or production release decision.

---

## 10. Full Auto Analysis + NC Generation (beta.7)

**KL-33 — 5-axis (A/B/C) not supported in NC renderer**  
The NC renderer (`backend/nc/renderer.py`) only emits X/Y/Z coordinates. Rotary
axis words (A, B, C) are not generated. 5-axis simultaneous paths will produce
geometrically incomplete NC text. Use only for 3-axis and 4-axis (A-axis) programs.  
*Workaround:* Use a qualified 5-axis post-processor external to MachiningPro.

**KL-34 — Post-processor profiles are ENGINEERING_PREVIEW; not machine-certified**  
All beta.7 post-processor profiles (`FANUC_STYLE_3AXIS_v1_PREVIEW`,
`HAAS_STYLE_3AXIS_v1_PREVIEW`, `GENERIC_ISO_TEST_v1`) carry `TEST_ONLY`
certification status. They are **not** certified for any specific machine model,
controller firmware version, or installation. Generated NC must not be loaded
onto a CNC controller without qualified engineer review and machine-specific
post-processor validation.  
`NC_PROGRAM_CAN_DISPATCH_CNC=NO`

**KL-35 — NC roundtrip uses full modal G-code parser (beta.8+); R-format arcs not reconstructed**  
The roundtrip verification (`backend/nc/roundtrip.py`) uses a full modal-state
NC parser (`backend/nc/parser.py`) tracking G0/G1/G2/G3, G17/18/19 (plane),
G20/21 (units), G90/91 (absolute/incremental), G54–G59 (WCS), T+M6 (tool),
and F words. R-format arcs (`G2 R10`) are not reconstructed
(ARC_FALLBACK_TO_CHORD=NO). Canned cycles are not supported. Roundtrip PASS
status indicates offline geometric fidelity of the rendered text, not
CNC-controller equivalence.  
`ROUNDTRIP_OFFLINE_ONLY · R_FORMAT_ARC_SKIPPED`

**KL-36 — Full Auto Analysis results are not cacheable across file changes**  
`FullAnalysisResult` is persisted per `request_id` but results are not invalidated
when the input STEP/CAD file changes. Re-upload the file and re-run analysis to
ensure results correspond to the current part geometry.

**KL-37 — NC 3D overlay backend complete (beta.8); frontend 3D rendering deferred — PARTIAL**  
`backend/nc/overlay.py` provides `NcOverlayViewModel` with CAM and NC segments
for all four modes (CAM_ONLY, NC_ONLY, CAM_VS_NC_OVERLAY, DIFFERENCE_ONLY).
Frontend 3D WebGL/Three.js rendering in the CAD/CAM workspace panel is deferred.
`FullAutoAnalysisPage` still renders NC as text; numerical deviation metrics are
shown in stage S24.  
`NC_3D_OVERLAY_READY=PARTIAL · BACKEND_DATA_MODEL=YES · FRONTEND_3D_RENDERING=DEFERRED`

**KL-38 — NC overlay frontend 3D rendering deferred to future sprint**  
`NcOverlayViewModel` data is built by `build_nc_overlay()` and typed in the
frontend (`NcOverlayViewModel` in `nc_path.ts`). No 3D canvas component renders
it in beta.8. Scheduled for a future sprint when the CAD/CAM workspace Three.js
integration is extended.  
`NC_3D_RENDERING_SPRINT=DEFERRED`


**KL-39 — Production readiness gate is synchronous — PARTIALLY_RESOLVED (Beta.9 Part 2)**
`run_production_readiness_gate()` performs all SI/CA/DC checks synchronously, taking ~3.5s
per uncached evaluation. The 60s in-process cache (`GATE_CACHE_TTL_SECONDS=60`) reduces
effective polling overhead to near-zero for normal usage patterns. The underlying synchronous
evaluation remains; async/background-task refactoring would be needed to fully resolve this.
`KL-39_STATUS=PARTIALLY_RESOLVED · CACHE_MITIGATES_POLLING_OVERHEAD=YES`

**KL-40 — DXF test isolation: optional ezdxf dependency — RESOLVED (Beta.9 Part 2)**
DXF test modules used to ERROR at collection time when `ezdxf` was not installed.
`pytest.importorskip("ezdxf")` guards added to 5 test modules. Tests now SKIP cleanly.
No change to production DXF parsing behavior.
`KL-40_STATUS=RESOLVED · DXF_OPTIONAL_DEPENDENCY_HANDLED=YES`

**KL-41 — Config audit CA-01 always WARN/FAIL in default dev environment — RESOLVED (Beta.9 Part 2)**
CA-01 was not distinguishing development vs production environments, causing it to always
WARN/FAIL in a default dev setup (no env vars configured). CA-01 is now environment-aware
via `MACHININGPRO_ENV` env var: dev environment allows WARN for missing auth; production/staging
environments FAIL closed. PILOT mode is PASS in all environments.
`KL-41_STATUS=RESOLVED · CONFIG_AUDIT_ENV_AWARE=YES`

---

## 11. Beta.9 New Limitations

**KL-42 — SIMULTANEOUS_5AXIS_VERIFICATION_READY=NO**  
Simultaneous 5-axis kinematic verification requires a fully demonstrated synchronized
X/Y/Z+A/B/C+TCP continuous machining path. Partial inverse kinematics is implemented
(3-axis=SOLVED, 4-axis B=SOLVED, 5-axis=PARTIAL) but no fully validated simultaneous path
exists in the test suite. `FULL_5AXIS_PRODUCTION_VERIFICATION=NO` remains the system-wide
invariant. Impact: 5-axis programs must be verified by qualified engineers using
certified post-processors.  
`FULL_5AXIS_PRODUCTION_VERIFICATION=NO · IK_5AXIS=PARTIAL`

**KL-43 — MACHINE_MOTION_PLAYBACK_READY=NO**  
Synchronized 3D axis-by-axis machine motion playback is not implemented.
Kinematic verification results are reported as a summary (topology, segments_checked,
limit violations, singularity events, continuity). No animated playback of machine
components (spindle, table, axes) is available. Deferred to a future sprint.  
`MACHINE_MOTION_PLAYBACK_READY=NO · KINEMATIC_SUMMARY_ONLY=YES`

**KL-44 — Digital Twin Viewer 3D rendering deferred**  
The digital twin viewer exposes machine verification data in the Full Auto Analysis
result panel (topology, fidelity chips, collision matrix, status badges). Full 3D
geometric rendering of PART/STOCK/FIXTURE/TOOL/HOLDER/SPINDLE_HEAD/TABLE in the
CAD/CAM workspace panel is deferred. Backend data models for all layers are complete;
frontend Three.js rendering integration is pending.  
`DIGITAL_TWIN_VIEWER_READY=PARTIAL · BACKEND_DATA=YES · FRONTEND_3D=DEFERRED`

**KL-45 — MACHINE_GEOMETRY_FIDELITY=BOUNDING_VOLUME for all catalog machines**  
Default catalog machines (e.g., haas-vf-2ss) carry `BOUNDING_VOLUME` geometry fidelity.
Machine body component meshes (column, saddle, table surface, spindle housing) are not
in the catalog. Machine component collision (SPINDLE_HEAD_PART, TABLE_TOOL, etc.) returns
`NOT_VERIFIABLE` for all default catalog machines. Users providing custom `MachineComponentGeometry`
objects can enable component collision; this is not automated.  
`MACHINE_GEOMETRY_FIDELITY=BOUNDING_VOLUME (default) · COMPONENT_COLLISION=NOT_VERIFIABLE`

**KL-46 — THREE_PLUS_TWO_VERIFICATION_READY=PARTIAL**  
Multi-segment indexed paths are supported in the motion verifier. Full re-index motion
simulation (safe retract path, index-at-speed, in-position dwell) requires a 4-axis
machine catalog entry with a verified index path in the test suite. Currently
`THREE_PLUS_TWO_TEST=NOT_VERIFIABLE` because no such machine+path combination is
exercised. Impact: 3+2 paths are kinematically checked (axis limits, singularity)
but re-index motion fidelity is not demonstrated end-to-end.  
`THREE_PLUS_TWO_VERIFICATION_READY=PARTIAL · RE_INDEX_MOTION_FIDELITY=NOT_DEMONSTRATED`

**KL-47 — CUTTING_PARAMETER_CONFIDENCE=LOW (reference data only)**  
Cutting parameters in the autonomous orchestrator are sourced from an engineering
reference library (ISO material group × operation). No validated catalog data is
integrated. All parameters carry `confidence=LOW` and `source=engineering_library`
with a `REFERENCE_ONLY` provenance note. Parameters require engineer review before
manufacturing use.  
`CUTTING_PARAMETER_CONFIDENCE=LOW · SOURCE=REFERENCE_ONLY`

**KL-48 — COST_ANALYSIS=NOT_PERFORMED without commercial_rates**  
The autonomous cost engine requires explicit commercial_rates input (machine hourly
rate, labor rate, material unit cost). When these are not provided by the engineer,
cost analysis is `NOT_PERFORMED`. Cost values are never fabricated or estimated from
defaults.  
`COST_ANALYSIS=NOT_PERFORMED_WITHOUT_RATES`

**KL-49 — REAL_STEP_AUTONOMOUS_TESTS skipped (test assets not in repo)**  
The 5 real STEP acceptance cases in `test_orchestrator.py` skip when STEP files are
absent from `test_assets/`. The orchestrator logic is exercised with synthetic
file refs instead. STEP files are excluded from the repository due to size.  
`REAL_STEP_AUTONOMOUS_SKIPPED=5`

**KL-50 — NC_PLAYBACK_WORKSPACE_READY=YES (RESOLVED beta.10 Part 4)**  
Interactive NC playback controls (PLAY/PAUSE/STOP/STEP±, 0.25×–4× speed,
timeline scrubber) implemented in `NcPlaybackTab` on the Autonomous Engineering
page. Modal state tracked via `computeModalAt`; Active Tool Assembly panel
synchronised to M6 tool changes; sessionStorage bridge provides 3D viewport sync.  
`NC_PLAYBACK_WORKSPACE_READY=YES · KL-50_STATUS=RESOLVED`

**KL-51 — OPERATION_TREE_READY=YES (RESOLVED beta.10 Part 4)**  
`OperationTreeTab` built with 18 sub-tabs covering SETUP, OPERATION,
FEATURE, TOOL, HOLDER, and NC-RANGE navigation. Bidirectional sync with
the NC playback position included.  
`OPERATION_TREE_READY=YES · KL-51_STATUS=RESOLVED`

**KL-52 — ACTIVE_TOOL_ASSEMBLY_UI=YES · NC_MODAL_STATE_UI=YES (RESOLVED beta.10 Part 4)**  
`ActiveToolAssembly` panel shows live tool/holder data synchronised to
the current playback line (M6-triggered update). `computeModalAt` tracks
G20/21, G90/91, G17/18/19, G54–G59, motion mode, feed, spindle, coolant.
Modal state displayed in the NC Playback panel alongside the scrubber.  
`ACTIVE_TOOL_ASSEMBLY_UI_READY=YES · NC_MODAL_STATE_UI_READY=YES · KL-52_STATUS=RESOLVED`

**KL-53 — OVERRIDE_RECOMPUTE_WORKFLOW_READY=YES (RESOLVED beta.10 Part 4)**  
`OverrideTab` with 16 sub-tabs implements machine/tool/holder/parameter
override with transitive stale-stage closure, audit log, and
`/api/autonomous/{id}/recompute` endpoint. Stale chips shown in `StagesTab`.
Safety invariants re-enforced after every override.  
`OVERRIDE_RECOMPUTE_WORKFLOW_READY=YES · KL-53_STATUS=RESOLVED`

---

## 12. Beta.10 New Limitations (Part 5)

**KL-54 — DOCX_EXPORT — RESOLVED (Pre-Release Blocker Closure)**  
~~DOCX_EXPORT=NOT_AVAILABLE in Autonomous Decision Package~~  
DOCX export now implemented in `decision_package_export.py` using `docx_exporter.py`
(raw OOXML — no `python-docx` required). All 6 formats verified: JSON, PDF, XLSX,
DOCX, CSV, ZIP. DOCX bundles into ZIP archive. API endpoint updated to support
`/api/autonomous/{id}/export/docx` and `/api/autonomous/{id}/export/csv`.  
`DECISION_PACKAGE_DOCX_EXPORT=YES · DECISION_PACKAGE_CSV_EXPORT=YES · KL54_STATUS=RESOLVED`

**KL-55 — Manufacturing catalog test assertions — RESOLVED (Pre-Release Blocker Closure)**  
~~Several tests assert superseded catalog state~~  
27 stale test assertions updated across 7 test files to reflect beta.10 canonical
catalog state (63 tools / 21 drills / 11 Sandvik 860-1) and STEP intake readiness
(STEP_IMPORT_READY=True, BREP_TOPOLOGY_READY=True, FEATURE_EXTRACTION_READY=True,
_3d_pipeline_readiness PARTIAL not NOT_IMPLEMENTED).  
`STALE_TESTS_FIXED=27 · KL55_STATUS=RESOLVED · 159 PASS in 7 stale test files`

---

**KL-56 — guhring-5514-0900 shank_diameter_mm — RESOLVED (KL56 Primary Source Closure)**  
**Severity:** LOW → RESOLVED  
**Commit:** (beta.10 KL56 closure)

guhring-5514-0900 (Gühring RT 100 U, 9.000 mm): shank diameter confirmed from
Gühring official catalog (Article 5514). d2 h6 = 10.00 mm. Note: d2 ≠ d1 for this
size (shank oversized at 10.0 mm vs. 9.0 mm cutting diameter). Catalog record,
regression test, and qualification documentation updated.  
`shank_diameter_mm=10.0 · KL56_STATUS=RESOLVED · LOW_BLOCKERS=0`


---

## 11. File Format Support (UNIVERSAL_FILE_FORMAT_COMMAND_ACCEPTANCE_01)

**KL-57 — gmsh IGES implicit delimiter — RESOLVED (beta.11 Part 1)**
gmsh/OpenCASCADE generates IGES files using an implicit delimiter form (`,,`) in the
global section. The canonical MachiningPro IGES parser previously required the standard
`1H,` delimiter. The parser now handles both explicit (`1H,`) and implicit (`,,`) delimiters.
Real IGES files from CATIA V5, NX, Creo, and gmsh all import successfully.
*Impact before fix:* Synthetic IGES B-Rep test returned NOT_GENERATABLE_WITH_CURRENT_CANONICAL_TOOLING.
*Status:* **RESOLVED** — `KL57_STATUS=RESOLVED · IGES_ROUNDTRIP_READY=YES` (beta.11 Part 1, commit 895fe12)

**KL-58 — IGES open-surface topology: KNOWN_FORMAT_LIMITATION**
CATIA V5, OCC, and gmsh IGES exporters produce open-shell entities (IGES type 128 NURBS
surface, type 144 trimmed surface) without closed B-Rep shells (type 186). The IGES
standard (AP203/AP214) does not mandate solid topology. MachiningPro imports these as
SURFACE_BREP: partial feature recognition is permitted; full manufacturing analysis is
blocked without confirmed solid topology.
*Technical boundary:* SURFACE_BREP → PARTIAL analysis. Closed EXACT_BREP topology cannot
be synthesized from open surfaces (HARD_RULE: open IGES surfaces are never artificial solids).
*Status:* **KNOWN_FORMAT_LIMITATION** — not a product defect; correct per IGES standard.
`KL58_STATUS=KNOWN_FORMAT_LIMITATION · GEOMETRY_FIDELITY=SURFACE_BREP`

**KL-59 — DWG requires optional conversion adapter**
DWG is a proprietary Autodesk binary format. No open-source canonical parser exists.
MachiningPro provides a DwgAdapterStub that recognizes the format and returns a structured
error result. Users must convert DWG to DXF via AutoCAD, LibreCAD, or ODA File Converter.
Preferred: Save As DXF R2010+ from your CAD tool.
*Impact:* 79 DWG real files classified OPTIONAL_DEPENDENCY (not UNSUPPORTED).
  Header recognized → `import_mode=OPTIONAL_DEPENDENCY`, fidelity=NOT_VERIFIABLE.
*Status:* **OPTIONAL_DEPENDENCY** — dependency available on Windows (ODA/LibreCAD); NOT_DEPLOYABLE on Render.
`KL59_STATUS=OPTIONAL_DEPENDENCY · DEPENDENCY_NAME=ODA File Converter / LibreCAD`

---

## 13. Beta.11 Universal CAD Interoperability (BETA11_PART1_UNIVERSAL_CAD_INTEROPERABILITY_01)

**KL-60 — Parasolid X_T / X_B: OPTIONAL_DEPENDENCY**
Parasolid geometry extraction requires the Siemens Parasolid SDK (commercial license).
The ParasolidAdapterStub parses the `**PARASOLID` header and reads application/file/date
metadata. Geometry topology (faces, edges, B-Rep shells) is blocked without the SDK.
`PARASOLID_IMPORT_MODE=OPTIONAL_DEPENDENCY · GEOMETRY_FIDELITY=NOT_VERIFIABLE`

**KL-61 — ACIS SAT: OPTIONAL_DEPENDENCY**
ACIS geometry extraction requires the Spatial 3D ACIS SDK or Autodesk Platform SDK.
The AcisAdapterStub reads the SAT ASCII header (entity count, version, units).
Geometry is blocked without the SDK.
`ACIS_IMPORT_MODE=OPTIONAL_DEPENDENCY · GEOMETRY_FIDELITY=NOT_VERIFIABLE`

**KL-62 — JT: OPTIONAL_DEPENDENCY**
JT tessellated mesh and B-Rep extraction requires the Siemens JT Open Toolkit.
The JtAdapterStub reads the JT ASCII version header.
Tessellated mesh extraction alone requires JT Open; B-Rep additionally requires the
Parasolid kernel.
`JT_VIEW_STATUS=OPTIONAL_DEPENDENCY · JT_BREP_STATUS=UNSUPPORTED`

**KL-63 — SolidWorks SLDPRT: UNSUPPORTED**
SLDPRT is a proprietary OLE/COM binary format. No open-source parser exists.
Recommended neutral export path: Save As STEP or IGES from SolidWorks.
`SLDPRT_IMPORT_MODE=UNSUPPORTED · USER_PATH=Export to STEP`

**KL-64 — CATIA V4 .model: UNSUPPORTED**
CATIA V4 binary files require CATIA V4/V5 or CAD Exchanger to decode.
No open-source parser for CATIA V4 binary geometry exists.
Recommended path: Open in CATIA V4/V5 and export to STEP or IGES.
`CATIA_V4_IMPORT_MODE=UNSUPPORTED · USER_PATH=Export to STEP or IGES`

**KL-65 — SketchUp SKP: UNSUPPORTED**
SKP requires the SketchUp API (Ruby SDK) or a licensed converter.
Recommended path: Export OBJ, STL, or Collada from SketchUp.
`SKP_IMPORT_MODE=UNSUPPORTED · USER_PATH=Export to OBJ or STL`

**KL-66 — PLY: TESSELLATED_MESH only (PLY_BREP_READY=NO)**
PLY polygon mesh files import successfully for visualization.
Closed-solid B-Rep topology cannot be derived from PLY mesh data.
Feature recognition and manufacturing analysis are blocked.
`PLY_VIEW_READY=YES · PLY_BREP_READY=NO · FEATURE_RECOGNITION_STATUS=NOT_VERIFIABLE`

**KL-57 RESOLVED (BETA11 Part 1) — IGES implicit delimiter now accepted**
Root cause: OCC 7.x / gmsh IGES export emits `,,` at the start of the global section
(implicit parameter delimiter), while the canonical parser previously required explicit
`1H,` Hollerith form. Per IGES spec §2.2.4.4, absence of P1/P2 means defaults apply
(',', ';'). The parser now accepts both explicit and implicit forms.
*Impact:* STEP→IGES→reimport roundtrip now works for gmsh-generated IGES files.
Geometry fidelity is SURFACE_BREP (entity types 108/142/144 — surfaces only; no
B-Rep types 186/514 produced by gmsh).
*Status:* RESOLVED — KL-57 closed.

---

## Beta 11 Part 3 (2026-12-09)

**KL-67 — 3D viewer uses face bounding boxes, not full mesh tessellation**
The CadViewer3D component renders each STEP face as a BoxGeometry scaled to its
bounding box. This gives a schematic wireframe layout that correctly reflects
body/face/surface class information but is not photorealistic mesh rendering.
Full tessellated mesh rendering would require a mesh export pass not currently
implemented. This is intentional for the engineering-preview stage.
*Status:* KNOWN_LIMITATION.

**KL-68 — Three.js bundle size**
Importing Three.js increases the frontend bundle by ~460 kB gzipped. Code splitting
(dynamic import of CadViewer3D) is not yet applied.
*Status:* KNOWN_LIMITATION. Non-blocking for beta.
