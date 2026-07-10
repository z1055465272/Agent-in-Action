# ============================================================
# Stage 1: Build static site with MkDocs
# ============================================================
FROM python:3.11-slim AS builder

WORKDIR /app

# Install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy source and build
COPY . .
RUN mkdocs build

# ============================================================
# Stage 2: Serve with Nginx
# ============================================================
FROM nginx:alpine

# Copy built site
COPY --from=builder /app/site /usr/share/nginx/html

# Custom nginx config for SPA-friendly 404 handling
RUN echo 'server { \
    listen       3222; \
    server_name  localhost; \
    location / { \
        root   /usr/share/nginx/html; \
        index  index.html index.htm; \
        try_files $uri $uri/ =404; \
    } \
    error_page   500 502 503 504  /50x.html; \
    location = /50x.html { \
        root   /usr/share/nginx/html; \
    } \
}' > /etc/nginx/conf.d/default.conf

EXPOSE 3222

CMD ["nginx", "-g", "daemon off;"]
