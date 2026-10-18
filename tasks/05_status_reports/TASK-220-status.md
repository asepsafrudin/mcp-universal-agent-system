# TASK-220 Status

**Task:** [TASK-220: Analisis Gap Bidang/Sub-Urusan Lampiran UU 23/2014 & Katalog Usulan Urusan Baru](../04_backlog/TASK-220-analisis-gap-bidang-urusan-lampiran-uu23.md)
**Last Updated:** 2026-10-18
**Updated By:** agent

---

## Current Status: SIAP FASE 1 (Fase 0 selesai; D1–D4 disetujui)

## Progress Checklist
- [x] Fase 0 — Inventaris read-only (baseline vs master)
- [ ] Fase 1 — Rekonsiliasi tiga sudut pandang
- [ ] Fase 2 — Verifikasi gap 164/164
- [ ] Fase 3 — Katalog usulan urusan baru
- [ ] Fase 4 — Laporan & decision paper

## Hasil Fase 0

| Metrik | Nilai |
| :--- | ---: |
| Bidang baseline | **33** |
| Sub-urusan baseline | **164** |
| Record `LAMPIRAN_URUSAN` | **274** |
| — `LAMPIRAN_VALID` / `USULAN_SUB_BARU` / `REVIEW` | 181 / 44 / 49 |
| Record terpetakan (exact+fuzzy) | **152** |
| Record tidak terpetakan | **122** |
| Sub-urusan tanpa record | **75** |
| Bidang tanpa record | **7** |
| Nama bidang di luar baseline | **11** |

Bidang tanpa record: Ketenteraman & Ketertiban Umum · Pemberdayaan Perempuan &
Pelindungan Anak · Pangan · Koperasi/UKM · Penanaman Modal · Kepemudaan & Olahraga ·
Persandian.

**Catatan:** angka 75/122 adalah batas atas; tiga sudut pandang (kelas pipeline lama,
pencocokan nama, resolver baseline) belum sepakat. Rekonsiliasi = Fase 1.

## Artefak

- Inventaris: `storage/reports/gap_lampiran_uu23.json` · `.csv`
- Skrip: `workspace/evaluasi-uu23-2014/scripts/inventory_gap_lampiran.py`
- Brief sesi: `workspace/evaluasi-uu23-2014/docs/sesi-gap-bidang-urusan-lampiran.md`
- Baseline: `storage/reports/matriks_komparasi_lampiran_uu23.json`
- Master: `storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.json`

## Verification Fase 0

| Aspek | Status | Detail |
| :--- | :--- | :--- |
| Read-only | ✅ | Nol mutasi dataset/matriks/publik |
| Reproducible | ✅ | `inventory_gap_lampiran.py` dapat dijalankan ulang |
| Lint skrip | ✅ | `ruff check` bersih |
| Dataset pasca-TASK-219 | ✅ | 787 record; audit `--strict` P1 0 |

## Keputusan (disetujui 2026-10-18)

- **D1** strict + status `TIDAK_RELEVAN`
- **D2** temuan + catatan singkat per bidang
- **D3** katalog usulan baru read-only
- **D4** keluaran markdown internal

## Blockers

Tidak ada. Fase 1 dapat dijalankan di sesi baru.

## Next Steps

1. Fase 1: rekonsiliasi 274 record (`kelas_lampiran` vs pencocokan nama vs resolver baseline).
2. Fase 2: verifikasi gap 164/164 dengan bukti.
3. Fase 3: katalog usulan baru (`BARU`/`VARIAN`/`SALAH_SEGMENTASI`).
4. Fase 4: laporan + decision paper.
