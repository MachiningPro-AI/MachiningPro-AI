# Universal CAD Interoperability Architecture

**Version:** 1.0.0-beta.11  
**Date:** 2026-12-09  
**Status:** PRODUCTION  

---

## Overview

MachiningPro AI implements a universal CAD interoperability pipeline that ingests
files from a wide range of CAD/CAM formats, classifies their geometry fidelity,
and routes them to the appropriate viewer and analysis workflow.

---

## Pipeline Layers

```
FILE INPUT
    │
    ▼
FORMAT DETECTION  (backend/interoperability/format_detection.py)
    │  detect_format(path) → DetectedFormat
    │
    ▼
FORMAT REGISTRY   (backend/interoperability/file_format_capability.py)
    │  get_format_by_id(id) → FormatCapability
    │  get_eligible_extensions() → list[str]
    │
    ▼
FORMAT ADAPTER    (backend/interoperability/adapters/*.py)
    │  adapter.ingest_file(source, descriptor, path) → CanonicalDocument
    │
    ▼
GEOMETRY FIDELITY (backend/interoperability/geometry_fidelity.py)
    │  GeometryFidelity enum: EXACT_BREP | CONVERTED_BREP | SURFACE_BREP |
    │                         TESSELLATED_MESH | 2D_VECTOR | DOCUMENT_ONLY |
    │                         METADATA_ONLY | CONVERTED_MESH | NOT_VERIFIABLE
    │
    ▼
FIDELITY GATE     (backend/interoperability/fidelity_gate.py)
    │  assess_fidelity(fidelity) → FidelityGateResult
    │    .feature_recognition_eligible
    │    .manufacturing_analysis_eligible
    │    .behavior (ManufacturingBehavior)
    │    .provenance_warning
    │
    ▼
MANUFACTURING     (backend/interoperability/manufacturing_analysis_gate.py)
ANALYSIS GATE     │  assess_manufacturing_readiness(input) → AnalysisGateResult
    │               .readiness: FULL | PARTIAL | BLOCKED | NOT_APPLICABLE
    │
    ▼
VIEWER ROUTING    (backend/interoperability/viewer_routing.py)
    │  route_viewer(fidelity) → ViewerRoute
    │    .viewer_type: VIEWER_3D_BREP | VIEWER_MESH | VIEWER_2D |
    │                  VIEWER_DOCUMENT | VIEWER_UNSUPPORTED
    │    .command_set: ViewerCommandSet
    │
    ▼
VIEWER / ANALYSIS OUTPUT
```

---

## Format Adapters

| Adapter | Module | Fidelity | Mode |
|---|---|---|---|
| `StepTokenAdapter` | `adapters/step.py` | EXACT_BREP | NATIVE |
| `IgesTokenAdapter` | `adapters/iges.py` | SURFACE_BREP | NATIVE |
| `DxfTokenAdapter` | `adapters/dxf.py` | TWO_D_VECTOR | NATIVE |
| `PlyAdapter` | `adapters/ply.py` | TESSELLATED_MESH | NATIVE |
| `DwgAdapterStub` | `adapters/dwg.py` | TWO_D_VECTOR | OPTIONAL_DEPENDENCY |
| `ParasolidAdapterStub` | `adapters/parasolid.py` | EXACT_BREP | OPTIONAL_DEPENDENCY |
| `AcisAdapterStub` | `adapters/acis.py` | EXACT_BREP | OPTIONAL_DEPENDENCY |
| `JtAdapterStub` | `adapters/jt.py` | TESSELLATED_MESH | OPTIONAL_DEPENDENCY |
| `SldprtAdapterStub` | `adapters/sldprt.py` | NOT_VERIFIABLE | UNSUPPORTED |
| `CatiaV4AdapterStub` | `adapters/catia_v4.py` | NOT_VERIFIABLE | UNSUPPORTED |
| `SkpAdapterStub` | `adapters/skp.py` | NOT_VERIFIABLE | UNSUPPORTED |

---

## Geometry Fidelity Policy

| Fidelity | Feature Recognition | Mfg Analysis | Viewer |
|---|---|---|---|
| EXACT_BREP | ELIGIBLE | ELIGIBLE | VIEWER_3D_BREP |
| CONVERTED_BREP | ELIGIBLE (with warning) | ELIGIBLE (with warning) | VIEWER_3D_BREP |
| SURFACE_BREP | ELIGIBLE (partial) | NOT ELIGIBLE | VIEWER_3D_BREP |
| TESSELLATED_MESH | NOT ELIGIBLE | NOT ELIGIBLE | VIEWER_MESH |
| TWO_D_VECTOR | ELIGIBLE (profile) | NOT APPLICABLE | VIEWER_2D |
| DOCUMENT_ONLY | NOT ELIGIBLE | NOT APPLICABLE | VIEWER_DOCUMENT |
| NOT_VERIFIABLE | NOT ELIGIBLE | BLOCKED | VIEWER_UNSUPPORTED |

---

## Viewer Command Sets

| Viewer | FIT | ZOOM | PAN | ROTATE | RESET |
|---|---|---|---|---|---|
| VIEWER_3D_BREP | ✓ | ✓ | ✓ | ✓ | ✓ |
| VIEWER_MESH | ✓ | ✓ | ✓ | ✓ | ✓ |
| VIEWER_2D | ✓ | ✓ | ✓ | — | ✓ |
| VIEWER_DOCUMENT | ✓ | ✓ | ✓ | — | ✓ |
| VIEWER_UNSUPPORTED | — | — | — | — | — |

---

## Security Constraints

- All file paths validated before dispatch
- Zero-byte and corrupt files return a failure `CanonicalDocument`, never an unhandled exception
- ZIP archives validated against path traversal (`../`, absolute paths, drive paths)
- Proprietary format stubs never execute untrusted binary parsers

---

## Deployment Matrix (Summary)

| Format | Dependency | Render Ready |
|---|---|---|
| STEP | PURE_PYTHON | YES |
| IGES | PURE_PYTHON | YES |
| DXF | PURE_PYTHON | YES |
| PLY | PURE_PYTHON | YES |
| DWG | OPTIONAL_BINARY | NO |
| Parasolid | LICENSED_SDK | NO |
| ACIS | LICENSED_SDK | NO |
| JT | LICENSED_SDK | NO |
| SLDPRT | EXTERNAL_CONVERTER | NO |
| CATIA V4 | EXTERNAL_CONVERTER | NO |
| SKP | EXTERNAL_CONVERTER | NO |

Full deployment matrix: `docs/interoperability/SUPPORTED_FILE_FORMAT_MATRIX.md`

---

## Related Documentation

- `docs/interoperability/CAD_CONVERSION_PROVENANCE.md` — provenance tracking
- `docs/interoperability/SUPPORTED_FILE_FORMAT_MATRIX.md` — full format matrix
- `docs/qualification/BETA11_PART1_UNIVERSAL_CAD_INTEROPERABILITY_01.md` — qualification report
- `KNOWN_LIMITATIONS.md` — KL-57 through KL-66
