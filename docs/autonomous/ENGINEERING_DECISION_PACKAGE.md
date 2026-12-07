# Engineering Decision Package

## Purpose

The Engineering Decision Package is a single canonical summary of all autonomous workflow results, designed for engineer review before any manufacturing decision.

## Contents

- Input summary (file_ref, material_id, machine_id, quantity, fixture_ref)
- Missing inputs explicitly listed
- Part analysis and feature summary
- Recommended process strategy + alternatives
- Machine selection (selected + alternatives + rejected with reasons)
- Tool and holder assignments
- Cutting parameters with provenance (source, confidence)
- Setup plan (setup count, orientation, WCS)
- Operation plan
- CAM summary status
- Simulation summary status
- Digital twin verification status
- NC generation + verification status
- Cycle time estimate
- Cost analysis (NOT_PERFORMED when commercial_rates absent)
- Production readiness status
- Engineering blockers and warnings
- Confidence model (9 dimensions)
- Engineer review status (always PENDING)

## Safety Invariants (always False)

```
autonomous_workflow_can_approve_production = False
nc_program_can_dispatch_cnc = False
real_machine_write_enabled = False
production_ready = False
engineer_review_status = "PENDING"
```

The decision package does not authorize production. It is a structured summary for qualified engineer review.
