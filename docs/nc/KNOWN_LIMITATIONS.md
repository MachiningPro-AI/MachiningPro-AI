# Known Limitations — NC Pipeline (beta.8)

**Date**: 2026-12-02  
**Version**: 1.0.0-beta.8

## KL-34 — RESOLVED (beta.8 Blocker Closure)
**Hardcoded WCS (G54) mapping — FIXED**  
Root causes F1 and F2 resolved:
- F1: `orchestrator.py` now reads `request.wcs_ref` and maps via canonical `map_wcs_ref()`.
- F2: `_map_wcs_ref()` now delegates to `backend.nc.wcs.map_wcs_ref()` with full
  G54–G59, WCS_1–6, WORK_OFFSET_1–6 support. Unknown inputs fail-closed to UNKNOWN.
- BY_DESIGN: Postprocessor profile `work_offset_commands` data is unchanged.
- BY_DESIGN: M06/M6 tool change patterns in `postprocessor.py` are unchanged.

`KL34_STATIC_AUDIT_PASS=YES`, `UNKNOWN_WCS_DOES_NOT_MAP_TO_WORK_OFFSET_1=YES`,
`FULL_AUTO_USES_PLAN_WCS=YES`, `WCS_MAPPING_SOURCE=CANONICAL_ADAPTER`

## KL-35 (pre-existing, HIGH)
**NC 3D reconstruction based on endpoint interpolation only**  
Arc (`G2`/`G3`) motions are parsed but interpolated as straight-line segments.
The reconstructed NC path will show a chord for each arc, not the true arc
geometry. Position deviation statistics are therefore unreliable for programs
with many circular interpolations.

## KL-37 — RESOLVED (beta.8 Blocker Closure)
**Spindle/coolant diff — FIXED**  
`compute_cam_nc_diff()` now tracks and compares spindle (speed rpm + direction) and
coolant mode from CAM IR vs parsed NC text. New fields: `spindle_mismatch_count`,
`spindle_state_mismatch_count`, `spindle_direction_mismatch_count`,
`coolant_mismatch_count`, `spindle_diff_status`, `coolant_diff_status`.

Generator IR kind mismatch (`spindle_cmd`/`coolant_cmd`) corrected to
`spindle_command`/`coolant_command` to match renderer contract.
NC parser now tracks S-word and M3/M4/M5/M7/M8/M9 state per motion.

`B_QA_02_STATUS=HUMAN_REVIEW_PENDING_NONBLOCKING` — TTS voice review applies to the
demo video pipeline only, not to NC engineering logic or safety. It does not block
the Public Beta RC gate (`B_QA_02_PUBLIC_BETA_BLOCKER=NO`).

## KL-38 (pre-existing, MEDIUM)
**Machine limit check: endpoints only, no path interpolation**  
`check_nc_machine_limits()` checks start and end endpoints of each segment.
If a rapid move has a start and end within limits but its linear path passes
through an overtravel zone (unusual but possible on diagonal rapids), no
violation is reported.

## KL-39 (new, LOW)
**NC Verification section (Section 29) only populated when `nc_result` passed**  
`build_full_manufacturing_report()` accepts `nc_result` as an optional keyword
argument. Reports generated without it show `NOT_PROVIDED` for all NC fields.
API callers must pass `nc_result` explicitly.

## KL-40 (new, LOW)
**Overlay segment cap at 2000**  
To prevent large API payloads, `_run_nc_reconstruction_pipeline()` serialises
at most 2000 NC overlay segments. NC programs longer than 2000 motions will show
truncated overlay data in the frontend 3D viewer.
