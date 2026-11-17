# NSPK Living Registry & Harvester Engine (UU 23/2014)

Modul mandiri (*independent module*) untuk mengindeks, memanen (*harvest* via Lightpanda), melacak silsilah (*lineage*), dan mengukur secara kuantitatif regulasi **Norma, Standar, Prosedur, dan Kriteria (NSPK)** pada **32 Urusan Pemerintahan Konkuren** dengan menempatkan **UU Nomor 23 Tahun 2014 sebagai poros jangkar (*Central Hub*)**.

---

## 🏛️ Arsitektur & Prinsip Desain

Modul ini mengimplementasikan **Kerangka Kerja 5 Lapisan Data (L0 s.d. L4)** dengan sistem validasi dua gerbang (Gerbang G1 Algoritmik & Gerbang G2 Human-in-the-Loop):

```
[ L0: Master Jangkar ] ──► Lampiran UU 23/2014 (32 Bidang A–FF, dikunci manual)
          │
[ L1: Registri Fakta ] ──► Teks netral transkripsi dari JDIH BPK (5.300+ klausul)
          │
[ L2: Relasi & Beban ] ──► Edge: SEJALAN, MENGGESER (formal/fungsional), MEMBEBANI
          │
[ L3: Indikator AI/AES] ──► Derived View: Alignment Index, Autonomy Erosion Score
          │
[ L4: Output & Paket ] ──► Evidence Pack bertanggal rilis, API, & Executive Brief
```

Untuk rincian metodologi lengkap, baca:

- 📖 [Dokumentasi Arsitektur 5 Lapisan](docs/01-arsitektur-5-lapisan.md)
- 📊 [Pedoman Metrik &amp; Indikator Kuantitatif L3](docs/02-pedoman-metrik-dan-indikator.md)
- 💻 [Panduan Operasional Baris Perintah (CLI Guide)](docs/03-panduan-operasional-cli.md)
- 🤖 [Tata Kelola Keagenan AI &amp; RBAC State Machine](docs/04-tata-kelola-agen-dan-rbac.md)

---

## 🌟 Fitur Utama

1. **Lightpanda Turbo Harvester (< 300 ms - 2s)**:
   - Memanen katalog regulasi dan tautan PDF resmi langsung dari portal **JDIH BPK** (`peraturan.bpk.go.id`) dan **Peraturan.go.id**.
   - Berjalan pada runtime V8 / Zig ringan tanpa membebani browser Playwright/Chromium penuh.
2. **Deep Legal PDF Extractor (PyMuPDF Digital Parsing)**:
   - Mampu membedah naskah raksasa ribuan halaman (misal: UU 6/2023 Cipta Kerja 1.127 halaman) menjadi ribuan klausul atomik dalam hitungan detik.
   - Mengurai Konsiderans (Menimbang/Mengingat), Batang Tubuh (Pasal per Pasal), Klasifikasi Kewenangan (Pusat/Provinsi/Kab-Kota), dan Tabel Lampiran Matriks SPM.
3. **Penyimpanan Berstandar PostgreSQL (`mcp_knowledge`)**:
   - `static.uu23_lampiran_bidang`: Lapisan L0 (32 Bidang Konkuren).
   - `nspk_regulasi_master`: Lapisan L1 (Metadata dokumen & tautan unduh).
   - `nspk_klausul_pasal`: Lapisan L1 (Klausul pasal dengan trigger GIN `tsvector`).
   - `nspk_lampiran_tabel`: Lapisan L1 (Matriks tabel standar teknis SPM JSONB).
   - `nspk_edge_relasi`: Lapisan L2 (Edge relasi SEJALAN, MENGGESER, MEMBEBANI).
   - `vw_nspk_indikator_urusan` & `vw_nspk_kuadran_derived`: Lapisan L3 (Metrik kuantitatif).
4. **Integrasi Eksternal (Lapisan L4)**:
   - **`evaluasi_uu23_enricher`**: Pengaya analisis sarmak daerah dan triase DIM di `workspace/evaluasi-uu23-2014`.
   - **`korespondensi_enricher`**: Penyedia data live untuk endpoint FastAPI `/api/uu23/nspk-inventory` di `workspace/korespondensi-server`.

---

## 🚀 Quickstart CLI

Jalankan perintah menggunakan virtual environment workspace:

```bash
# 1. Cek status basis data terkini
/home/aseps/MCP/.venv/bin/python cli.py status

# 2. Audit kekosongan hukum (Regulatory Vacuum) pada 32 urusan
/home/aseps/MCP/.venv/bin/python cli.py gap-audit

# 3. Panen regulasi baru per bidang (misal: Bidang C - PU-PR)
/home/aseps/MCP/.venv/bin/python cli.py harvest C --max 5

# 4. Ekstraksi PDF hukum ke dalam ribuan klausul pasal
/home/aseps/MCP/.venv/bin/python cli.py extract-pdf 301

# 5. Temu-balik pasal spesifik berdasarkan kata kunci dan kewenangan
/home/aseps/MCP/.venv/bin/python cli.py query-pasal --keyword "balita" --kewenangan KABUPATEN_KOTA
```

---

## 📁 Struktur Repositori

```text
workspace/nspk-registry/
├── AGENTS.md                  # Norma dan protokol operasional lokal
├── README.md                  # Dokumentasi utama proyek
├── pyproject.toml             # Konfigurasi dependensi mandiri
├── cli.py                     # Entrypoint CLI utama
├── docs/                      # Dokumentasi komprehensif
│   ├── 01-arsitektur-5-lapisan.md
│   ├── 02-pedoman-metrik-dan-indikator.md
│   └── 03-panduan-operasional-cli.md
├── models/                    # Skema database & migrasi
│   ├── init_db.py             # DDL master regulasi & delegasi
│   ├── migrate_clause_tables.py # DDL klausul pasal & tabel lampiran
│   ├── migrate_l2_edges.py    # DDL Lapisan L2 edges & Lapisan L3 views
│   └── schemas.py             # Kontrak data Pydantic
├── nspk_core/                 # Inti engine sistem
│   ├── harvester/             # Lightpanda scraper JDIH BPK
│   ├── extractor/             # PyMuPDF deep legal PDF parser
│   └── importer/              # Baseline JSON importer
├── connectors/                # SDK integrasi pengaya (Enrichers)
│   ├── evaluasi_uu23_enricher.py
│   └── korespondensi_enricher.py
└── storage/                   # Storage isolation (diabaikan oleh git)
    ├── pdfs/                  # Cache berkas PDF naskah resmi
    └── snapshots/             # Backup indeks berkala
```
