# 🌌 MCP Unified Hub

> **The Universal Intelligence Orchestrator**
> Sebuah infrastruktur AI Agent terpusat yang mengintegrasikan Memori Jangka Panjang (LTM), Otomatisasi Alur Kerja, dan Layanan MCP dalam satu ekosistem yang kohesif.

---

## 🏗️ Arsitektur Hub & Submodule

Sistem ini menggunakan arsitektur **Hub & Submodule** untuk manajemen repositori yang efisien dan modular:

- **`core/mcp-unified/`**: Inti dari layanan MCP Server (SSE & Stdio).
- **`deployments/`**: Tempat hosting infrastruktur & layanan eksternal (Vane, WAHA, Serena, Database).
- **`suite/`**: Paket aplikasi administratif dan pengolahan dokumen.
- **`memory/`**: Basis pengetahuan dan pipeline distilasi memori.
- **`scripts/`**: Kumpulan alat operasional dan pemeliharaan.

---

## 🚀 Perintah Cepat (Quick Start)

Gunakan script `./manage_repos.sh` untuk mengelola seluruh ekosistem:

```bash
# Sinkronisasi seluruh repositori
./manage_repos.sh pull

# Cek kesehatan sistem
bash scripts/mcp_health_check.sh

# Jalankan audit kebersihan workspace
python3 scripts/workspace_hygiene_audit.py
```

---

## 🛡️ Aturan Operasional Agent

Setiap AI Agent yang bekerja di repositori ini **WAJIB** mengikuti:
1. **Blackbox Protocol**: Memahami, merencanakan, mengeksekusi, dan memvalidasi secara bertahap.
2. **Workspace Hygiene**: Tidak meninggalkan residu di root. Simpan file di folder yang sesuai.
3. **Namespace Isolation**: Selalu gunakan parameter `namespace` dalam setiap operasi memori.

📖 **Detail Lengkap**: [docs/00-meta/02-agent-operational-rules.md](docs/00-meta/02-agent-operational-rules.md)

---

## 📚 Dokumentasi Terpusat

Seluruh panduan teknis, arsitektur, dan SOP tersedia di folder **[`docs/`](./docs/README.md)**.

---
*Versi: 2.5 | Terakhir Diperbarui: 2026-05-11*
