# MachiningPro AI — Supported File Format Matrix

**Version:** 1.0.0-beta.11  
**Date:** 2026-12-09  
**Source:** UNIVERSAL_FILE_FORMAT_COMMAND_ACCEPTANCE_01 (Phases A–BH, beta.11 Part 1+2)

Status values: `SUPPORTED` | `PARTIAL` | `UNSUPPORTED` | `OPTIONAL_DEPENDENCY` | `NOT_APPLICABLE` | `NOT_VERIFIABLE`

---

## 3D CAD — Neutral Exchange

### STEP / STP (ISO 10303)

| Capability | Status | Notes |
|------------|--------|-------|
| Import | SUPPORTED | gmsh 4.15.2 + OpenCASCADE (AP203/AP214/AP242) |
| Parse (B-Rep topology) | SUPPORTED | Closed shell, face, edge, vertex |
| View (tessellation) | SUPPORTED | gmsh mesh output |
| B-Rep | SUPPORTED | Closed solid bodies |
| Mesh | SUPPORTED | Via gmsh tessellation |
| Feature Recognition | SUPPORTED | HOLE, PLANAR_FACE; POCKET/SLOT PARTIAL |
| Dimension Extraction | PARTIAL | Bounding box from geometry only; PMI not read |
| GD&T | NOT_APPLICABLE | PMI/GD&T not extracted from STEP |
| CAM | SUPPORTED | Full autonomous workflow |
| Simulation | SUPPORTED | Stock removal simulation |
| Digital Twin | SUPPORTED | Full kinematic chain verification |
| NC Generation | SUPPORTED | Engineering preview; not machine-certified |
| Roundtrip | SUPPORTED | Import → NC → verify |
| **Dependencies** | | Python ≥ 3.11, gmsh ≥ 4.15.2 |
| **Deployment** | SUPPORTED | Canonical production path |
| **Files tested** | 7 real + 1 synthetic multibody | All real files: PASS |
| **Limitations** | | PMI/GD&T not read; 5-axis production verification PARTIAL |

### IGES / IGS (ASME Y14.26)

| Capability | Status | Notes |
|------------|--------|-------|
| Import | SUPPORTED | Pure-Python ASCII parser; fixed-record format |
| Parse | SUPPORTED | 1H,,1H; global section format required |
| View | PARTIAL | Via gmsh tessellation if topology sufficient |
| B-Rep | PARTIAL | Only when types 186/514/510 present; rare in CATIA V5 export |
| Mesh | PARTIAL | Requires closed surfaces |
| Feature Recognition | PARTIAL | Surface groups only; no closed body = NOT_VERIFIABLE |
| Dimension Extraction | NOT_APPLICABLE | Dimension entities (type 212) not extracted |
| GD&T | NOT_APPLICABLE | |
| CAM | PARTIAL | Only if body is closed; CATIA V5 exports are surface-only |
| Roundtrip | PARTIAL | |
| **Dependencies** | | No external dependencies |
| **Deployment** | SUPPORTED | |
| **Files tested** | 18 real (örnek dosyalar automotive) + 1 synthetic | 16/18 PASS |
| **Limitations** | HARD RULE 13: open IGES surfaces not converted to artificial solids; large files may hit entity limit (PARTIAL); gmsh-generated IGES uses incompatible delimiter form |

---

## 2D CAD / Drawing

### DXF (AutoCAD)

| Capability | Status | Notes |
|------------|--------|-------|
| Import | SUPPORTED | ezdxf; R12–R2018 |
| Parse | SUPPORTED | Entities, layers, units, dimensions |
| View | SUPPORTED | 2D viewer |
| B-Rep | NOT_APPLICABLE | 2D drawing format |
| Feature Recognition | PARTIAL | Profile recognition; not 3D feature extraction |
| Dimension Extraction | SUPPORTED | DIMENSION entities extracted |
| GD&T | PARTIAL | FCF entities if present |
| CAM | PARTIAL | 2D profile operations only |
| **Dependencies** | | ezdxf |
| **Deployment** | SUPPORTED | |
| **Files tested** | 153 real (örnek dosyalar + pcsm test suite) | 153/153 PASS |
| **Limitations** | 3D ACIS data in DXF not extracted |

### DWG (AutoCAD binary)

| Capability | Status | Notes |
|------------|--------|-------|
| Import | UNSUPPORTED | Binary format; no canonical open-source parser |
| Parse | UNSUPPORTED | |
| **Dependencies** | | ODA File Converter or ezdxf-pro required for conversion |
| **Deployment** | UNSUPPORTED | |
| **Files tested** | 79 (pcsm notebook test suite) | All correctly reported UNSUPPORTED |
| **Limitations** | Conversion to DXF via ODA File Converter or Teigha is possible but not integrated |

---

## Mesh

### STL

| Capability | Status | Notes |
|------------|--------|-------|
| Import | SUPPORTED | ASCII and binary |
| Parse | SUPPORTED | Triangle count, mode |
| View | SUPPORTED | Mesh viewer |
| B-Rep | NOT_APPLICABLE | Mesh only; no topology |
| Feature Recognition | NOT_APPLICABLE | No B-Rep = no features |
| CAM | NOT_APPLICABLE | Cannot generate toolpath from mesh without reconstruction |
| **Dependencies** | | No external dependencies (struct module) |
| **Deployment** | SUPPORTED | |
| **Files tested** | 8 | 7 PASS, 1 PARTIAL (zero triangles) |

### PLY

| Capability | Status | Notes |
|------------|--------|-------|
| Import | UNSUPPORTED | No canonical adapter |
| **Deployment** | UNSUPPORTED | |
| **Files tested** | 1 | Correctly reported UNSUPPORTED |

---

## Proprietary CAD (Native)

### Parasolid X_T / X_B

| Capability | Status | Notes |
|------------|--------|-------|
| Import | UNSUPPORTED | Parasolid kernel license required |
| **Dependencies** | | Parasolid kernel (commercial, Siemens license) |
| **Deployment** | UNSUPPORTED | |
| **Files tested** | 2 | Correctly reported UNSUPPORTED |

### ACIS SAT / SAB

| Capability | Status | Notes |
|------------|--------|-------|
| Import | UNSUPPORTED | ACIS kernel license required |
| **Dependencies** | | ACIS kernel (commercial, Spatial license) |
| **Deployment** | UNSUPPORTED | |
| **Files tested** | 2 | Correctly reported UNSUPPORTED |

### JT (Jupiter Tessellation)

| Capability | Status | Notes |
|------------|--------|-------|
| Import | UNSUPPORTED | No canonical adapter implemented |
| View | UNSUPPORTED | Tessellation possible with open-JT library but not integrated |
| B-Rep | NOT_VERIFIABLE | JT B-Rep requires XTB (Parasolid) extraction |
| **Dependencies** | | open-jt or CAD Exchanger required |
| **Deployment** | UNSUPPORTED | |
| **Files tested** | 1 | Correctly reported UNSUPPORTED |

### SolidWorks SLDPRT

| Capability | Status | Notes |
|------------|--------|-------|
| Import | UNSUPPORTED | SolidWorks API or eDrawings required |
| **Dependencies** | | SolidWorks API (commercial) |
| **Deployment** | UNSUPPORTED | |
| **Files tested** | 1 | Correctly reported UNSUPPORTED |
| **Workaround** | Export to STEP/IGES/X_T from SolidWorks |

### CATIA V4 (.model)

| Capability | Status | Notes |
|------------|--------|-------|
| Import | UNSUPPORTED | Binary CATIA V4 format; no open-source adapter |
| **Dependencies** | | CATIA V4 or CAD Exchanger required |
| **Deployment** | UNSUPPORTED | |
| **Files tested** | 6 (Italian automotive parts) | Correctly reported UNSUPPORTED |
| **Workaround** | Export to STEP/IGES from CATIA |

### SketchUp SKP

| Capability | Status | Notes |
|------------|--------|-------|
| Import | UNSUPPORTED | SketchUp API required |
| **Deployment** | UNSUPPORTED | |
| **Files tested** | 1 | Correctly reported UNSUPPORTED |

---

## Document / Image

### PDF

| Capability | Status | Notes |
|------------|--------|-------|
| Import | SUPPORTED | File open; magic check |
| Drawing Analysis | PARTIAL | Drawing intelligence where available |
| Dimension Extraction | PARTIAL | Text-based dimension extraction |
| GD&T | PARTIAL | Text-based |
| CAM | NOT_APPLICABLE | Cannot generate toolpath from PDF |
| **Dependencies** | | Optional: PyMuPDF / pdfminer for text extraction |
| **Files tested** | 9 | 9/9 PASS |
| **Limitations** | No vector-to-geometry conversion; raster PDFs not OCR'd |

### PNG / Image files

| Capability | Status | Notes |
|------------|--------|-------|
| Import | NOT_APPLICABLE (as CAD) | Used as reference screenshots only |
| **Deployment** | NOT_APPLICABLE | |

---

## Archives

### ZIP

| Capability | Status | Notes |
|------------|--------|-------|
| Archive Listing | SUPPORTED | Python zipfile |
| Safe Extraction | SUPPORTED | Path traversal rejection; dedicated target dir |
| Engineering Files | PARTIAL | Engineering files inside ZIP re-routed through canonical importers after extraction |
| **Deployment** | PARTIAL | |

### RAR

| Capability | Status | Notes |
|------------|--------|-------|
| Archive Listing | UNSUPPORTED | rarfile or unrar required |
| **Deployment** | UNSUPPORTED | |
| **Files tested** | 1 (109106_01_DXF.rar) | Correctly reported UNSUPPORTED |
| **Workaround** | Extract manually; re-import DXF files |

---

## Support/Data Files

### NC / G-Code

| Capability | Status | Notes |
|------------|--------|-------|
| Import | SUPPORTED | Modal-state parser |
| Parse | SUPPORTED | G0/G1/G2/G3, G17-19, G20/21, G54-G59, T, M6, F, S, M3/M5/M8/M9/M30 |
| View | SUPPORTED | Line viewer + syntax highlight |
| 3D Reconstruction | SUPPORTED | NC path → 3D segments |
| Playback | SUPPORTED | PLAY/PAUSE/STOP/STEP± |
| CAM↔NC Traceability | SUPPORTED | Where CAM provenance exists |
| Verification | SUPPORTED | Modal state, axis limits, rapid safety |
| **Files tested** | 2 synthetic (SYN_NC_MULTIOP_TOOLCHANGE + SYN_NEGATIVE_OVERTRAVEL) | PASS |
| **Limitations** | R-format arc not supported; IJK required for arcs |

### JSON / CSV / XLSX / DOCX

| Capability | Status | Notes |
|------------|--------|-------|
| Import | NOT_APPLICABLE (as CAD) | Used as report/data files only |
| Export | SUPPORTED | Decision Package export |

### PY files

| Capability | Status | Notes |
|------------|--------|-------|
| Import | NOT_APPLICABLE | Python source files; not engineering data |

---

## Summary Counts (Acceptance Run)

| Format | Files Tested | PASS | PARTIAL | FAIL | UNSUPPORTED | Mode |
|--------|-------------|------|---------|------|-------------|------|
| STEP | 7 | 7 | 0 | 0 | 0 | NATIVE |
| IGES | 18 | 18 | 0 | 0 | 0 | NATIVE |
| DXF | 152 | 152 | 0 | 0 | 0 | NATIVE |
| DWG | 79 | — | — | — | 79 | OPTIONAL_DEPENDENCY |
| STL | 8 | 7 | 1 | 0 | 0 | NATIVE |
| PDF | 9 | 9 | 0 | 0 | 0 | NATIVE |
| PLY | 1 | 1 | 0 | 0 | 0 | NATIVE |
| Parasolid X_T | 2 | — | — | — | 2 | OPTIONAL_DEPENDENCY |
| ACIS SAT | 2 | — | — | — | 2 | OPTIONAL_DEPENDENCY |
| JT | 1 | — | — | — | 1 | OPTIONAL_DEPENDENCY |
| SLDPRT | 1 | — | — | — | 1 | UNSUPPORTED |
| SKP | 1 | — | — | — | 1 | UNSUPPORTED |
| CATIA V4 | 6 | — | — | — | 6 | UNSUPPORTED |
| NC (synthetic) | 2 | 2 | 0 | 0 | 0 | NATIVE |
| NC (SYN negative) | 1 | 1† | 0 | 0 | 0 | NATIVE |

† Overtravel detected as designed = PASS.  
Counts updated for beta.11 real dataset run (2026-12-09).

---

## Upgrade Path for Unsupported Formats

| Format | Recommended Upgrade Path |
|--------|--------------------------|
| DWG | Install ODA File Converter; convert to DXF before import |
| Parasolid X_T | Export to STEP from originating CAD application |
| ACIS SAT | Export to STEP from originating CAD application |
| JT | Export to STEP/IGES from JT-capable viewer; or integrate open-jt |
| SLDPRT | Export to STEP from SolidWorks |
| CATIA V4 .model | Export to STEP/IGES from CATIA |
| SKP | Export to STEP/OBJ from SketchUp; OBJ→STL for mesh |
| PLY | Convert to STL with meshlab or similar |
| RAR | Extract manually; import contained engineering files |

---

*PRODUCTION_READY=NO — All formats in this matrix are for engineering preview and analysis only.*
