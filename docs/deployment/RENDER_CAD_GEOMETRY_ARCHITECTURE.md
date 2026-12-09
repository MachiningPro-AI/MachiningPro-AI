# Render CAD Geometry Architecture

**Version:** 1.0.0-beta.11
**Date:** 2026-12-09
**Status:** BETA — PRODUCTION_READY=NO

## Engine Stack

| Engine | Local | Render |
|--------|-------|--------|
| **gmsh 4.15.2 (OCC backend)** | READY | READY |
| pythonocc-core | NOT_AVAILABLE | NOT_AVAILABLE |
| Three.js (frontend) | READY | READY |

## STEP Import (PRIMARY PATH)

- Engine: `backend/step_brep/gmsh_step_parser.py` — gmsh Python wheel (pure pip)
- Provides: `body_count`, `surface_count`, `edge_count`, per-face `bbox_min`/`bbox_max`/`normal_at_center`
- Fidelity: `EXACT_BREP`
- Viewer: face bounding-box wireframe via `GET /api/cad-features/{id}/viewer-data`

## IGES Import

- Engine: `backend/interoperability/adapters/iges.py` — header/entity tokenizer
- Fidelity: `SURFACE_BREP` (KL-58: closed-solid topology requires pythonocc-core)
- Viewer: not available (viewer_ready=False)

## 3D Viewer

- Component: `frontend/app/src/components/CadViewer3D.tsx`
- Library: Three.js (bundled in frontend, no CDN)
- Geometry: per-face BoxGeometry from gmsh parse data
- Commands: FIT, RESET (UI buttons); ZOOM/PAN/ROTATE via OrbitControls (mouse)
- Local status: READY
- Render status: READY (Three.js is bundled, no extra deploy step)

## Deployment Notes

- `gmsh` pip wheel includes OCC backend binaries — available on Render Linux
- `pythonocc-core` is NOT deployed; IGES topology remains SURFACE_BREP on Render
- Three.js is bundled in the frontend build; no separate CDN or install needed
