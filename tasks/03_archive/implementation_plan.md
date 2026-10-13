# Implementation Plan – Modular MCP Upgrade

## Overview
Reference repository **multiple‑mcp‑server‑by‑kimi** provides a 5‑layer architecture with 8 independent servers using **SQLite + sqlite‑vec** for local‑first storage. This plan adapts that architecture to the current workspace (`/home/aseps/MCP`).

## Directory Layout
```
/home/aseps/MCP/
├── servers/
│   ├── orchestrator/
│   ├── decision/
│   ├── core/
│   ├── memory/
│   ├── knowledge/
│   ├── document/
│   ├── skills/
│   └── bridge/
├── shared/
├── config/
├── scripts/
├── tasks/01_active/   <-- implementation plan lives here
└── docs/09-proposals/proposal_modular_mcp.md
```

## Phase‑wise Implementation (9 Phases)
| Phase | Focus | Duration | Key Deliverables |
|------|-------|----------|-----------------|
| **1️⃣ Foundation & Shared Infra** | `shared/`, `config/`, `data/`, `Makefile` | Week 1 | Config loader, Ollama embedding client, Redis cache, base Makefile |
| **2️⃣ Core Server** | Filesystem & shell tools, security, web utils, health endpoint | Weeks 1‑2 | `servers/core/main.py` with auto‑discovery registry |
| **3️⃣ Memory Server** | Migrate PostgreSQL → SQLite + sqlite‑vec, `memories` schema, embedding client | Week 2 | `servers/memory` with `memory_save`, `memory_search`, `memory_list`, `memory_delete` |
| **4️⃣ Knowledge Server** | File indexing, hybrid semantic/keyword search, incremental sync | Weeks 2‑3 | `servers/knowledge` with `knowledge_index`, `knowledge_search`, `knowledge_reindex` |
| **5️⃣ Skills Server** | Skill registry & semantic recall | Week 3 | `servers/skills` with CRUD tools (`skill_register`, `skill_recall`, …) |
| **6️⃣ Document Server** | PP‑StructureV3 OCR pipeline, PDF handling | Weeks 3‑4 | `servers/document` with `ocr_extract_text`, `ocr_parse_document` |
| **7️⃣ Bridge Server** | Gmail, Telegram, Gemini, Vision, MikroTik adapters | Week 4 | `servers/bridge` exposing credential‑managed APIs |
| **8️⃣ Decision & Orchestrator** | SemIf decision routing, MAF orchestrator for task graph, SSE inter‑service communication | Weeks 4‑5 | `servers/decision` & `servers/orchestrator` with `/health` endpoints |
| **9️⃣ Deployment & Dev Experience** | Docker‑Compose, helper scripts, universal editor configs, CI/CD test suite | Week 5 | Full‑stack dev environment, automated tests, documentation |

## Risks & Mitigations
- **SQLite concurrency** – enable WAL mode, use connection pooling.
- **Ollama availability** – health‑check before server start; fallback to remote embeddings.
- **Data migration** – write one‑off migration scripts, keep PostgreSQL backup.
- **Breaking changes** – provide compatibility shim in each server and migrate agents gradually.

## Deliverables
- Complete `servers/` hierarchy with health endpoints.
- Updated `Makefile` and `docker‑compose.yml`.
- CI pipeline (pytest, ruff, mypy) integrated.
- Documentation updates (`ARCHITECTURE.md`, `MEMORY.md`, `KNOWLEDGE.md`, `SKILLS.md`, `SECURITY.md`, `DEPLOYMENT.md`).
- This implementation plan file stored at `tasks/01_active/implementation_plan.md`.

---
*Prepared by Antigravity Agent, based on the junior‑analyst report and the reference multi‑MCP repository.*
