# Stage 1: Build the React + Vite application
FROM node:22-alpine AS builder

WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci

# Copy source and .env (if present) for Vite build-time configuration
COPY . .

# Optional build-time override via --build-arg or docker-compose build.args
ARG VITE_API_BASE_URL

RUN if [ -z "$VITE_API_BASE_URL" ]; then unset VITE_API_BASE_URL; fi && npm run build

# Stage 2: Serve static bundle with Nginx
FROM nginx:1.27-alpine

COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=builder /app/dist /usr/share/nginx/html

EXPOSE 80

CMD ["nginx", "-g", "daemon off;"]

