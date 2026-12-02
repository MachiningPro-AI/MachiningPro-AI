# NC Capability Matrix (beta.8)

**Date**: 2026-12-02

## Post-processor profiles

| Profile ID | Dialect | Arcs | Multi-setup | Status |
|------------|---------|------|-------------|--------|
| `GENERIC_ISO_TEST_v1` | Generic ISO | Yes (G2/G3) | No | PREVIEW |
| `FANUC_STYLE_3AXIS_v1_PREVIEW` | Fanuc 3-axis | Yes | No | PREVIEW |
| `HAAS_STYLE_3AXIS_v1_PREVIEW` | HAAS 3-axis | Yes | No | PREVIEW |

## NC Verification checks

| Check | Method | Covered |
|-------|--------|---------|
| NC text parses without error | `parse_nc_to_motions()` | YES |
| Endpoints reconstruct to XYZ path | `reconstruct_nc_path()` | YES |
| CAM vs NC position deviation | `compute_cam_nc_diff()` | YES |
| CAM vs NC feed mismatch | `compute_cam_nc_diff()` | YES |
| CAM vs NC tool ID mismatch | `compute_cam_nc_diff()` | YES |
| CAM vs NC WCS mismatch | `compute_cam_nc_diff()` | YES |
| CAM vs NC arc direction mismatch | `compute_cam_nc_diff()` | YES |
| Machine axis travel limits | `check_nc_machine_limits()` | YES |
| CAM vs NC spindle speed/direction | `compute_cam_nc_diff()` | YES (KL-37 RESOLVED) |
| CAM vs NC coolant mode | `compute_cam_nc_diff()` | YES (KL-37 RESOLVED) |
| Cutter compensation (G41/G42) | — | NOT_IMPLEMENTED |
| Sub-program / macro expansion | — | NOT_IMPLEMENTED |

## Production authority

| Capability | Status |
|------------|--------|
| `FULL_AUTO_ANALYSIS_CAN_APPROVE_PRODUCTION` | NO — always |
| `NC_VERIFICATION_CAN_APPROVE_PRODUCTION` | NO — always |
| `NC_VERIFICATION_CAN_RELEASE_PRODUCTION` | NO — always |
| `NC_PROGRAM_CAN_DISPATCH_CNC` | NO — always |
| `POST_PROCESSOR_CAN_DISPATCH_CNC` | NO — always |
| `IS_DISPATCHABLE` | ALWAYS_FALSE |
| `REAL_MACHINE_WRITE_FOUND` | NO |
| `AUTO_APPROVAL_ADDED` | NO |

## Readiness matrix

| Dimension | Status |
|-----------|--------|
| `PUBLIC_DEMO_READY` | YES |
| `CLOSED_BETA_READY` | YES |
| `PUBLIC_BETA_READY` | YES (KL-34 RESOLVED, KL-37 RESOLVED, PUBLIC_BETA_BLOCKERS=0, _PIPELINE_GATE_OPEN=True) |
| `PRODUCTION_READY` | NO |
