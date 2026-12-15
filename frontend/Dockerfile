FROM node:20-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY . .
RUN npm run build

FROM nginx:1.27-alpine
ENV PORT=80 BACKEND_UPSTREAM=backend:8000
COPY --from=build /app/dist /usr/share/nginx/html
COPY nginx.conf.template /etc/nginx/templates/default.conf.template
ENV NGINX_ENVSUBST_FILTER="^(PORT|BACKEND_UPSTREAM)$"
EXPOSE 80
HEALTHCHECK --interval=20s --timeout=5s --retries=5 CMD wget -q --spider http://127.0.0.1:${PORT}/ || exit 1
CMD ["nginx", "-g", "daemon off;"]
