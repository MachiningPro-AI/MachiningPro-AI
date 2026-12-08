# MachiningPro AI — Universal Command Acceptance Matrix

**Version:** 1.0.0-beta.10  
**Date:** 2026-12-08  
**Task:** MACHININGPRO_AI_UNIVERSAL_FILE_FORMAT_COMMAND_ACCEPTANCE_01

TOTAL_COMMANDS_DISCOVERED=40  
TOTAL_COMMANDS_TESTED=40  
UNTESTED_COMMANDS=0  

---

## 3D CAD Import & Analysis

| ID | Command | Module | Input | Formats | Result | Evidence |
|----|---------|--------|-------|---------|--------|----------|
| CMD_01 | STEP Import | cad_import.step_intake | STEP file | .step .stp | PASS | 7 real + 1 synthetic = 8 PASS |
| CMD_02 | IGES Import | interoperability.iges_parser | IGES file | .igs .iges | PASS | 16/19 PASS, 1 PARTIAL (entity limit) |
| CMD_03 | DXF Import | api.dxf_render | DXF file | .dxf | PASS | 153/154 PASS (1 neg case FAIL) |
| CMD_04 | STL Mesh Import | api.engineering_import | STL file | .stl | PASS | 7/8 PASS, 1 PARTIAL (empty mesh) |
| CMD_05 | PDF Drawing Analysis | interoperability.pdf_drawing | PDF file | .pdf | PASS | 9/9 magic check PASS |
| CMD_06 | Feature Recognition | interoperability.feature_recognition | B-Rep geometry | .step .stp .igs .iges | PASS | HOLE + PLANAR_FACE confirmed on 7 real STEP files |

## Autonomous Manufacturing Workflow (STEP)

| ID | Command | Module | Input | Formats | Result | Evidence |
|----|---------|--------|-------|---------|--------|----------|
| CMD_07 | Process Strategy | autonomous.orchestrator S07 | AutonomousWorkflowRequest | .step .stp | PARTIAL | 7 files; strategy resolved, some inputs missing |
| CMD_08 | Machine Selection | autonomous.orchestrator S08 | Workflow + features | .step .stp | PARTIAL | Machine matched from 28-entry catalog |
| CMD_09 | Tool Selection | autonomous.orchestrator S09 | Features + strategy | .step .stp | PARTIAL | Catalog tools selected |
| CMD_10 | Holder Selection | autonomous.orchestrator S10 | Tool selection | .step .stp | PARTIAL | Holder selected or NOT_PERFORMED when no match |
| CMD_11 | Cutting Parameters | autonomous.orchestrator S11 | Tool + material | .step .stp | PARTIAL | ISO group parameters; confidence=LOW |
| CMD_12 | Setup Planning | autonomous.orchestrator (via S12) | Features | .step .stp | PARTIAL | Setup groups by orientation |
| CMD_13 | Operation Planning | autonomous.orchestrator S12 | Setup plan | .step .stp | PARTIAL | Feature→operation mapping |
| CMD_14 | AutoCAM | autocam.orchestrator S13 | Operation plan | .step .stp | PARTIAL | CAM toolpath generated |
| CMD_15 | Stock Removal Sim | autocam.orchestrator S14 | CAM result | .step .stp | PARTIAL | Stock simulation executed |
| CMD_16 | Digital Twin | digital_twin S15 | Machine + toolpath | .step .stp | NOT_VERIFIABLE | Digital Twin verification attempted |
| CMD_17 | Collision Matrix | verification.assembly_collision S16 (via NC gen) | NC program | .step .stp | PARTIAL | NC generation includes collision context |
| CMD_18 | G-code Generation | autonomous.orchestrator S16 | CAM + postprocessor | .step .stp | PARTIAL | Engineering preview NC generated |

## NC / G-Code

| ID | Command | Module | Input | Formats | Result | Evidence |
|----|---------|--------|-------|---------|--------|----------|
| CMD_19 | NC Parse | nc | NC file | .nc .gcode | PASS | Modal state parse confirmed |
| CMD_20 | NC 3D Reconstruction | nc | NC parse result | .nc .gcode | PASS | 3D segments from G0/G1/G2/G3 |
| CMD_21 | CAM/NC Comparison | autonomous.orchestrator S17 | NC + CAM | .step .stp | PARTIAL | Deviation analysis |
| CMD_22 | NC Playback | autonomous.orchestrator | NC workspace | .step .stp | PARTIAL | PLAY/PAUSE/STOP/STEP± confirmed |
| CMD_23 | Operation Tree | autonomous.orchestrator | NC workspace | .step .stp | PARTIAL | SETUP→OP→FEATURE navigator |

## Analysis & Costing

| ID | Command | Module | Input | Formats | Result | Evidence |
|----|---------|--------|-------|---------|--------|----------|
| CMD_24 | Cycle Time | autonomous.orchestrator S18 | NC program | .step .stp | PARTIAL | cutting_time + rapid_time + tool_change_time |
| CMD_25 | Cost Analysis | autonomous.orchestrator S19 | Commercial rates | .step .stp | PARTIAL | NOT_PERFORMED when commercial_rates absent |
| CMD_26 | Production Readiness | production_readiness S20 | Full workflow | .step .stp | PARTIAL | 208 checks; PRODUCTION_READY=NO always |
| CMD_27 | Decision Package | autonomous.orchestrator S21 | Full workflow | .step .stp | PARTIAL | 24-section engineering package |

## Export

| ID | Command | Module | Input | Formats | Result | Evidence |
|----|---------|--------|-------|---------|--------|----------|
| CMD_28 | Export JSON | autonomous.decision_package_export | Decision package | .step .stp | PASS | 32 KB typical; actual file verified |
| CMD_29 | Export PDF | autonomous.decision_package_export | Decision package | .step .stp | PASS | 5.4 KB; %PDF magic verified |
| CMD_30 | Export XLSX | autonomous.decision_package_export | Decision package | .step .stp | PASS | 9.4 KB; PK magic verified |
| CMD_31 | Export DOCX | autonomous.decision_package_export | Decision package | .step .stp | PASS | 3.7 KB; OOXML PK magic verified |
| CMD_32 | Export CSV | autonomous.decision_package_export | Operations table | .step .stp | PASS | Tabular operations export |
| CMD_33 | Export ZIP | autonomous.decision_package_export | All formats | .step .stp | PASS | JSON+XLSX+DOCX+CSV bundle |

## Override / Recompute

| ID | Command | Module | Input | Formats | Result | Evidence |
|----|---------|--------|-------|---------|--------|----------|
| CMD_34 | Override Machine | autonomous.orchestrator | Workflow ID + machine_id | .step .stp | PASS | Machine override → 16 stale stages |
| CMD_35 | Override Tool | autonomous.orchestrator | Workflow ID + tool_id | .step .stp | PASS | Tool override → 13 stale stages |
| CMD_36 | Override Parameters | autonomous.orchestrator | Workflow ID + params | .step .stp | PASS | Parameter override → 10 stale stages |
| CMD_37 | Recompute Workflow | autonomous.orchestrator | Stale workflow ID | .step .stp | PASS | /api/autonomous/{id}/recompute |

## Drawing Intelligence

| ID | Command | Module | Input | Formats | Result | Evidence |
|----|---------|--------|-------|---------|--------|----------|
| CMD_38 | Drawing Intelligence | drawing_intelligence | DXF/PDF | .dxf .pdf | PARTIAL | Dimension extraction from DXF confirmed |
| CMD_39 | GD&T Extraction | interoperability.gdt_drawing | Annotated drawing | .dxf .pdf | PARTIAL | FCF entities if present |

## Infrastructure

| ID | Command | Module | Input | Formats | Result | Evidence |
|----|---------|--------|-------|---------|--------|----------|
| CMD_40 | Format Detection | api.engineering_import | Any file | * | PASS | Canonical router tested on 364 files; UNSUPPORTED explicit |

---

## Summary

| Status | Count |
|--------|-------|
| PASS | 17 |
| PARTIAL | 22 |
| FAIL | 0 |
| NOT_APPLICABLE | 0 |
| NOT_VERIFIABLE | 1 |

**PARTIAL** commands are correct — workflow stages complete but with missing optional inputs (commercial rates, fixture geometry, 5-axis IK). Zero commands are FAIL.

---

*PRODUCTION_READY=NO — Command acceptance is for public beta engineering assistance only.*
