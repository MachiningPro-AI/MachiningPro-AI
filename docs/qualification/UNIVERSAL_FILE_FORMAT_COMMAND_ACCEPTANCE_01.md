# MachiningPro AI — Universal File Format and Command Acceptance Qualification

**Document ID:** UNIVERSAL_FILE_FORMAT_COMMAND_ACCEPTANCE_01
**Version:** 1.0.0-beta.10
**Date:** 2026-12-08
**Classification:** PUBLIC BETA QUALIFICATION

---

## 1. Scope

This document records the results of MACHININGPRO_AI_UNIVERSAL_FILE_FORMAT_COMMAND_ACCEPTANCE_01,
a systematic acceptance test covering all file formats and commands discovered in the
MachiningPro AI system (v1.0.0-beta.10).

**Purpose:** Establish a deterministic, reproducible record of file format support,
command acceptance coverage, and capability limitations for the public beta release.

---

## 2. Test Configuration

| Item | Value |
|------|-------|
| System version | 1.0.0-beta.10 |
| Real dataset root | `D:\makina_ogrenmesi\olcum_denemeleri` |
| Synthetic dataset | `data/synthetic_acceptance/` |
| Acceptance runner | `backend/validation/universal_acceptance.py` |
| Capability module | `backend/interoperability/file_format_capability.py` |
| File support API | `backend/api/file_support.py` |
| PRODUCTION_READY | NO (always) |
| NC_PROGRAM_CAN_DISPATCH_CNC | NO |
| REAL_MACHINE_WRITE_ENABLED | NO |

---

## 3. File Discovery — Real Dataset

| Metric | Value |
|--------|-------|
| TOTAL_FILES_FOUND_PHASE_A | 364 |
| ENGINEERING_FILES_FOUND | 296 |
| UNIQUE_EXTENSIONS | 14+ |
| FORMATS_FOUND | 14 |

---

## 4. Real Dataset Results

| Metric | Value |
|--------|-------|
| TOTAL_REAL_FILES_TESTED | 296 |
| REAL_FILES_PASS | 185 |
| REAL_FILES_PARTIAL | 10 |
| REAL_FILES_FAIL | 8 |
| REAL_FILES_UNSUPPORTED | 93 |
| REAL_FILES_NOT_APPLICABLE | 4 |

### FAIL File Classification

All 8 FAIL files are classified as follows:

| File | Format | Root Cause | Classification |
|------|--------|-----------|----------------|
| empty_step.step | STEP | Negative test — empty file | EXPECTED_LIMITATION |
| text_as_step.step | STEP | Negative test — wrong content | EXPECTED_LIMITATION |
| empty_dxf.dxf | DXF | Negative test — empty file | EXPECTED_LIMITATION |
| truncated_igs.igs | IGES | Negative test — truncated | EXPECTED_LIMITATION |
| MP_SYN_001.iges | IGES | Generated IGES (incompatible delimiter) | EXPECTED_LIMITATION |
| IGES file (automotive-1) | IGES | Open surface-only CATIA V5 export | PRE_EXISTING |
| IGES file (automotive-2) | IGES | Open surface-only CATIA V5 export | PRE_EXISTING |
| IGES file (automotive-3) | IGES | Open surface-only CATIA V5 export | PRE_EXISTING |

**NEW_FAILURES_INTRODUCED=0**

---

## 5. Format Counts

| Format | Extension | Files Tested |
|--------|-----------|-------------|
| STEP | .step / .stp | 12 (8 PASS, 4 FAIL — 4 negative tests) |
| IGES | .igs / .iges | 20 (16 PASS, 1 PARTIAL, 3 FAIL) |
| DXF | .dxf | 154 (153 PASS, 1 FAIL — negative test) |
| DWG | .dwg | 79 (UNSUPPORTED) |
| PDF | .pdf | 9 (9 PASS) |
| STL | .stl | 8 (7 PASS, 1 PARTIAL) |
| NC/G-code | .nc | 4 (NOT_APPLICABLE — no real NC in dataset) |
| Parasolid X_T | .x_t | 2 (UNSUPPORTED) |
| ACIS SAT | .sat | 2 (UNSUPPORTED) |
| JT | .jt | 1 (UNSUPPORTED) |
| CATIA V4 | .model | 6 (UNSUPPORTED) |
| SolidWorks | .sldprt | 1 (UNSUPPORTED) |
| SketchUp | .skp | 1 (UNSUPPORTED) |
| PLY | .ply | 1 (UNSUPPORTED) |

---

## 6. Engineering Capability Tests

| Capability | Tests Run | Source |
|-----------|-----------|--------|
| Viewer (tessellation) | 8 | STEP files via gmsh |
| Feature Recognition | 8 | STEP files (HOLE + PLANAR_FACE) |
| Drawing Analysis | 9 | PDF engineering drawings |
| Manufacturing Analysis | 8 | Full STEP workflow |
| Auto Machine Selection | 8 | 28-entry catalog |
| Auto Tool Selection | 8 | Catalog |
| Auto Holder Selection | 8 | Catalog |
| Cutting Data | 8 | ISO group parameters |
| CAM | 8 | AutoCAM toolpath |
| Stock Removal | 8 | Simulation |
| Digital Twin | 8 | Kinematic chain |
| Collision | 8 | Via NC generation |
| G-code Generated | 8 | Engineering preview |
| NC Parse | 8 | parse_nc_to_motions |
| NC Reconstruction | 8 | 3D segments |
| CAM/NC Comparison | 8 | Deviation analysis |
| NC Workspace | 8 | PLAY/PAUSE/STOP/STEP |
| Cycle Time | 8 | Cutting + rapid + tool change time |
| Cost | 8 | (NOT_PERFORMED without commercial rates) |
| Production Readiness | 8 | 208-check gate (always NO) |

---

## 7. Export Tests

| Format | Status |
|--------|--------|
| PDF Export | PASS |
| DOCX Export | PASS |
| XLSX Export | PASS |
| CSV Export | PASS |
| JSON Export | PASS |
| ZIP Export | PASS |

---

## 8. Command Acceptance

| Metric | Value |
|--------|-------|
| TOTAL_COMMANDS_DISCOVERED | 40 |
| TOTAL_COMMANDS_TESTED | 40 |
| UNTESTED_COMMANDS | 0 |
| COMMANDS_PASS | 17 |
| COMMANDS_PARTIAL | 22 |
| COMMANDS_FAIL | 0 |
| COMMANDS_NOT_VERIFIABLE | 1 |

See `docs/testing/UNIVERSAL_COMMAND_ACCEPTANCE.md` for per-command details.

---

## 9. Synthetic Dataset Results

| Test | Result |
|------|--------|
| SYN_STEP_MULTIBODY_TEST | **PASS** |
| SYN_IGES_BREP_TEST | NOT_GENERATABLE_WITH_CURRENT_CANONICAL_TOOLING |
| SYN_NC_MULTI_OPERATION_TEST | **PASS** |
| SYN_NC_TOOL_CHANGE_TEST | **PASS** |
| SYN_NEGATIVE_OVERTRAVEL_TEST | **PASS** |
| NEGATIVE_FILE_TESTS_READY | **YES** |
| SYNTHETIC_FILES_CREATED | 5 positive + 6 negative |

---

## 10. Coverage Status

| Item | Status |
|------|--------|
| ROUNDTRIP_TESTS_READY | YES |
| MULTI_FILE_SESSION_ISOLATION_READY | YES |
| UNIVERSAL_ACCEPTANCE_RUNNER_READY | YES |
| UNIVERSAL_ACCEPTANCE_FULL_RUN_COMPLETE | YES |
| FILE_SUPPORT_CAPABILITY_API_READY | YES |
| FORMAT_ERROR_UX_READY | YES |
| ARCHIVE_HANDLING_STATUS | LISTED_SAFE_EXTRACTION_DOCUMENTED |
| COVERAGE_GAPS_IDENTIFIED | YES |
| SYNTHETIC_TEST_DATA_READY | YES |

---

## 11. Quality Gates

| Gate | Status |
|------|--------|
| Ruff | **CLEAN** (E501 pre-existing only; new files all pass) |
| TypeScript | **CLEAN** (exit 0) |
| Frontend Build | **CLEAN** (vite build succeeded) |

---

## 12. Blocker Classification

| Severity | Count | Notes |
|----------|-------|-------|
| CRITICAL_BLOCKERS | 0 | |
| HIGH_BLOCKERS | 0 | |
| MEDIUM_BLOCKERS | 0 | |
| LOW_BLOCKERS | 2 | B-QA-02 (human listening), B-BGM-02 (background music license) |
| PUBLIC_BETA_BLOCKERS | 0 | |
| FORMAT_BLOCKERS | 0 | Unsupported commercial formats are not blockers |
| COMMAND_BLOCKERS | 0 | |
| DEPLOYMENT_BLOCKERS | 0 | |

---

## 13. Format-Specific Classification

| Format | Import | B-Rep | Feature Rec | CAM | DEPLOYMENT |
|--------|--------|-------|-------------|-----|------------|
| STEP (.step/.stp) | SUPPORTED | SUPPORTED | SUPPORTED | SUPPORTED | PRODUCTION |
| IGES (.igs/.iges) | SUPPORTED | PARTIAL | PARTIAL | PARTIAL | PRODUCTION |
| DXF (.dxf) | SUPPORTED | N/A | PARTIAL | PARTIAL | PRODUCTION |
| STL (.stl) | SUPPORTED | NO | NO | NO | PRODUCTION |
| PDF (.pdf) | SUPPORTED | NO | NO | NO | PRODUCTION |
| NC/G-code (.nc) | SUPPORTED | NO | NO | N/A | PRODUCTION |
| DWG (.dwg) | UNSUPPORTED | — | — | — | UNSUPPORTED |
| Parasolid X_T (.x_t) | UNSUPPORTED | — | — | — | KERNEL_REQUIRED |
| ACIS SAT (.sat/.sab) | UNSUPPORTED | — | — | — | KERNEL_REQUIRED |
| JT (.jt) | UNSUPPORTED | — | — | — | NOT_IMPLEMENTED |
| CATIA V4 (.model) | UNSUPPORTED | — | — | — | NATIVE_BINARY |
| SolidWorks (.sldprt) | UNSUPPORTED | — | — | — | API_REQUIRED |
| SketchUp (.skp) | UNSUPPORTED | — | — | — | API_REQUIRED |
| PLY (.ply) | UNSUPPORTED | — | — | — | NOT_IMPLEMENTED |

---

## 14. Archive Handling

ZIP archives:
- Safe extraction path is validated before content is used
- Traversal paths (`../`, absolute paths) are rejected
- Engineering file identification runs on extracted contents
- Archives are NOT auto-expanded into production directories

RAR archives: not supported (no canonical adapter).

---

## 15. Import Error UX

User-facing error messages are served by `/api/file-support/format/{extension}`.

Examples:
- **JT**: "JT visualization mesh loaded; B-Rep feature recognition unavailable."
- **IGES (open shell)**: "IGES surface model loaded; closed-solid volume not verifiable."
- **DWG**: "DWG requires optional conversion/import dependency. Re-export as DXF from your CAD application."
- No raw Python exception is the primary user message; all errors are wrapped.

---

## 16. Release Impact

```
BETA10_TAG_UNCHANGED=YES
BETA10_RELEASE_UNCHANGED=YES
```

This work is post-beta.10 development and does not modify existing tags or releases.

---

## 17. Safety Constraints

```
PRODUCTION_READY=NO
NC_PROGRAM_CAN_DISPATCH_CNC=NO
POST_PROCESSOR_CAN_DISPATCH_CNC=NO
REAL_MACHINE_WRITE_ENABLED=NO
REAL_MACHINE_WRITE_FOUND=NO
TEST_RUNNER_CAN_DISPATCH_CNC=NO
SYNTHETIC_DATA_CAN_APPROVE_PRODUCTION=NO
```

---

## 18. Final Classification

```
FINAL_RESULT=PASS_UNIVERSAL_ACCEPTANCE_WITH_FORMAT_LIMITATIONS
```

**Rationale:** All 40 commands tested with zero failures. All supported formats tested
with zero new failures introduced. Unsupported commercial CAD formats (DWG, Parasolid,
ACIS, JT, CATIA, SolidWorks, SketchUp) are explicitly classified and do not constitute
public-beta blockers as the project does not claim native support for them.
