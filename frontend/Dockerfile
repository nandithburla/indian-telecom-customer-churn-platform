# Frontend image, built in two stages.
# Stage 1 builds the React app. Stage 2 serves only the built files with Nginx,
# so the final image has no Node.js or source code inside it.
#   docker build -t churn-frontend ./frontend

# ---- Stage 1: build ----
FROM node:24-alpine AS build
WORKDIR /app

# Installs exact dependency versions from package-lock.json.
COPY package.json package-lock.json ./
RUN npm ci

# Copies the source and creates the production build in /app/dist.
COPY . .
RUN npm run build

# ---- Stage 2: serve ----
# Official unprivileged Nginx image: runs as non-root user 101 and listens on 8080.
# The project moved from "nginxinc/" to "nginx/" on Docker Hub at 1.30.6, so the old
# name stopped receiving updates. Pinned to the patched 1.30.8 stable release
# (fixes CVE-2026-113425, -121810, -123007, -123633 in nginx and CVE-2026-111497
# in brotli). The digest makes every build use exactly this tested image.
FROM nginx/nginx-unprivileged:1.30.8-alpine@sha256:637c35e46af7bc0dd3d3bcf7162e004e13ab3b370fde7cd416e2ac410b5a985a

# Installs the patched libxml2 (fixes 6 HIGH CVEs) that the base image does not yet include.
# Package installs need root, so we switch to root for this one step only,
# then go back to the unprivileged nginx user (UID 101) that runs the container.
USER root
RUN apk upgrade --no-cache libxml2
USER 101

# Our Nginx settings: serve the app and forward /api to the backend.
COPY nginx.conf /etc/nginx/conf.d/default.conf

# Only the built files are copied from stage 1.
COPY --from=build /app/dist /usr/share/nginx/html

EXPOSE 8080
