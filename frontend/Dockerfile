# Build stage: Node, node_modules and the sources are only needed to produce
# dist/, and are discarded with this stage.
FROM node:24-alpine AS build
WORKDIR /app
# Dependencies before the code, so this layer is cached between code changes.
# npm ci installs exactly what the lockfile pins, and fails if it is out of sync.
COPY package*.json ./
RUN npm ci
COPY . .
RUN npm run build

# Final stage: only the static build. The unprivileged image runs nginx as a
# non-root user, which is why it listens on 8080 instead of 80.
FROM nginxinc/nginx-unprivileged:alpine
COPY --from=build /app/dist /usr/share/nginx/html
COPY nginx.conf /etc/nginx/conf.d/default.conf

EXPOSE 8080
