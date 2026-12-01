# MachiningPro AI — Capability Matrix
Version: 1.0.0-beta.7 | Date: 2026-11-30

| Capability | Status | Notes |
|------------|--------|-------|
| Machine Catalog | BETA_READY | 37 machines, 11 manufacturers |
| Cutting Tool Catalog | BETA_READY | 40 tools, 5 manufacturers |
| Tool Holder Catalog | BETA_READY | 17 holders, 5 manufacturers |
| Cutting Parameters | BETA_READY | 74 REFERENCE_ONLY records; most materials NOT_AVAILABLE (KL-05) |
| Tool Life (Empirical) | BETA_READY | Taylor equation, tool wear model |
| Machine-Tool-Holder Compatibility | BETA_READY | 3-state engine, 494 COMPATIBLE |
| Configuration Selection | BETA_READY | RPM margin + reference criteria |
| Material Intelligence | PREVIEW | 19 materials, 6 API endpoints |
| Process Route Optimization | BETA_READY | 5 strategies, 10-component scoring, Pareto |
| GD&T Intelligence | BETA_READY | FCF, bonus tolerance, VC, composite FCF |
| Drawing Semantic Extraction | BETA_READY | PDF + DXF, 6 parsers |
| CAD Feature Recognition | BETA_READY | B-Rep engine, DXF, STEP L1 (HOLE + PLANAR_FACE) |
| CAD Workspace (3D viewer) | BETA_READY | STEP/IGES/STL/DXF; GMSH tessellation; face/edge selection |
| Auto CAM (20-stage pipeline) | BETA_READY | POST /api/autocam/run; HOLE/POCKET/SLOT/SHOULDER; real catalog tools; real toolpath; safety gate locked |
| CAM Workspace | BETA_READY | Feature-aware toolpath; DRILL_CYCLE; catalog tool lookup |
| Simulation Workspace | BETA_READY | Stock removal VOXEL_APPROXIMATE; 7-state verification panel |
| Process Capability | BETA_READY | IT table, tolerance/surface capability |
| Cycle Time Estimation | BETA_READY | Operation-level, bounded NC parser |
| Manufacturing Plan | BETA_READY | 12 modules, 8 tabs, approval workflow |
| Inspection Plan | BETA_READY | 20 methods, coverage rate |
| Control Plan | BETA_READY | Frequency, sampling, reaction plan |
| Export (JSON/CSV/HTML/NC Handoff) | BETA_READY | Traceability fingerprint, REFERENCE_ONLY |
| Export (PDF/DOCX/XLSX/ZIP) | BETA_READY | /api/reports/generate/{format}/download |
| Workflow Persistence | BETA_READY | SQLite (data/workflows.db); WAL mode; survives restart |
| Report History Persistence | BETA_READY | SQLite (data/report_history.db); persistent artifact store |
| STEP Level 2 B-Rep | OPTIONAL_DEPENDENCY | Requires pythonocc-core |
| VLM/OCR Analysis | OPTIONAL_DEPENDENCY | Requires Ollama + granite3.2-vision:2b |
| Multi-user Auth | NOT_IMPLEMENTED | Single shared credential |
| Exact Gouge Detection | BETA_READY | GOUGE_GEOMETRY=BREP_EXACT (OCC Boolean); GOUGE_VOLUME=APPROXIMATE (~0.42%); KL-07 RESOLVED; KL-26 volume approx; KL-27 parametric tool |
| Conservative Gouge Check | BETA_READY | GOUGE_CONSERVATIVE=PARTIAL/FAIL; bbox-based; never PASS; independent from exact |
| Holder Collision (3 checks) | BETA_READY | HOLDER_PART/STOCK/FIXTURE_COLLISION; SIMPLIFIED_CYLINDER fidelity; NOT_PERFORMED without geometry (KL-21) |
| Fixture Collision (2 checks) | BETA_READY | TOOL_FIXTURE_COLLISION + PART_FIXTURE_INTERFERENCE; bbox; NOT_PERFORMED without fixture geometry (KL-22) |
| Machine Envelope (WCS-aware) | BETA_READY | Catalog axis limits; WCS transform; structured AxisLimitViolation; PASS/FAIL/NOT_VERIFIABLE |
| Auto CAM DOCX Report | BETA_READY | DOCX via docx_exporter.py; canonical snapshot; KL-20 closed |
| Verification UI (11 checks) | BETA_READY | All tool/holder/fixture/envelope/gouge checks displayed; NOT_VERIFIABLE/NOT_PERFORMED never green |
| Beta6 Report Snapshot (09a/09b/09c) | BETA_READY | Tool geometry + stock volume + digital twin sections in Auto CAM report |
| B-Rep Volume (HIGH_FIDELITY) | BETA_READY | BREP_SOLID_VOLUME via OCC getMass; ≤3.2e-15 relative error on analytic primitives |
| Quality Modes (FAST/BALANCED/HIGH_FIDELITY) | BETA_READY | Algorithm differentiation enforced; QUALITY_MODE_PROVENANCE=CATALOG_PARAMETRIC on all results |
| Machine Digital Twin | BETA_READY | PARTIAL fidelity; TOOL_ONLY motion; KL-31 (no body mesh); KL-29 (singularity=NOT_IMPLEMENTED) |
| Axis Limit Verification | BETA_READY | Linear + rotary (A); 18/28 linear limits, 5/28 rotary; B/C deferred (KL-30) |
| Kinematic Overtravel Detection | BETA_READY | AxisViolation(axis, command_value, limit_min, limit_max, excess); Cases A/B/C validated |
| Machine Collision (7 types) | BETA_READY | HEAD_PART/STOCK/FIXTURE + SPINDLE_PART/FIXTURE + TABLE_TOOL/HOLDER; NOT_VERIFIABLE without body mesh |
| Tool Geometry (PARAMETRIC_BREP) | BETA_READY | Catalog-parametric BREP in HIGH_FIDELITY mode; KL-27 (no customer STEP) |
| Holder Geometry (PARAMETRIC_BREP) | BETA_READY | Catalog-parametric in HIGH_FIDELITY; SIMPLIFIED_CYLINDER in FAST/BALANCED |
| Tool-Holder Assembly | BETA_READY | stickout_mm + gauge_length_mm; assembly collision FAST=NO, BALANCED=SIMPLIFIED, HF=BREP |
| Auto CAM Plan Persistence (beta6) | BETA_READY | Beta6Snapshot survives restart; _SAFETY_INVARIANTS re-enforced on every _deserialise() |
| State Immutability | BETA_READY | Reload/report/simulation never promotes engineering approval |
| NC Renderer (IR → G-code) | ENGINEERING_PREVIEW | render_nc_program(); X/Y/Z only; KL-33 (no 5-axis A/B/C); KL-34 (not machine-certified); work_offset from profile |
| NC Roundtrip Verification | ENGINEERING_PREVIEW | offline only; modal-state parser (beta.8); max/mean/RMS deviation + feed/tool/WCS/motion-type/arc mismatch counts; KL-35; ROUNDTRIP_OFFLINE_ONLY |
| Post-Processor Profiles (3) | ENGINEERING_PREVIEW | GENERIC_ISO_TEST + FANUC_STYLE_3AXIS + HAAS_STYLE_3AXIS; all TEST_ONLY cert; work_offset_commands profile-driven; KL-34 |
| NC Machine Limit Verification | ENGINEERING_PREVIEW | verify_machine_limits(); AxisViolation(axis, command_value, limit_min, limit_max, excess); REACHABLE=PASS, OVERTRAVEL=FAIL; no silent clamping |
| NC Visualization | PARTIAL | TEXT_ONLY (frontend); NC_3D_OVERLAY_READY=PARTIAL (backend model only); KL-37 KL-38 |
| NC 3D Path Reconstruction | ENGINEERING_PREVIEW | backend/nc/reconstruct.py; ParsedNCMotion→ReconstructedNCSegment; IJK arc center EXACT; ARC_FALLBACK_TO_CHORD=NO; R-format skipped |
| NC Modal State Parser | ENGINEERING_PREVIEW | backend/nc/parser.py; G0/G1/G2/G3+G17/18/19+G20/21+G90/91+G54-G59+T+M6+F; UNKNOWN_INITIAL_POSITION_GUESSED=NO |
| CAM/NC Alignment Diff | ENGINEERING_PREVIEW | backend/nc/diff.py; endpoint-to-endpoint; position/feed/tool/WCS/motion-type/arc mismatch; POSITION_TOLERANCE=0.01mm; KL-35 |
| Full Auto Analysis (25-stage) | ENGINEERING_PREVIEW | POST /api/full-analysis/run; NC text download; engineer gate; S25=NOT_PERFORMED; FULL_AUTO_ANALYSIS_CAN_APPROVE_PRODUCTION=NO |
| Full Auto Analysis Persistence | ENGINEERING_PREVIEW | SQLite (data/full_analysis_results.db); safety invariants re-enforced on reload; never promotes to production |
| Stage Dependency Model | ENGINEERING_PREVIEW | fail-closed cascade; missing data → NOT_PERFORMED/BLOCKED (never PASS); docs/full_analysis/STAGE_DEPENDENCY_MODEL.md |
| PFMEA | NOT_IMPLEMENTED | Deferred |
| SPC | NOT_IMPLEMENTED | Deferred |
| MES/ERP Integration | NOT_IMPLEMENTED | Deferred |
