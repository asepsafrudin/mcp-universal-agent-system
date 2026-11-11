# Prompt Sesi 233 — Sinkronisasi Baseline Relasional 9 Atom Lampiran UU 23/2014

**Task:** [TASK-233](../../../tasks/02_completed/TASK-233-sinkronisasi-baseline-relasional-lampiran-uu23.md)
**Status:** COMPLETED (2026-10-20)
**Dibuat:** 2026-10-19
**Sifat:** prompt arsip — task sudah dieksekusi. Lihat [`sesi-233-hasil.md`](sesi-233-hasil.md).

> **Catatan:** prompt ini disimpan sebagai jejak eksekusi. Jangan dijalankan ulang tanpa
> keputusan owner baru; 8 residual pra-eksisting tercatat di task dan status report.

---

## 1. Ringkasan

TASK-230/231 memperbaiki baseline `matriks_komparasi_lampiran_uu23.json`, tetapi tabel relasional
`uu23_lampiran_kewenangan` / `_butir` belum ikut. Audit read-only menemukan **9 atom** berbeda
(`BB_sub_2`, `EE_sub_1..3`). Task ini menyinkronkan JSON → DB secara bertarget, dengan dry-run,
backup, `--apply`, idempotensi, dan drift-test paritas isi.

## 2. Prompt siap paste

```text
Lanjutkan proyek Evaluasi UU 23/2014 — sesi baru: TASK-233 (Sinkronisasi Baseline Relasional 9 Atom Lampiran UU 23/2014).

## BACA DULU (urutan wajib, jangan mulai sebelum selesai)
1. workspace/evaluasi-uu23-2014/docs/prompt-sesi-233-sinkronisasi-baseline-relasional.md
2. tasks/02_completed/TASK-233-sinkronisasi-baseline-relasional-lampiran-uu23.md
3. tasks/05_status_reports/TASK-233-status.md
4. storage/reports/matriks_komparasi_lampiran_uu23.json (READ-ONLY; sha256 3276e03c96594e39d0cdbd22e2176af0d656c46d75de6a12abd058222272d1fe)
5. scripts/build_matriks_komparasi_uu23.py (perhatikan arah DB → JSON di baris 66–75; JANGAN dijalankan untuk "sync")
6. scripts/audit_atom_lampiran_uu23.py
7. scripts/audit_uu23_lampiran.py
8. core/mcp-unified/scripts/uu23_relational_schema.sql
9. core/mcp-unified/scripts/load_uu23_to_postgres.py (hanya untuk memahami; DILARANG dipakai: beda JSON + TRUNCATE)
10. tasks/02_completed/TASK-230-rekonstruksi-pengelolaan-hutan-08-094-baseline-bb.md
11. tasks/02_completed/TASK-231-rekonstruksi-matriks-ee-perindustrian-dan-catatan-dd.md
12. storage/reports/pgvector-uu23-sync-20261019_165416.md (provenans sesi sebelumnya; BUKAN objek task ini)

## KONDISI AWAL TERVERIFIKASI (2026-10-19)
- JSON baseline kanonik: sha256 3276e03c96594e39d0cdbd22e2176af0d656c46d75de6a12abd058222272d1fe.
- Tabel: bidang 32, sub_urusan 164, kewenangan 492, butir 565.
- 9 atom drift (JSON kanonik vs DB), lengkap dengan id DB:
  - BB/2/pemerintah_pusat — id 430 — JSON 7 butir, DB 6
  - BB/2/daerah_provinsi — id 431 — JSON 8 butir, DB 3
  - EE/1/pemerintah_pusat — id 475 — JSON 1 butir, DB 0; teks lama masih di teks_umum
  - EE/1/daerah_provinsi — id 476 — JSON 1 butir, DB 0
  - EE/1/daerah_kabupaten_kota — id 477 — JSON 1 butir, DB 0
  - EE/2/pemerintah_pusat — id 478 — JSON 4 butir, DB 2
  - EE/3/pemerintah_pusat — id 481 — JSON 1 butir, DB 0; teks lama masih di teks_umum
  - EE/3/daerah_provinsi — id 482 — JSON 1 butir, DB 0
  - EE/3/daerah_kabupaten_kota — id 483 — JSON 1 butir, DB 0
- Estimasi setelah sinkronisasi: total butir 565 → 579 (+14); count 492/164/32 tetap.
- Gate lama hanya memeriksa count "baseline PG 492"; drift isi ini lolos dari gate tersebut.
- Vector store sudah tersinkron dan BUKAN bagian task ini: baseline 584, daerah 823, KL 625.

## GATE 0 — minta keputusan owner (jangan menebak)
D1. Cakupan: patch 9 atom saja (REKOMENDASI) vs sinkronisasi penuh 492 atom.
D2. Arah: JSON kanonik → DB satu arah; JSON read-only; DB tidak boleh menimpa JSON. (Rekomendasi: ya)
D3. Metode: UPDATE/INSERT bertarget per (kewenangan_id, huruf) setelah backup (REKOMENDASI) vs TRUNCATE + rebuild (ditolak).
D4. Drift-test paritas isi (teks_umum + jumlah/isi butir) ditambahkan ke gate repo. (Rekomendasi: ya)
D5. Token: SETUJU TASK-233 <token>; catat token + sha256 di apply manifest, status report, dan laporan akhir.
Jika token belum ada: BERHENTI setelah Fase 0. Jangan menulis ke DB.

## FASE & GATE
- Fase 0: read-only. Verifikasi hash JSON, petakan 9 atom ke id DB, tulis inventory + manifest per-record
  (teks_umum lama → baru; daftar butir huruf/teks lama → baru; alasan TASK-230/231).
  Gate 0: 9/9 terpetakan; manifest lengkap; D1–D5 + token; nol mutasi.
- Fase 1: buat scripts/sync_uu23_relational_baseline.py (dry-run default). Dry-run harus menunjukkan
  diff 9 atom, 0 atom lain, estimasi +14 butir. Buat backup snapshot baris terdampak + manifest sha256.
  Uji jalur negatif (sumber tidak ada, atom tidak ketemu, butir duplikat) → gagal sebelum tulis.
  Gate 1: diff terbatas 9 atom; 0 tulis; backup terbaca.
- Fase 2: --apply setelah token. Verifikasi 9/9 atom identik JSON; 492/164/32 tetap; butir 579;
  0 atom lain berubah (hash before/after); dry-run ulang 0 perubahan; audit --strict P1=0.
  Gate 2: paritas 9/9; 0 regresi; idempoten; audit hijau.
- Fase 3: tambah drift-test paritas JSON ↔ DB untuk 492 atom; daftarkan ke gate repo;
  dokumentasikan route JSON → loader → tabel relasional; laporan + status + gate repo.
  Gate 3: test menggigit saat drift disuntikkan; make tasks-check & make lint hijau.

## BATASAN KERAS
- storage/reports/matriks_komparasi_lampiran_uu23.json READ-ONLY. Jangan menulis/meregenerasinya.
- Jangan menjalankan scripts/build_matriks_komparasi_uu23.py untuk sinkronisasi (arahnya DB → JSON).
- Jangan memakai core/mcp-unified/scripts/load_uu23_to_postgres.py (JSON berbeda + TRUNCATE).
- Jangan mengubah master sarmak, vector store, atau skema tabel.
- Jangan menyentuh atom di luar 9 atom target.
- Backup + manifest sha256 + dry-run default + --apply + token owner sebelum mutasi.
- Tanpa sudo; Python lewat /home/aseps/MCP/.venv/bin/python.
- Jangan mengklaim selesai tanpa bukti query before/after.

## PERINTAH TERSEDIA
cd /home/aseps/MCP
.venv/bin/python scripts/sync_uu23_relational_baseline.py --dry-run        # setelah Fase 1
.venv/bin/python scripts/sync_uu23_relational_baseline.py --backup         # snapshot
.venv/bin/python scripts/sync_uu23_relational_baseline.py --apply --token "SETUJU TASK-233 <token>"
.venv/bin/python scripts/audit_atom_lampiran_uu23.py
.venv/bin/python scripts/audit_uu23_lampiran.py
make tasks-check && make lint

## ARTEFAK
- storage/reports/task-233_inventory.json
- storage/reports/task-233_inventory.md
- storage/reports/task-233_dryrun.json
- storage/reports/task-233_apply_manifest.json
- storage/reports/task-233_idempotence.json
- storage/reports/task-233_report.md
- storage/backups/task-233-relational-<timestamp>/
- workspace/evaluasi-uu23-2014/docs/sesi-233-hasil.md

## DEFINISI SELESAI
- 9/9 atom identik dengan JSON pada teks_umum, jumlah butir, dan isi butir.
- 492 kewenangan / 164 sub-urusan / 32 bidang tetap; total butir 579.
- 0 atom lain berubah (hash before/after); dry-run kedua 0 perubahan.
- Drift-test paritas isi tersedia dan gagal saat disimpangkan.
- Backup + manifest sha256 + token owner tercatat.
- make tasks-check dan make lint hijau; laporan + status diperbarui.

## MULAI DENGAN
Fase 0 read-only: verifikasi sha256 JSON, petakan 9 atom ke id DB, dan tulis
storage/reports/task-233_inventory.json + .md beserta manifest per-record.
Setelah itu BERHENTI di Gate 0 dan ajukan D1–D5 beserta token.
```

---

## 3. Catatan penggunaan

- **Prompt ini sudah dieksekusi pada 2026-10-20.** Jangan jalankan ulang tanpa persetujuan owner baru.
- Paste blok di atas ke sesi baru; jangan mencampur dengan TASK-234.
- Fase 0 read-only; jangan meminta atau menjalankan `--apply` sebelum token.
- Jika hanya ingin inventaris, instruksi "berhenti setelah Fase 0" sudah menjadi default.
- Token dan sha256 wajib muncul di apply manifest, status report, dan laporan akhir.
