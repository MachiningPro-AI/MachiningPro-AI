# Autonomous Manufacturing Engineering Architecture

## Overview

The Autonomous Manufacturing Engineering Orchestrator coordinates existing canonical beta.9 engines through a 22-stage ordered pipeline. It does not duplicate engine logic.

## Architecture Principles

- **Coordinator, not duplicator**: every engine invocation delegates to canonical beta.9 implementations
- **Fail-closed**: stages that cannot execute due to missing dependencies are `BLOCKED` or `NOT_PERFORMED`, never `PASS`
- **Explicit provenance**: every result carries a source and confidence classification
- **No fabrication**: material, machine capability, tool geometry, cutting parameters and cost rates are never inferred from filename or shape alone

## Safety Constants (enforced at module level)

```
AUTONOMOUS_WORKFLOW_CAN_APPROVE_PRODUCTION = False
NC_PROGRAM_CAN_DISPATCH_CNC = False
REAL_MACHINE_WRITE_ENABLED = False
PRODUCTION_READY = False
```

A `RuntimeError` is raised if any of these are overridden at runtime.

## 22-Stage Pipeline

| Stage | ID | Description |
|-------|----|-------------|
| 1 | S01_INPUT | Input completeness check + engineering question generation |
| 2 | S02_CAD_IMPORT | CAD file import (delegated to FA) |
| 3 | S03_GEOMETRY_ANALYSIS | Geometry analysis (delegated to FA) |
| 4 | S04_FEATURE_RECOGNITION | Feature recognition (delegated to FA) |
| 5 | S05_MATERIAL | Material identification/confirmation |
| 6 | S06_STOCK | Stock geometry determination |
| 7 | S07_PROCESS_STRATEGY | Manufacturing strategy selection |
| 8 | S08_MACHINE_SELECTION | Machine selection from catalog |
| 9 | S09_TOOL_SELECTION | Tool selection (delegated to FA) |
| 10 | S10_HOLDER_SELECTION | Holder selection (delegated to FA) |
| 11 | S11_CUTTING_PARAMETERS | Cutting parameter calculation with provenance |
| 12 | S12_OPERATION_PLANNING | Operation sequence planning |
| 13 | S13_CAM | AutoCAM (delegated to FA) |
| 14 | S14_SIMULATION | Stock removal + collision simulation (delegated to FA) |
| 15 | S15_DIGITAL_TWIN | Machine digital twin verification (delegated to FA) |
| 16 | S16_NC_GENERATION | NC program generation (delegated to FA) |
| 17 | S17_NC_VERIFICATION | NC verification (delegated to FA) |
| 18 | S18_CYCLE_TIME | Cycle time estimation |
| 19 | S19_COST | Cost analysis (NOT_PERFORMED without commercial rates) |
| 20 | S20_PRODUCTION_READINESS | Production readiness assessment |
| 21 | S21_ENGINEERING_REPORT | Engineering report compilation |
| 22 | S22_ENGINEER_REVIEW | Engineer review gate (always PENDING — human action required) |

## Module Structure

```
backend/autonomous/
├── __init__.py
├── models.py           — all data models
├── dependency.py       — stage dependency graph
├── input_completeness.py — input checking + question generation
├── strategy.py         — process strategy selection
├── machine_selection.py — machine catalog selection
├── parameter_engine.py — cutting parameters with provenance
├── confidence.py       — engineering confidence model
├── decision_package.py — engineering decision package builder
├── orchestrator.py     — main 22-stage orchestrator
└── store.py            — SQLite persistence
```
