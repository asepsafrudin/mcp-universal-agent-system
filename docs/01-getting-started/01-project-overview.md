# 01-project-overview — Gambaran Besar MCP Unified Hub

> Hub ini menyatukan server MCP modular, layanan aplikasi, dan storage bersama tanpa menjadikan semuanya satu daemon.

---

## 🎯 Visi

Menjadikan **MCP Unified** sebagai infrastruktur tunggal yang memungkinkan AI Agent mana pun (Cursor, OpenHands, CrewAI, dll) untuk memiliki:
1.  **Shared Memory**: Konteks yang tidak hilang antar sesi.
2.  **Universal Tools**: Akses ke seluruh kapabilitas sistem melalui satu protokol.
3.  **Portability**: Kemudahan berpindah folder atau proyek tanpa kehilangan pengetahuan.

---

## 🏗️ Komponen Utama

Stack MCP aktif berada di [`servers/`](../../servers/), terdiri dari 11 server domain
yang didaftarkan pada [`config/modular-servers.json`](../../config/modular-servers.json).
IDE menjalankannya melalui stdio dengan `servers.stdio_runner` sesuai [`.mcp.json`](../../.mcp.json).
HTTP persisten hanya dipakai untuk konsumen service-to-service terdaftar; Office,
ULA, dan Legal juga menyediakan SSE. Tidak semua server harus aktif sebagai daemon.

Aplikasi dan integrasi berada terpisah di `services/`; `core/` dan `deployments/`
adalah submodule yang dikelola sebagai repositori terpisah. Monolit MCP lama
`core/mcp-unified` pada port `:8000` telah dipensiunkan (TASK-314, 25 November 2026).

📖 **Informasi Teknis Mendalam**:
- [**Arsitektur Sistem**](../02-architecture/01-system-overview.md)
- [**Ikhtisar stack MCP aktif**](../generated/mcp-stack.md)
- [**Alur developer dan menjalankan server**](../02-architecture/26-alur-developer-satu-jalur.md)
- [**Manajemen Database**](../06-database/01-schema-architecture.md)

---

## 🧠 Filosofi Kerja

- **Autonomous yet Controlled**: Agent memiliki kebebasan mengeksekusi task, namun dibatasi oleh `Security Whitelist` dan `Dependency Rules`.
- **Documentation as Code**: Dokumentasi dalam folder `docs/` adalah "Source of Truth" yang harus selalu sinkron dengan kenyataan teknis.
- **Audit-Ready**: Setiap aksi agent dicatat dalam log dan database untuk audit dan perbaikan berkelanjutan.

---

---

*Terakhir Diperbarui: 2026-12-10*
