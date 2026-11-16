# PROJECT: SATRIA Bot & WhatsApp Baileys Assistant

**ID Proyek:** satria-bot  
**Tipe:** Conversational Agent & Notification Gateway  
**Status:** PRODUKSI AKTIF  
**Port Alokasi:**
- Port `3001`: `whatsapp-bot-ai` (Node.js Baileys Socket)
- Port `8105`: `satria-cognitive-webhook` (FastAPI Layer 5)
- Port `8107`: `satria-mcp` (Satria MCP Facade Server)

---

## 🏗️ Spesifikasi Arsitektur
- **Teknologi**: Node.js Baileys + Python Microsoft Agent Framework (MAF)
- **Shared Primitives**: `core/agent-framework/` (`channel_router.py`, `prompt_builder.py`)
- **Shared Storage**: `storage/whatsapp/` (Session credentials & logs)
- **MCP Scope yang Relevan**: `mcp-bridge`, `mcp-memory`, `mcp-core`

## 🛡️ Batasan & Invariant Proyek
1. Invariant Kepatuhan PDP: Nomor telepon dan identitas pengguna wajib dienkripsi/redacted di log.
2. Pengiriman naskah PDF keluar wajib melalui whitelist resmi (`TASK-301`).

---
*Akta Kelahiran Terstandarisasi The Factory Architecture*
