#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="/home/aseps/MCP"
ENV_FILE="$REPO_ROOT/config/env/.env.librechat"
YAML_FILE="$REPO_ROOT/services/librechat/librechat.yaml"
MONGO_DATA="$REPO_ROOT/storage/librechat/mongo"
PGVECTOR_DATA="$REPO_ROOT/storage/librechat/pgvector"
SEARXNG_DATA="$REPO_ROOT/storage/librechat/searxng"
SEARXNG_SETTINGS="$REPO_ROOT/services/librechat/searxng/settings.yml"

if [[ ! -f "$ENV_FILE" ]]; then
  echo "File environment tidak ditemukan: $ENV_FILE" >&2
  exit 1
fi

mkdir -p "$MONGO_DATA" "$PGVECTOR_DATA" "$SEARXNG_DATA"

set -a
# shellcheck disable=SC1090
source "$ENV_FILE"
set +a

# Jalankan MongoDB internal (:27017 bind 127.0.0.1) khusus store sesi/chat LibreChat
# (Fallback dari FerretDB v1.24.2 karena belum mendukung TTL index expireAfterSeconds LibreChat v0.8.8)
docker rm -f satria-librechat-ferretdb satria-librechat-mongo >/dev/null 2>&1 || true
docker run -d \
  --name satria-librechat-mongo \
  --restart unless-stopped \
  --network host \
  -v "$MONGO_DATA:/data/db" \
  mongo:7 --bind_ip 127.0.0.1 --port 27017 >/dev/null

# Jalankan pgvector khusus LibreChat RAG (:5434 bind 127.0.0.1)
docker rm -f satria-librechat-pgvector >/dev/null 2>&1 || true
docker run -d \
  --name satria-librechat-pgvector \
  --restart unless-stopped \
  --network host \
  -e "POSTGRES_DB=${POSTGRES_DB:-librechat_rag}" \
  -e "POSTGRES_USER=${POSTGRES_USER:-librechat_rag}" \
  -e "POSTGRES_PASSWORD=${POSTGRES_PASSWORD}" \
  -v "$PGVECTOR_DATA:/var/lib/postgresql/data" \
  pgvector/pgvector:pg16 -c listen_addresses=127.0.0.1 -c port=5434 >/dev/null

for _ in $(seq 1 30); do
  if docker exec satria-librechat-pgvector pg_isready -h 127.0.0.1 -p 5434 -U "${POSTGRES_USER:-librechat_rag}" >/dev/null 2>&1; then
    break
  fi
  sleep 1
done

# Jalankan LibreChat RAG API (:8109 bind 127.0.0.1) terhubung ke pgvector (:5434) & Ollama (:11434)
docker rm -f satria-librechat-rag >/dev/null 2>&1 || true
docker run -d \
  --name satria-librechat-rag \
  --restart unless-stopped \
  --network host \
  --env-file "$ENV_FILE" \
  ghcr.io/danny-avila/librechat-rag-api-dev-lite:latest >/dev/null

# Jalankan SearXNG internal (:8080 bind 127.0.0.1) untuk Global Web Search LibreChat
docker rm -f satria-librechat-searxng >/dev/null 2>&1 || true
docker run -d \
  --name satria-librechat-searxng \
  --restart unless-stopped \
  -p "127.0.0.1:8080:8080" \
  -e "SEARXNG_SECRET=${SEARXNG_SECRET_KEY}" \
  -e "SEARXNG_SETTINGS_PATH=/etc/searxng/settings.yml" \
  -v "$SEARXNG_SETTINGS:/etc/searxng/settings.yml:ro" \
  -v "$SEARXNG_DATA:/var/cache/searxng" \
  docker.io/searxng/searxng:latest >/dev/null

for _ in $(seq 1 30); do
  if curl -fsS "http://127.0.0.1:8080/healthz" >/dev/null 2>&1 || curl -fsS "http://127.0.0.1:8080/search?q=test&format=json" >/dev/null 2>&1; then
    break
  fi
  sleep 1
done

# Jalankan LibreChat (:3080) terhubung ke MongoDB (:27017), Ollama (:11434), SearXNG (:8080), dan satria-mcp (:8107)
docker rm -f satria-librechat-web >/dev/null 2>&1 || true
docker run -d \
  --name satria-librechat-web \
  --restart unless-stopped \
  --network host \
  --env-file "$ENV_FILE" \
  -e "HOST=127.0.0.1" \
  -e "PORT=3080" \
  -e "CONFIG_PATH=/app/librechat.yaml" \
  -e "APP_TITLE=Satria AI" \
  -e "CUSTOM_FOOTER=Satria AI — Belum punya API Key atau butuh tambahan saldo kredit? Kunjungi [Pusat Transaksi & Billing](https://satria.supd2.net/billing)" \
  -v "$YAML_FILE:/app/librechat.yaml:ro" \
  -v "$REPO_ROOT/services/librechat/custom-assets/logo.svg:/app/client/dist/assets/logo.svg:ro" \
  -v "$REPO_ROOT/services/librechat/custom-assets/favicon-32x32.png:/app/client/dist/assets/favicon-32x32.png:ro" \
  -v "$REPO_ROOT/services/librechat/custom-assets/favicon-16x16.png:/app/client/dist/assets/favicon-16x16.png:ro" \
  -v "$REPO_ROOT/services/librechat/custom-assets/apple-touch-icon-180x180.png:/app/client/dist/assets/apple-touch-icon-180x180.png:ro" \
  -v "$REPO_ROOT/services/librechat/custom-assets/icon-192x192.png:/app/client/dist/assets/icon-192x192.png:ro" \
  -v "$REPO_ROOT/services/librechat/custom-assets/satria-brand.svg:/app/client/dist/assets/satria-brand.svg:ro" \
  -v "$REPO_ROOT/services/librechat/custom-assets/satria-riset.svg:/app/client/dist/assets/satria-riset.svg:ro" \
  -v "$REPO_ROOT/services/librechat/custom-assets/satria-naskah.svg:/app/client/dist/assets/satria-naskah.svg:ro" \
  -v "$REPO_ROOT/services/librechat/custom-assets/satria-audit.svg:/app/client/dist/assets/satria-audit.svg:ro" \
  -v "$REPO_ROOT/services/librechat/custom-assets/satria-build.svg:/app/client/dist/assets/satria-build.svg:ro" \
  -v "$REPO_ROOT/services/librechat/custom-assets/ula-loket.svg:/app/client/dist/assets/ula-loket.svg:ro" \
  -v "$REPO_ROOT/storage/librechat/images:/app/client/public/images" \
  -v "$REPO_ROOT/storage/librechat/uploads:/app/uploads" \
  -v "$REPO_ROOT/logs/librechat:/app/api/logs" \
  satria-librechat-web:v0.8.9-interactive-form >/dev/null

echo "MongoDB (:27017), pgvector (:5434), RAG API (:8109), SearXNG (:8080), dan LibreChat (:3080) telah dijalankan."
