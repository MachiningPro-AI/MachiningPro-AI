# Known Limitations — NC Pipeline (beta.8)

**Date**: 2026-12-02  
**Version**: 1.0.0-beta.8

## KL-34 (pre-existing, HIGH)
**Hardcoded WCS (G54) and tool change (M06/M6) in NC generation**  
Post-processor renderer uses a fixed G54 WCS offset and M06 tool change command.
Multi-setup parts with different WCS assignments and machines that use T-M6 vs.
T-M06 will produce incorrect NC. Workaround: use `GENERIC_ISO_TEST_v1` profile
only for single-setup verification scenarios.

## KL-35 (pre-existing, HIGH)
**NC 3D reconstruction based on endpoint interpolation only**  
Arc (`G2`/`G3`) motions are parsed but interpolated as straight-line segments.
The reconstructed NC path will show a chord for each arc, not the true arc
geometry. Position deviation statistics are therefore unreliable for programs
with many circular interpolations.

## KL-37 (pre-existing, MEDIUM)
**Spindle speed and coolant not in CAM–NC diff**  
`compute_cam_nc_diff()` does not check S-word (spindle speed) or M07/M08/M09
(coolant) commands. Spindle and coolant mismatches between CAM plan and NC
program are silently undetected.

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
