# 🏛️ Korespondensi Hub - Smart Archive Intelligence (2026)

> **Pilot Project Perundang-undangan (PUU)**  
> *Sistem backend terpadu untuk validasi, sinkronisasi, dan audit korespondensi.*

## 🌟 Gambaran Umum

**Korespondensi Hub** adalah pusat pemrosesan data korespondensi yang mentransformasi data mentah dari berbagai sumber (Google Sheets, GDrive Vision) menjadi database terstruktur. Sistem ini dioptimalkan untuk performa tinggi dan integrasi agen AI melalui FastAPI.

## 🚀 Fitur Utama

*   **Unified API**: Endpoint terpusat untuk pencarian surat, data personel, dan timeline.
*   **Deep Audit Engine**: Pemrosesan Vision/OCR otomatis untuk validasi dokumen fisik.
*   **Automatic Mailmerge**: Pembuatan lembar disposisi DOCX secara on-demand.
*   **WAHA Integration**: Pengiriman notifikasi anomali data via WhatsApp.

## 🗺️ Arsitektur Endpoint & Pemetaan Database (ERD)

Berikut adalah pemetaan interaksi rute API backend (`web_app.py`) terhadap tabel PostgreSQL maupun penyimpanan berkas flat/log:

```mermaid
flowchart LR
    %% Data Sources (Tables & Files)
    subgraph Database Tables
        T_INTERNAL[(surat_masuk_puu_internal)]
        T_EKSTERNAL[(surat_dari_luar_bangda)]
        T_DISPO[(disposisi_distributions)]
        T_KELUAR[(surat_keluar_puu)]
        T_UNIFIED[(mcp_korespondensi_unified)]
        T_VISION[(vision_results)]
        T_SYNC[(correspondence_sync_runs)]
        T_STAFF[(staff_details)]
        T_RAW[(korespondensi_raw_pool)]
    end

    subgraph File Storage
        F_JSON([master_struktur_...json])
        F_ANOMALY([anomaly_reports.jsonl])
        F_LOGS([web_hub.log])
    end

    %% Endpoints / Routes Group
    E_DASH["/ (Dashboard)<br>/api/dashboard/summary"]
    E_INTERNAL["/internal<br>/filtering<br>/api/internal/*<br>/api/disposisi/*"]
    E_EKSTERNAL["/surat-eksternal<br>/api/surat-eksternal/*"]
    E_PUU_VAULT["/puu-vault<br>/api/vault/*"]
    E_ARSIP["/arsip/{category}<br>/penyusunan<br>/arsip-produk"]
    E_SYNC["/sync<br>/api/sync/etl<br>/api/sync/logs"]
    E_PEGAWAI["/pegawai<br>/api/personnel/search"]
    E_POSISI["/api/knowledge/posisi/*"]
    E_ANOMALY["/api/anomaly-reports/*"]
    E_STRUKTUR["/struktur"]
    E_ADMIN["/api/admin/logs"]

    %% Mappings
    E_DASH --> T_INTERNAL
    E_INTERNAL --> T_INTERNAL
    
    E_EKSTERNAL --> T_EKSTERNAL
    E_EKSTERNAL --> T_DISPO
    
    E_PUU_VAULT --> T_KELUAR
    E_PUU_VAULT --> T_UNIFIED
    
    E_ARSIP --> T_UNIFIED
    E_ARSIP --> T_VISION
    E_ARSIP -.-> T_KELUAR
    
    E_SYNC --> T_SYNC
    E_PEGAWAI --> T_STAFF
    E_POSISI --> T_RAW
    
    E_ANOMALY --> F_ANOMALY
    E_STRUKTUR --> F_JSON
    E_ADMIN --> F_LOGS

    classDef table fill:#1e40af,stroke:#93c5fd,color:white,stroke-width:2px;
    classDef file fill:#166534,stroke:#86efac,color:white,stroke-width:2px;
    classDef endpoint fill:#374151,stroke:#d1d5db,color:white;
    
    class T_INTERNAL,T_EKSTERNAL,T_DISPO,T_KELUAR,T_UNIFIED,T_VISION,T_SYNC,T_STAFF,T_RAW table;
    class F_JSON,F_ANOMALY,F_LOGS file;
    class E_DASH,E_INTERNAL,E_EKSTERNAL,E_PUU_VAULT,E_ARSIP,E_SYNC,E_PEGAWAI,E_POSISI,E_ANOMALY,E_STRUKTUR,E_ADMIN endpoint;
```

> [!NOTE]
> Semua panggilan API dari sisi frontend (file `.html` dalam folder `templates`) saat ini selaras dengan daftar endpoint di atas. Audit tanggal 30 Juli 2026 tidak menemukan adanya pemanggilan *orphan endpoints*.

## 📁 Struktur Proyek

```text
/home/aseps/MCP/korespondensi-server/
├── src/
│   ├── web_app.py                  # Core FastAPI application & API
│   ├── parser_nomor_nd.py          # Logic Parser Permendagri 83/2022
│   ├── database.py                 # Postgres Integration
│   └── services/                   # Business logic (Sync, Personnel, Mailmerge)
├── scripts/                        # Operasional internal & Maintenance
├── docs/                           # Dokumentasi teknis & Script Registry
├── static/                         # Assets UI (CSS, JS)
├── templates/                      # Jinja2 Templates (HTML Hub)
└── requirements.txt                # Python dependencies
```

## ⚙️ Persyaratan Sistem & Instalasi

### Prerequisites
*   **Python 3.12+**
*   **PostgreSQL** (Database: `mcp_knowledge`)
*   **PYTHONPATH Configuration**: Projek ini bergantung pada modul di folder induk. Pastikan `/home/aseps/MCP` terdaftar dalam `PYTHONPATH`.
    ```bash
    export PYTHONPATH="/home/aseps/MCP:/home/aseps/MCP/korespondensi-server"
    ```

### Cara Menjalankan

Layanan ini berjalan sebagai API Server berbasis FastAPI.

1.  **Akses via run.sh**:
    ```bash
    cd /home/aseps/MCP/korespondensi-server
    ./run.sh
    ```
    Layanan akan tersedia di `http://localhost:8082`.

2.  **Akses via Systemd**:
    ```bash
    sudo systemctl start korespondensi-server.service
    ```

## 📜 Dokumentasi Lanjutan

*   [**Modul Sarmak Pemda & Matriks DIM Daerah (Handover)**](docs/evaluasi-uu23-sarmak-pemda.md) — pipeline data, kontrak API, frontend, change log
*   [Laporan Audit Database & Tabel Aktif](docs/database-tables-report.md)
*   [Katalog Skrip Lengkap](docs/SCRIPTS_REGISTRY.md)
*   [Detail Sistem Parsing](docs/DOKUMENTASI_SISTEM_PARSING.md)
*   [Audit Backend `evaluasi-uu23/lampiran`](docs/audit-matriks-komparasi-lampiran.md)

---
<div align="center">
**🏗️ Managed by Antigravity AI**
</div>
