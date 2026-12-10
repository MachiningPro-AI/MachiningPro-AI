# =============================================================================
# MachiningPro AI — Production Docker Image
# MACHININGPRO_AI_RENDER_DOCKER_PYTHONOCC_CONDA_FIX_01
#
# Two-stage build:
#   Stage 1 (frontend-build): Node 22 — Vite/TypeScript SPA compilation
#   Stage 2 (runtime):        mambaorg/micromamba — conda-forge CAD kernel
#
# Key dependencies:
#   libglu1-mesa              — gmsh OpenGL tessellation (libGLU.so.1)
#   libgomp1                  — OpenMP for OpenCASCADE parallel mesh operations
#   tesseract-ocr             — OCR binary (optional in app logic)
#   pythonocc-core 8.0.1.2    — conda-forge OpenCASCADE Python bindings
#   gmsh==4.15.2              — STEP/IGES tessellation via bundled OCC backend
#
# pythonocc-core has no PyPI wheel; conda-forge (micromamba) is the only
# supported distribution channel for linux-64.
# =============================================================================

# -----------------------------------------------------------------------------
# Stage 1: Frontend build (Node 22)
# -----------------------------------------------------------------------------
FROM node:22-slim AS frontend-build

WORKDIR /build

# Cache npm install layer: copy manifests first
COPY frontend/app/package.json frontend/app/package-lock.json ./frontend/app/
RUN cd frontend/app && npm ci

# Copy source and build (vite outDir: ../../frontend/dist → /build/frontend/dist)
COPY frontend/app/ ./frontend/app/
RUN cd frontend/app && npm run build

# -----------------------------------------------------------------------------
# Stage 2: Python CAD runtime (conda-forge / micromamba)
# -----------------------------------------------------------------------------
FROM mambaorg/micromamba:2-debian12-slim AS runtime

# System libraries (run as root before switching to conda user)
USER root
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        libglu1-mesa \
        libgomp1 \
        tesseract-ocr \
    && rm -rf /var/lib/apt/lists/*

# Install Python 3.12 + pythonocc-core 8.0.1.2 from conda-forge.
# conda-forge is the only supported channel for pythonocc-core on linux-64.
RUN micromamba install -y -n base -c conda-forge \
        "python=3.12" \
        "pythonocc-core=8.0.1.2" \
    && micromamba clean --all --yes

# Put conda bin on PATH so python, pip, uvicorn all resolve to the conda env.
# This is the single Python runtime — gmsh (pip) and pythonocc-core (conda)
# share the same Python 3.12 interpreter at /opt/conda/bin/python.
ENV PATH="/opt/conda/bin:${PATH}"

WORKDIR /app

# Install project Python dependencies into the conda Python environment.
# pythonocc-core is listed only as an optional extra in pyproject.toml
# ([cad-kernel]) so pip install . does NOT attempt to install it.
COPY pyproject.toml README.md ./
COPY backend/ ./backend/
RUN pip install --no-cache-dir .

# Ensure the backend module is loaded from /app (project layout),
# not from the site-packages copy, so app.py resolves frontend/dist correctly.
ENV PYTHONPATH=/app

# Copy pre-built frontend assets from Stage 1
# Target: /app/frontend/dist — matches app.py path resolution
COPY --from=frontend-build /build/frontend/dist ./frontend/dist

# Data directory for SQLite databases (created at runtime by the app)
RUN mkdir -p /app/data

# Non-root user for container security
RUN useradd --system --no-create-home --shell /bin/false appuser \
    && chown -R appuser:appuser /app

USER appuser

# Build-time import validation
RUN python -c "\
from OCC.Core.STEPControl import STEPControl_Reader; \
from OCC.Core.IGESControl import IGESControl_Reader; \
from OCC.Core.BRep import BRep_Tool; \
print('PYTHONOCC_OK')"
RUN python -c "import gmsh; print(gmsh.__version__)"

# Health check (Render also uses healthCheckPath in render.yaml)
HEALTHCHECK --interval=30s --timeout=10s --start-period=120s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:${PORT:-10000}/api/health')" || exit 1

# Start command — PORT is injected by Render at runtime
CMD ["sh", "-c", "uvicorn backend.api.app:app --host 0.0.0.0 --port ${PORT:-10000}"]
