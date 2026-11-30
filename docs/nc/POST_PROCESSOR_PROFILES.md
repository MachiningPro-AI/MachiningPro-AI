# Post-Processor Profiles

**Version:** beta.7  
**Safety:** All profiles `not_dispatchable=True`; none are machine-certified

## Overview

Post-processor profiles define the dialect mapping from MachiningPro's NC IR to controller-specific G-code. All beta.7 profiles are **ENGINEERING_PREVIEW** or **TEST_ONLY** status.

## Profile Registry

| Profile ID                     | Dialect               | Cert Status    | Block Numbers |
|--------------------------------|-----------------------|----------------|---------------|
| `GENERIC_ISO_TEST_v1`          | GENERIC_ISO_TEST      | TEST_ONLY      | No            |
| `FANUC_STYLE_3AXIS_v1_PREVIEW` | FANUC_STYLE_PREVIEW   | TEST_ONLY      | Yes (N1,+1)   |
| `HAAS_STYLE_3AXIS_v1_PREVIEW`  | HAAS_STYLE_PREVIEW    | TEST_ONLY      | No            |

## Profile Details

### GENERIC_ISO_TEST_v1

Base ISO 6983 test profile. Used for unit tests and roundtrip verification.

- Spindle: M03 (CW), M04 (CCW), M05 (OFF)
- Coolant: M08 (FLOOD), M09 (OFF)
- Tool change: `T{n}M6`
- Block numbers: disabled

### FANUC_STYLE_3AXIS_v1_PREVIEW

Fanuc-style preview profile for 3-axis milling. **NOT** certified for any real Fanuc controller model.

- Safety banner: `FANUC_STYLE_ENGINEERING_PREVIEW_ONLY`, `NOT_FOR_REAL_FANUC_CONTROLLER`
- Tool change: `T{tool:02d}M06` (zero-padded)
- Block numbers: enabled (N1, increment 1)

### HAAS_STYLE_3AXIS_v1_PREVIEW

Haas-style preview profile for 3-axis milling. **NOT** certified for any real Haas controller model.

- Block numbers: disabled
- Tool change: `T{n}M06`

## Safety Rules

**HARD RULE 7:** Do not assume Fanuc/Siemens/Heidenhain/Haas dialect from machine name alone. The post-processor must be explicitly selected by the user.

**HARD RULE 6:** Never generate machine-specific production NC without a legitimate post-processor definition. If the requested profile is not in the registry: `POST_PROCESSOR_STATUS=NOT_AVAILABLE`.

## Adding New Profiles

1. Create a `PostProcessorProfile` with `not_machine_certified=True`, `not_dispatchable=True`
2. Set `certification_status=PostCertificationStatus.TEST_ONLY`
3. Add required `safety_banner_lines` including `ENGINEERING_PREVIEW_ONLY` and `DO_NOT_DISPATCH_TO_CNC`
4. Register in `PROFILE_REGISTRY`
5. Document machine qualification steps in a separate QA document before changing cert status

## Production Certification Path (Future)

A profile can only be promoted from TEST_ONLY after:
- Dry-run verification on representative parts (≥50 parts)
- Qualified engineer sign-off
- Controller firmware version pinned
- Machine builder authorization (where required by controller license)
