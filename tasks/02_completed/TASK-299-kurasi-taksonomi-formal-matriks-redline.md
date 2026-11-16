# TASK-299: Kurasi Taksonomi Formal Pemerintahan pada Dokumen Matriks Komparasi Redline UU 23/2014

**Dibuat:** 2026-10-28  
**Status:** COMPLETED  
**Priority:** HIGH  
**Assignee:** Antigravity / AI Agent  

---

## 1. Latar Belakang & Tujuan

Dokumen **`arsip/matriks-komparasi-perubahan-uu23-redline.html`** (dan berkas sumber Markdown-nya `workspace/korespondensi-server/docs/matriks-komparasi-perubahan-uu23-redline.md`) merupakan instrumen analitis hukum utama dalam menyajikan perbandingan naskah asli vs usulan perubahan UU No. 23/2014.

Saat ini, beberapa elemen judul, header tabel, dan teks pengantar masih menggunakan terminologi teknis internal perekayasa perangkat lunak (seperti: *"Struktur Strict"*, *"Peta mesin yang direkonsiliasi"*, *"record dipindah bukan dihapus"*, *"Gate I/II"*). Agar dokumen ini memiliki wibawa dan kedudukan yang setara dengan dokumen resmi birokrasi pemerintahan (Naskah Akademik, Daftar Inventarisasi Masalah/DIM, dan Kertas Posisi Regulasi), diksi dan taksonominya perlu dikurasi mengikuti kaidah tata naskah dinas Permendagri No. 1/2023 dan UU No. 12/2011 jo UU No. 13/2022.

**Tujuan TASK-299:**
1. Menyelaraskan judul utama dokumen dan header topbar menjadi standar resmi perancangan perundang-undangan.
2. Meningkatkan taksonomi bagian Rekonsiliasi Eksekutif dari istilah teknis database/mesin ke terminologi telaah yuridis akuntabel (prinsip preservasi aspirasi *zero-entity-loss*).
3. Memformalkan nomenklatur dan deskripsi Bagian K1 s.d. K4 menjadi klaster telaah akademik dan harmonisasi norma.
4. Memperbarui generator (`generate_matriks_komparasi_redline_v4.py`), renderer (`render_matriks_html.py`), dan melakukan regenerasi serta sinkronisasi artefak HTML di `storage/reports/arsip_html_publik/` dan `public/assets/`.

---

## 2. Rencana Eksekusi Bertahap

### Fase 1: Pembaruan Template & Teks Generator Python (`generate_matriks_komparasi_redline_v4.py`)
- Ubah H1 dan sub-heading:
  - Dari: `# Matriks Komparasi Usulan Perubahan UU No. 23 Tahun 2014 — Struktur Strict`  
    Menjadi: `# Naskah Komparasi Perubahan Materi Muatan UU No. 23 Tahun 2014 (Sanding Redline & Harmonisasi Norma)`
  - Dari: `## Pemisahan Redline Normatif (I/II) dan Kajian (K1–K4)`  
    Menjadi: `## Klasifikasi Komparasi Normatif (Bagian I/II) dan Klaster Telaah Yuridis (Bagian K1–K4)`
- Selaraskan diksi Landasan Data & Peta:
  - Dari: `Peta presentasi: strict-presentasi.jsonl — peta mesin yang direkonsiliasi terhadap master aktif.`  
    Menjadi: `Instrumen Inventarisasi: strict-presentasi.jsonl — matriks klasifikasi dan rekonsiliasi yuridis terhadap naskah aspirasi aktif.`
  - Dari: `Prinsip: record yang tidak lagi tampil di kolom redline dipindah ke Bagian K1–K4, bukan dihapus.`  
    Menjadi: `Prinsip Akuntabilitas: Materi muatan yang tidak diklasifikasikan sebagai norma redline dialihkan ke Klaster Telaah Yuridis (Bagian K1–K4) guna menjamin keutuhan seluruh aspirasi (Zero-Entity-Loss).`
- Formalkan teks pengantar Bagian K1–K4:
  - K1: `🔎 BAGIAN K1 — KAJIAN NARATIF & PERTIMBANGAN AKADEMIK (LAMPIRAN URUSAN)`
  - K2: `📚 BAGIAN K2 — INVENTARISASI MASALAH YURIDIS & EVALUASI EMPIRIS (BATANG TUBUH & LAMPIRAN)`
  - K3: `⚖️ BAGIAN K3 — HARMONISASI HUKUM & SINKRONISASI REGULASI (UJI MATERI MK & PERATURAN PERUNDANG-UNDANGAN)`
  - K4: `🗂️ BAGIAN K4 — STATUS REKOMENDASI & TINDAK LANJUT REGULASI`

### Fase 2: Penyelarasan Renderer HTML (`scripts/render_matriks_html.py`)
- Ubah `<title>` dan topbar `<h1>` menjadi: `Naskah Komparasi Perubahan UU No. 23 Tahun 2014 — Sanding Redline & Harmonisasi Norma`.
- Perbarui footer metadata pelacakan agar mencerminkan taksonomi formal.

### Fase 3: Regenerasi Dokumen Markdown & HTML
- Jalankan `generate_matriks_komparasi_redline_v4.py` untuk memperbarui Markdown kanonik.
- Jalankan `render_matriks_html.py` untuk menghasilkan HTML teredaksi.
- Sinkronkan ke `storage/reports/arsip_html_publik/` dan `public/assets/`.

### Fase 4: Pengujian & Dokumentasi
- Jalankan tes relevan (`pytest workspace/evaluasi-uu23-2014/tests/test_insight.py`).
- Catat keputusan di `docs/keputusan.md` dan perbarui `tasks/tasks_manifest.json`.

---

## 3. Acceptance Criteria

- [x] Seluruh judul, sub-judul, dan catatan metodologi pada generator v4 selaras dengan taksonomi resmi kedinasan.
- [x] Dokumen HTML hasil render menampilkan H1 dan topbar formal: *Naskah Komparasi Perubahan Materi Muatan UU No. 23 Tahun 2014 (Sanding Redline & Harmonisasi Norma)*.
- [x] Bagian K1–K4 memiliki nomenklatur resmi yang berwibawa di mata pembuat kebijakan / pimpinan birokrasi.
- [x] Berkas HTML di `storage/reports/arsip_html_publik/` dan `public/assets/` tersegarkan secara sinkron.
- [x] Unit test `test_insight.py` lulus 100% (exit 0).
- [x] Keputusan resmi tercatat di `docs/keputusan.md`.

---

## 4. Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---|---|---|---|
| 2026-10-28 | ACTIVE | agent | Rencana TASK-299 disusun dan didaftarkan ke manifest |
| 2026-10-28 | COMPLETED | agent | Taksonomi diksi diselaraskan, generator/renderer diperbarui, Markdown/HTML diregenerasi & dipublikasi, tes 9/9 lulus |
