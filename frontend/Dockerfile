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
# Nginx image that runs as a non-root user and listens on port 8080.
FROM nginxinc/nginx-unprivileged:stable-alpine

# Our Nginx settings: serve the app and forward /api to the backend.
COPY nginx.conf /etc/nginx/conf.d/default.conf

# Only the built files are copied from stage 1.
COPY --from=build /app/dist /usr/share/nginx/html

EXPOSE 8080
