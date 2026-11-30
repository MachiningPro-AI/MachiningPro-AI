# Full Auto Analysis Safety

**Version:** beta.7  
**Classification:** ENGINEERING_PREVIEW  
**Review status:** Not production-qualified

## Safety Invariants

The following properties are **hardcoded** in `FullAnalysisResult` and cannot be overridden:

| Invariant                               | Value | Location                              |
|----------------------------------------|-------|---------------------------------------|
| `full_auto_analysis_can_approve_production` | False | `models.py` dataclass default + `_ensure_safety()` |
| `full_auto_analysis_can_release_production` | False | same                                  |
| `full_auto_analysis_can_dispatch_cnc`   | False | same                                  |
| `nc_program_can_dispatch_cnc`           | False | same                                  |
| `nc_program_production_release`         | False | same                                  |
| `real_machine_write_enabled`            | False | same                                  |
| `auto_approval_added`                   | False | same                                  |
| `is_engineering_preview`                | True  | same                                  |

`_ensure_safety()` is called at the end of `run_full_analysis()` and after every load from the database to prevent any deserialization from restoring approval flags.

## Hard Rules

**HARD RULE 1:** Automatic analysis must NEVER convert missing data into PASS. A stage that depends on unavailable inputs must report `NOT_PROVIDED`, `INSUFFICIENT_DATA`, or `FAIL` — never `PASS`.

**HARD RULE 2:** `FULL_AUTO_ANALYSIS_CAN_APPROVE_PRODUCTION=NO` always.

**HARD RULE 3:** `FULL_AUTO_ANALYSIS_CAN_DISPATCH_CNC=NO` and `NC_PROGRAM_CAN_DISPATCH_CNC=NO` always.

**HARD RULE 4:** `REAL_MACHINE_WRITE_ENABLED=NO` always.

**HARD RULE 5:** Generated NC/G-code is `ENGINEERING_PREVIEW` until a qualified engineer reviews it and the post-processor is validated for the specific machine.

**HARD RULE 6:** Never generate machine-specific production NC without a legitimate post-processor definition. Missing post: `POST_PROCESSOR_STATUS=NOT_AVAILABLE`.

**HARD RULE 7:** Do not assume Fanuc/Siemens/Heidenhain/Haas dialect from machine name alone.

**HARD RULE 8:** Beta.7 is primarily verified for 3-axis / 4-axis. Do not claim full 5-axis NC verification.

## Engineer Review Gate (S25)

Stage S25 (`ENGINEER_REVIEW_GATE`) is **always** `NOT_PERFORMED`. It represents the mandatory human engineer review before any generated NC program could be used on a machine. This stage can never be automatically completed by software.

A `NOT_PERFORMED` status on S25 means:
- No qualified engineer has reviewed the NC program
- The program has not been approved for use on any specific machine
- The program must not be loaded onto any CNC controller

## NC Download

The `/api/full-analysis/{id}/nc-text` endpoint serves the NC text with:
1. A mandatory safety header prepended to every download
2. HTTP headers `X-Dispatch-Allowed: false`, `X-Engineering-Preview: true`
3. Filename `engineering_preview_{id}.nc` (not `production.nc`)

The safety header content:
```
( ENGINEERING PREVIEW ONLY )
( NC_PROGRAM_CAN_DISPATCH_CNC=NO )
( FULL_AUTO_ANALYSIS_CAN_APPROVE_PRODUCTION=NO )
( MACHINE_REVIEW_REQUIRED_BEFORE_USE )
( DO NOT RUN ON MACHINE WITHOUT QUALIFIED ENGINEER REVIEW )
```

## What Full Auto Analysis Can Do

- Identify potential manufacturability issues early
- Generate indicative toolpaths for visualization
- Provide estimated cycle times and costs for quotation
- Produce engineering preview NC text for offline review
- Verify NC geometric fidelity via offline roundtrip

## What Full Auto Analysis Cannot Do

- Approve a part for production
- Release NC code for CNC dispatch
- Replace qualified engineer review
- Certify dimensional accuracy of machined parts
- Account for machine-specific fixtures, offsets, or tool geometry
- Handle 5-axis simultaneous cutting paths (beta.7 limitation)
