# Kinematic Verification

**Version:** 1.0.0-beta.6
**Date:** 2026-11-30
**Status:** BETA_READY

---

## Verification Chain

```
AutoCamPlan (toolpath segments)
  → verify_machine_limits(kinematic_model, segments)
       → per-axis: check command_value vs [limit_min, limit_max]
       → AxisViolation(axis, command_value, limit_min, limit_max, excess)
  → MachineLimitVerificationResult(status, violations)
       status: PASS | FAIL | NOT_PERFORMED
```

---

## API

```python
from backend.verification.machine_kinematics import (
    build_test_only_kinematic_model,
    MachineArchitecture,
    verify_machine_limits,
)

model = build_test_only_kinematic_model(
    machine_id="VMC-500",
    architecture=MachineArchitecture.THREE_AXIS_VMC,
    x_range=(-500, 500),
    y_range=(-400, 400),
    z_range=(-300, 0),
)
result = verify_machine_limits(model, segments)
# result.status: "PASS" | "FAIL"
# result.violations: list[AxisViolation]
```

## Acceptance Cases (Step 9, beta.6)

| Case | Machine | Toolpath | Expected | Result |
|------|---------|----------|----------|--------|
| A — Reachable | 3-axis VMC | X±100, Y±50, Z -5 to -20 | PASS, 0 violations | PASS |
| B — Linear overtravel | 3-axis VMC | X=650mm (limit +500) | FAIL, excess=150mm | FAIL |
| C — Rotary limit | 4-axis A±110° | A=150° (excess=40°) | FAIL, A violation | FAIL |

All 3 acceptance cases passed verification.

---

## Axis Limits in Catalog

- 18 of 28 machines have X/Y/Z limits defined
- 5 of 28 machines have A-axis (rotary table) limits defined
- 0 of 28 machines have B/C-axis limits defined (5-axis)

Machines without axis limits → `NOT_PERFORMED` (fail-closed per HR11).

---

## Limitations

**KL-29 — SINGULARITY_CHECK=NOT_IMPLEMENTED**
Kinematic singularity detection (gimbal lock at 5-axis head/table transitions)
is not implemented. For 5-axis paths near singularity configurations, the
kinematic verifier reports axis limits only; singularity risk is `NOT_CHECKED`.

**KL-30 — B/C axis limits not populated in catalog**
5-axis machines (FIVE_AXIS_TRUNNION, FIVE_AXIS_HEAD_TABLE) have architecture
defined but no B/C axis limits in the catalog. 5-axis kinematic verification
will return `NOT_PERFORMED` for B/C axes.

---

## Safety Notes

- `KINEMATIC_VERIFICATION_CAN_DISPATCH_CNC=NO`
- `KINEMATIC_VERIFICATION_CAN_APPROVE_PRODUCTION=NO`
- A PASS result means no axis limit violations detected in simulation.
  It does NOT mean the machining operation is safe or approved.
- `TEST_ONLY` kinematic models (build_test_only_kinematic_model) are for
  unit testing only and are not registered in the production catalog.
