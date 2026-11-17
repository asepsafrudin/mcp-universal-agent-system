# Modular MCP ULA Server (`servers/ula`)

> **Unit Layanan Administrasi (ULA) Ditjen Bina Pembangunan Daerah Kemendagri.**  
> Server modular MCP resmi untuk intake naskah non-SRIKANDI, pemantauan batas SLA disposisi, validasi naskah dinas pra-kirim, rekapitulasi harian operasional, dan integrasi penemuan SOP ULA.

---

## 1. Spesifikasi Teknis

- **Port HTTP/SSE**: `8018` (terdaftar di `config/port-registry.json`)
- **Transport Stdio**: `python -m servers.stdio_runner ula`
- **Manifest ID**: `ula` (`config/modular-servers.json`, `expected_tools: 6`)
- **Unit Systemd**: `infrastructure/systemd/mcp-ula-server.service` (bagian dari `mcp-modular.target`)
- **Isolasi Penyimpanan (*Storage Isolation*)**:
  - Database Operasional: `/home/aseps/MCP/storage/ula_discovery/ula_discovery.db` (SQLite WAL)
  - Log Transkrip & Ekspor: `/home/aseps/MCP/storage/ula_discovery/exports/`

---

## 2. Daftar Perkakas Aktif (6 Tools)

| Nama Tool | Kategori & Sifat | Fungsi Utama |
| :--- | :--- | :--- |
| `ula_register_intake` | Intake *(Auto / Read-Safe)* | Mencatat berkas masuk fisik/kurir/WA, menerbitkan nomor resi tanda terima sementara, dan mengekstrak metadata dari lampiran PDF secara otomatis. |
| `ula_track_disposisi_sla` | Monitoring *(Auto / Read-Safe)* | Memantau daftar disposisi aktif yang mendekati atau melewati batas SLA (standar 3 hari kerja) dan menghitung beban per unit. |
| `ula_dispatch_sla_reminder` | Eskalasi *(Wajib HITL)* | Menyusun draf pengingat tindak lanjut disposisi ke TU/PIC unit pengolah. Wajib konfirmasi operator (`approved_by_operator=True`) untuk pengiriman dan audit log. |
| `ula_check_klasifikasi_dan_pra_kirim` | Validasi *(Auto / Read-Safe)* | Memeriksa kepatuhan kode klasifikasi arsip (Permendagri 83/2022) dan kelengkapan lampiran sebelum naskah diajukan ke pimpinan / SRIKANDI. |
| `ula_generate_daily_rekap` | Pelaporan *(Auto / Read-Safe)* | Menghasilkan rekapitulasi harian surat masuk dan status disposisi berdasarkan data riil tabel database format Markdown/JSON. |
| `ula_discovery_get_status` | Inspeksi *(Read-Only)* | Memeriksa progres wawancara penemuan SOP operasional ULA dari bot SATRIA. |

---

## 3. Ekstraksi Metadata PDF Otomatis

Ketika parameter `lampiran_path` disertakan pada `ula_register_intake`:
1. **Keamanan Jalur**: Divalidasi melalui `servers/ula/tools/path_guard.py` guna mencegah *path traversal* dan memblokir akses ke berkas rahasia (`config/env/`, `.git/`).
2. **Ekstraksi Asinkron**: Teks dibaca via `shared.office.pdf_handler` tanpa memblokir event loop.
3. **Parser Heuristik (`servers/ula/tools/pdf_extractor.py`)**:
   - Nomor surat (`Nomor : ...`)
   - Tanggal surat (`... November 2026`)
   - Sifat surat (`BIASA`, `PENTING`, `KILAT`)
   - Kode klasifikasi kearsipan (misal: `100.4.3`, `050.13`)
   - Instansi pengirim dari kop naskah dinas.

---

## 4. REST API Endpoints untuk Antarmuka Database (`/api`)

Selain protokol MCP Stdio/SSE, server menyediakan endpoint HTTP REST standar pada port `8018` untuk dashboard web, portal loket, dan antarmuka pegawai ULA:

| Endpoint | Method | Fungsi & Deskripsi |
| :--- | :---: | :--- |
| `/api/intake` | `GET` | Daftar tiket intake dengan filter (`status`, `kanal`, `unit`, `search`, `limit`, `offset`). |
| `/api/intake/{id}` | `GET` | Detail lengkap tiket intake beserta metadata PDF hasil ekstraksi. |
| `/api/intake/{id}` | `PATCH` | Pembaruan status intake (`status_sync_srikandi`, `nomor_agenda_srikandi`, `catatan_loket`). |
| `/api/sla/summary` | `GET` | Ringkasan beban per unit dan daftar tiket yang mendekati atau melewati batas waktu 72 jam. |
| `/api/rekap/daily` | `GET` | Statistik intake harian berdasarkan tanggal dan unit dalam format JSON. |
| `/api/audit/reminders` | `GET` | Riwayat audit pengingat disposisi (rekaman jejak HITL operator). |
| `/api/discovery/sessions` | `GET` | Daftar sesi dan kemajuan topik wawancara penemuan SOP lapangan. |

---

## 5. Roadmap Integrasi Masa Depan

Lihat dokumen arsitektur lengkap di [`docs/09-proposals/15-mcp-ula-srikandi-disposisi-roadmap.md`](../../docs/09-proposals/15-mcp-ula-srikandi-disposisi-roadmap.md):
1. **Otomasi Input ke SRIKANDI (`servers/ula`)**:
   - Menjembatani tiket intake `PENDING_SRIKANDI_UPLOAD` menjadi registrasi resmi SRIKANDI.
   - Pemanfaatan akun operator/loket untuk pengisian formulir otomatis.
2. **Otomasi Cetak Lembar Disposisi (Pola Komposisi)**:
   - **`servers/ula`**: Mengelola data disposisi pimpinan, tiket intake, dan pilihan tujuan unit.
   - **`servers/office`**: Bertindak sebagai engine render dokumen (`render_docx_template` & konversi ke PDF siap cetak).
