# =============================================================================
# MachiningPro AI — Production Docker Image
# MACHININGPRO_AI_RENDER_GMSH_NATIVE_LIBS_FIX_01
#
# Two-stage build:
#   Stage 1 (frontend-build): Node 22 — Vite/TypeScript SPA compilation
#   Stage 2 (runtime):        mambaorg/micromamba:2-debian12-slim
#
# Key dependencies:
#   libglu1-mesa              — gmsh: libGLU.so.1
#   libgl1                    — gmsh: libGL.so.1 (pulled in by libglu1-mesa)
#   libgomp1                  — OpenMP for OCC parallel mesh operations
#   libx11-6                  — gmsh/FLTK: libX11.so.6
#   libxcursor1               — gmsh/FLTK: libXcursor.so.1
#   libxext6                  — gmsh/FLTK: libXext.so.6
#   libxfixes3                — gmsh/FLTK: libXfixes.so.3
#   libxft2                   — gmsh/FLTK: libXft.so.2
#   libxinerama1              — gmsh/FLTK: libXinerama.so.1
#   libxrender1               — gmsh/FLTK: libXrender.so.1
#   libfontconfig1            — gmsh/FLTK: libfontconfig.so.1
#   tesseract-ocr             — OCR binary (optional in app logic)
#   pythonocc-core 8.0.1.2    — conda-forge OpenCASCADE Python bindings
#   gmsh==4.15.2              — STEP/IGES tessellation via bundled OCC backend
#
# gmsh DT_NEEDED audit performed on libgmsh.so.4.15 (manylinux_2_24_x86_64):
#   20 NEEDED entries; X11/GL/font entries require explicit Debian packages.
#   pythonocc-core has no PyPI wheel; conda-forge is the only supported channel.
# =============================================================================

# -----------------------------------------------------------------------------
# Stage 1: Frontend build (Node 22)
# -----------------------------------------------------------------------------
FROM node:22-slim AS frontend-build

WORKDIR /build

COPY frontend/app/package.json frontend/app/package-lock.json ./frontend/app/
RUN cd frontend/app && npm ci

COPY frontend/app/ ./frontend/app/
RUN cd frontend/app && npm run build

# -----------------------------------------------------------------------------
# Stage 2: Python CAD runtime (conda-forge / micromamba)
# -----------------------------------------------------------------------------
FROM mambaorg/micromamba:2-debian12-slim AS runtime

USER root

# System libraries required by gmsh 4.15.2 (libgmsh.so.4.15 DT_NEEDED audit):
#   X11/FLTK:    libx11-6 libxcursor1 libxext6 libxfixes3 libxft2 libxinerama1 libxrender1
#   Font:        libfontconfig1
#   OpenGL:      libglu1-mesa (libGLU.so.1 + pulls libgl1 for libGL.so.1)
#   OpenMP:      libgomp1
#   OCR:         tesseract-ocr (optional in app logic; never blocks startup)
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        libglu1-mesa \
        libgomp1 \
        libx11-6 \
        libxcursor1 \
        libxext6 \
        libxfixes3 \
        libxft2 \
        libxinerama1 \
        libxrender1 \
        libfontconfig1 \
        tesseract-ocr \
    && rm -rf /var/lib/apt/lists/*

# Install Python 3.12 + pythonocc-core 8.0.1.2 from conda-forge
RUN micromamba install -y -n base -c conda-forge \
        "python=3.12" \
        "pythonocc-core=8.0.1.2" \
    && micromamba clean --all --yes

# Put conda bin on PATH: single Python runtime for pip, uvicorn, and all deps
ENV PATH="/opt/conda/bin:${PATH}"

WORKDIR /app

# Install project Python dependencies (gmsh, fastapi, etc.) into the conda env
COPY pyproject.toml README.md ./
COPY backend/ ./backend/
RUN pip install --no-cache-dir .

# PYTHONPATH: load backend module from /app, not from site-packages copy
ENV PYTHONPATH=/app

# --- Native library gate ---
# ldd the gmsh shared library; fail the build if any entry is "not found"
RUN ldd /opt/conda/lib/libgmsh.so.4.15 \
    | grep "not found" \
    && { echo "GMSH_LDD_MISSING: see above"; exit 1; } \
    || echo "GMSH_LDD_CLEAN=PASS"

# --- Build-time import validation ---
RUN python -c "\
from OCC.Core.STEPControl import STEPControl_Reader; \
from OCC.Core.IGESControl import IGESControl_Reader; \
from OCC.Core.BRep import BRep_Tool; \
print('PYTHONOCC_OK')"
RUN python -c "import gmsh; print(gmsh.__version__)"
RUN python -c "\
import gmsh; \
gmsh.initialize(['-v', '0']); \
gmsh.model.add('test'); \
gmsh.clear(); \
print('GMSH_HEADLESS_OK')"

# Copy pre-built frontend assets from Stage 1
COPY --from=frontend-build /build/frontend/dist ./frontend/dist

# Data directory for SQLite databases
RUN mkdir -p /app/data

# Non-root user for container security
RUN useradd --system --no-create-home --shell /bin/false appuser \
    && chown -R appuser:appuser /app

USER appuser

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=120s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:${PORT:-10000}/api/health')" || exit 1

# Start command — PORT is injected by Render at runtime
CMD ["sh", "-c", "uvicorn backend.api.app:app --host 0.0.0.0 --port ${PORT:-10000}"]
