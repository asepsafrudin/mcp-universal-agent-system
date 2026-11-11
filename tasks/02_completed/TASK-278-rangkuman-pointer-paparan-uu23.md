# TASK-278: L5 Rangkuman Pointer Paparan — Markdown Siap Baca dari Bukti L4

**Dibuat:** 2026-10-25
**Status:** SELESAI 2026-10-25 (F0–F3); D1–D9 = A
**Priority:** MEDIUM (deliverable turunan; tidak mengubah bukti)
**Assignee:** TBD (sesi baru)
**Inisiatif:** Pipeline Paparan UU 23/2014 (L0–L5)
**Terkait:** TASK-274, TASK-275, TASK-276, TASK-277 (selesai)
**Prompt sesi:** `workspace/paparan-uu23-2026/docs/prompt-sesi-2026-10-25-l5-rangkuman-pointer.md`
**Input kanonik:** `storage/pointers/*.jsonl`, `storage/reports/pointers.md`,
`storage/reports/pointers-residual.md`

---

## 1. Latar Belakang

TASK-277 menghasilkan **994 pointer** untuk **994 butir** `data`/`kutipan` dari **231 kartu**
di 17 dokumen. Keluarannya akurat tetapi bersifat mesin: JSONL + tabel cakupan + register
residual. Pembaca manusia masih harus membuka JSONL untuk memahami isi paparan.

L5 menutup jarak itu: **rangkuman Markdown** yang menyajikan butir bukti per dokumen/halaman,
dengan ID bukti, status presisi, status hukum, dan residual yang dipisahkan. L5 **tidak**
menambah klaim dan **tidak** mengubah L0–L4.

## 2. Fakta Baseline (2026-10-25)

| Metrik | Nilai |
| :-- | --: |
| Dokumen / kartu | 17 / 231 |
| Pointer / butir | 994 / 994 (0 dilewati) |
| `OK` (punya region) | 414 (42%) |
| `NO_REGION` (halaman saja) | 557 (56%) |
| Residual | 23 (`L0_GAP` 11, `TIDAK_LITERAL` 8, `PARAFRASE` 3, `TURUNAN` 1) |
| Catatan audit | 266 (155 token angka, 54 nomor halaman, 57 ganda) |
| Rujukan hukum per kartu | 19 temuan (`DICABUT` 7, `SEBAGIAN` 9, `ERRATA` 3) |
| Rekonsiliasi B1 | COCOK 4 · BERBEDA 7 · DI_LUAR_CAKUPAN 1 |

Konsekuensi desain: hanya 42% bukti punya region; residual 2% harus tetap terlihat tetapi
tidak boleh menjadi bukti.

## 3. Definisi Operasional

L5 = **rangkuman bukti**, bukan analisis:

- Satu pernyataan = satu butir pointer (atau satu poin ringkasan yang merujuk ≥1 ID bukti).
- ID bukti: `[<slug> hlm <N> · <card_path>]`.
- Setiap butir menampilkan presisi (`OK`/`NO_REGION`) dan, bila ada, status hukum.
- Residual dikumpulkan di blok terpisah per dokumen/halaman, tidak dicampur ke tabel bukti.
- `inti_pesan`/`poin` kartu boleh muncul sebagai **konteks berlabel "tanpa pointer"**, bukan bukti.

**Bukan L5:** sintesis tematik lintas dokumen, rekomendasi kebijakan, koreksi kartu, OCR/vision,
impor hukum, atau perubahan skema pointer.

## 4. Ruang Lingkup

**Dikerjakan:**

- `scripts/build_pointer_summary.py` (deterministik, `--dry-run` default, `--only`, `--apply`).
- Pembacaan `storage/pointers/*.jsonl` + `pointers.md` + `pointers-residual.md`.
- Keluaran `storage/reports/rangkuman-pointer.md` (satu berkas) sesuai D1–D9.
- Ringkasan cakupan, tabel bukti per halaman, blok residual, blok catatan audit, status hukum.
- Tes unit + gate proyek.

**Tidak dikerjakan:**

- Mengubah `storage/{extracted,normalized,semantic,pointers,geometry,layout}`.
- Memanggil model bahasa/vision.
- Menambah atau mengubah status pointer.

## 5. Fase & Gate

| Fase | Isi | Gate terukur |
| :-- | :-- | :-- |
| **F0** | Read-only: pilih 3 dokumen sampel (terbesar/menengah/terkecil), usulkan tata letak, contoh 1 halaman | Sampel + contoh keluaran; 0 mutasi |
| **F1** | Generator `build_pointer_summary.py` untuk 3 dokumen sampel | Setiap butir bukti ber-ID; residual terpisah; tes unit |
| **F2** | Produksi 17 dokumen | 231 kartu / 994 butir tercakup atau alasan pengecualian; residual tepat 23 |
| **F3** | Integrasi & penutupan | README/AGENTS, `pytest`, `verify_output.py`, `tasks-check`, 0 mutasi |

## 6. Keputusan Owner (D1–D9)

Rincian opsi + alasan ada di brief sesi §5. Ringkas:

| Kode | Pertanyaan | Rekomendasi |
| :-- | :-- | :-- |
| D1 | Bentuk rangkuman | **A** enumerasi per dokumen + ≤5 poin ringkasan |
| D2 | Urutan | **A** dokumen → halaman → kartu |
| D3 | Butir sebagai bukti | **A** `OK`+`NO_REGION`; residual terpisah |
| D4 | Detail bukti | **A** halaman + kutipan + region/role |
| D5 | Status hukum | **A** tampilkan non-`BERLAKU` + hitungan |
| D6 | Catatan audit | **A** penanda inline + tabel |
| D7 | ID bukti | **A** `[slug hlm N · data[i]]` |
| D8 | Berkas & generator | **A** satu `rangkuman-pointer.md` + skrip |
| D9 | `inti_pesan`/`poin` | **A** konteks berlabel, bukan bukti |

## 7. Acceptance Criteria

- [x] 17 dokumen / 231 kartu tercakup; setiap butir `data`/`kutipan` muncul atau alasannya dicatat.
- [x] 0 klaim tanpa ID bukti; 0 kutipan karangan.
- [x] Residual 23 dilaporkan persis dan tidak dipakai sebagai bukti.
- [x] Presisi `OK` 414 / `NO_REGION` 557 ditampilkan; tidak ada bbox yang diklaim untuk `PAGE`.
- [x] 266 catatan audit diringkas dan ditandai (label sumbu tidak tampil sebagai nilai).
- [x] Dua kali produksi menghasilkan sha256 identik.
- [x] 0 mutasi lapisan L0–L4.
- [x] `pytest tests -q`, `verify_output.py`, `make -C /home/aseps/MCP tasks-check` hijau.

## 7a. Hasil Produksi (2026-10-25)

| Metrik | Hasil | Bukti |
| :-- | --: | :-- |
| Dokumen / kartu | 17 / 231 | tabel Cakupan |
| Kartu dengan butir / tanpa butir | 215 / 16 | tabel Kartu tanpa butir |
| Pointer | 994 | `storage/pointers/*.jsonl` |
| Bukti (`OK` + `NO_REGION`) | 971 (414 + 557) | tabel bukti per halaman |
| Residual | 23 (`L0_GAP` 11 · `TIDAK_LITERAL` 8 · `PARAFRASE` 3 · `TURUNAN` 1) | blok Residual dokumen |
| Catatan audit | 266 (angka 155 · halaman 54 · ganda 57) | tabel Catatan audit dokumen |
| Baris bukti ber-ID | 971/971 | tes `test_baseline_data_nyata` |
| sha256 keluaran | `219ba4fc06939e684d17543522416841a8003cb1805c1a38c135c4800cfde763` | dua kali `--apply` identik |
| Ukuran / baris | 306 KB / 3.171 baris | `wc -l` |

Keluaran: `storage/reports/rangkuman-pointer.md` (satu berkas).
Generator: `scripts/build_pointer_summary.py` (`--dry-run` default, `--only`, `--apply`, `--preview`).
Tes: `tests/test_pointer_summary.py` (5 tes, termasuk baseline data nyata).

### Keputusan D1–D9 yang diterapkan

| Kode | Keputusan | Implementasi |
| :-- | :-- | :-- |
| D1 | A | Enumerasi per dokumen + `### Ringkasan dokumen` maksimum 5 poin, tiap poin ber-ID |
| D2 | A | Urutan dokumen (pointer terbanyak dulu) → halaman → butir kartu |
| D3 | A | `OK`+`NO_REGION` di tabel bukti; residual di blok terpisah per halaman dan per dokumen |
| D4 | A | Kolom Teks + Presisi (`OK` · role / `NO_REGION` · halaman); sha256 tetap di JSONL |
| D5 | A | Kolom Hukum hanya non-`BERLAKU`; jumlah `BERLAKU` dilaporkan per dokumen |
| D6 | A | Penanda inline (`angka`/`halaman`/`ganda`) + tabel Catatan audit per dokumen |
| D7 | A | ID `[<slug> hlm <N> · <card_path>]`, dapat dicari langsung di JSONL |
| D8 | A | Satu `storage/reports/rangkuman-pointer.md` + `scripts/build_pointer_summary.py` |
| D9 | A | `inti_pesan` sebagai "Konteks kartu (tanpa pointer, bukan bukti)" |

## 8. Risiko & Mitigasi

| Risiko | Mitigasi |
| :-- | :-- |
| Ringkasan dianggap verdict | Legenda di kepala berkas + status per butir |
| Residual terangkat jadi bukti | Blok residual terpisah; tes menolak residual di tabel bukti |
| Angka label sumbu tampil sebagai nilai | `catatan` wajib tampil inline |
| Narasi menambah klaim | Poin ringkasan wajib punya ≥1 ID bukti |
| Rangkuman membengkak | Satu berkas + tabel ringkas; detail tetap di JSONL |

## 9. Dependensi

- Depends on: TASK-277 (selesai). Blocks: tidak ada.

## 10. Catatan Operasional

- Interpreter `/home/aseps/MCP/.venv/bin/python`; dilarang `sudo`.
- Keluaran hanya di `storage/reports/`.
- Baca `README.md` §L4 dan brief sesi sebelum mulai.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-10-25 | BACKLOG | Command Code (sesi persiapan L5) | Task + brief sesi + 9 keputusan (rekomendasi A) dibuat dari baseline L4; belum ada kode atau mutasi data |
| 2026-10-25 | SELESAI | Command Code (sesi L5, D1–D9=A) | F0 sampel 3 dokumen; F1 `build_pointer_summary.py` + 5 tes; F2 produksi 17 dokumen/231 kartu/994 pointer (971 bukti, 23 residual, 266 catatan); F3 README §L5, 0 mutasi L0–L4, sha256 deterministik `219ba4fc…de763` |
