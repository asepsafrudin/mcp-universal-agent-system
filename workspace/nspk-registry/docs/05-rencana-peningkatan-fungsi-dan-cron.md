# Dokumen Peningkatan Fungsi & Integrasi Cronjob: `nspk_core`

**Objek Modul:** `/home/aseps/MCP/workspace/nspk-registry/nspk_core`  
**Komponen:** `harvester/`, `extractor/`, `importer/`  
**Status Evaluasi:** Memerlukan Refactoring Arsitektur Data & Otomasi Cron Rutin  
**Tanggal:** 17 November 2026  

---

## 1. Temuan Hasil Pemeriksaan Cronjob Rutin

Berdasarkan pemeriksaan langsung pada `crontab -l` dan `config/cron-registry.json`:

```text
0 21 */5 * * /home/aseps/MCP/.venv/bin/python /home/aseps/MCP/scripts/cron/cron_monitor_peraturan_bpk.py
0 21 */5 * * /home/aseps/MCP/.venv/bin/python /home/aseps/MCP/scripts/cron/cron_monitor_peraturan_goid.py
```

### Anomali & Kesenjangan (*Gaps*):
1. **Cronjob BPK Berjalan Terisolasi (Siloed Execution)**:
   - Skrip `cron_monitor_peraturan_bpk.py` berjalan setiap 5 hari sekali, namun ia memasukkan data ke `memories` (pgvector namespace `puu:regulasi:pencari`) dan file state lokal `peraturan_bpk_state.json`.
   - **Sama sekali belum terhubung ke tabel `nspk_regulasi_master` atau `nspk_klausul_pasal`**.
2. **Tidak Ada Cronjob Otomatis untuk `nspk-registry`**:
   - Modul `nspk-registry` saat ini **100% dipicu manual** via CLI (`cli.py harvest`, `cli.py extract-pdf`).
   - Tidak ada jadwal periodik untuk memindai pembaruan regulasi pada 32 urusan konkuren UU 23/2014.
3. **Ketidaksesuaian Scraping Engine**:
   - Skrip cron lama masih memakai `httpx` + `BeautifulSoup` statis (sering terblokir atau lambat), sedangkan `nspk_core/harvester` sudah menggunakan **Lightpanda V8 Engine** yang jauh lebih cepat (< 2 detik).

---

## 2. Peta Rencana Peningkatan Fungsi (*Enhancement Roadmap*)

```mermaid
flowchart TD
    subgraph Cron ["1. Otomasi Terjadwal (Cron Layer)"]
        CRON_SCHED["Cron Rutin: 0 22 */3 * *<br/>cron_nspk_living_harvest.py"]
    end

    subgraph Harvester ["2. Peningkatan Harvester (nspk_core/harvester)"]
        H1["Multi-Query 32 Urusan Terjadwal"]
        H2["Deteksi Dinamis Status Dicabut/Mengubah"]
        H3["Incremental State Tracker"]
    end

    subgraph Extractor ["3. Peningkatan Extractor (nspk_core/extractor)"]
        E1["pymupdf-layout / OCR Fallback"]
        E2["Pengenal Matriks Tabel SPM Lanjutan"]
        E3["Pemberi Skor Keyakinan Otomatis (G1)"]
    end

    subgraph Importer ["4. Penataan Importer (nspk_core/importer)"]
        I1["Pensiunkan JSON Hardcoded Statis"]
        I2["Migrasi ke Seeder/Sync Terverifikasi JDIH"]
    end

    CRON_SCHED --> H1
    H1 --> H2 --> H3
    H3 -->|URL PDF Baru| E1
    E1 --> E2 --> E3
    I1 --> I2
```

---

## 3. Rincian Teknis Peningkatan per Komponen

### A. Modul Harvester (`nspk_core/harvester/`)
* **Masalah Saat Ini**:
  - `harvest_service.py` hanya memanen satu bidang jika dipanggil manual lewat argumen CLI.
  - Query pencarian masih statis (`Standar Pelayanan Minimal {nama}`, `NSPK {nama}`).
* **Target Peningkatan**:
  1. **Batch Harvesting 32 Urusan**:
     - Tambahkan fungsi `harvest_all_bidang(limit_per_bidang=5)` yang beriterasi otomatis pada tabel `static.uu23_lampiran_bidang` (A s.d. FF) dengan jeda adaptif (*politeness rate-limit*).
  2. **Pelacak Status Keberlakuan Tingkat Klausul**:
     - Parsing metadata relasi pencabutan BPK secara mendalam (`Mencabut` / `Dicabut oleh`) untuk memperbarui kolom `status_keberlakuan` dan mengisi tabel `nspk_riwayat_perubahan` (yang saat ini masih 0 baris).
  3. **Tautan Langsung PDF yang Andal**:
     - Tangani tautan PDF yang berada di balik redirect JavaScript atau sub-domain JDIH kementerian terkait.

---

### B. Modul Extractor (`nspk_core/extractor/`)
* **Masalah Saat Ini**:
  - Jika PDF bertipe *scanned* raster (citra hasil scan fotokopi), sistem langsung berhenti dengan error `Teks terlalu pendek (perlu OCR)`.
  - Tabel matriks SPM pada lampiran PDF multi-halaman sering terputus jika melewati batas halaman (*cross-page tables*).
* **Target Peningkatan**:
  1. **Integrasi Tiered OCR (Sesuai Aturan Workspace)**:
     - Terapkan hierarki OCR workspace: jika teks digital kosong, kirim halaman target ke Tier 1 (`docTR` lokal port `8090` atau VLM Flash) sebelum menyerah.
  2. **Pendeteksian Matriks Lampiran Multi-Kolom**:
     - Gunakan heuristik deteksi header tabel SPM (Kolom: *Jenis Layanan, Mutu Teknis, Penerima Hak, Instansi Pelaksana*) untuk menghasilkan JSONB terstruktur pada `nspk_lampiran_tabel`.
  3. **Otomasi Deteksi Konsiderans UU 23/2014**:
     - Parser khusus pada bagian `Mengingat:` untuk langsung mendeteksi apakah regulasi mengutip UU 23/2014 atau masih mengutip UU 32/2004 (indikator regulasi usang).

---

### C. Modul Importer (`nspk_core/importer/`)
* **Masalah Saat Ini**:
  - Bergantung pada berkas lokal `inventaris_nspk_terstruktur.json` yang hanya memuat 3 bidang (G, Q, Z), tanpa URL PDF, dan judul terpotong.
* **Target Peningkatan**:
  1. **Depresiasi Sumber Statis**:
     - Ganti peran `importer` dari sekadar pembaca JSON mentah menjadi modul **Data Hydrator / Normalizer**.
  2. **Sinkronisasi Balik dari Master BPK**:
     - Buat skrip *enrichment job* yang membaca 262 regulasi baseline di database, lalu mencari padanan judul lengkap, tautan PDF, dan status aktifnya di JDIH BPK secara otomatis.

---

### D. Pembangunan Cronjob Rutin Terpadu (`cron_nspk_living_harvest.py`)
Tambahkan satu cron script terdaftar di `config/cron-registry.json`:

```python
# Jadwal Rekomendasi: Tiap 3 hari pukul 22:00 WIB (0 22 */3 * *)
# Alur Kerja:
1. Scan 32 Bidang di static.uu23_lampiran_bidang.
2. Identifikasi urusan yang RAWAN_VACUUM (regulasi < 3).
3. Jalankan Lightpanda Harvester untuk urusan target.
4. Jika ditemukan PDF baru:
   - Unduh dan verifikasi SHA-256.
   - Jalankan LegalPdfExtractor (ekstraksi pasal & lampiran).
5. Catat log eksekusi ke logs/cron_nspk_living_harvest.log.
```
