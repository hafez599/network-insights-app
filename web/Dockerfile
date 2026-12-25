# This image already runs as a non-root user (UID 101)
FROM nginxinc/nginx-unprivileged:stable-alpine

# Kubernetes Service name by default; override it for local tests
ENV API_UPSTREAM=api:8000

COPY default.conf.template /etc/nginx/templates/
COPY index.html /usr/share/nginx/html/