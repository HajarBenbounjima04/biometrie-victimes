#!/bin/bash
echo "Test de la configuration Caddy..."
docker run --rm \
  -v "$(pwd)/proxy/Caddyfile:/etc/caddy/Caddyfile" \
  -v "$(pwd)/certs:/etc/caddy/certs:ro" \
  caddy:2.7 caddy validate --config /etc/caddy/Caddyfile
