# Arsitektur `mcp-office-server` (Port `8017`)

> **Status:** Aktif (Fase 1–4 selesai) | **Port:** `8017` | **Service:** `mcp-office-server`  
> **Lokasi Kode:** `servers/office/` | **Manifest:** `config/modular-servers.json` & `config/port-registry.json`

---

## 1. Latar Belakang & Keputusan Arsitektur

Sebelumnya, kapabilitas perkantoran hanya tersedia melalui:
1. Kelas `OfficeAdminAgent` (`core/mcp-unified/agents/profiles/office_admin_agent.py`), yaitu profil `BaseAgent` internal yang menerima `Task(type, payload)` untuk orkestrasi otonom.
2. Hub monolitik `mcp-unified` yang memuat 150+ tool sekaligus.

Untuk mendukung **multi-client** (Antigravity, LibreChat, Satria Bot, Claude Code, Cline, Telegram/WhatsApp Gateway) secara ringan tanpa *tool overload*, kapabilitas Office dan generator Naskah Dinas Ditjen Bina Bangda dipisahkan menjadi modular server **`mcp-office-server`** pada port **`8017`**, sementara `OfficeAdminAgent` tetap dipertahankan sebagai worker internal bagi `mcp-orchestrator-server` (`8010`).

---

## 2. Batas Tegas Domain (`mcp-office-server` vs Legal Drafting)

`servers/office/` **dilarang mengimpor modul `legal_*`** (diverifikasi otomatis oleh `test_office_server_has_no_legal_imports`):

| Aspek | `mcp-office-server` (Administrasi Umum) | Domain Legal Drafting (`legal_*`) |
| :--- | :--- | :--- |
| **Fokus Dokumen** | Nota Dinas (Tier 1 & 2), Surat Dinas (Tier 3), Undangan, Surat Tugas, Spreadsheet, PDF | Rancangan PUU/SE, Naskah Akademik, Matriks DIM, PKS/Kontrak, Telaah Yuridis |
| **Logika** | Pengisian master template Kop Garuda + validasi redaksional baku | Analisis norma, *AST parsing*, *redlining*, validasi hierarki & yurisdiksi |
| **Keamanan** | `path_guard.py` (membatasi jalur absolut ke workspace, OneDrive PUU Bangda, dan `/tmp`), `download_signer.py` (HMAC-SHA256 signed URL), Bearer auth opsional (`OFFICE_MCP_TOKEN`) pada `/sse` & `/messages/`, serta CORS terbatas | Isolasi akses dokumen hukum & kontrak sensitif |

---

## 3. Daftar Tool Terdaftar (`12` Tools)

### A. Primitif Office (`servers/office/tools/office_primitives.py`)
Membungkus pustaka bersama murni `shared.office` (`shared/office/`) secara non-blocking (`asyncio.to_thread` untuk fungsi sinkron) tanpa manipulasi runtime `sys.path.insert`:
1. `read_docx` — membaca paragraf, tabel, dan metadata `.docx`
2. `write_docx` — menulis `.docx` baru dari blok konten
3. `render_docx_template` — merender template Jinja2 (`docxtpl`)
4. `convert_to_pdf` — konversi `.docx`/`.xlsx`/`.pptx` ke `.pdf` via LibreOffice
5. `read_xlsx` — membaca data sheet `.xlsx`
6. `extract_text_pdf` — ekstraksi teks native PDF digital (Tier 0)

### B. Domain Naskah Dinas Bangda (`servers/office/tools/naskah_dinas_tools.py`)
1. `compose_naskah_dinas_skeleton` — algoritma komposisi kerangka kalimat baku (pembuka, butir koordinasi PUU–Subdit / QA Sesditjen, permohonan, dan penutup) berdasarkan pemicu dan arah hierarki Tier 1–3.
2. `validate_naskah_dinas_text` — validator deterministik yang menolak:
   - Kata sapaan terlarang (`Bapak`, `Ibu`, `Saudara`)
   - Keterangan/kalimat di dalam tanda kurung `(...)`
   - Pola `Judul: Penjelasan` pada awal butir bernomor
   - Duplikasi substansi lintas-tier (`prior_tier_points` dengan kemiripan Jaccard ≥ 70%)
3. `generate_nota_dinas` — generator Nota Dinas **Tier 1** (PUU → Sesditjen) & **Tier 2** (Sesditjen → Dirjen) dari master template dengan pelestarian Kop Garuda (`<w:drawing>`), pemotongan halaman sisa template, guardrail redaksional `strict=True`, cek anti-duplikasi, dan batas halaman PDF (`max_pages=1`).
4. `generate_surat_dinas` — generator Surat Dinas **Tier 3** (Sesditjen → Karo Hukum / K/L) dengan guardrail yang sama.

### C. Referensi Resmi Organisasi & Klasifikasi Surat (`servers/office/tools/reference_lookup_tools.py`)
1. `lookup_struktur_bangda` — pencarian unit kerja, pimpinan, pangkat, NIP, dan sub-unit dari `storage/admin_data/struktur_organisasi/master_struktur_bangda_2025.json`.
2. `lookup_kode_klasifikasi_surat` — pencarian kode klasifikasi arsip Permendagri 83/2022 beserta format penomoran ND PUU, ND Sesditjen, dan Surat Dinas Bangda.

---

## 4. Endpoint & Pengoperasian

- **HTTP / FastAPI:** `GET /health`, `GET /tools`, `GET /tools/{tool_name}`, `POST /tools/call`
- **MCP SSE & JSON-RPC:** `GET /sse`, `POST /messages/` (`initialize`, `tools/list` dengan `inputSchema` JSON Schema, `tools/call`; mendukung Bearer token `OFFICE_MCP_TOKEN`)
- **Unduhan Berkas (`.docx`/`.pdf`):** `GET /files/{filename}` & `GET /office-files/{filename}` (verifikasi HMAC `?exp=...&sig=...` saat `OFFICE_DOWNLOAD_SECRET` aktif; di-route melalui Cloudflare Tunnel `https://satria.supd2.net/office-files/`)
- **Integrasi LibreChat:** terdaftar sebagai `mcp-office` di `services/librechat/librechat.yaml` (aktif pada preset `satria-naskah` dan `satria-audit`)
- **Integrasi Antigravity IDE (Gemini Agentic):** terdaftar sebagai `mcp-office-server` di `~/.gemini/config/mcp_config.json` via launcher Stdio `scripts/run_mcp_office_stdio.py` (`servers/office/stdio_server.py`)
- **Systemd Unit:** user service aktif `~/.config/systemd/user/mcp-office-server.service` (bind `127.0.0.1:8017`, memuat `config/env/.env.office`) & template `infrastructure/systemd/mcp-office-server.service`
- **Docker Compose:** service `office` (`8017:8017`) pada `deployments/modular-mcp/docker-compose.yml`
- **Tes:** `pytest servers/tests/test_office_server.py servers/tests/test_modular_manifest.py`

