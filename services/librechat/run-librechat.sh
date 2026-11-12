#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="/home/aseps/MCP"
ENV_FILE="$REPO_ROOT/config/env/.env.librechat"
YAML_FILE="$REPO_ROOT/services/librechat/librechat.yaml"
MONGO_DATA="$REPO_ROOT/storage/librechat/mongo"
PGVECTOR_DATA="$REPO_ROOT/storage/librechat/pgvector"

if [[ ! -f "$ENV_FILE" ]]; then
  echo "File environment tidak ditemukan: $ENV_FILE" >&2
  exit 1
fi

mkdir -p "$MONGO_DATA" "$PGVECTOR_DATA"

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

# Jalankan LibreChat (:3080) terhubung ke MongoDB (:27017), Ollama (:11434), dan satria-mcp (:8107)
docker rm -f satria-librechat-web >/dev/null 2>&1 || true
docker run -d \
  --name satria-librechat-web \
  --restart unless-stopped \
  --network host \
  --env-file "$ENV_FILE" \
  -e "HOST=127.0.0.1" \
  -e "PORT=3080" \
  -e "CONFIG_PATH=/app/librechat.yaml" \
  -e "CUSTOM_FOOTER=Satria AI — Belum punya API Key atau butuh tambahan saldo kredit? Kunjungi [Pusat Transaksi & Billing](https://satria.supd2.net/billing)" \
  -v "$YAML_FILE:/app/librechat.yaml:ro" \
  -v "$REPO_ROOT/storage/librechat/images:/app/client/public/images" \
  -v "$REPO_ROOT/storage/librechat/uploads:/app/uploads" \
  -v "$REPO_ROOT/logs/librechat:/app/api/logs" \
  ghcr.io/danny-avila/librechat-dev:latest >/dev/null

echo "MongoDB (:27017), pgvector (:5434), RAG API (:8109), dan LibreChat (:3080) telah dijalankan."
