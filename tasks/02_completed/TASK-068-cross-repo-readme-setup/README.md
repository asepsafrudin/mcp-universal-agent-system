# TASK-068: Cross-Repo README + Setup Script (Opsi 4)

**Dibuat:** 2026-07-09
**Status:** 🟢 COMPLETED
**Priority:** MEDIUM (dokumentasi monorepo)
**Assignee:** 🤖 Cline Agent (Cline IDE)

---

## 🎯 Tujuan

Dokumentasikan struktur monorepo hub + submodules, dan sediakan setup script verifikasi.

## 🏗️ Struktur Monorepo (aktual 2026-07-09)

```
mcp-universal-agent-system (hub, branch: initial-hub)
├── core/                    → submodule: mcp-core-unified
│   ├── mcp-unified/         → MCP server, knowledge, agents
│   └── shared/
├── deployments/             → submodule: mcp-service-connectors
│   └── services/            → Vane, WAHA, Serena, DB infra
├── services/                → in-hub services
│   ├── ai-orchestrator/     → LangGraph + tools (KB PUU, LTM, contacts)
│   ├── whatsapp-bot-ai/     → Baileys WhatsApp bot
│   ├── telegram-bot/
│   ├── doctr-worker/
│   └── xlsx-gdrive-workflow/
├── scripts/                 → ops scripts (manage_repos, setup_monorepo, health)
├── docs/                    → Source of Truth
├── tasks/                   → task control center
└── .gitmodules
```

### Submodules (`.gitmodules`)

| Path | Remote |
|------|--------|
| `core` | `https://github.com/asepsafrudin/mcp-core-unified.git` |
| `deployments` | `https://github.com/asepsafrudin/mcp-service-connectors.git` |

> Catatan: `suite/` dan `memory/` yang disebut di README lama **sudah dihapus** (TASK-060).

## 🔧 Deliverable

1. **`scripts/setup_monorepo.sh`** — verifikasi hub, submodule init, path, venv, env, service, DB, Ollama
2. **Update `README.md` root** — struktur monorepo akurat + quick start

## 📂 File

| File | Status |
|------|--------|
| `scripts/setup_monorepo.sh` | NEW |
| `README.md` | MODIFIED |

## 🚀 Quick Start

```bash
# Clone hub + submodules
git clone --recurse-submodules https://github.com/asepsafrudin/mcp-universal-agent-system.git
cd mcp-universal-agent-system

# Atau jika sudah clone tanpa --recurse-submodules:
git submodule update --init --recursive

# Verifikasi setup
bash scripts/setup_monorepo.sh

# Ops harian
bash scripts/manage_repos.sh status
bash scripts/manage_repos.sh pull
bash scripts/mcp_health_check.sh
```

---

*Status: 🟢 COMPLETED*
