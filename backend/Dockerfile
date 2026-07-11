# =============================================================================
# backend/Dockerfile — FastAPI + ML Model Container
# =============================================================================
#
# WHAT IS A DOCKERFILE?
#   A Dockerfile is a recipe for building a Docker image.
#   An image is a lightweight, self-contained filesystem snapshot that includes:
#     - The operating system layer (python:3.11-slim = minimal Debian)
#     - Python runtime
#     - All installed packages (from requirements.txt)
#     - Your application code
#
#   When you run `docker-compose up`, Docker builds this image once and then
#   launches a container from it. The container is an isolated running instance
#   of that image — like a mini virtual machine but much lighter.
#
# WHY python:3.11-slim?
#   The "slim" variant strips out compilers, documentation, and other tools
#   that are not needed at runtime. This makes the image significantly smaller
#   (≈150 MB vs ≈900 MB for the full image), which means:
#     - Faster image pulls from Docker Hub (less to download)
#     - Smaller attack surface (fewer installed tools)
#     - Faster container startup
# =============================================================================

# Base image: Python 3.11 minimal Debian
FROM python:3.11-slim

# WORKDIR sets the working directory INSIDE the container for all subsequent
# RUN, COPY, CMD instructions. Creates the directory if it doesn't exist.
# Every file path below is relative to /app inside the container.
WORKDIR /app

# ── STEP 1: Copy requirements and install dependencies ──────────────────────
#
# WHY COPY requirements.txt BEFORE the source code?
#   Docker builds images in layers. Each instruction creates a new layer.
#   Layers are CACHED — if a layer hasn't changed, Docker reuses the cached
#   version instead of rebuilding it.
#
#   If we copied all source files first, then requirements.txt, any code
#   change would invalidate the pip install layer and force re-downloading
#   all packages from scratch (slow — can take minutes).
#
#   By copying requirements.txt first and running pip install BEFORE copying
#   source code, the pip layer is only rebuilt when requirements.txt changes.
#   Code changes leave the pip layer untouched → much faster rebuilds.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
#
# --no-cache-dir: Don't store pip's download cache inside the image.
# We don't need the cache after install, so this saves image disk space.

# ── STEP 2: Copy application code ───────────────────────────────────────────
#
# We copy ml/ and backend/ separately from other files.
# This means:
#   - ml/models/ (trained model artifacts) can be mounted as a volume
#     so the container uses the latest model without rebuilding
#   - Only the directories the app actually needs are included
#     (no frontend/, no notebooks/, no .env)
COPY ml/ ./ml/
COPY backend/ ./backend/

# ── STEP 3: Expose the port ──────────────────────────────────────────────────
#
# EXPOSE documents which port this container listens on.
# It does NOT actually open the port — that's done in docker-compose.yml
# with the "ports" mapping. EXPOSE is documentation + convention.
EXPOSE 8000

# ── STEP 4: Start the server ─────────────────────────────────────────────────
#
# CMD is the command that runs when the container starts.
# Using JSON array format (exec form) is preferred over shell form because:
#   - The process runs directly (PID 1), not wrapped in a shell
#   - Docker's SIGTERM shutdown signal reaches the process directly
#     for graceful shutdown (finishing in-flight requests before stopping)
#
# We bind to 0.0.0.0 (all interfaces) so the container accepts traffic
# from Docker's internal network, not just localhost.
# Inside Docker, processes binding to 127.0.0.1 are invisible to other containers.
CMD ["uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000"]
