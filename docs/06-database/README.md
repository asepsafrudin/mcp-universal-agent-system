# 06-database — Manajemen Data & Memori

> Pusat informasi skema database, memori jangka panjang (LTM), dan protokol akses data.

---

## 📋 Konten Utama (Database Core)

| File | Deskripsi |
|------|-----------|
| [`01-schema-architecture.md`](./01-schema-architecture.md) | Arsitektur skema PostgreSQL, pgvector, dan manajemen namespace (Migration). |
| [`02-agent-db-protocol.md`](./02-agent-db-protocol.md) | Aturan dan catatan penting bagi AI Agent untuk mengakses database. |
| [`03-debugging-checklist.md`](./03-debugging-checklist.md) | Langkah-langkah pengecekan jika terjadi masalah koneksi atau error DB. |
| [`04-startup-matrix.md`](./04-startup-matrix.md) | Matriks kesiapan layanan database saat startup sistem. |
| [`05-knowledge-rag-deep-dive.md`](./05-knowledge-rag-deep-dive.md) | Detail teknis integrasi RAG (Retrieval-Augmented Generation) dan LTM. |
| [`06-ula-surat-luar-relation-fix.md`](./06-ula-surat-luar-relation-fix.md) | Solusi pemulihan mandiri (self-healing) untuk relasi disposisi eksternal ULA & lampiran Drive. |
| [`07-ocr-maturity-audit.md`](./07-ocr-maturity-audit.md) | Analisis kuantitatif kedewasaan, akurasi, tingkat koreksi, dan keandalan data docTR vs Google Vision. |
| [`pipeline_uu23_relational_baseline.md`](./pipeline_uu23_relational_baseline.md) | Pipeline satu arah JSON kanonik → tabel relasional Lampiran UU 23/2014, termasuk residual pra-eksisting. |

---

## 🗂️ Sub-Direktori

### 📋 [SOP](./sop/)
Kumpulan prosedur operasional standar untuk tugas database spesifik:
- Ekstraksi tanggal surat PUU.

### 🔍 [Investigations](./investigations/)
Hasil audit dan investigasi database historis:
- Database connection & integrity investigation reports.

---

## 🛠️ Panduan Bagi Agent

1.  **Cek Koneksi**: Selalu gunakan `03-debugging-checklist.md` jika mendapat error `connection refused`.
2.  **Pahami Namespace**: Baca `01-schema-architecture.md` untuk memahami bagaimana data diisolasi.
3.  **Akses Terpadu**: Gunakan `05-knowledge-rag-deep-dive.md` sebagai referensi saat mengimplementasikan fitur pencarian semantik.

---

*Terakhir Diperbarui: 2026-10-20*
