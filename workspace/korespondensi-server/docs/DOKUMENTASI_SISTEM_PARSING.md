# Dokumentasi Teknis: Sistem Parsing & Validasi Nomor ND (Arsip Daerah) - Versi 2026

## 1. Ringkasan Eksekutif
Sistem ini merupakan mesin validasi dan enrichment data otomatis untuk kolom `NOMOR ND` pada database kearsipan daerah. Sistem ini menjembatani kesenjangan antara format penomoran surat internal dinas (yang sering bervariasi dan mengandung kode lokal) dengan standar baku **Permendagri No. 83 Tahun 2022** tentang Kode Klasifikasi Arsip.

**Tujuan Utama:**
- Menstandarisasi data arsip masuk/keluar.
- Memvalidasi kebenaran kode klasifikasi terhadap perihal surat.
- Mengurangi intervensi manual dalam proses indexing arsip.
- Menyediakan data terstruktur untuk analisis kinerja organisasi (SLA).

---

## 2. Arsitektur Data & Alur Proses

### 2.1 Sumber Data
1.  **Referensi Pusat**: `docs/kodefikasi_arsip_full.json` (Tree structure Permendagri 83/2022).
2.  **Mapping Bridge**: Konfigurasi lokal yang memetakan unit kerja/internal code ke kode referensi (misal: "SD.IV" -> "500.7").
3.  **Input Data**: Database PostgreSQL (`mcp_knowledge`) - Tabel: `surat_masuk_puu_internal`, `surat_keluar_puu`.

### 2.2 Alur Pipeline Parsing
```mermaid
graph TD
    A[Input: Nomor ND Mentah] --> B[Preprocessing & Normalisasi]
    B --> C{Ekstraksi Kode Utama}
    C -->|Kode Valid| D[Lookup Referensi Pusat]
    C -->|Kode Invalid/Tidak Lengkap| E[Context-Aware Correction]
    E -->|Deteksi Kata Kunci Perihal| F[Auto-Correct Kode]
    E -->|Gagal Auto-Correct| G[Mapping Bridge Unit Kerja]
    G --> H[Fallback ke Parent Code]
    D --> I[Enrichment Metadata]
    F --> I
    H --> I
    I --> J[Output: JSON & Database Entry]
```

---

## 3. Komponen Inti & Logika Bisnis

### 3.1 Preprocessing & Normalisasi (ULA Standard)
Sebelum parsing, string `NOMOR ND` dibersihkan dari noise format yang sering muncul akibat input manual di ULA:
- **Normalisasi Pemisah**: Mengubah `-` menjadi `.` pada bagian kode (contoh: `500-8` → `500.8`).
- **Pembersihan Spasi**: Menghapus spasi berlebih di sekitar separator `/`.
- **Dynamic Segment Detection**: Sistem menggunakan Regex untuk mendeteksi mana yang merupakan Tahun, Unit Kerja (`BU`, `KEU`, `PUU`), dan Kode Klasifikasi.

### 3.2 Strategi Intelijen Validasi (Triangulasi)

Sistem menggunakan prinsip **Triangulasi Data** untuk menentukan tingkat validitas:

1.  **Unit vs Kode**: Setiap unit memiliki "Kamus Ekspektasi Kode".
    - `KEU` (Keuangan) → Ekspektasi: `900`.
    - `PUU` (Hukum) → Ekspektasi: `100` atau `180`.
    - `PRC` (Perencanaan) → Ekspektasi: `000.3`.
2.  **Substansi vs Kode**: Menganalisis kata kunci pada "Perihal" untuk mengonfirmasi kode klasifikasi.
3.  **Otonomi Nomor Urut**: Sistem mengakui bahwa nomor urut bersifat independen per bagian.

---

## 4. Anomaly Scoring & Quality Flagging

Sistem memberikan nilai **Anomaly Score (0-100)** untuk setiap input:

| Score | Status | Deskripsi |
| :--- | :--- | :--- |
| **0 - 20** | **CLEAN** | Struktur sempurna, kode sesuai dengan unit dan perihal. |
| **21 - 50** | **WARNING** | Struktur standar, namun kode tidak ditemukan di Permendagri (Fallback ke Induk). |
| **51 - 80** | **ANOMALY** | Ketidaksesuaian antara Unit dan Kode (misal: Unit KEU memakai kode 100). |
| **81 - 100** | **CRITICAL** | Kontradiksi total antara Perihal, Kode, dan Unit. Potensi salah input fatal. |

---

## 5. Spesifikasi Teknis Parser Intelijen (`src/parser_nomor_nd.py`)

### 5.1 Contoh Pemetaan Struktur Sekretariat
**Input**: `900.1.8.2/112/BU/SET`
**Hasil Mapping**:
```json
{
  "kode_klasifikasi": "900.1.8.2",
  "nomor_urut": "112",
  "unit_pengolah": "BU",
  "unit_induk": "SET",
  "validation": {
    "is_consistent": true,
    "deskripsi": "Pembayaran Honorarium/Upah",
    "anomali_score": 0
  }
}
```

---

## 6. Integrasi Master Struktur (Bangda 2026)

Parser terintegrasi dengan `src/master_struktur_bangda2026_final.json` untuk:
- Memvalidasi hirarki Subdit di bawah Direktorat.
- Memastikan singkatan unit (misal: `SD.I`) terpetakan ke nama bidang yang benar sesuai struktur organisasi terbaru.

---

*Dokumen ini versi 2.1 (2026 Intelligence Edition). Terakhir diperbarui: 20 April 2026.*
*Fokus: Validasi Struktural & Anomaly Detection.*
