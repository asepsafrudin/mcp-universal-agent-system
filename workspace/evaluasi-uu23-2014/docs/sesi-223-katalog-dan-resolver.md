# Sesi TASK-223 — Katalog Usulan BARU & Perbaikan Resolver

**Tanggal disiapkan:** 2026-10-18
**Task:** `tasks/04_backlog/TASK-223-katalog-usulan-baru-dan-resolver-uu23.md`
**Sifat:** Tindak lanjut TASK-220. Read-only untuk katalog/skema; patch generator di branch terpisah.

> **Update pasca-TASK-222:** kondisi awal dan prompt siap-paste ada di
> [`prompt-sesi-223-katalog-resolver.md`](./prompt-sesi-223-katalog-resolver.md).
> Dokumen ini tetap menjadi brief fase; prompt tersebut memuat 10 record
> `PERLU_DECISION_OWNER`, 5 record `sub-global`, dan kendala generator untracked.

---

## 0. Baca dulu (urutan wajib)

1. `tasks/04_backlog/TASK-223-katalog-usulan-baru-dan-resolver-uu23.md`
2. `tasks/05_status_reports/TASK-223-status.md`
3. `storage/reports/katalog_usulan_lampiran_uu23.json` — 30 kelompok BARU + disposisi awal
4. `storage/reports/rekonsiliasi_gap_lampiran_uu23.json` — 7 konflik nama vs resolver
5. `storage/reports/status_sub_urusan_uu23.json` — 164 sub baseline
6. `workspace/korespondensi-server/scripts/generate_matriks_komparasi_redline_v4.py` — resolver
7. `storage/reports/matriks_komparasi_lampiran_uu23.json` — baseline (read-only)

## 1. Kondisi awal

- 30 kelompok BARU: 8 `DIUSULKAN_PRIORITAS`, 15 `DIUSULKAN`, 7 `PARKING_LOT`.
- Tiga kelemahan resolver: sub-global lintas bidang, sub nama duplikat, belum multi-sub.
- Belum ada perubahan skema/matriks.

## 2. Fase dan gate

| Fase | Isi | Gate |
| :--- | :--- | :--- |
| 0 | Validasi 30 kelompok + disposisi final | 30/30 berdisposisi |
| 1 | Ringkasan 8 usulan prioritas | 8/8 tersedia |
| 2 | Patch resolver + regression test 274 record | Test lulus; record benar tidak berubah |
| 3 | Dry-run matriks + diff | Diff terdokumentasi; nol penimpaan tanpa approval |

## 3. Batasan keras

- Tanpa `sudo`; Python lewat `.venv/bin/python`.
- Jangan mengubah baseline atau menambah sub ke Lampiran.
- Patch generator di branch terpisah; jangan menimpa matriks terbit tanpa gate.
- Katalog tetap read-only.
- Setiap usulan wajib punya kutipan verbatim + instansi + bidang induk.

## 4. Perintah kerja

```bash
cd /home/aseps/MCP
.venv/bin/python workspace/evaluasi-uu23-2014/scripts/audit_fragmen_lanjutan.py --strict
make tasks-check && make lint
```

## 5. Definisi selesai

- 30/30 kelompok berdisposisi final + alasan.
- 8/8 ringkasan prioritas tersedia.
- Patch resolver lulus regression test dan tidak mengubah record yang sudah benar.
- Dry-run diff matriks terdokumentasi; nol penimpaan tanpa persetujuan.
- Nol perubahan skema Lampiran.
