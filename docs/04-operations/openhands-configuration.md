# OpenHands MCP Integration — Configuration Reference

> Dokumentasi official environment variables dan konfigurasi untuk OpenHands SDK v1.15.0 integration di ekosistem MCP Unified.
> Sumber: `core/mcp-unified/plugins/oh_integration/config.py`

---

## 📋 Daftar Environment Variables

### 🔷 LLM Backend (WAJIB untuk real execution)

| Variable | Default | Required | Deskripsi |
|----------|---------|----------|-----------|
| `LLM_API_KEY` | `""` (kosong) | **WAJIB** | API key untuk model LLM (Anthropic, OpenAI, Gemini, dll) |
| `OPENHANDS_LLM_MODEL` | `anthropic/claude-sonnet-4-5-20250929` | **WAJIB** | Model ID dalam format `provider/model_name` (litellm format) |
| `LLM_API_BASE` | `None` | Opsional | Base URL untuk LLM provider kustom (self-hosted, Ollama, vLLM) |

**Contoh nilai:**

```bash
# Anthropic
export LLM_API_KEY="sk-ant-xxxxxxxx"
export OPENHANDS_LLM_MODEL="anthropic/claude-sonnet-4-5-20250929"

# OpenAI
export LLM_API_KEY="sk-proj-xxxxxxxx"
export OPENHANDS_LLM_MODEL="openai/gpt-4o"

# Gemini via OpenRouter
export LLM_API_KEY="sk-or-xxxxxxxx"
export OPENHANDS_LLM_MODEL="openrouter/google/gemini-2.0-flash-001"

# Ollama (self-hosted)
export LLM_API_KEY="ollama"  # any value works
export OPENHANDS_LLM_MODEL="ollama/qwen2.5-coder:7b"
export LLM_API_BASE="http://localhost:11434"
```

> **Catatan:** Format model menggunakan [litellm](https://docs.litellm.ai/docs/providers) convention: `provider/model_name`

---

### 🔷 Redis / Task Persistence

| Variable | Default | Required | Deskripsi |
|----------|---------|----------|-----------|
| `REDIS_URL` | `redis://localhost:6379/0` | **WAJIB** | Redis connection URL untuk task state |
| `OPENHANDS_REDIS_URL` | fallback ke `REDIS_URL` | Opsional | Redis URL spesifik untuk OpenHands |
| `OPENHANDS_REDIS_PREFIX` | `openhands:task:` | Opsional | Prefix key Redis untuk task state |

---

### 🔷 Workspace & Execution

| Variable | Default | Required | Deskripsi |
|----------|---------|----------|-----------|
| `OPENHANDS_WORKSPACE` | `/tmp/openhands_workspaces` | Opsional | Base directory untuk workspace task |
| `OPENHANDS_TIMEOUT` | `1800` (30 menit) | Opsional | Timeout per task dalam detik (min: 60) |
| `OPENHANDS_MAX_AGENTS` | `3` | Opsional | Max concurrent agent (min: 1) |
| `OPENHANDS_USE_SANDBOX` | `true` | Opsional | Gunakan Docker sandbox untuk isolasi (butuh Docker) |
| `OPENHANDS_SANDBOX_IMAGE` | `python:3.11-slim` | Opsional | Docker image untuk sandbox |

---

### 🔷 Logging & Debugging

| Variable | Default | Required | Deskripsi |
|----------|---------|----------|-----------|
| `OPENHANDS_DEBUG` | `false` | Opsional | Enable verbose logging untuk debugging |
| `LOG_LEVEL` | `INFO` | Opsional | Log level global (`DEBUG`, `INFO`, `WARNING`, `ERROR`) |

---

## 🚀 Quick Setup

### 1. Set LLM Credentials (WAJIB)

```bash
# Pilih salah satu provider

# === Anthropic (recommended) ===
export LLM_API_KEY="sk-ant-xxxxxxxx"
export OPENHANDS_LLM_MODEL="anthropic/claude-sonnet-4-5-20250929"

# === OpenAI ===
# export LLM_API_KEY="sk-proj-xxxxxxxx"
# export OPENHANDS_LLM_MODEL="openai/gpt-4o"

# === Gemini ===
# export LLM_API_KEY="xxxxxxxx"
# export OPENHANDS_LLM_MODEL="gemini/gemini-2.0-flash-001"
```

### 2. Start Redis (WAJIB untuk task persistence)

```bash
redis-server --daemonize yes
# atau via docker:
# docker run -d --name redis -p 6379:6379 redis:7
```

### 3. Set Environment di MCP Config

Tambahkan ke `blackbox_mcp_settings.json`:

```json
{
  "mcpServers": {
    "mcp-unified": {
      "command": "/home/aseps/MCP/.venv/bin/python3",
      "args": ["/home/aseps/MCP/mcp-unified/mcp_server.py"],
      "env": {
        "PYTHONPATH": "/home/aseps/MCP/mcp-unified",
        "MCP_SERVER_MODE": "true",
        "LLM_API_KEY": "sk-ant-xxxxxxxx",
        "OPENHANDS_LLM_MODEL": "anthropic/claude-sonnet-4-5-20250929",
        "REDIS_URL": "redis://localhost:6379/0",
        "OPENHANDS_WORKSPACE": "/tmp/openhands_workspaces",
        "OPENHANDS_USE_SANDBOX": "false",
        "LOG_LEVEL": "INFO"
      }
    }
  }
}
```

> **⚠️ Penting:** `command` HARUS menggunakan `/home/aseps/MCP/.venv/bin/python3` (bukan `python3` system) karena hanya di `.venv` SDK openhands terinstall. Lihat audit report untuk detail.

---

## 🔍 Verifikasi Setup

```bash
# 1. Cek Python path dan SDK
/home/aseps/MCP/.venv/bin/python3 -c "
from openhands.sdk import LLM, Agent, Conversation, Tool
print('SDK OK - siap digunakan')
"

# 2. Cek environment variables
echo "LLM_API_KEY=${LLM_API_KEY:0:10}..."
echo "OPENHANDS_LLM_MODEL=$OPENHANDS_LLM_MODEL"
echo "REDIS_URL=$REDIS_URL"

# 3. Test task submission via MCP
# Gunakan tool `run_coding_task` dari MCP unified
```

---

## 📚 Referensi Official

- [OpenHands SDK GitHub](https://github.com/OpenHands/software-agent-sdk)
- [OpenHands SDK Documentation](https://docs.openhands.dev/sdk)
- [litellm providers](https://docs.litellm.ai/docs/providers) — format model name
- [Redis Documentation](https://redis.io/docs/)

---

*Versi: 1.0 | Terakhir Diperbarui: 2026-05-11 | Berdasarkan OpenHands SDK v1.15.0*