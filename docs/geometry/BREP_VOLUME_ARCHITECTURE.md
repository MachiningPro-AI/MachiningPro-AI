# B-Rep Volume Architecture

**Version:** 1.0.0-beta.6
**Date:** 2026-11-30
**Status:** BETA_READY

---

## Overview

MachiningPro AI uses the OpenCASCADE Technology (OCC) kernel via GMSH to compute
exact volumetric properties of solid geometry. This document describes the B-Rep
volume pipeline added in beta.6.

---

## Volume Methods

| Method | Fidelity | Used In |
|--------|----------|---------|
| `BREP_SOLID_VOLUME` | `BREP_EXACT` | Stock initial/remaining volume (HIGH_FIDELITY mode) |
| `BREP_BOOLEAN_OCC` | `BREP_EXACT` | Removed volume via Boolean subtraction |
| `VOXEL_APPROXIMATE` | `APPROXIMATE_VOXEL` | FAST and BALANCED modes |

---

## Pipeline

```
STEP File → gmsh.model (OCC kernel)
         → getBoundingBox → StockModel bounds
         → getMass(density=1.0) → initial_volume_mm3    [BREP_SOLID_VOLUME]
         → Boolean(stock - tool_sweep) → removed solid
         → getMass → removed_volume_mm3                  [BREP_BOOLEAN_OCC]
         → initial - removed → remaining_volume_mm3
```

---

## Validation Results (beta.6, Step 8)

| Test Case | Expected (mm³) | Computed (mm³) | Rel. Error |
|-----------|---------------|----------------|------------|
| BOX 50×30×10 | 15 000.000 | 15 000.000 | ≤ 3.2e-15 |
| BOX 100×80×25 | 200 000.000 | 200 000.000 | ≤ 3.2e-15 |
| CYLINDER r=20 h=40 (BREP subtraction) | 50 265.482 | 50 265.482 | ≤ 1.0e-6 |
| COMPOSITE (box − 2 cylinders) | 3 141.593 removed | 3 141.593 | ≤ 1.0e-6 |

Machine precision errors: ≤ 3.2e-15 relative for analytic primitives.
BREP_BOOLEAN tool sweeps: ≤ 1.0e-6 relative (OCC Boolean tessellation).

---

## Known Limitations

**KL-26 — Gouge volume is approximate (voxel), not B-Rep exact**
The existing gouge detection (`GOUGE_GEOMETRY=BREP_EXACT`) correctly identifies
whether gouging occurs and where, but the reported `gouge_volume_mm3` uses the
voxel approximation method (~0.42% relative error). Exact gouge volume via B-Rep
Boolean is pending.

---

## Safety Notes

- `BREP_VOLUME_CAN_APPROVE_PRODUCTION=NO`
- `BREP_VOLUME_CAN_DISPATCH_CNC=NO`
- Volume results are for informational/advisory use only.
- All volumes expose `volume_method` and `volume_fidelity` fields.
