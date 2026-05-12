---
description: Menyatukan kecerdasan agent melalui satu hub universal dan memori jangka panjang
---

# 01-project-overview — Gambaran Besar MCP Unified

> Menyatukan kecerdasan agent melalui satu hub universal dan memori jangka panjang.

---

## 🎯 Visi

Menjadikan **MCP Unified** sebagai infrastruktur tunggal yang memungkinkan AI Agent mana pun (Cursor, OpenHands, CrewAI, dll) untuk memiliki:
1.  **Shared Memory**: Konteks yang tidak hilang antar sesi.
2.  **Universal Tools**: Akses ke seluruh kapabilitas sistem melalui satu protokol.
3.  **Portability**: Kemudahan berpindah folder atau proyek tanpa kehilangan pengetahuan.

---

## 🏗️ Komponen Utama

MCP Unified beroperasi dalam **4-Layer Architecture** (Agents, Skills, Tools, Core) yang menjamin isolasi dan keamanan eksekusi.

📖 **Informasi Teknis Mendalam**:
- [**Arsitektur Sistem**](../02-architecture/01-system-overview.md)
- [**Alur Data & RAG**](../02-architecture/02-data-flow.md)
- [**Manajemen Database**](../06-database/01-schema-architecture.md)

---

## 🧠 Filosofi Kerja

- **Autonomous yet Controlled**: Agent memiliki kebebasan mengeksekusi task, namun dibatasi oleh `Security Whitelist` dan `Dependency Rules`.
- **Documentation as Code**: Dokumentasi dalam folder `docs/` adalah "Source of Truth" yang harus selalu sinkron dengan kenyataan teknis.
- **Audit-Ready**: Setiap aksi agent dicatat dalam log dan database untuk audit dan perbaikan berkelanjutan.

---

## 🛣️ Peta Jalan (Roadmap)

1.  **Fase 1: Foundation** (Tool Registry & Basic I/O) ✅
2.  **Fase 2: Memory** (LTM & Vector Search Integration) ✅
3.  **Fase 3: Unified** (Konsolidasi ke mcp-unified) ✅
4.  **Fase 4: Observability & Hardening** (Status saat ini) 🚀
5.  **Fase 5: Scale & Auto-Discovery** (Future)

---

*Terakhir Diperbarui: 2026-04-21*
