# Machine Digital Twin Architecture

**Version:** 1.0.0-beta.6
**Date:** 2026-11-30
**Status:** BETA_READY (PARTIAL fidelity — see limitations)

---

## Overview

The Machine Digital Twin in MachiningPro AI provides:
1. Axis limit verification (linear + rotary)
2. Component collision detection (7 check types)
3. Machine envelope checking (WCS-aware)
4. Motion fidelity declaration

It does NOT provide:
- Singularity detection (NOT_IMPLEMENTED)
- Multi-body dynamics simulation
- Thermal compensation
- CNC dispatch (BLOCKED by design)

---

## Architectures Supported

| Architecture | Axes | Catalog Coverage |
|-------------|------|-----------------|
| THREE_AXIS_VMC | X, Y, Z | 18/28 with limits |
| FOUR_AXIS_TABLE | X, Y, Z, A | 5/28 with rotary |
| FIVE_AXIS_TRUNNION | X, Y, Z, A, C | 0/28 with B/C limits |
| FIVE_AXIS_HEAD_TABLE | X, Y, Z, B, C | 0/28 with B/C limits |

Total catalog: 28 machines, all with `architecture` defined.

---

## Motion Fidelity

`MACHINE_MOTION_FIDELITY=TOOL_ONLY`

The simulation tracks the tool tip and tool axis vector. Machine body meshes
(column, saddle, table, spindle housing) are not seeded in the catalog.
Component collision uses bounding-box approximation.

---

## Collision Check Types (7)

| Check | Type |
|-------|------|
| HEAD_PART | Spindle head vs. part bbox |
| HEAD_STOCK | Spindle head vs. stock bbox |
| HEAD_FIXTURE | Spindle head vs. fixture bbox |
| SPINDLE_PART | Spindle vs. part bbox |
| SPINDLE_FIXTURE | Spindle vs. fixture bbox |
| TABLE_TOOL | Table vs. tool bbox |
| TABLE_HOLDER | Table vs. holder bbox |

Without component geometry (3D mesh): all checks return `NOT_VERIFIABLE`.
With bounding geometry: checks return CLEAR/NEAR_MISS/COLLISION.

---

## Beta6Snapshot Fields

```python
class MachineDigitalTwinBeta6:
    architecture: str               # THREE_AXIS_VMC etc.
    axis_config: str                # 3-axis / 4-axis / 5-axis
    axis_limits: dict               # per-axis min/max
    current_axis_state: dict        # commanded position
    kinematics_status: str          # PASS | FAIL | NOT_PERFORMED
    overtravel_results: list        # AxisViolation records
    rotary_limit_results: list      # AxisViolation records (A/B/C)
    component_collision_results: dict   # check_type → status
    simulation_quality_mode: str    # FAST | BALANCED | HIGH_FIDELITY
    machine_motion_fidelity: str    # TOOL_ONLY
```

---

## Safety Declarations

- `DIGITAL_TWIN_CAN_APPROVE_PRODUCTION=NO`
- `DIGITAL_TWIN_CAN_RELEASE_PRODUCTION=NO`
- `DIGITAL_TWIN_CAN_DISPATCH_CNC=NO`
- `SINGULARITY_CHECK=NOT_IMPLEMENTED`
- `REAL_MACHINE_WRITE_FOUND=NO`

The digital twin is a simulation tool. Its results are advisory only.
Production machining requires human review and physical machine qualification.
