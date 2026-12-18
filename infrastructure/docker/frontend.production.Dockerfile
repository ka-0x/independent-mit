# Independent MIT — production frontend image (React build served by unprivileged nginx).
# Build context: project root
# The development image (frontend.Dockerfile) is unchanged.
FROM node:24-alpine AS build

# Production builds disable the public registration UI. Local development
# (Vite and the development Dockerfile) leaves this unset, so registration
# stays visible there.
ARG VITE_ALLOW_REGISTRATION=false
ENV VITE_ALLOW_REGISTRATION=${VITE_ALLOW_REGISTRATION}

WORKDIR /app/frontend
COPY frontend/package.json frontend/package-lock.json* ./
RUN npm ci --no-audit --no-fund || npm install --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

FROM nginxinc/nginx-unprivileged:1.29-alpine

COPY infrastructure/docker/nginx.production.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/frontend/dist /usr/share/nginx/html

EXPOSE 8080
CMD ["nginx", "-g", "daemon off;"]
