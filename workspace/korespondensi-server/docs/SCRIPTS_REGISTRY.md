# 📜 Katalog Skrip Otomasi (Scripts Registry)

Dokumen ini mencatat seluruh skrip pendukung yang digunakan dalam ekosistem **Korespondensi Server** dan **MCP Unified**.

## 1. Skrip Core ETL & Sinkronisasi (Global)
Lokasi: `/home/aseps/MCP/scripts/`

| Nama Skrip | Fungsi Utama | Cara Menjalankan |
| :--- | :--- | :--- |
| `etl_korespondensi_db_centric.py` | Mengambil data dari Google Sheets dan memasukkannya ke PostgreSQL. | `python3 etl_korespondensi_db_centric.py` |
| `process_gdrive_to_vision.py` | Melakukan OCR/Vision pada file PDF di Google Drive dan menyimpan hasilnya ke database. | `python3 process_gdrive_to_vision.py --limit 10` |
| `sync_disposisi_to_gdrive.py` | Mengunggah file DOCX disposisi yang dihasilkan secara lokal ke folder tujuan di Google Drive. | `python3 sync_disposisi_to_gdrive.py` |
| `mcp_health_check.sh` | Melakukan pemeriksaan kesehatan seluruh layanan MCP (Database, Bot, Server). | `./mcp_health_check.sh` |
| `build_pemda_gdrive_relational_index.py` | Membangun index relasi Sarmak Pemda GDrive (19 berkas/16 daerah) + `index_sarmak_daerah.json`. Lihat [handover Sarmak Pemda](evaluasi-uu23-sarmak-pemda.md). | `python3 scripts/build_pemda_gdrive_relational_index.py` |
| `generate_all_pemda_dim_master.py` | Mengompilasi Grand Master DIM 16 Pemda (201 butir, Taksonomi 7 Pilar). | `python3 scripts/generate_all_pemda_dim_master.py` |
| `test_pemda_audit_and_dim.py` | Uji integritas data relasi Pemda & DIM (5 tes integrasi). | `python3 scripts/test_pemda_audit_and_dim.py` |

## 2. Skrip Operasional Internal
Lokasi: `/home/aseps/MCP/korespondensi-server/scripts/`

| Nama Skrip | Fungsi Utama | Cara Menjalankan |
| :--- | :--- | :--- |
| `audit_consistency_db.py` | Mencari ketidakkonsistenan data antara tabel `raw_pool` dan tabel hasil pemrosesan. | `python3 scripts/audit_consistency_db.py` |
| `mailmerge_puu_surat.py` | Melakukan proses mailmerge masal untuk surat-surat PUU. | `python3 scripts/mailmerge_puu_surat.py` |
| `report_puu_posisi_mapping.py` | Menghasilkan laporan statistik pemetaan posisi surat (SLA). | `python3 scripts/report_puu_posisi_mapping.py` |
| `indexer_sync.py` | Sinkronisasi metadata dokumen dari filesystem ke database kearsipan. | `python3 scripts/indexer_sync.py --sync` |

## 3. Skrip Pembersihan & Pemeliharaan (Maintenance)
Lokasi: `/home/aseps/MCP/scripts/`

| Nama Skrip | Fungsi Utama | Cara Menjalankan |
| :--- | :--- | :--- |
| `cleanup_duplicates.py` | Menghapus entri duplikat pada database korespondensi berdasarkan nomor ND. | `python3 cleanup_duplicates.py` |
| `patch_tanggal_surat.py` | Memperbaiki format tanggal yang rusak pada database lama. | `python3 patch_tanggal_surat.py` |
| `centralize_secrets_audit.py` | Memeriksa seluruh skrip dari adanya *hardcoded secrets* atau password. | `python3 centralize_secrets_audit.py` |

---

## 🛠️ Jadwal Otomasi (Cron)

Sistem menjalankan skrip-skrip berikut secara otomatis via Cron:
1.  **ETL Sheets**: Setiap 30 menit.
2.  **Vision OCR**: Setiap 2 jam.
3.  **LTM Sync**: Setiap hari pukul 00:00.

*Catatan: Pastikan virtual environment (`/home/aseps/MCP/.venv`) diaktifkan sebelum menjalankan skrip Python secara manual.*

## 4. Skrip yang menggunakan tabel (tidak terdaftar di Registry)

Berikut ini adalah skrip‑skrip yang terdeteksi mengakses tabel PostgreSQL namun belum tercantum di katalog skrip otomasi.

| Lokasi | Nama Skrip | Deskripsi singkat |
| :--- | :--- | :--- |
| `/home/aseps/MCP/korespondensi-server/scripts/` | `audit_consistency_db.py` | Audit konsistensi data antara `raw_pool` dan tabel hasil. |
| `/home/aseps/MCP/korespondensi-server/scripts/` | `report_puu_mailmerge_health.py` | Laporan kesehatan proses mailmerge PUU. |
| `/home/aseps/MCP/korespondensi-server/scripts/` | `report_puu_posisi_mapping.py` | Laporan statistik pemetaan posisi surat. |
| `/home/aseps/MCP/korespondensi-server/scripts/` | `mailmerge_puu_surat.py` | Proses mailmerge massal surat PUU. |
| `/home/aseps/MCP/korespondensi-server/src/` | `server.py` | API server yang mengakses `korespondensi_raw_pool`. |
| `/home/aseps/MCP/korespondensi-server/src/scripts/` | `sync_json_to_db.py` | Sinkronisasi JSON ke tabel `staff_details`. |
| `/home/aseps/MCP/korespondensi-server/src/services/` | `posisi_bridge.py` | Bridge untuk data posisi dari `korespondensi_raw_pool`. |
| `/home/aseps/MCP/korespondensi-server/src/services/` | `anomaly_report_service.py` | Laporan anomali surat masuk. |
| `/home/aseps/MCP/korespondensi-server/src/services/` | `mailmerge.py` | Akses tabel `surat_masuk_puu_internal` untuk mailmerge. |
| `/home/aseps/MCP/korespondensi-server/src/` | `web_app.py` | Web UI yang menampilkan data surat. |
| `/home/aseps/MCP/korespondensi-server/src/services/` | `sync_service.py` | Sinkronisasi data dari `raw_pool` ke tabel surat. |
| `/home/aseps/MCP/korespondensi-server/scratch/` | `backfill_dari_full.py` | Backfill kolom `dari_full` pada surat. |
| `/home/aseps/MCP/korespondensi-server/scratch/` | `fix_timeline.py` | Perbaikan timeline posisi surat. |
| `/home/aseps/MCP/korespondensi-server/scratch/` | `fix_refined_status.py` | Backfill status pengiriman surat. |
| `/home/aseps/MCP/korespondensi-server/scratch/` | `test_db_parsing.py` | Pengujian parsing tabel `vision_results`. |
| `/home/aseps/MCP/korespondensi-server/scratch/` | `test_backend.py` | Pengujian backend dengan query surat. |
| `/home/aseps/MCP/korespondensi-server/scratch/` | `fix_vault_posisi_and_events.py` | Sinkronisasi posisi dan event vault. |
| `/home/aseps/MCP/korespondensi-server/scratch/` | `check_schema.py` | Pemeriksaan skema tabel `surat_keluar_puu`. |
| `/home/aseps/MCP/korespondensi-server/scratch/` | `migration_add_notes_tags.py` | Migrasi menambah kolom catatan & tags. |
| `/home/aseps/MCP/korespondensi-server/scratch/` | `migration_add_status_col.py` | Migrasi menambah kolom status & posisi. |
| `/home/aseps/MCP/korespondensi-server/scratch/` | `sync_db_staff.py` | Sinkronisasi data staff ke `master_json` & `staff_details`. |
| `/home/aseps/MCP/korespondensi-server/scratch/` | `check_statuses.py` | Pemeriksaan status pengiriman surat. |
| `/home/aseps/MCP/korespondensi-server/scratch/` | `backfill_vault_events.py` | Backfill tabel `vault_events` dari surat. |

## 5. Pipeline Matriks Komparasi Perubahan UU 23/2014 (Sanding Redline v4)

Jejak lengkap: [`docs/PIPELINE_MATRIKS_KOMPARASI_REDLINE.md`](PIPELINE_MATRIKS_KOMPARASI_REDLINE.md)

| Nama Skrip | Lokasi | Fungsi Utama | Cara Menjalankan |
| :--- | :--- | :--- | :--- |
| `compile_master_dataset.py` | `/home/aseps/MCP/scripts/` | Menyatukan batch atomik → master `sarmak_master_atomik.json` (+ memanggil enrichment otomatis). | `python3 scripts/compile_master_dataset.py` |
| `enrich_sarmak_bidang.py` | `/home/aseps/MCP/scripts/` | Menurunkan kembali `bidang_urusan` yang hilang (idempoten). | `python3 scripts/enrich_sarmak_bidang.py [--dry-run]` |
| `generate_matriks_komparasi_redline_v4.py` | `/home/aseps/MCP/workspace/korespondensi-server/scripts/` | Merender Markdown sanding redline dari Golden Dataset atomik. | `python3 workspace/korespondensi-server/scripts/generate_matriks_komparasi_redline_v4.py` |
| `render_matriks_html.py` | `/home/aseps/MCP/scripts/` | Render HTML ber-navigasi (TOC + pencarian) + redaksi PII. | `/home/aseps/MCP/.venv/bin/python scripts/render_matriks_html.py` |
| `lint_sarmak_atomik.py` | `/home/aseps/MCP/scripts/` | Validator skema kanonik + guard kelengkapan entitas atomik. | `python3 scripts/lint_sarmak_atomik.py <berkas.jsonl>` |
| `publish_public.py` | `/home/aseps/MCP/scripts/` | Publikasi ke kanal publik (salin aset + render index + PII scan). | `python3 scripts/publish_public.py` |
