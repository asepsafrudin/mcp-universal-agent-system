# Hasil Sesi — 2026-10-22 (Publikasi, Dokumentasi & Audit)

**Status:** sesi ditutup · pekerjaan berlanjut besok
**Prompt berikutnya:** [prompt-sesi-272-netralisasi-tautan.md](prompt-sesi-272-netralisasi-tautan.md)
**Task:** TASK-264 ✓ · TASK-268 ✓ · TASK-271 · TASK-272 (aktif)

---

## 1. Yang selesai hari ini

| Task | Hasil |
|---|---|
| TASK-268 | 3 dokumen resmi: `spesifikasi-sistem.md`, `alur-kerja.md`, `kesiapan-audit-forensik.md` |
| TASK-264 | Audit pra-publikasi: `storage/reports/audit-pra-publikasi.md` |

Penyesuaian teknis yang menyertai: **hash master diseragamkan** — dashboard,
atestasi, dan halaman publik kini memakai sha256 `…json` (`942b5774…`);
sebelumnya halaman publik memakai hash `…jsonl`.

## 2. Temuan audit (ringkas)

| Temuan | Tingkat | Dampak |
|---|---|---|
| 804 tautan `drive.google.com`; 3/3 sampel terbuka tanpa izin | **tinggi** | redaksi dapat dilewati |
| 185 tautan `/review`, 19 `.md`, 2 `file://` | sedang | 404 / bocor path lokal |
| 1 fragmen NIP 12 digit (Jatim Matriks) | rendah | perlu dilengkapi |
| `/health` membocorkan path absolut | rendah | internal |

Guard terverifikasi: `sumber/*.pdf`, `/openapi.json`, traversal → 404.

**Keputusan yang disarankan:** tayangkan `/` saja untuk rapat; tahan
`/dokumen/` dan `/arsip/` sampai TASK-272 selesai.

## 3. Keadaan sistem saat sesi ditutup

- Layanan 8085 berjalan (uvicorn manual), rute dan guard seperti sebelumnya.
- Dataset tidak diubah pada sesi ini: 814 record · 769 aktif · lint **LOLOS**.
- Tidak ada perubahan pada HTML publik — TASK-272 belum dieksekusi.

## 4. Titik lanjut besok

1. **TASK-272** — netralisasi tautan + redaksi NIP (detail markup di §6 task).
2. **TASK-265** — pemisahan rute publik vs internal.
3. **TASK-266** — systemd + tunnel TLS.
4. **TASK-267** — hardening & observabilitas.
5. **TASK-270** — runbook take-down & bukti.

## 5. Temuan yang masih terbuka

- **TASK-271** — 21 record aktif hasil pemecahan KL-17-002 belum ada di
  `strict-presentasi.jsonl` (780 dari 814).
- Kode dan dataset belum terversikan git (`workspace/`, `storage/` di-ignore) —
  keputusan pemilik.
- Belum ada append-only log perubahan; jejak mengandalkan skrip + backup.
- 238 direktori backup tanpa kebijakan retensi.
