# TASK-226 Status

**Task:** [TASK-226: Rekonsiliasi Matriks–Catatan Permasalahan (Anti-Double-Counting) UU 23/2014](../04_backlog/TASK-226-rekonsiliasi-matriks-catatan-pokok-masalah-uu23.md)
**Last Updated:** 2026-10-19
**Updated By:** Command Code Agent

---

## Current Status: BACKLOG

Task dan sesi baru sudah disiapkan. **Belum ada mutasi** pada master, batch, skema, Markdown,
HTML, maupun manifest. Sesi eksekusi harus berhenti di Gate 0 sampai owner menjawab D1–D6 dan
memberikan token.

## Progress Checklist
- [ ] Fase 0 — Audit pairing 787 record & katalog keputusan (read-only)
- [ ] Fase 1 — Skema/linter + merge script + perbaikan atomizer (dry-run)
- [ ] Fase 2 — Apply pilot G ke master/JSONL
- [ ] Fase 3 — Regenerasi Markdown/HTML/publikasi/arsip/manifest
- [ ] Fase 4 — Laporan, dokumentasi, papan task, gate repo

## Preaudit read-only (2026-10-19)

- Master kanonik: **787** record; SHA256 `9dcf195cec1927c2f9e301672d52363476d739942e05406461c1437f3b66e1f8`.
- JSONL kanonik: **787** baris; SHA256 `15615a6a6c8d51d1…`.
- Distribusi target: **444** batang tubuh, **274** lampiran urusan, **69** kajian naratif.
- **285** record punya `kewenangan_*`; **188** `LAMPIRAN_URUSAN` di antaranya belum punya `pokok_masalah`.
- **91** record `pokok_masalah == usulan_norma_baru`; **98** record `pokok_masalah == bunyi_rekomendasi_saran`.
- **37** record `LAMPIRAN_URUSAN` tanpa `kewenangan_*`.
- Pasangan ketat (dokumen + sub-urusan sama): **3**, yaitu trio G.
- Snapshot beku `workspace/evaluasi-uu23-2014/inputs/master/`: 787 ID sama, tetapi **35 record**
  berbeda pada `bidang_urusan`/`sub_bidang_urusan`/`sub_urusan_multi` (stale, belum memuat remap TASK-222/223/224).

### Trio G

| Matriks | Record matriks | Catatan | Record catatan |
| :--- | :--- | :--- | :--- |
| Pelatihan Kerja | `SARM-DAERAH-08-067` | butir 4) | `SARM-DAERAH-08-160` |
| Penempatan Tenaga Kerja | `SARM-DAERAH-08-068` | butir 5) | `SARM-DAERAH-08-161` |
| Pengawasan Ketenagakerjaan | `SARM-DAERAH-08-069` | butir 6) | `SARM-DAERAH-08-162` |

Record matriks: `pokok_masalah = None`, `kewenangan_provinsi` terisi.
Record catatan: `pokok_masalah == bunyi_rekomendasi_saran == usulan_norma_baru`, `kewenangan_* = None`.

## Akar masalah

`scripts/atomize_saran_daerah_squad1.py:526–560` membuat record baru untuk setiap butir catatan
dengan tiga field sekaligus diisi teks yang sama. Generator Markdown lalu menampilkan
`usulan_norma_baru` lebih dulu (`generate_matriks_komparasi_redline_v4.py:525–542`), sehingga
catatan muncul di kolom Rumusan Usulan dan record menjadi usulan kedua.

## Keputusan Gate 0 (D1–D6)

| Kode | Pertanyaan | Rekomendasi |
| :--- | :--- | :--- |
| D1 | Cakupan apply | Audit 787/787; **apply pilot G 3 pasang dulu**; kandidat lain diparkir |
| D2 | Semantik merge | Catatan → `pokok_masalah` matriks; record catatan tetap ada dengan `status_record=DIGABUNG` + `digabung_ke`; total 787, aktif 784 |
| D3 | Field provenance | `status_record`, `digabung_ke`, `pokok_masalah_sumber`, `catatan_butir` |
| D4 | Akar masalah | Perbaiki atomizer **dan** tambahkan tahap merge deterministik di compiler |
| D5 | Re-baseline | Regenerasi Markdown/HTML/publikasi/arsip/manifest + refresh snapshot + rekonsiliasi angka turunan |
| D6 | Token | `SETUJU TASK-226 <token>`; berhenti setelah Fase 0 tanpa token |

## Basis data

- Preaudit: `storage/reports/task-226_preaudit_pairs.json`
- Brief sesi: `workspace/evaluasi-uu23-2014/docs/prompt-sesi-226-rekonsiliasi-matriks-catatan.md`
- Task: `tasks/04_backlog/TASK-226-rekonsiliasi-matriks-catatan-pokok-masalah-uu23.md`

## Next Steps

1. Owner membaca brief sesi dan menjawab D1–D6 + token.
2. Fase 0 read-only: katalog 787/787 + manifest keputusan.
3. Fase 1 dry-run; Fase 2 apply pilot G; Fase 3 regenerasi; Fase 4 laporan/gate.

## Blockers

Menunggu keputusan D1–D6 dan token owner sebelum mutasi.
