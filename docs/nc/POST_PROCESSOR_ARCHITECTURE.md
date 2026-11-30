# NC Post-Processor Architecture

**Module:** `backend/nc/postprocessor.py`
**Version:** 1.0.0-beta.7
**Status:** ENGINEERING_PREVIEW — no profile is production-certified

## Architecture

```
FullAnalysisRequest.post_profile_id
        │
        ▼
  get_profile(profile_id)   ← PostProcessorProfile registry
        │                      (GENERIC_ISO_TEST, FANUC_STYLE_3AXIS, HAAS_STYLE_3AXIS)
        ▼
  NCGenerationInput.post_profile
        │
        ▼
  generate_nc() → NCProgram IR
        │
        ▼
  render_nc_program(program, profile) → G-code text
        │
        ▼
  run_nc_roundtrip(program, profile) → RoundtripResult
```

## PostProcessorProfile Fields

| Field | Type | Purpose |
|---|---|---|
| `profile_id` | str | Unique identifier |
| `dialect` | str | Controller dialect identifier |
| `certification_status` | str | TEST_ONLY / QUALIFIED / CERTIFIED |
| `not_dispatchable` | bool | Always True for all beta.7 profiles |
| `not_machine_certified` | bool | Always True for all beta.7 profiles |
| `unit_commands` | dict | G20/G21 mappings |
| `spindle_commands` | dict | M03/M04/M05 |
| `coolant_commands` | dict | M07/M08/M09 |
| `supported_motion_codes` | dict | G0/G1/G2/G3 |
| `program_end_commands` | list | M30/M2 etc. |

## Registered Profiles (beta.7)

### GENERIC_ISO_TEST_v1

```
certification_status=TEST_ONLY
not_dispatchable=True
not_machine_certified=True
dialect=GENERIC_ISO_TEST
```

Minimal ISO-style G-code for internal testing and roundtrip verification.
Not intended for production or any real CNC controller.

### FANUC_STYLE_3AXIS_v1_PREVIEW

```
certification_status=TEST_ONLY
not_dispatchable=True
not_machine_certified=True
dialect=FANUC_STYLE_PREVIEW
```

Fanuc-style syntax reference (Engineering Preview only).
**Not machine-certified. Never dispatchable.**
Dialect assumed from profile only — never from machine name.

### HAAS_STYLE_3AXIS_v1_PREVIEW

```
certification_status=TEST_ONLY
not_dispatchable=True
not_machine_certified=True
dialect=HAAS_STYLE_PREVIEW
```

Haas-style syntax reference (Engineering Preview only).
**Not machine-certified. Never dispatchable.**

## Safety Invariants

```
NC_PROGRAM_CAN_DISPATCH_CNC=NO       (all profiles, hardcoded)
NC_PROGRAM_PRODUCTION_RELEASE=NO     (all profiles, hardcoded)
IS_ENGINEERING_PREVIEW=YES           (all profiles, hardcoded)
CONTROLLER_DIALECT_FROM_PROFILE_ONLY=YES  (HARD RULE 7: never infer from machine name)
```

## Adding a New Profile

A new profile is ALWAYS:
- `certification_status=TEST_ONLY` until formally certified
- `not_dispatchable=True` until a qualified engineer authorises dispatch
- `not_machine_certified=True` until tested on the target controller

Do not set `not_dispatchable=False` without explicit engineering sign-off.
