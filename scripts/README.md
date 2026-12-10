# Tata Kelola & Katalog Skrip — MCP Unified Hub

> Dokumen ini adalah standar resmi tata kelola skrip (*Lifecycle-Driven Script Governance*) di repositori `/home/aseps/MCP`.

---

## 1. Prinsip Utama Tata Kelola

1. **Storage Isolation ("Code is Code, Data is Storage")**:
   - Skrip **dilarang** menulis data biner, artefak ekstraksi, hasil scrap, atau file JSON keluaran ke dalam folder `scripts/` atau direktori source (`core/`, `servers/`).
   - Seluruh data persisten diarahkan ke `storage/` (misal `storage/reports/`, `storage/admin_data/`) dan file log ke `logs/`.
2. **Higiene Kredensial & Secrets**:
   - **Dilarang keras** menulis atau meng-hardcode API key, token, atau password di dalam kode skrip.
   - Gunakan selalu loader `core.secrets.load_runtime_secrets()` atau `scripts.load_env.load_env()` yang memuat variabel dari `config/env/` (`.env.workspace`, `.env.core`, `.env.cloud`, `.env.integrations`).
3. **Resilient Root Resolution**:
   - Hindari evaluasi naive `Path(__file__).resolve().parents[1]`.
   - Gunakan pola penelusuran root dinamis yang tahan terhadap struktur subdirektori berkedalaman bervariasi:
     ```python
     from pathlib import Path
     ROOT = next((p for p in Path(__file__).resolve().parents if (p / "config" / "modular-servers.json").exists()), Path(__file__).resolve().parents[2])
     ```
4. **Registrasi Layanan & Tugas Terjadwal**:
   - Jika skrip membuka socket listening port baru (8000–8999), daftarkan ke `config/port-registry.json`.
   - Jika skrip dijadwalkan berkala via crontab, daftarkan deskripsi, jadwal, dan path log-nya ke `config/cron-registry.json`.

---

## 2. Struktur Direktori Taksonomi

Direktori `scripts/` ditata berdasarkan siklus hidup (*lifecycle*) dan domain tanggung jawab:

| Subdirektori | Domain & Fungsi | Contoh Skrip Utama |
|---|---|---|
| **`scripts/ops/`** | Manajemen operasional server modular MCP, health gate, self-heal non-sudo, triase insiden AI (MAF OpenRouter), digest alert WhatsApp, bridge runners, generator systemd, sinkronisasi aturan global, dan hook linter. | `mcp_servers.py`, `mcp_health_gate.py`, `mcp_health_check.sh`, `mcp_self_heal.py`, `health_triage_ai.py`, `mcp_alert.py`, `generate_systemd_units.py`, `sync_global_agent_config.py`, `lint_agents_rules.py` |
| **`scripts/cron/`** | Tugas otomatisasi berkala yang dijalankan oleh daemon `cron` sistem. | `cron_monitor_peraturan_bpk.py`, `cron_monitor_peraturan_goid.py`, `scrape_srikandi.py` |
| **`scripts/etl/`** | Pipeline ekstraksi, transformasi, dan pemuatan data terstruktur, sinkronisasi dokumen korespondensi, integrasi Google Drive, dan OCR vision. | `etl_surat_luar_2026.py`, `etl_bangda_ula_dedicated.py`, `sync_disposisi_to_gdrive.py`, `sync_conversations_to_ltm_v2.py`, `process_gdrive_to_vision.py` |
| **`scripts/maintenance/`** | Pemeliharaan database (PostgreSQL & SQLite), backfill embedding pgvector, sinkronisasi tasks manifest, dan evaluasi kesehatan task. | `sync_postgres_to_sqlite.py`, `backup_mcp_knowledge.py`, `migrate_bangda_schema.py`, `sync_tasks_manifest.py`, `task_health.py`, `report_memory_status.py` |
| **`scripts/matriks_pipeline/`** | Engine pemrosesan dan audit kanonik saran/masukan evaluasi revisi UU Nomor 23 Tahun 2014. | `run_pipeline.py`, `map_all_sarmak_to_database.py`, `audit_reproducibility.py`, `enrich_ocr_metadata.py` |
| **`scripts/db/`** | Definisi skema basis data mentah, DDL, dan berkas migrasi tabel. | `create_surat_puu_table.sql`, `create_surat_keluar_ula_table.sql`, `create_hybrid_browser_log_table.sql` |
| **`scripts/helpers/`** | Modul utilitas tingkat rendah yang diimpor oleh pipeline dan tools. | Utilitas helper parsing dan normalisasi teks |
| **`scripts/parsers/`** | Parser format khusus (PDF native, RTF, XLSX matriks kompleks). | Parser pengekstraksi struktur halaman dan tabel |
| **`scripts/rag/`** | Modul kalkulasi similarity, query vector store, dan reranking RAG. | Evaluasi dan pembantu semantic search |
| **`scripts/archive/tasks/`** | Arsip skrip tugas sekali pakai (*one-off scripts*) yang telah selesai dikerjakan (dump, inspect ad-hoc, patch lampau). | `dump_kalbar_*.py`, `reconstruct_*_full.py`, `inspect_*_sulsel.py` |
| **`scripts/archive/tests/`** | Arsip uji coba manual, script tes ad-hoc, dan eksperimen verifikasi fitur masa lalu. | Uji konektivitas ad-hoc, benchmark internal, dan skrip `test_*.py` mandiri |

---

## 3. SOP Penambahan Skrip Baru

Bila Anda membuat skrip baru:
1. **Pilih Subfolder yang Tepat**: Jangan menyimpan skrip langsung di root `scripts/`.
   - Gunakan `ops/` untuk alat kendali server & tooling developer.
   - Gunakan `cron/` untuk script yang dipanggil jadwal cron.
   - Gunakan `etl/` untuk konversi atau ingest data.
   - Gunakan `maintenance/` untuk sinkronisasi DB atau manifest internal.
   - Gunakan `scripts/archive/tasks/` bila skrip hanya bertujuan untuk migrasi satu kali (*throwaway migration*).
2. **Gunakan Python Virtualenv Proyek**:
   - Selalu targetkan `/home/aseps/MCP/.venv/bin/python`.
3. **Validasi Kualitas Kode**:
   - Pastikan skrip lolos linting dan tidak memicu secret leak:
     ```bash
     make global-rules-check
     make test
     ```
