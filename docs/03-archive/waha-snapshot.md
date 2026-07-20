# WAHA Configuration Snapshot

**Date Archived:** 2026-07-20
**Reason:** Migrating to Baileys as the primary WhatsApp engine. WAHA is kept as a fallback/archive.

## compose.yaml (`/home/aseps/MCP/deployments/services/waha/compose.yaml`)

```yaml
services:
  waha:
    image: devlikeapro/waha:latest
    container_name: waha
    ports:
      - "3000:3000"
    environment:
      - WHATSAPP_API_KEY=mcp_unified_secret # match .env
    volumes:
      - waha-data:/app/data
    restart: unless-stopped

volumes:
  waha-data:
    name: "waha-data"
```

## Status
Container `waha` is currently stopped and auto-restart has been disabled (`docker update --restart=no waha`).
