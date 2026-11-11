# Sesi TASK-221 — Atomisasi Hulu Gap Lampiran UU 23/2014

**Tanggal disiapkan:** 2026-10-18
**Task:** `tasks/04_backlog/TASK-221-atomisasi-hulu-gap-lampiran-uu23.md`
**Sifat:** Tindak lanjut TASK-220. Fase 0–4 read-only; Fase 5 mutasi setelah persetujuan.

---

## 0. Baca dulu (urutan wajib)

1. `tasks/04_backlog/TASK-221-atomisasi-hulu-gap-lampiran-uu23.md`
2. `tasks/05_status_reports/TASK-221-status.md`
3. `storage/reports/gap_lampiran_uu23.md` — temuan TASK-220
4. `storage/reports/status_sub_urusan_uu23.json` — 41 sub `ADA_MASUKAN` dengan bukti hulu
5. `storage/reports/gap_lampiran_uu23_bukti_hulu.json` — dokumen+baris bukti
6. `storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.json` — skema record target (read-only)
7. `storage/reports/katalog_usulan_lampiran_uu23.json` — batas usulan baru (di luar scope)

## 1. Kondisi awal

- 41 sub punya bukti hulu, 0 record master.
- Prioritas 1: C (9 sub, matriks Kementerian PU) + I (4 sub, matriks Badan Pangan Nasional).
- Prioritas 2: N (2), H (6), R (6).
- Prioritas 3: X (3), F (2), B (2), O (1), W (1), AA (1), V (1), E (2), Q (1).

## 2. Fase dan gate

| Fase | Isi | Gate |
| :--- | :--- | :--- |
| 0 | Skema staging + validator + aturan ID/dedupe | Skema tersedia; nol mutasi |
| 1 | Atomisasi C + I (13 sub) | 13/13 lengkap; 0 duplikat |
| 2 | Atomisasi N + H + R (14 sub) | 14/14 teratomisasi/beralasan |
| 3 | Atomisasi X/F/B/O/W/AA/V/E/Q (14 sub) | 14/14 teratomisasi/beralasan |
| 4 | Dry-run diff + paket intake | 41/41 akuntabel; owner setuju |
| 5 | Apply + audit | Backup; P1=0; rekon 787+delta |

## 3. Batasan keras

- Tanpa `sudo`; Python lewat `/home/aseps/MCP/.venv/bin/python`.
- Fase 0–4 **read-only**; jangan menyentuh master.
- Fase 5 wajib: backup bertimestamp → dry-run → `--apply` → persetujuan eksplisit.
- Jangan mengarang teks: setiap record wajib punya kutipan verbatim + dokumen + halaman.
- Jangan mengubah `BATANG_TUBUH`/`KAJIAN_NARATIF`.
- Jangan membuat sub-urusan baru; itu scope TASK-223.
- Artefak staging/laporan di `storage/`; skrip di `workspace/evaluasi-uu23-2014/scripts/`.

## 4. Perintah kerja

```bash
cd /home/aseps/MCP
.venv/bin/python workspace/evaluasi-uu23-2014/scripts/audit_fragmen_lanjutan.py --strict
make tasks-check && make lint
```

## 5. Definisi selesai

- 41/41 sub berstatus `TERATOMISASI` atau `TIDAK_DAPAT_DIPECAH` + alasan.
- Staging record lengkap, unik, dan berprovenans.
- Dry-run diff disetujui owner sebelum apply.
- Audit `--strict` P1=0; rekon master + matriks.
- Nol mutasi tanpa backup + persetujuan.
