# =============================================================================
# frontend/Dockerfile — React App Multi-Stage Build
# =============================================================================
#
# WHAT IS A MULTI-STAGE BUILD?
#   A multi-stage build uses multiple FROM instructions in one Dockerfile.
#   Each FROM starts a fresh image. You can COPY files FROM one stage INTO
#   the next, leaving behind everything else.
#
#   WHY DOES THIS MATTER?
#   Building a React app requires Node.js, npm, all devDependencies
#   (webpack, Babel, TypeScript, ESLint, etc.) — hundreds of MB of tools
#   that are ONLY needed during the build, not at runtime.
#
#   Without multi-stage:
#     Image = Node.js runtime + all dev tools + source code + built files
#     Size ≈ 800 MB+, security risk (unnecessary tools in production)
#
#   With multi-stage:
#     Stage 1 (builder): Node.js + dev tools → builds dist/ folder
#     Stage 2 (final):   nginx alpine → only the built static files
#     Size ≈ 25 MB, minimal attack surface, nothing but what nginx needs
#
#   The builder stage is DISCARDED after the build — it never ships.
#   Only the final nginx image is the actual container that runs.
# =============================================================================


# ══════════════════════════════════════════════════════════════════════════════
# STAGE 1: builder
# Purpose: Install dependencies and build the React production bundle
# ══════════════════════════════════════════════════════════════════════════════

# node:20-alpine: Node.js 20 LTS on Alpine Linux (tiny base, ~50 MB)
# "AS builder" names this stage so we can reference it in COPY --from=builder
FROM node:20-alpine AS builder

WORKDIR /app

# ── Layer caching trick (same as backend) ──
# Copy package files first so npm install layer is cached unless
# dependencies actually change — not on every code change.
COPY frontend/package*.json ./

# Install ALL dependencies (including devDependencies needed for the build)
RUN npm install

# Now copy the React source code
COPY frontend/ .

# Build the production bundle
# Vite outputs optimized, minified HTML/CSS/JS to the dist/ directory
# These are the ONLY files we need in the final container
RUN npm run build


# ══════════════════════════════════════════════════════════════════════════════
# STAGE 2: final production image
# Purpose: Serve the built React files with nginx
# Everything from Stage 1 (node_modules, source, build tools) is DISCARDED
# ══════════════════════════════════════════════════════════════════════════════

# nginx:alpine: the official nginx web server on Alpine (~7 MB total image base)
FROM nginx:alpine

# Copy ONLY the built static files from Stage 1's dist/ folder
# --from=builder references the named stage above
# /app/dist is where Vite put the built files in Stage 1
# /usr/share/nginx/html is where nginx serves static files from by default
COPY --from=builder /app/dist /usr/share/nginx/html

# Copy our custom nginx config to replace the default one
# This config adds the /api/ proxy rules to forward requests to FastAPI
COPY nginx.conf /etc/nginx/conf.d/default.conf

# nginx listens on port 80 by default
EXPOSE 80

# nginx:alpine's default CMD starts nginx in the foreground
# We don't need to override CMD — the base image handles it
