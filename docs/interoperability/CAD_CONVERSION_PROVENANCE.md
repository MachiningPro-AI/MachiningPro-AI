# CAD Conversion Provenance

**Version:** 1.0.0-beta.11  
**Date:** 2026-12-09  

---

## Purpose

Whenever a CAD file is imported through a conversion step (rather than a
direct native reader), the system records a **provenance warning** that
surfaces in the UI and in the manufacturing analysis gate.  This ensures
users are aware that geometry has passed through a conversion step and may
have accumulated small tolerances or topology changes.

---

## Provenance Levels

| Level | Trigger | UI Warning |
|---|---|---|
| None | EXACT_BREP from native reader | — |
| CONVERTED_BREP | Neutral format conversion (e.g. Parasolid → STEP → reimport) | "Geometry was converted. Small tolerances may differ from source." |
| SURFACE_BREP | IGES surface-only export (KL-58) | "Surface B-Rep loaded. Closed-solid properties cannot be fully verified." |
| NOT_VERIFIABLE | Unsupported/stub adapter | "Format not supported. No geometry available." |

---

## Roundtrip Provenance

### STEP → STEP (reimport)

| Property | Before | After |
|---|---|---|
| Fidelity | EXACT_BREP | EXACT_BREP |
| Topology preserved | YES | YES |
| Provenance warning | None | None |

### STEP → IGES → reimport

| Property | Before | After |
|---|---|---|
| Fidelity | EXACT_BREP | SURFACE_BREP |
| Topology preserved | PARTIAL (surface-only) | PARTIAL |
| Provenance warning | None | SURFACE_BREP warning |

**KL-58:** IGES AP203/AP214 does not mandate closed-solid topology.
Surface-only export is a known format limitation, not a product defect.
See `KNOWN_LIMITATIONS.md` KL-58.

### DXF → DXF (reimport)

| Property | Before | After |
|---|---|---|
| Fidelity | TWO_D_VECTOR | TWO_D_VECTOR |
| Topology preserved | YES | YES |
| Provenance warning | None | None |

---

## FidelityGateResult.provenance_warning

The `FidelityGateResult` dataclass exposes a `provenance_warning: str` field:

- Empty string (`""`) — no provenance concern
- Non-empty string — displayed in the UI as an amber/warning banner

Manufacturing analysis is gated on `manufacturing_analysis_eligible` from
the same result, independent of the provenance warning.

---

## Implementation

```python
# backend/interoperability/fidelity_gate.py
result = assess_fidelity(GeometryFidelity.CONVERTED_BREP)
# result.provenance_warning == "Geometry was converted from a neutral format..."
# result.feature_recognition_eligible == True
# result.manufacturing_analysis_eligible == True  (with warning)
```

---

## Related

- `KNOWN_LIMITATIONS.md` KL-57, KL-58, KL-59
- `docs/interoperability/UNIVERSAL_CAD_INTEROPERABILITY_ARCHITECTURE.md`
- `docs/interoperability/SUPPORTED_FILE_FORMAT_MATRIX.md`
