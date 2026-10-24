# TASK-268: Dokumentasi Resmi: Spesifikasi, Alur Kerja, Kesiapan Audit Forensik

**Dibuat:** 2026-10-22
**Status:** COMPLETED 2026-10-22 — dokumen tersusun; sisa temuan dibuka sebagai TASK-271
**Priority:** HIGH
**Assignee:** TBD
**Inisiatif:** Publikasi online sementara untuk presentasi rapat
**Terkait:** docs/sesi-publikasi-online.md

**Target Komponen:**
- `docs/spesifikasi-sistem.md`
- `docs/alur-kerja.md`
- `docs/kesiapan-audit-forensik.md`

---

## 1. Latar Belakang

Belum ada dokumentasi resmi yang menjelaskan sistem, alur kerja, dan kesiapan audit. Tiga dokumen ini yang paling sering diminta saat audit maupun pengajuan dukungan.

## 2. Ruang Lingkup

- Spesifikasi: tujuan, aktor, rute, model data, batasan, dependensi.
- Alur kerja: pipeline stage→manifest→dashboard→payload, peran HITL, gerbang mutu.
- Audit forensik: lineage, hash/manifest, jejak perubahan, atestasi, rollback, log.

## 3. Langkah

1. Inventaris bahan: `inputs/SOURCES.json`, `manifests/dokumen_sumber.json`, `storage/reports/dashboard_status.json`, atestasi, 7 skrip `scripts/apply_*.py` + backup.
2. Susun tiga dokumen dengan rujukan berkas nyata.
3. Sertakan perintah verifikasi yang dapat dijalankan ulang.

## 4. Kriteria Selesai

- [x] Tiga dokumen ada dan saling merujuk.
- [x] Setiap klaim dapat ditelusuri ke berkas atau perintah.
- [x] Dokumen menyebutkan keterbatasan yang diketahui.

## 5. Risiko

- Dokumentasi menyimpang dari implementasi bila tidak diperbarui.
- Klaim berlebihan merusak kredibilitas saat audit.

## 6. Hasil

Dokumen yang dihasilkan:

- `docs/spesifikasi-sistem.md` — tujuan, aktor, arsitektur, rute, model data, batasan, keamanan.
- `docs/alur-kerja.md` — pipeline 5 tahap, peran HITL, gerbang mutu, pola koreksi 9 langkah.
- `docs/kesiapan-audit-forensik.md` — lineage, bukti hash, jejak koreksi, rollback, temuan terbuka.

Temuan yang dibuka sebagai task lanjutan: **21 record aktif tanpa baris
`strict-presentasi`** → TASK-271.

Penyesuaian teknis yang menyertai: hash master diseragamkan — dashboard,
atestasi, dan halaman publik kini memakai sha256 `…json` (`942b5774…`),
sebelumnya halaman publik memakai hash `…jsonl`.
