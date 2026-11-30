# Tool-Holder Assembly

**Version:** 1.0.0-beta.6
**Date:** 2026-11-30
**Status:** BETA_READY

---

## Assembly Model

A tool-holder assembly in MachiningPro AI consists of:

```
Spindle
  └─ Holder (shank → taper → body → nose)
       └─ Tool (gauge plane → flute → tip)
            gauge_length_mm = holder.gauge_length_mm + tool.stickout_mm
```

## Fidelity (beta.6)

| Field | Source | Fidelity |
|-------|--------|----------|
| `stickout_mm` | Catalog / user input | `CATALOG_PARAMETRIC` |
| `gauge_length_mm` | Catalog holder + stickout | `CATALOG_PARAMETRIC` |
| `assembly_fidelity` | Combined assembly | `CATALOG_PARAMETRIC` |
| Holder geometry | Catalog parametric BREP | `PARAMETRIC_BREP` |
| Tool geometry | Catalog parametric BREP | `PARAMETRIC_BREP` |

## Assembly Collision (by Quality Mode)

| Quality Mode | Assembly Collision | Fidelity |
|--------------|-------------------|----------|
| FAST | NOT_ENABLED | — |
| BALANCED | ENABLED | SIMPLIFIED_CYLINDER |
| HIGH_FIDELITY | ENABLED | PARAMETRIC_BREP |

## Catalog Coverage

- 17 tool holders (5 manufacturers)
- All have: `type`, `taper`, `gauge_length_mm`, `max_tool_diameter_mm`
- Compatibility table: `machine_tool_holder_compatibility`
  → 494 `COMPATIBLE` records as of beta.5

## Known Limitations

**KL-27 — Parametric geometry (not customer STEP)**
See `HIGH_FIDELITY_TOOL_GEOMETRY.md`.

**KL-28 — B/C rotary axis assembly collision not implemented for 5-axis**
5-axis assembly collision uses the same 7-check model as 3-axis. For
multi-orientation setups (B-axis tilt, C-axis rotation), assembly
interference at non-zero angles is `NOT_PERFORMED`. All holders are
verified at the HOME (zero) orientation only.

---

## Safety Notes

- `ASSEMBLY_CAN_DISPATCH_CNC=NO`
- `ASSEMBLY_CAN_APPROVE_PRODUCTION=NO`
