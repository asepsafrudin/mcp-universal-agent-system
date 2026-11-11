# Hasil Sesi TASK-233 — Sinkronisasi Baseline Relasional 9 Atom Lampiran UU 23/2014

**Tanggal:** 2026-10-20  
**Status:** SELESAI  
**Task:** [`TASK-233`](../../../tasks/04_backlog/TASK-233-sinkronisasi-baseline-relasional-lampiran-uu23.md)  
**Laporan Lengkap:** [`storage/reports/task-233_report.md`](../../../storage/reports/task-233_report.md)  
**Apply Manifest:** [`storage/reports/task-233_apply_manifest.json`](../../../storage/reports/task-233_apply_manifest.json)  
**Idempotence Report:** [`storage/reports/task-233_idempotence.json`](../../../storage/reports/task-233_idempotence.json)  
**Inventaris Fase 0:** [`storage/reports/task-233_inventory.md`](../../../storage/reports/task-233_inventory.md)  

---

## Ringkasan

Menuntaskan sinkronisasi baseline satu arah dari `storage/reports/matriks_komparasi_lampiran_uu23.json` (kanonik, read-only) ke tabel database relasional PostgreSQL (`uu23_lampiran_kewenangan` dan `uu23_lampiran_kewenangan_butir`). 

Sinkronisasi memulihkan 9 atom kewenangan yang tertinggal pasca-rekonstruksi TASK-230/231. Database kini konsisten penuh dengan baseline kanonik, dengan total butir bertambah tepat +14 butir (565 → 579) dan tanpa mempengaruhi atom lain.

## Keputusan Owner (Gate 0)

- **D1–D5 DISETUJUI** dengan rekomendasi:
  - D1: Patch bertarget 9 atom saja (`BB_sub_2`, `EE_sub_1..3`).
  - D2: Satu arah (JSON kanonik → DB relasional).
  - D3: UPDATE/INSERT bertarget setelah snapshot backup (tanpa `TRUNCATE`).
  - D4: Drift-test paritas isi didaftarkan ke gerbang repo.
  - D5: Token `SETUJU TASK-233 <token_bebas>` disahkan dan dicatat ke apply manifest.

## Hasil Rekonsiliasi Database

| Tabel / Metrik | Sebelum | Sesudah | Delta | Keterangan |
| :--- | :---: | :---: | :---: | :--- |
| `uu23_lampiran_bidang` | 32 | 32 | 0 | Tetap |
| `uu23_lampiran_sub_urusan` | 164 | 164 | 0 | Tetap |
| `uu23_lampiran_kewenangan` | 492 | 492 | 0 | Tetap |
| `uu23_lampiran_kewenangan_butir` | 565 | **579** | **+14** | Distribusi tepat pada 9 atom target |
| Atom Drift Tersisa | 9 | **0** | -9 | Idempoten terverifikasi |

## Rincian Perubahan 9 Atom

1. **`BB/sub_2/pemerintah_pusat` (ID 430):** + Butir `[g]` (KHDTK) → 7 butir.
2. **`BB/sub_2/daerah_provinsi` (ID 431):** Update teks butir `[c]`, + Butir `[d, e, f, g, h]`, `kosong=False` → 8 butir.
3. **`EE/sub_1/pemerintah_pusat` (ID 475):** Teks umum dikosongkan (pindah ke butir), + Butir `[a]` → 1 butir.
4. **`EE/sub_1/daerah_provinsi` (ID 476):** + Butir `[a]` → 1 butir.
5. **`EE/sub_1/daerah_kabupaten_kota` (ID 477):** + Butir `[a]` → 1 butir.
6. **`EE/sub_2/pemerintah_pusat` (ID 478):** Update teks butir `[b]`, + Butir `[c, d]` → 4 butir.
7. **`EE/sub_3/pemerintah_pusat` (ID 481):** Teks umum dikosongkan (pindah ke butir), + Butir `[a]` → 1 butir.
8. **`EE/sub_3/daerah_provinsi` (ID 482):** + Butir `[a]` → 1 butir.
9. **`EE/sub_3/daerah_kabupaten_kota` (ID 483):** + Butir `[a]` → 1 butir.

## Tooling & Drift Gate yang Ditambahkan

- Script sinkronisasi bertarget & aman: [`scripts/sync_uu23_relational_baseline.py`](file:///home/aseps/MCP/scripts/sync_uu23_relational_baseline.py)
- Snapshot backup otomatis: `storage/backups/task-233-relational-20261020_073704/`
- Unit test paritas isi: [`tests/uu23_relational_parity_test.py`](file:///home/aseps/MCP/tests/uu23_relational_parity_test.py)
- Target makefile: `make test-uu23-parity` & disertakan dalam `make gate`.
