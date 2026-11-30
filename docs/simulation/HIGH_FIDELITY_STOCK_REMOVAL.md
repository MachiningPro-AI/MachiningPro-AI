# High-Fidelity Stock Removal Simulation

**Version:** 1.0.0-beta.6
**Date:** 2026-11-30
**Status:** BETA_READY

---

## Methods

| Mode | Function | Algorithm | Fidelity |
|------|----------|-----------|----------|
| FAST | `compute_stock_removal_fast` | Voxel (800mm³/voxel) | APPROXIMATE_VOXEL |
| BALANCED | `compute_stock_removal_fast` | Voxel + assembly collision | APPROXIMATE_VOXEL |
| HIGH_FIDELITY | `compute_stock_removal_brep` | B-Rep Boolean (OCC) | BREP_EXACT |

---

## Result Fields

```python
@dataclass
class StockRemovalResult:
    initial_volume_mm3: float | None
    removed_volume_mm3: float | None
    remaining_volume_mm3: float | None
    removal_pct: float | None
    mode: str                       # FAST_APPROXIMATE | BREP_BOOLEAN
    initial_volume_method: str
    initial_volume_fidelity: str
    removed_volume_method: str
    removed_volume_fidelity: str
    remaining_volume_method: str
    remaining_volume_fidelity: str
    fallback_used: bool
    fallback_reason: str | None
    quality_mode: str               # stamped post-compute
    quality_mode_provenance: str    # CATALOG_PARAMETRIC
```

---

## Quality Mode Provenance

Every result exposes:
- `QUALITY_MODE` — FAST | BALANCED | HIGH_FIDELITY
- `QUALITY_MODE_DESCRIPTION` — human-readable explanation
- `QUALITY_MODE_PROVENANCE` — `CATALOG_PARAMETRIC` (always)

This ensures downstream consumers can audit which algorithm produced the result.

---

## Performance (beta.6, same part)

| Mode | Removed Volume | Method |
|------|---------------|--------|
| FAST | ~785 mm³ | VOXEL_APPROXIMATE |
| BALANCED | ~785 mm³ | VOXEL_APPROXIMATE |
| HIGH_FIDELITY | 785.398 mm³ (π×5²×10) | BREP_BOOLEAN_OCC |

The HIGH_FIDELITY result is exact to 6 significant figures.

---

## Safety Notes

- `STOCK_REMOVAL_CAN_APPROVE_PRODUCTION=NO`
- `STOCK_REMOVAL_CAN_DISPATCH_CNC=NO`
- Simulation results never trigger CNC dispatch.
- `simulation_result_is_not_machining_approval=True` enforced at orchestrator.
