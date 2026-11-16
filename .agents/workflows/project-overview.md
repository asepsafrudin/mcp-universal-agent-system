---
description: Menyatukan kecerdasan agent melalui satu hub universal dan memori jangka panjang
---

# 01-project-overview — Gambaran Besar MCP Unified

> Menyatukan kecerdasan agent melalui satu hub universal dan memori jangka panjang.

## 🎯 Visi

Menjadikan **MCP Unified Hub** sebagai infrastruktur tunggal yang memungkinkan AI Agent mana pun (Cursor, Cline, Antigravity, Kimi, OpenHands) untuk memiliki:
1.  **Shared Memory**: Konteks episodik yang tidak hilang antar sesi (MemForge PostgreSQL + pgvector).
2.  **Universal Modular Tools**: Akses ke seluruh kapabilitas sistem melalui protokol MCP modular (`servers/` via `servers.stdio_runner`).
3.  **Portability & Resilience**: Kemudahan bekerja tanpa kehilangan pengetahuan melalui Tri-Tier Documentation Architecture (`docs/`) dan Task Lifecycle (`tasks/`).

## 🏗️ Komponen Utama

MCP Unified beroperasi dalam **4-Layer Architecture** (Agents, Skills, Tools, Core/Modular Servers) yang menjamin isolasi dan keamanan eksekusi.

📖 **Informasi Teknis Mendalam**:
- [**Arsitektur Sistem**](../../docs/02-architecture/system-overview.md)
- [**Peta Navigasi & Hierarki Tri-Tier**](../../docs/README.md)
- [**Katalog Tata Kelola Skrip**](../../scripts/README.md)
- [**Gerbang Pengetahuan Task**](../../tasks/README.md)

## 🧠 Filosofi Kerja

- **Autonomous yet Controlled**: Agent memiliki kebebasan mengeksekusi task, namun dibatasi oleh 8 Invariant Keselamatan (`AGENTS.md`).
- **Tiered Source of Truth**: Kode & tes (Tier 0) dan manifes mesin (Tier 1) memvalidasi kebenaran di atas prosa bebas.
- **Audit-Ready & Zero-Leakage**: Setiap aksi dicatat dalam log/git, dan namespace memori terisolasi ketat (`puu:{domain}:{agent}` atau `shared_*`).

## 🛣️ Peta Jalan (Roadmap)

1.  **Fase 1: Foundation** (Tool Registry & Basic I/O) ✅
2.  **Fase 2: Memory** (LTM & Vector Search Integration) ✅
3.  **Fase 3: Unified & Modular MCP v4.4** (Penyatuan Dualitas Modular Servers - TASK-310) ✅
4.  **Fase 4: Lifecycle-Driven Governance** (Scripts Taxonomy & Tri-Tier Docs - TASK-311/312) ✅
5.  **Fase 5: Scale, Observability & Hardening** (Status saat ini) 🚀

*Terakhir Diperbarui: 2026-11-16*
