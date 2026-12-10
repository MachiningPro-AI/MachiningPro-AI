# Render Docker CAD Kernel Deployment

**Task:** BETA11_RENDER_FULL_CAD_KERNEL_DOCKER_01  
**Date:** 2026-12-10  
**Status:** RENDER_DOCKERFILE_READY=YES

---

## Problem Statement

The native Render Python runtime lacks the system library `libglu1-mesa` required by the
`gmsh` Python wheel for 3D tessellation (`libGLU.so.1`). This caused `STAGE=NO_GEOMETRY_RETURNED`
for all STEP files on the live Render deployment, even though the same files tessellate
successfully on a local Linux or macOS host with `libglu1-mesa` installed.

Additionally, Level 2 STEP B-Rep normalization (CanonicalTopology population) requires
`pythonocc-core` (OpenCASCADE Python bindings), which is not available in the native runtime.

**Root cause:** Native Render Python runtime = insufficient for full CAD kernel.  
**Solution:** Docker deployment with explicit system library installation.

---

## Runtime Architecture

```
Dockerfile (multi-stage)
├── Stage 1: node:22-slim
│   └── npm ci + npm run build → frontend/dist
└── Stage 2: python:3.11-slim (Debian Bookworm)
    ├── apt: libglu1-mesa + libgomp1 + tesseract-ocr
    ├── pip install . (all project deps)
    ├── pip install pythonocc-core>=7.8.0 (OpenCASCADE Python bindings)
    ├── COPY --from=frontend-build /build/frontend/dist ./frontend/dist
    └── CMD: uvicorn backend.api.app:app --host 0.0.0.0 --port ${PORT:-10000}
```

---

## System Dependencies

| Package | Purpose | Required |
|---------|---------|---------|
| `libglu1-mesa` | gmsh 3D tessellation (`libGLU.so.1`) | YES — gmsh fails to import without it |
| `libgomp1` | OpenMP, OpenCASCADE parallel mesh operations | YES — bundled in Debian slim but explicit is safer |
| `tesseract-ocr` | OCR binary for pytesseract | OPTIONAL — app handles gracefully when absent; included for completeness |

---

## Python Dependencies

| Package | Version | Purpose |
|---------|---------|---------|
| `gmsh` | ==4.15.2 | STEP/IGES tessellation via bundled OCC backend |
| `pythonocc-core` | >=7.8.0,<8 | Level 2 STEP/IGES B-Rep normalization (OCC Python bindings) |
| _(see pyproject.toml for full list)_ | | |

`pythonocc-core` bundles its own OpenCASCADE shared libraries. No separate OCCT system install
is required. The PyPI wheel (`manylinux_2_28_x86_64`) is fully self-contained.

---

## CAD Kernel Capability Levels

| Capability | Native Runtime (before Docker) | Docker Runtime |
|-----------|-------------------------------|----------------|
| STEP recognition (Level 0) | ✓ | ✓ |
| STEP header parse (Level 1) | ✓ | ✓ |
| STEP tessellation (gmsh OCC) | ✗ (libGLU absent) | ✓ |
| STEP Level 2 B-Rep (pythonocc) | ✗ (not installed) | ✓ (partial — OCCTBridge stub) |
| IGES tessellation (gmsh OCC) | ✗ (libGLU absent) | ✓ |
| Feature recognition (HOLE/PLANAR_FACE) | ✗ | ✓ |
| Body count, face count | ✗ | ✓ |
| OCR (tesseract) | ✗ | ✓ (optional) |

---

## render.yaml Changes

```diff
- env: python
- nativePackages:
-   - libglu1-mesa
- buildCommand: cd frontend/app && npm ci && npm run build && cd ../.. && pip install .
- startCommand: uvicorn backend.api.app:app --host 0.0.0.0 --port $PORT
+ env: docker
+ dockerfilePath: ./Dockerfile
+ dockerContext: .
```

All `envVars` entries are preserved unchanged.

---

## Security

- Container runs as non-root `appuser` (UID from `useradd --system`)
- No credentials or secrets baked into the image
- `.dockerignore` excludes `.env*`, `data/*.db`, and large sample CAD files
- Build context does not contain Windows-local paths

---

## Resource Classification

The Docker image with `pythonocc-core` and `gmsh` is approximately 1.5–2 GB uncompressed.
Render Free tier (512 MB RAM) may experience memory pressure during large STEP file tessellation.

**RENDER_RESOURCE_CLASSIFICATION: FREE_TIER_CONSTRAINED**

Recommendation: Upgrade to Render Starter ($7/month, 512 MB guaranteed, no sleep) or
Standard ($25/month, 2 GB) for production CAD workloads.

---

## Known Limitations in Docker Deployment

- **OCCTBridge (Stage 4C-b):** `pythonocc-core` is installed and Level 2 reads shapes, but
  the full B-Rep → CanonicalGeometry/CanonicalTopology mapping is marked PARTIAL (deferred).
  Shape count and OCC entity refs are populated; full surface/topology extraction requires
  the OCCTBridge implementation (future work).

- **SQLite persistence:** Render Free tier uses ephemeral disk. Workflow history and
  manufacturing plans are lost on each deployment. Use Render Disks or external Postgres
  for persistent state.

- **Image build time:** Full Docker build (Node 22 + Python 3.11 + pip + npm) takes
  approximately 5–10 minutes on Render's build infrastructure.
