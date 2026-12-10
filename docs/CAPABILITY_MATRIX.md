# MachiningPro AI — Capability Matrix
Version: 1.0.0-beta.11 | Date: 2026-12-09 (Part 1+2 Universal CAD Interoperability)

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
| STEP Level 2 B-Rep | DOCKER_ONLY | pythonocc-core installed in Docker runtime; native Render runtime lacks libglu1-mesa (KL-68 RESOLVED) |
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
| Machine Digital Twin (beta.9) | BETA_READY | create_machine_digital_twin(); 7 topologies; fidelity classified; KL-45 (BOUNDING_VOLUME default) |
| Kinematic Chain (beta.9) | BETA_READY | XYZ/XYZ_A/XYZ_B/XYZ_C/XYZ_AC/XYZ_BC/XYZ_AB/UNKNOWN; FK all 7; IK PARTIAL |
| Forward Kinematics (beta.9) | BETA_READY | All 7 topologies; UNKNOWN → NOT_VERIFIABLE fail-closed |
| Inverse Kinematics (beta.9) | PARTIAL | 3-axis=SOLVED; 4-axis B=SOLVED; 4-axis A/C=PARTIAL; 5-axis=PARTIAL |
| Singularity Detection (beta.9) | BETA_READY | XYZ_BC/XYZ_AC/XYZ_AB supported; UNKNOWN → NOT_VERIFIABLE; KL-29 RESOLVED |
| Kinematic Continuity (beta.9) | BETA_READY | ROTARY_JUMP_COUNT + MAX_ROTARY_JUMP_DEG + IK_BRANCH_CHANGE_COUNT |
| Rotary Axis Limits (beta.9) | BETA_READY | Per-axis: VALUE/LIMIT_MIN/LIMIT_MAX/EXCESS/SOURCE; KL-30 RESOLVED for A/B; C deferred |
| Tool Assembly Geometry (beta.9) | BETA_READY | TOTAL_ASSEMBLY_LENGTH + MAX_ASSEMBLY_DIAMETER + GAUGE_LENGTH from holder catalog |
| Collision Pair Matrix (beta.9) | BETA_READY | 15+ pairs AABB; fixture missing→NOT_PERFORMED; machine missing→NOT_VERIFIABLE; KL-45 |
| Multi-Axis Verification (beta.9) | BETA_READY | run_multi_axis_verification(); motion+envelope+collision+singularity+continuity orchestrator |
| Machine Envelope (beta.9) | BETA_READY | check_machine_envelope(); catalog travel bounds; KL-24 (static catalog) |
| 3+2 Indexed Verification (beta.9) | PARTIAL | Multi-segment paths verified; re-index motion fidelity not demonstrated; KL-46 |
| Simultaneous 5-axis (beta.9) | NO | IK PARTIAL; no demonstrated path; FULL_5AXIS_PRODUCTION_VERIFICATION=NO; KL-42 |
| Machine Motion Playback (beta.9) | NO | Summary only; 3D axis playback deferred; KL-43 |
| Digital Twin Viewer (beta.9) | PARTIAL | Full Auto UI panel (mav_* fields + collision matrix); 3D workspace rendering deferred; KL-44 |
| Full Auto MAV Integration (beta.9) | BETA_READY | S17_KINEMATICS_VERIFICATION; 28 mav_* fields in FullAnalysisResult |
| Production Readiness Gate (beta.9) | BETA_READY | 208 checks; 60s cache; store health; env-aware CA-01; startup gate JSON log |
| Machine Digital Twin (beta.6) | SUPERSEDED | Replaced by beta.9 canonical machine_digital_twin.py |
| Axis Limit Verification | BETA_READY | Linear + rotary (A/B); SUPERSEDED by beta.9 kinematic chain (see above) |
| Kinematic Overtravel Detection | BETA_READY | AxisViolation(axis, command_value, limit_min, limit_max, excess) |
| Machine Collision (7 types) | BETA_READY | SUPERSEDED by beta.9 15-pair matrix; NOT_VERIFIABLE without body mesh (KL-45) |
| Tool Geometry (PARAMETRIC_BREP) | BETA_READY | Catalog-parametric BREP; KL-27 (no customer STEP) |
| Holder Geometry (PARAMETRIC_BREP) | BETA_READY | Canonical holder model (beta.9); gauge_length from catalog; KL-21 RESOLVED |
| Tool-Holder Assembly | BETA_READY | SUPERSEDED by beta.9 build_tool_assembly() with TOTAL_ASSEMBLY_LENGTH |
| Auto CAM Plan Persistence (beta6) | BETA_READY | Beta6Snapshot survives restart; _SAFETY_INVARIANTS re-enforced on every _deserialise() |
| State Immutability | BETA_READY | Reload/report/simulation never promotes engineering approval |
| NC Renderer (IR → G-code) | ENGINEERING_PREVIEW | render_nc_program(); X/Y/Z only; KL-33 (no 5-axis A/B/C); KL-34 (not machine-certified); work_offset from profile |
| NC Roundtrip Verification | ENGINEERING_PREVIEW | offline only; modal-state parser (beta.8); max/mean/RMS deviation + feed/tool/WCS/motion-type/arc mismatch counts; KL-35; ROUNDTRIP_OFFLINE_ONLY |
| Post-Processor Profiles (3) | ENGINEERING_PREVIEW | GENERIC_ISO_TEST + FANUC_STYLE_3AXIS + HAAS_STYLE_3AXIS; all TEST_ONLY cert; work_offset_commands profile-driven; KL-34 |
| NC Machine Limit Verification | ENGINEERING_PREVIEW | verify_machine_limits(); AxisViolation(axis, command_value, limit_min, limit_max, excess); REACHABLE=PASS, OVERTRAVEL=FAIL; no silent clamping |
| NC Visualization | PARTIAL | TEXT_ONLY (frontend); NC_3D_OVERLAY_READY=PARTIAL (backend model only); KL-37 KL-38 |
| NC 3D Path Reconstruction | ENGINEERING_PREVIEW | backend/nc/reconstruct.py; ParsedNCMotion→ReconstructedNCSegment; IJK arc center EXACT; ARC_FALLBACK_TO_CHORD=NO; R-format skipped |
| NC Modal State Parser | ENGINEERING_PREVIEW | backend/nc/parser.py; G0/G1/G2/G3+G17/18/19+G20/21+G90/91+G54-G59+T+M6+F; UNKNOWN_INITIAL_POSITION_GUESSED=NO |
| CAM/NC Alignment Diff | ENGINEERING_PREVIEW | backend/nc/diff.py; 9 diff types: position/feed/tool/WCS/motion-type/arc/spindle/coolant/count-mismatch; POSITION_TOLERANCE=0.01mm; KL-35 |
| Full Auto Analysis (25-stage) | ENGINEERING_PREVIEW | POST /api/full-analysis/run; NC text download; engineer gate; S25=NOT_PERFORMED; FULL_AUTO_ANALYSIS_CAN_APPROVE_PRODUCTION=NO |
| Full Auto Analysis Persistence | ENGINEERING_PREVIEW | SQLite (data/full_analysis_results.db); safety invariants re-enforced on reload; never promotes to production |
| Stage Dependency Model | ENGINEERING_PREVIEW | fail-closed cascade; missing data → NOT_PERFORMED/BLOCKED (never PASS); docs/full_analysis/STAGE_DEPENDENCY_MODEL.md |
| PFMEA | NOT_IMPLEMENTED | Deferred |
| SPC | NOT_IMPLEMENTED | Deferred |
| MES/ERP Integration | NOT_IMPLEMENTED | Deferred |
| Autonomous Engineering Orchestrator | ENGINEERING_PREVIEW | 22-stage pipeline; fail-closed; delegates to canonical FA engines; KL-47/48/49 |
| Input Completeness Engine | ENGINEERING_PREVIEW | Material never inferred from filename; explicit NOT_PROVIDED when absent |
| Engineering Question Engine | ENGINEERING_PREVIEW | 6 questions derived from missing dependencies; Q-MAT-01..Q-TOL-01 |
| Process Strategy Selection | ENGINEERING_PREVIEW | 3-axis/4-axis/3+2/turning/mill-turn/drilling; machine constraint downgrade explicit |
| Autonomous Machine Selection | ENGINEERING_PREVIEW | 28 catalog entries; axis+envelope filter; explicit confidence |
| Cutting Parameter Provenance | ENGINEERING_PREVIEW | ISO group × operation; confidence=LOW (reference only); machine limit clamping |
| Engineering Confidence Model | ENGINEERING_PREVIEW | 9 dimensions; heuristic (not statistical probability); overall=minimum |
| Engineering Decision Package | ENGINEERING_PREVIEW | Canonical summary; engineer_review_status=PENDING always |
| Autonomous Cost Analysis | ENGINEERING_PREVIEW | NOT_PERFORMED when commercial_rates absent; never fabricated |
| Autonomous Workflow Persistence | ENGINEERING_PREVIEW | SQLite; safety invariants re-enforced on load |
| Autonomous Engineering UI | ENGINEERING_PREVIEW | One-click workflow; stage progress; results tabs; override with audit trail |
| G-Code Workspace (beta.10/P3) | ENGINEERING_PREVIEW | Line-numbered NC viewer; syntax colour; search; download .nc; NC_PROGRAM_CAN_DISPATCH_CNC=NO; KL-50 |
| NC Line Traceability (beta.10/P3) | ENGINEERING_PREVIEW | NcLineTrace per line; bidirectional NC↔CAM index; ordinal match for engineering-preview NC; exact for post-comment NC |
| CAM–NC Difference UI (beta.10/P3) | ENGINEERING_PREVIEW | 10 diff categories (POSITION/FEED/TOOL/WCS/MOTION_TYPE/ARC/SPINDLE/SPINDLE_STATE/SPINDLE_DIRECTION/COOLANT); max/mean/RMS deviation |
| Collision + Machine Verification UI (beta.10/P3) | ENGINEERING_PREVIEW | 8-pair collision matrix; kinematic status (linear/rotary/singularity/continuity/envelope) |
| Production Readiness UI (beta.10/P3) | ENGINEERING_PREVIEW | PRODUCTION_READY=NO banner; 9 readiness categories; blockers + warnings |
| Engineering Decision Package UI (beta.10/P3) | ENGINEERING_PREVIEW | 24-section package; executive summary; engineer review (5 states); JSON/PDF/XLSX/ZIP export; DOCX=NOT_AVAILABLE |
| NC Playback Workspace (beta.10/P4) | ENGINEERING_PREVIEW | PLAY/PAUSE/STOP/STEP±; 0.25×–4× speed; timeline scrubber; computeModalAt; ActiveToolAssembly; sessionStorage 3D sync; KL-50 RESOLVED |
| Operation Tree Navigator (beta.10/P4) | ENGINEERING_PREVIEW | 18-tab OperationTreeTab; SETUP→OP→FEATURE/TOOL/HOLDER/NC-RANGE; bidirectional sync; KL-51 RESOLVED |
| Active Tool Assembly Panel (beta.10/P4) | ENGINEERING_PREVIEW | M6-triggered live tool/holder display; NC-synchronised; KL-52 RESOLVED |
| Override / Recompute Workflow (beta.10/P4) | ENGINEERING_PREVIEW | OverrideTab 16-tab; transitive stale closure; audit log; /recompute endpoint; safety invariants re-enforced; KL-53 RESOLVED |
| File Format Support API (AW/AX) | BETA_READY | /api/file-support/capabilities + /format/{ext}; UX messages for 14 formats; no raw exception exposed |
| Universal File Acceptance (Phase AI-BG) | BETA_READY | 300 real + 5 synthetic tested; 40/40 commands; STEP/IGES/DXF/PDF/STL/NC supported; DWG/Parasolid/ACIS/JT/CATIA/SOLIDWORKS/SKP/PLY explicit UNSUPPORTED |
| Universal CAD Interoperability (beta.11 Part 1+2) | BETA_READY | Fidelity gate; mfg gate; viewer routing; 11 adapters (4 native+4 opt-dep+3 unsupported); KL-57 RESOLVED; KL-58 KNOWN_FORMAT_LIMITATION; KL-59 OPTIONAL_DEPENDENCY; KL-60..66 documented |
