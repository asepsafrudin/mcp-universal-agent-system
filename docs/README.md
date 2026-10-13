# 📚 Dokumentasi MCP Unified Server

> **Personal MCP Hub** — Infrastruktur agent terpusat yang bisa digunakan oleh agent manapun dari folder manapun tanpa setup ulang.

---

## 🗂️ Navigasi Dokumentasi

Dokumentasi ini diorganisir dengan numerik prefix untuk urutan logis pembacaan:

| Folder | Kategori | Deskripsi |
|--------|----------|-----------|
| [`00-meta/`](./00-meta/) | Meta | Aturan agent, standar dokumentasi, & SOP runner coding (MAF; OpenHands deprecated) |
| [`01-getting-started/`](./01-getting-started/) | Getting Started | Onboarding, setup, dan quick start |
| [`02-architecture/`](./02-architecture/) | Arsitektur | System design dan data flow |
| [`03-development/`](./03-development/) | Development | Panduan dev, backlog, dan riset |
| [`04-operations/`](./04-operations/) | Operasional | Deployment, security, dan maintenance |
| [`05-integrations/`](./05-integrations/) | Integrasi | Third-party (Telegram, Gemini, OCR) |
| [`06-database/`](./06-database/) | Database | Schema, LTM/RAG, dan SOP DB |
| [`09-proposals/`](./09-proposals/) | Proposals | Usulan fitur dan perubahan besar |
| [`99-archive/`](./99-archive/) | Arsip | Dokumentasi lama dan history |
| [`kanal-publik/`](./kanal-publik/) | Publikasi | Kanal publik (materi "keluar") & kebijakan internal-vs-publik |

---

## 🌐 Public Surface

Materi yang tampil ke pihak luar dikelola di **[`public/`](../public/)** (registry `manifest.json` + generator `scripts/publish_public.py`). Kebijakan & batas internal-vs-publik: [`kanal-publik/`](./kanal-publik/).

---

## 🚀 Quick Start

```bash
# 1. Setup environment
cp .env.example .env
# Edit .env dengan konfigurasi Anda

# 2. Start services
docker-compose up -d postgres redis

# 3. Run MCP Server
cd mcp-unified && ./run.sh

# 4. Verify
curl http://localhost:8000/health
```

📖 **Detail lengkap**: Lihat [`01-getting-started/`](./01-getting-started/)

---

## 🏗️ System Overview

```mermaid
flowchart LR
    User["User/IDE"] --> Hub["MCP Unified Hub"] --> Services["Services & Tools"]
    Hub --> LTM[("Long-Term Memory")]
```

📖 **Detail Arsitektur**: Lihat Master Diagram di [**02-architecture/01-system-overview.md**](./02-architecture/01-system-overview.md)

---

## 📋 Status Sistem

| Komponen | Status | Dokumentasi |
|----------|--------|-------------|
| Core Server | ✅ Running | [`02-architecture/`](./02-architecture/) |
| Long-term Memory | ✅ PostgreSQL + pgvector | [`06-database/`](./06-database/) |
| Working Memory | ✅ Redis | [`02-architecture/`](./02-architecture/) |
| Security Hardening | ✅ Phase 1 Complete | [`04-operations/security.md`](./04-operations/security.md) |
| Task System | ✅ Active | [`03-development/task-system.md`](./03-development/task-system.md) |
| SATRIA MCP Adapter | ✅ Active & Benchmarked | [`02-architecture/10-satria-mcp-adapter-and-resilience.md`](./02-architecture/10-satria-mcp-adapter-and-resilience.md) |

---

## 🔍 Konteks Session

**Siapa**: Developer membangun Personal MCP Hub  
**Status**: Stabilisasi Arsitektur & Hardening (Phase 4)  
**Fase Sekarang**: **Observability & Automation** (April 2026)  

📄 **Session Context**: [`01-getting-started/session-brief.md`](./01-getting-started/session-brief.md)

---

## 🛠️ Tech Stack

| Layer | Technology |
|-------|------------|
| Core | Python 3.12+, FastAPI |
| Memory | PostgreSQL 16 + pgvector, Redis |
| Protocol | MCP (Model Context Protocol) |
| Deployment | Docker, systemd |

---

## 📖 Dokumentasi Terkait

- **MCP Protocol**: https://modelcontextprotocol.io/
- **CrewAI**: https://docs.crewai.com/
- **FastAPI**: https://fastapi.tiangolo.com/

---

## 🔒 Mandatory BLACKBOX Policy (AI Agent - `mcp/`)

Kebijakan ini **wajib** untuk semua AI agent yang bekerja pada scope `mcp/`.

### Cakupan
- Berlaku untuk seluruh aktivitas AI agent terkait `mcp/`
- Mencakup analisis, perencanaan, perubahan file, validasi, dan pelaporan hasil

### Aturan Wajib
1. AI agent **harus** menggunakan workflow BLACKBOX secara penuh:
   - memahami task
   - menelusuri file relevan
   - membaca konteks file
   - menyusun plan
   - meminta konfirmasi sebelum edit
   - melakukan perubahan bertahap
   - melaporkan hasil akhir
2. Setiap perubahan pada dokumentasi/kode di area `mcp/` harus terdokumentasi jelas.
3. Tidak boleh melakukan perubahan langsung tanpa rencana yang terkonfirmasi.
4. Wajib menjaga konsistensi struktur dokumentasi dan standar teknis project.
5. Wajib menjaga kebersihan root `mcp/` agar tidak ada file residu; setiap file harus ditempatkan pada folder yang semestinya sesuai struktur project.

6. **Coding Runner Standard**: Delegasi tugas coding mengikuti [03-openhands-work-standard.md](./00-meta/03-openhands-work-standard.md). Sejak TASK-132 runner utama adalah **MAF** (`MAFCodeAgent`); integrasi OpenHands deprecated dan jalur fallback dilarang mengklaim sukses tanpa eksekusi nyata (TASK-165).

### Checklist Kepatuhan
- [ ] Task dipahami dan ruang lingkup `mcp/` tervalidasi
- [ ] File relevan ditemukan dan dibaca
- [ ] Plan perubahan disusun dan dikonfirmasi
- [ ] Implementasi mengikuti plan
- [ ] Hasil akhir dilaporkan dengan ringkas dan teknis

## 🤝 Kontribusi

Dokumentasi ini menggunakan struktur numerik prefix:
- `00-`: Meta dan guidelines
- `01-99`: Urutan logis pembacaan
- Dua digit untuk memungkinkan penambahan folder di tengah tanpa rename

---

*Last Updated: 2026-04-21*
