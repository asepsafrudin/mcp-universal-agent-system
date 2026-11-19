# Spesifikasi Paparan 12 Slide — Dashboard Evaluasi UU 23/2014 (Multi-Mesin)

> **Skrip Generator Utama:** [`scripts/build_paparan_deckcraft.py`](../scripts/build_paparan_deckcraft.py)  
> **Payload Engine-Agnostic:** `storage/reports/paparan/paparan_payload.json`  
> **Tema Visual:** Cerah & Penuh Warna (*Vibrant Light Theme*: `#FFFFFF`, `#F0F9FF`, `#2563EB`, `#0D9488`, `#F97316`, `#7C3AED`, `#10B981`)

---

## 1. Review Urutan Logis 12 Slide (Makro → Aktor → Substansi → Lampiran)

Urutan slide disusun mengikuti alur deduktif agar pembaca memahami gambaran besar terlebih dahulu sebelum masuk ke bedah pasal dan rincian lampiran urusan:

| Slide | Judul / Fokus Materi | Sumber Data Kanonik | Catatan Urutan |
| :---: | :--- | :--- | :--- |
| **1** | **Sampul Cerah** (`44` Dokumen · `814` Record · `0` PII) | `dashboard_status.json` | Pembuka ringkas dengan 3 *highlight pill* |
| **2** | **Gambaran Umum Dashboard** (KPI, Status Record, Validasi Lint) | `dashboard_status.json` | Fondasi angka & kebersihan data |
| **3** | **Rekapitulasi Aspirasi Pemangku Kepentingan** (Pemda `581`/`71%` vs K/L `188`/`23%`) | `serve/peta_data.py` | **Diletakkan di Slide 3** agar profil pengusul & Top 5 instansi dipahami sebelum masuk ke materi |
| **4** | **Sebaran Target Record, Progres HITL (`2,3%`) & Kanal Publikasi** | `dashboard_status.json` | Menyambungkan target muatan dengan status operasional |
| **5** | **Klasifikasi 4 Tipe Artefak Masukan & Kesiapan Redline** | `dashboard_status.json` | Kesiapan struktur dokumen sumber |
| **6** | **Klaster Prioritas Pasal Krusial — Grafik Top 5 Pasal** | `strict-presentasi.jsonl` | Transisi dari statistik ke materi muatan krusial |
| **7** | **Bedah Yuridis Pasal Krusial (1/2): Pasal 12, Pasal 27, Pasal 251** | `strict-presentasi.jsonl` + `sarmak_master_atomik.jsonl` | 3 kolom berwarna: pengusul & pokok permasalahan yuridis |
| **8** | **Bedah Yuridis Pasal Krusial (2/2): Pasal 14 & Pasal 279** | `strict-presentasi.jsonl` + `sarmak_master_atomik.jsonl` | 2 kolom berwarna: ESDM & *money follows function* |
| **9** | **Harmonisasi Pembagian Urusan Konkuren — Top 10 & 3 Bidang Baru** | `serve/peta_data.py` | `35 bidang · 322 usulan · 3 bidang baru (15) · 4 lintas bidang` |
| **10** | **Matriks Rekapitulasi Bidang Urusan (Top Volume & 3 Bidang Baru)** | `serve/peta_data.py` | Tabel ringkas menyorot status `Bidang Baru` |
| **11** | **Usulan Sub-Urusan Baru (1/2): `14` Usulan (`10` Baru · `4` Penambahan)** | `serve/peta_data.py` | Baris 1–7 (`Sub-Urusan Baru`) |
| **12** | **Usulan Sub-Urusan Baru (2/2): Sisa `3` Baru & `4` Penambahan Eksisting** | `serve/peta_data.py` | Baris 8–14 (penutup rincian lampiran) |

---

## 2. Penggunaan Ulang untuk Mesin Paparan Alternatif

Skrip `scripts/build_paparan_deckcraft.py --dry-run` menghasilkan **`storage/reports/paparan/paparan_payload.json`** yang berisi seluruh data terkurasi untuk ke-12 slide di atas. Mesin alternatif di luar DeckCraft (seperti **PptxGenJS**, **python-pptx**, **Marp**, **Slidev**, **Quarto**, atau **Typst**) cukup membaca `paparan_payload.json` tanpa perlu mengulang logika agregasi data.
