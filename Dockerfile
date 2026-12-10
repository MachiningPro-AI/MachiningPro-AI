# =============================================================================
# MachiningPro AI — Production Docker Image
# BETA11_RENDER_FULL_CAD_KERNEL_DOCKER_01
#
# Two-stage build:
#   Stage 1 (frontend-build): Node 22 — Vite/TypeScript SPA compilation
#   Stage 2 (runtime):        Python 3.11-slim — FastAPI + gmsh + pythonocc-core
#
# Key dependencies:
#   libglu1-mesa   — gmsh OpenGL tessellation (libGLU.so.1)
#   libgomp1       — OpenMP, used by OpenCASCADE for parallel mesh operations
#   tesseract-ocr  — OCR (pytesseract binary; optional in app logic)
#   pythonocc-core — OpenCASCADE Python bindings for STEP/IGES B-Rep (Level 2)
#   gmsh==4.15.2   — STEP/IGES tessellation via bundled OCC backend
#
# Runtime environment variable:
#   PORT — injected by Render at startup; defaults to 10000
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
# Stage 2: Python CAD runtime (Python 3.11-slim / Debian Bookworm)
# -----------------------------------------------------------------------------
FROM python:3.11-slim AS runtime

# System libraries
#   libglu1-mesa  : gmsh requires libGLU.so.1 for 3D tessellation
#   libgomp1      : OpenMP used by OCCT for parallel B-Rep operations
#   tesseract-ocr : OCR binary for pytesseract (optional in app; never blocks startup)
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        libglu1-mesa \
        libgomp1 \
        tesseract-ocr \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install Python dependencies
#   Step 1: copy project manifest and install declared dependencies + app package
#   Step 2: install pythonocc-core (OpenCASCADE Python bindings, STEP Level 2)
COPY pyproject.toml README.md ./
COPY backend/ ./backend/
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir . \
    && pip install --no-cache-dir "pythonocc-core>=7.8.0,<8"

# Ensure the backend module is loaded from /app (project layout),
# not from the site-packages copy, so app.py resolves frontend/dist correctly.
ENV PYTHONPATH=/app

# Copy pre-built frontend assets from Stage 1
# Target: /app/frontend/dist — matches app.py path resolution
COPY --from=frontend-build /build/frontend/dist ./frontend/dist

# Non-root user for container security
RUN useradd --system --no-create-home --shell /bin/false appuser \
    && mkdir -p /app/data \
    && chown -R appuser:appuser /app

USER appuser

# Health check (Render also uses healthCheckPath in render.yaml)
HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:${PORT:-10000}/api/health')" || exit 1

# Start command — PORT is injected by Render at runtime
CMD ["sh", "-c", "uvicorn backend.api.app:app --host 0.0.0.0 --port ${PORT:-10000}"]
