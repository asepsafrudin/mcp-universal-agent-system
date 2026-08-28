# TASK-040: OpenHands Service Registry

Generated: `date`

## Core Services

| Service | Base URL | Health Endpoint | Auth Mode | Description |
|---------|----------|-----------------|-----------|-------------|
| mcp_sse | http://localhost:8001 | /health | X-API-Key | MCP SSE Server |
| knowledge_admin | http://localhost:8002 | /health | None | Knowledge Admin Dashboard |
| whatsapp | http://localhost:9090 | /status | Bearer Token | WhatsApp Gateway (waha) |
| telegram | http://localhost:8080 | /health | Bot Token | Telegram Bot |
| postgres_knowledge | localhost:5432 | N/A | DATABASE_URL | PostgreSQL Knowledge DB |
| redis_cache | localhost:6379 | N/A | REDIS_URL | Redis Cache/Queue |
| admin_ui | http://localhost:8000/admin | /admin/health | X-API-Key | Admin UI Controller |
| scheduler | systemd:mcp-unified.service | /scheduler/status | Internal | MCP Scheduler |

## Usage Notes
- Reference TASK-039 ENV_CONTEXT.md for runtime vars
- URLs normalized untuk localhost dev environment
- Production: Ganti dengan Kubernetes service names

## MCP Tool Reference
```
use_mcp_tool(server_name=\"mcp-unified\", tool_name=\"*\")
