# High-Fidelity Tool Geometry

**Version:** 1.0.0-beta.6
**Date:** 2026-11-30
**Status:** BETA_READY

---

## Geometry Fidelity Levels

| Level | Description | Available |
|-------|-------------|-----------|
| `SIMPLIFIED` | Cylinder bounding approximation | YES (catalog fallback) |
| `PARTIAL` | Diameter + length from catalog | YES (catalog standard) |
| `PARAMETRIC_BREP` | Full parametric solid from geometry descriptor | YES (beta.6, HIGH_FIDELITY mode) |
| `EXACT_STEP` | Customer-supplied STEP geometry | NOT_IMPLEMENTED |

---

## Fidelity by Quality Mode

| Quality Mode | Tool Geometry Fidelity | Holder Fidelity |
|--------------|----------------------|-----------------|
| FAST | SIMPLIFIED | SIMPLIFIED |
| BALANCED | PARTIAL | SIMPLIFIED |
| HIGH_FIDELITY | PARAMETRIC_BREP | PARAMETRIC_BREP |

---

## Catalog Coverage (beta.6)

- 40 cutting tools in catalog
- All have: `diameter_mm`, `length_mm`, `flute_length_mm`, `tool_type`
- HIGH_FIDELITY mode builds parametric solid from these fields using OCC swept
  cross-section (cylindrical shank + cutting geometry descriptor)
- `TOOL_GEOMETRY_PROVENANCE=CATALOG_PARAMETRIC`

---

## Limitations

**KL-27 — Parametric tool geometry, not customer STEP geometry**
Tool geometry in HIGH_FIDELITY mode is built parametrically from catalog fields
(diameter, length, type). It is NOT imported from a customer-supplied STEP file.
For exact tool body collision, customers must provide tool STEP files (not yet
supported). `TOOL_GEOMETRY_FIDELITY=PARAMETRIC_BREP` correctly declares this.

---

## Safety Notes

- `TOOL_GEOMETRY_CAN_DISPATCH_CNC=NO`
- `TOOL_GEOMETRY_CAN_APPROVE_PRODUCTION=NO`
