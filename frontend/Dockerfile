# Frontend multi-stage build: build Vite React app, serve with nginx
FROM node:18-alpine AS builder

WORKDIR /app

# Install dependencies
COPY package.json package-lock.json* ./
RUN npm ci --silent --no-fund --no-audit || npm install --no-fund --no-audit

# Copy source and build
COPY . .
RUN npm run build

# Production image
FROM nginx:stable-alpine
LABEL org.opencontainers.image.source=""

# Remove default nginx index page
RUN rm -rf /usr/share/nginx/html/*

# Copy built assets
COPY --from=builder /app/dist /usr/share/nginx/html

# Custom nginx config for SPA fallback and API proxy
COPY nginx.conf /etc/nginx/conf.d/default.conf

EXPOSE 80

CMD ["nginx", "-g", "daemon off;"]
