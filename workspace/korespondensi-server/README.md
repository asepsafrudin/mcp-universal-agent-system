# 🏛️ Korespondensi Hub - Smart Archive Intelligence (2026)

> **Pilot Project Perundang-undangan (PUU)**  
> *Sistem full-stack terpadu untuk validasi, sinkronisasi, disposisi, dan audit korespondensi.*

## 🌟 Gambaran Umum

**Korespondensi Hub** adalah pusat pemrosesan data korespondensi yang mengintegrasikan data dari berbagai sumber (Google Sheets, Google Drive Vision/OCR, dan arsip persuratan SRIKANDI) ke dalam database terstruktur. Sistem ini terdiri dari backend API berbasis **FastAPI** (port `8082`) dan frontend SPA berbasis **React 19 + TypeScript + Vite** (port `3005`).

## 🚀 Fitur Utama

*   **Modular REST API (9 Router)**: Endpoint terpusat untuk dashboard, surat internal/eksternal, lembar disposisi, arsip/vault PUU, klaster hukum, master istilah, webhook, admin kepegawaian PUU, dan laporan SRIKANDI.
*   **Integrasi Arsip SRIKANDI**: Eksplorasi naskah, statistik, indeks vektor, dan unduhan lampiran dari database SQLite *read-only* (`storage/admin_data/srikandi_korespondensi.db`).
*   **Lembar Disposisi & Mailmerge DOCX**: Sinkronisasi dua arah (`surat_masuk_puu_internal`/`eksternal` ↔ `lembar_disposisi`) dan pembuatan lembar disposisi DOCX secara *on-demand*.
*   **Legal Clusters Intelligence**: Klasifikasi dan penelusuran surat masuk eksternal berdasarkan klaster isu hukum.
*   **Deep Audit & Vision/OCR**: Pemrosesan PDF/OCR otomatis untuk validasi dokumen fisik serta kanal publik *read-only* (`/public`).

## 🗺️ Arsitektur Sistem & Pemetaan Router

```mermaid
flowchart LR
    subgraph Frontend ["Frontend SPA (Vite :3005)"]
        UI["React 19 + TypeScript<br>TanStack Query · Tailwind v4"]
    end

    subgraph Backend ["Backend FastAPI (:8082 — src/web_app.py)"]
        R_DASH["/api/dashboard/*"]
        R_SURAT["/api/surat-internal<br>/api/surat-eksternal<br>/api/personnel/*"]
        R_DISPO["/api/disposisi/*"]
        R_ARSIP["/api/arsip/*<br>(/surat-keluar-puu, /puu-vault)"]
        R_CLUSTER["/api/clusters/*"]
        R_ISTILAH["/api/master/istilah"]
        R_SRIKANDI["/api/srikandi/*"]
        R_ADMIN["/api/admin/*"]
        R_WEBHOOK["/api/webhook/*"]
        M_PUBLIC["/public (Static Read-Only)"]
    end

    subgraph PG ["PostgreSQL (mcp_knowledge)"]
        T_INT[("surat_masuk_puu_internal")]
        T_EKS[("surat_masuk_puu_eksternal")]
        T_DISPO[("lembar_disposisi<br>master_puu_*")]
        T_KELUAR[("surat_keluar_puu<br>mcp_korespondensi_unified")]
        T_ISTILAH[("master_istilah")]
        T_SYNC[("correspondence_sync_runs<br>vision_results")]
    end

    subgraph SQLite ["SQLite Read-Only"]
        S_DB[("srikandi_korespondensi.db<br>(srikandi_surat, srikandi_lampiran,<br>srikandi_vector_index)")]
    end

    subgraph Storage ["File & Logs"]
        F_PUB(["/home/aseps/MCP/public"])
        F_LOGS(["server.log · logs/"])
    end

    UI --> Backend
    R_DASH --> T_INT
    R_DASH --> T_EKS
    R_SURAT --> T_INT
    R_SURAT --> T_EKS
    R_DISPO --> T_DISPO
    R_DISPO --> T_INT
    R_DISPO --> T_EKS
    R_ARSIP --> T_KELUAR
    R_ARSIP --> T_SYNC
    R_CLUSTER --> T_EKS
    R_ISTILAH --> T_ISTILAH
    R_SRIKANDI --> S_DB
    R_ADMIN --> T_DISPO
    R_ADMIN --> F_LOGS
    R_WEBHOOK --> T_SYNC
    M_PUBLIC --> F_PUB
```

### Pemetaan Rute Halaman Frontend (`frontend/src/App.tsx`)

| Path UI | Halaman | Fokus Fungsional |
|---|---|---|
| `/dashboard` | `Dashboard.tsx` | Ringkasan metrik dan status korespondensi |
| `/surat-eksternal` | `SuratEksternal.tsx` | Daftar, pemrosesan PDF, dan klaster surat dari luar Bangda |
| `/disposisi` | `LembarDisposisi.tsx` | Manajemen, sinkronisasi, dan unduh DOCX lembar disposisi |
| `/internal` | `SuratInternal.tsx` | Pengelolaan surat masuk internal dan timeline PIC |
| `/surat-keluar-puu` | `Vault.tsx` | Arsip produk hukum & surat keluar PUU (`/vault` redirect ke sini) |
| `/arsip` | `Arsip.tsx` | Eksplorasi arsip terkategori |
| `/srikandi` | `SrikandiReport.tsx` | Laporan, statistik, dan unduhan lampiran naskah SRIKANDI |
| `/admin` | `Pengaturan.tsx` | Pengaturan sistem, master istilah, pegawai/tim PUU, dan log (`/settings` redirect ke sini) |

## 📁 Struktur Proyek

```text
/home/aseps/MCP/workspace/korespondensi-server/
├── src/
│   ├── main.py                     # Entrypoint layanan (--mode web | mcp)
│   ├── web_app.py                  # Aplikasi FastAPI utama & registrasi 9 router
│   ├── config.py                   # Konfigurasi aplikasi
│   ├── database.py                 # Koneksi & helper PostgreSQL
│   ├── parser_nomor_nd.py          # Parser nomor naskah dinas (Permendagri 83/2022)
│   ├── routers/                    # 9 router modular (dashboard, surat, disposisi, arsip,
│   │                               # admin, webhook, master_istilah, clusters, srikandi)
│   ├── schemas/                    # Skema Pydantic request/response
│   ├── services/                   # Logika bisnis (sync, mailmerge, cluster, ocr, personnel, dll.)
│   └── scripts/                    # Skrip parser dokumen & finalisasi database
├── frontend/
│   ├── src/
│   │   ├── App.tsx                 # Routing SPA React Router v7
│   │   ├── pages/                  # Halaman utama aplikasi
│   │   ├── components/             # Komponen UI bersama (Sidebar, TopNav, RoleBadge, dll.)
│   │   ├── layouts/, providers/, stores/, lib/, types/
│   └── package.json                # Vite 6 + React 19 + Tailwind CSS v4 + TanStack Query
├── scripts/                        # Utilitas operasional & sinkronisasi
├── docs/                           # Dokumentasi teknis, audit, dan laporan
├── tests/                          # Unit & integration tests
├── korespondensi-server.service    # Unit systemd layanan backend (:8082)
├── run.sh                          # Skrip runner backend lokal
└── requirements.txt                # Dependensi Python
```

## ⚙️ Persyaratan Sistem & Cara Menjalankan

### Prasyarat
*   **Python 3.12+** (menggunakan virtual environment `/home/aseps/MCP/.venv`)
*   **Node.js & npm** (untuk frontend Vite di `frontend/`)
*   **PostgreSQL** (database `mcp_knowledge`) dan SQLite `storage/admin_data/srikandi_korespondensi.db`
*   **PYTHONPATH**: `/home/aseps/MCP:/home/aseps/MCP/workspace/korespondensi-server`

### Menjalankan Layanan

1.  **Backend API (`http://localhost:8082`)**:
    ```bash
    cd /home/aseps/MCP/workspace/korespondensi-server
    ./run.sh
    ```
    *Health check*: `GET http://127.0.0.1:8082/api/health` → `{"status":"online"}`

2.  **Frontend SPA (`http://localhost:3005`)**:
    ```bash
    cd /home/aseps/MCP/workspace/korespondensi-server/frontend
    npm run dev
    ```

3.  **Unit Systemd**: Definisi layanan tersedia pada [korespondensi-server.service](korespondensi-server.service).

## 📜 Dokumentasi Lanjutan

*   [**Referensi API Aktif (`docs/api/`)**](docs/api/README.md) — daftar lengkap endpoint 9 router FastAPI & catatan legacy
*   [**Laporan Audit Frontend & Desain**](docs/frontend-audit-report.md) — audit komponen, build Vite, dan design tokens Kemendagri
*   [**Modul Sarmak Pemda & Matriks DIM Daerah**](docs/evaluasi-uu23-sarmak-pemda.md) — pipeline data dan kontrak modul evaluasi UU 23/2014
*   [**Matriks Komparasi Perubahan UU 23 (Redline)**](docs/matriks-komparasi-perubahan-uu23-redline.md) — dokumentasi komparasi naskah redline
*   [**Laporan Audit Database & Tabel Aktif**](docs/reports/database-tables-report.md) — pemetaan tabel database PostgreSQL
*   [**Katalog Skrip Lengkap**](docs/SCRIPTS_REGISTRY.md) — daftar skrip operasional dan maintenance
*   [**Detail Sistem Parsing**](docs/DOKUMENTASI_SISTEM_PARSING.md) — arsitektur ekstraksi dan parsing dokumen
*   [**Urutan Mailmerge PUU**](docs/PUU_MAILMERGE_SEQUENCE.md) — alur pembuatan lembar disposisi DOCX
*   [**Audit Backend `evaluasi-uu23/lampiran`**](docs/audit-matriks-komparasi-lampiran.md) — catatan audit backend lampiran

---
<div align="center">
**🏗️ Managed by Antigravity AI**
</div>
