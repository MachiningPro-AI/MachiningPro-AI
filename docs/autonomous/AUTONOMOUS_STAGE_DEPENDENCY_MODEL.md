# Autonomous Stage Dependency Model

Each stage declares: `required_inputs`, `optional_inputs`, `depends_on`, `outputs`, `failure_modes`, `stale_when_changed`.

A stage is `BLOCKED` when any item in `depends_on` is `BLOCKED` or `FAILED`.
A stage is `STALE` when any item in `stale_when_changed` has been modified since the stage last ran.

## Key Dependency Rules

- **S05_MATERIAL** depends on S01; blocked when no file provided
- **S08_MACHINE_SELECTION** depends on S07; blocked when machine_id invalid or no machine fits envelope  
- **S11_CUTTING_PARAMETERS** depends on S08 + S09; NOT_PERFORMED when material_id absent
- **S13–S17** (FA delegation) depend on S08 + S09 + S10 + S12
- **S19_COST** is always NOT_PERFORMED when commercial_rates not provided
- **S22_ENGINEER_REVIEW** is always PENDING — never automatic

## Stale Invalidation Triggers

| Changed Input | Stale Stages |
|---------------|-------------|
| file_ref | S01 and downstream |
| material_id | S05, S11, S19 and downstream |
| machine_id | S08, S11, S15 and downstream |
| fixture_ref | S14, S15 and downstream |
| post_profile_id | S16, S17, S20 and downstream |
| commercial_rates | S19 |
