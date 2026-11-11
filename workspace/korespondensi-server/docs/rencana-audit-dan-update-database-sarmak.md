# Rencana Aksi: Audit & Update Database Korespondensi-Server
## Integrasi Data Ekstraksi Sarmak Daerah & Sarmak Kementerian ke PostgreSQL `mcp_knowledge`

**Dokumen Kontrak & Rencana Kerja Bertahap**  
**Lokasi Dokumen:** `workspace/korespondensi-server/docs/rencana-audit-dan-update-database-sarmak.md`  
**Status:** Draf Usulan Rencana Terpadu (Memadukan Laporan Audit Otentik `storage/reports/*.md`)  
**Tanggal:** 2026-10-16  
**Auditor/Arsitek:** Antigravity AI Agent  

---

## 1. Latar Belakang & Landasan Otoritatif

Aplikasi `korespondensi-server` (backend FastAPI + frontend React/Vite) berfungsi sebagai pusat intelijen tata kelola persuratan dinas dan modul evaluasi substansi revisi **UU No. 23 Tahun 2014 tentang Pemerintahan Daerah**.

Pada sesi-sesi audit sebelumnya, telah dihasilkan berkas-berkas audit kurasi mendalam berstandar yuridis (Taksonomi 7 Pilar DIM v2.0) yang tersimpan di `storage/reports/`. Berkas-berkas markdown tersebut merupakan **landasan primer terverifikasi (*audited ground truth*)**, yang dipadukan dengan data mentah ekstraksi dari `workspace/Gdrive-sync/`:

### 1.1 Korpus Masukan Daerah (16 Pemda, 19 Berkas Otentik, 201 Butir DIM)
- **Landasan Audit Primer:** `storage/reports/master_dim_pemda_uu23.md` (388 KB, 5.108 baris) & `master_dim_pemda_uu23.json`.
  - Memuat **201 butir rekomendasi** dari 16 Daerah (6 Provinsi, 6 Kabupaten, 4 Kota).
  - Klasifikasi lengkap Taksonomi 7 Pilar DIM v2.0 & Disposisi (`APPROVED`: 176 butir, `PARKING_LOT`: 25 butir).
  - Metadata surat resmi: nomor surat, tanggal surat, pejabat penandatangan, perihal, dan tautan berkas otentik Google Drive.
- **Relasi & File Otentik:** `storage/reports/master_index_relasi_pemda_gdrive.json` dan `storage/reports/index_sarmak_daerah.json`.
- **Ekstraksi Tekstual & Konteks Lapangan:** `workspace/Gdrive-sync/saran-masukan-daerah/output/kompilasi.json` (sections, points, rumusan pasal, dan kutipan OCR).

### 1.2 Korpus Masukan Kementerian & Lembaga (24 K/L, 109 Butir DIM)
- **Landasan Audit Primer:** `storage/reports/master_dim_24_kl_uu23.md` (7 KB) & `master_dim_24_kl_uu23.json`.
  - Memuat **109 butir rekomendasi** dari 24 Kementerian dan Lembaga Negara (BPOM, Bappenas, Bapanas, Kemnaker, Kemensos, ANRI, Polkam, BSSN, Kemenko Pangan, Kemhan, Kemendag, ATR/BPN, Kementan, Kemenko Perekonomian, Kemenhub, KP2MI, Kemenpora, KKP, Komdigi, Kemenpera, Ekraf, Kemendikdasmen, KemenPU, BKKBN).
- **24 Berkas Audit Spesifik per Instansi:**
  - `storage/reports/dim_resmi_uu23_anri.md`
  - `storage/reports/dim_resmi_uu23_atrbpn.md`
  - `storage/reports/dim_resmi_uu23_bapanas.md`
  - `storage/reports/dim_resmi_uu23_bappenas.md`
  - `storage/reports/dim_resmi_uu23_kemensos.md`
  - `storage/reports/dim_resmi_uu23_kemhan.md`, dst.
- **Ekstraksi Tekstual & Konteks Lapangan:** `workspace/Gdrive-sync/saran-masukan-kementerian/output/kompilasi_kementerian.json` (5.193 baris: coverages, metadata surat dinas, isi_saran_summary, dan isi_masukan_summary).

---

## 2. Audit Baseline: Status Quo Database PostgreSQL `mcp_knowledge`

Pemeriksaan aktual terhadap PostgreSQL (port 5433) per 16 Oktober 2026:

| Nama Tabel | Baris Saat Ini | Status & Kesenjangan (*Gap*) |
| :--- | :---: | :--- |
| `dim_uu23_konsolidasi` | **109** | **Hanya memuat 109 butir K/L**. 201 butir DIM Daerah belum masuk ke tabel ini. Perlu penambahan field pembeda (`tipe_pengusul`: `PEMDA` vs `KEMEN_LEMBAGA`). |
| `knowledge_documents` | **5.498** | RAG pgvector 768-dim. Namespace `puu:regulasi:sarmak_daerah` dan `puu:regulasi:sarmak_kl` **masih kosong (0 dokumen)**. |
| `uu23_batang_tubuh_komparasi` | **277** | Komparasi pasal batang tubuh naskah asli vs usulan. |
| `uu23_lampiran_usulan` | **299** | Usulan pembagian urusan konkuren lampiran 32 bidang. |
| `mcp_korespondensi_unified` | **64** | Pool korespondensi umum. |

### Mengapa Perlu Sinkronisasi ke Database?
1. **Penyatuan Akses Data:** Saat ini backend `evaluasi_uu23.py` membaca K/L dari PostgreSQL, namun membaca Daerah dari file JSON statis. Penyatuan ke `dim_uu23_konsolidasi` memungkinkan kueri analitik SQL gabungan, filter multi-dimensi instan, dan integrasi dasbor visual.
2. **Kesiapan RAG AI Agent:** Seluruh butir rekomendasi perlu di-embed (768-dim) ke `knowledge_documents` agar AI Legal Agent (`puu:regulasi:pencari` & `puu:legal:analyst`) dapat melakukan *hybrid semantic search* secara akurat.
3. **Penyelarasan dengan Audit Terbaru:** Mengeliminasi disparitas antara dokumen audit Markdown di `storage/reports/` dengan basis data operasional server.

---

## 3. Matriks Pemetaan Target Database

### 3.1 Skema `dim_uu23_konsolidasi` (Relasional Terpadu)

Setiap butir usulan dari berkas audit `storage/reports/` akan di-ingest dengan pemetaan:

```sql
Target Kolom         | Sumber Data Pemda (201 Butir)              | Sumber Data K/L (109 Butir)
---------------------+--------------------------------------------+--------------------------------------------
id_dim               | id_dim (misal: "DIM-UU23-KAB-BDG-001")      | id_dim (misal: "DIM-KL-BPOM-001")
instansi             | Nama Daerah (misal: "Kabupaten Bandung")   | Nama Instansi (misal: "BPOM")
nomor_surat          | nomor_surat resmi                          | nomor_surat resmi
tanggal_surat        | tanggal_surat (YYYY-MM-DD)                 | tanggal_surat (YYYY-MM-DD)
penandatangan        | Nama / Jabatan Penandatangan               | Nama / Jabatan Penandatangan
pasal_terkait        | Lokus regulasi / pasal terdampak           | Pasal / Bab terkait
pokok_substansi      | Pokok materi muatan / judul rekomendasi    | Pokok substansi usulan
permasalahan         | Permasalahan eksisting                     | Permasalahan operasional K/L
usulan_perubahan     | Rumusan usulan norma                       | Usulan reformulasi redaksional
pilar_dim            | Taksonomi 7 Pilar DIM (Pilar 1 s.d. 7)     | Taksonomi 7 Pilar DIM
kategori_aksi        | Tipe aksi norma (Amend, Add, Remove)       | Tipologi perubahan
status_inventarisasi | Disposisi kode (APPROVED, PARKING_LOT)     | Disposisi / Status inventarisasi
gdrive_url           | Tautan file otentik Google Drive           | Tautan file otentik Google Drive
sumber_kutipan       | JSON: {sumber_audit_md, ocr_points, dll}   | JSON: {sumber_audit_md, ringkasan_surat}
```

### 3.2 Skema Vektorisasi `knowledge_documents` (pgvector 768-dim)
- **Model Embedding:** `nomic-embed-text` via Ollama lokal (`http://localhost:11434`).
- **Namespace Terisolasi (Zero-Leakage):**
  - `puu:regulasi:sarmak_daerah` (201 butir DIM Daerah + ringkasan per Pemda).
  - `puu:regulasi:sarmak_kl` (109 butir DIM K/L + 24 ringkasan eksekutif K/L).
- **Struktur Dokumen RAG:**
  - `title`: `[DIM-DAERAH] {instansi} - {pasal_terkait}` atau `[DIM-KL] {instansi} - {pasal_terkait}`
  - `content`: Teks kuantisasi komprehensif (Latar belakang, permasalahan, rumusan norma usulan, disposisi, dan metadata surat dinas).
  - `metadata`: JSON terstruktur (`{id_dim, instansi, nomor_surat, tanggal, pilar_dim, disposisi, gdrive_url}`).

---

## 4. Protokol Keselamatan Data (Data Loss Prevention - DLP)

Sesuai norma `AGENTS.md §1`:
1. **Pencadangan Fisik Sebelum DML:**
   - Membuat snapshot tabel sebelum eksekusi:
     ```sql
     CREATE TABLE IF NOT EXISTS dim_uu23_konsolidasi_backup_20261016 AS 
     SELECT * FROM dim_uu23_konsolidasi;
     ```
2. **Idempotensi via UPSERT:**
   - Memastikan constraint unik pada `id_dim`:
     ```sql
     ALTER TABLE dim_uu23_konsolidasi ADD CONSTRAINT dim_uu23_konsolidasi_id_dim_key UNIQUE (id_dim);
     ```
   - Menggunakan `INSERT ... ON CONFLICT (id_dim) DO UPDATE ...` agar skrip dapat dijalankan berulang tanpa merusak atau menduplikasi baris.
3. **Workspace Privilege:**
   - Tanpa `sudo`, menggunakan python venv workspace `/home/aseps/MCP/.venv/bin/python`.

---

## 5. Rencana Kerja Bertahap (5 Fase Terstruktur)

```mermaid
flowchart TD
    subgraph FASE1["Fase 1: Pre-Flight Harmonization"]
        A1["Baca master_dim_pemda_uu23.md (201 butir)"]
        A2["Baca master_dim_24_kl_uu23.md + 24 file dim_resmi_*.md"]
        A3["Kompilasi dataset staging JSON terstandarisasi"]
    end

    subgraph FASE2["Fase 2: Safety & Skema Database"]
        B1["Snapshot backup: dim_uu23_konsolidasi_backup_20261016"]
        B2["Pastikan UNIQUE constraint pada id_dim"]
    end

    subgraph FASE3["Fase 3: ETL ke dim_uu23_konsolidasi"]
        C1["Upsert 201 butir DIM Daerah"]
        C2["Enrich & Upsert 109 butir DIM K/L"]
        C3["Verifikasi total 310 butir di database"]
    end

    subgraph FASE4["Fase 4: RAG Vector Ingestion (pgvector)"]
        D1["Vektorisasi nomic-embed-text via Ollama"]
        D2["Ingest namespace puu:regulasi:sarmak_daerah"]
        D3["Ingest namespace puu:regulasi:sarmak_kl"]
        D4["Test cosine similarity & hybrid search"]
    end

    subgraph FASE5["Fase 5: Rekonsiliasi API Backend & Handover"]
        E1["Harmonisasi endpoint evaluasi_uu23.py (Postgres priority + JSON fallback)"]
        E2["Pengujian endpoint /api/uu23/dim/items & /dim-daerah/items"]
        E3["Penyusunan laporan hasil akhir di docs/"]
    end

    FASE1 --> FASE2 --> FASE3 --> FASE4 --> FASE5
```

### Rincian Pelaksanaan:

- **Fase 1: Pre-Flight Harmonization (Penyelarasan Data Audit MD)**
  - Mengembangkan skrip parsing & staging yang mengekstrak 201 butir dari `storage/reports/master_dim_pemda_uu23.md` / `.json` dan 109 butir dari `storage/reports/master_dim_24_kl_uu23.md` / `dim_resmi_uu23_*.md`.
  - Memperkaya butir dengan nomor surat dan tanggal otentik dari GDrive index.

- **Fase 2: Safety Backup & Skema Database**
  - Membuat tabel backup `dim_uu23_konsolidasi_backup_20261016`.
  - Memastikan skema tabel dan constraint unik `id_dim` siap menerima upsert.

- **Fase 3: Ingestion ke Relasional (`dim_uu23_konsolidasi`)**
  - Mengeksekusi sinkronisasi relasional.
  - Memverifikasi hitungan baris: dari 109 baris menjadi **310 baris terpadu** (109 K/L + 201 Daerah).

- **Fase 4: Ingestion ke Vektor RAG (`knowledge_documents`)**
  - Mengalirkan butir teks ke Ollama `nomic-embed-text` (768-dim).
  - Menyimpan ke namespace resmi `puu:regulasi:sarmak_daerah` dan `puu:regulasi:sarmak_kl`.
  - Menguji akurasi temu-balik semantik.

- **Fase 5: Rekonsiliasi Backend Router & Verifikasi Akhir**
  - Memperbarui `src/routers/evaluasi_uu23.py` agar endpoint `/dim-daerah/items` dapat mengambil langsung dari basis data PostgreSQL `dim_uu23_konsolidasi WHERE id_dim LIKE 'DIM-UU23-%'` dengan fallback JSON jika offline.
  - Menguji respon API melalui HTTP test / unit test.
  - Dokumentasi hasil akhir di direktori `workspace/korespondensi-server/docs/`.

---

## 6. Kriteria Keberhasilan (Definition of Done)

1. [ ] Backup tabel fisik `dim_uu23_konsolidasi_backup_20261016` dibuat dan terverifikasi.
2. [ ] Tabel `dim_uu23_konsolidasi` memuat lengkap **310 butir DIM** (201 Daerah + 109 K/L).
3. [ ] Tidak ada duplikasi atau data hilang selama proses upsert.
4. [ ] Namespace `puu:regulasi:sarmak_daerah` dan `puu:regulasi:sarmak_kl` di `knowledge_documents` terisi vektor aktif.
5. [ ] Endpoint FastAPI `/api/uu23/dim/items` dan `/api/uu23/dim-daerah/items` berhasil mengembalikan data dari database dengan status `200 OK`.
6. [ ] Dokumen laporan dan catatan teknis tersimpan rapi di direktori `docs/` sesuai prinsip *Storage Isolation*.
