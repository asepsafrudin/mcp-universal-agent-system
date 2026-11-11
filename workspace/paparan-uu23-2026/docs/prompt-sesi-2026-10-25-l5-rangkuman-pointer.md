# Prompt Sesi Baru — L5 Rangkuman Pointer Paparan (TASK-278)

Dibuat: 2026-10-25
Status: **SELESAI DIJALANKAN** 2026-10-25 (D1–D9 = A; lihat §7 hasil)
Task: `tasks/02_completed/TASK-278-rangkuman-pointer-paparan-uu23.md`
Proyek: `/home/aseps/MCP/workspace/paparan-uu23-2026`

## 0. Baca hanya ini (hemat konteks)

1. `tasks/02_completed/TASK-278-rangkuman-pointer-paparan-uu23.md` — rencana, fase, AC, hasil.
2. Dokumen ini — konteks ringkas, keputusan, prompt siap tempel.
3. `workspace/paparan-uu23-2026/README.md` §L4 — kontrak pointer dan batasnya.
4. `workspace/paparan-uu23-2026/storage/reports/pointers.md` — cakupan pointer (kanonik).
5. `workspace/paparan-uu23-2026/storage/reports/pointers-residual.md` — residual + rekonsiliasi B1.

Jangan memuat ulang percakapan lama; semua angka ada di §1 dan §2.

## 1. Baseline yang tidak boleh diubah (2026-10-25)

L0–L4 sudah selesai dan **beku** untuk sesi ini:

- L0 **17/17 PASS**; L3 **231 kartu**; `pytest tests -q` **285 passed**.
- L4 produksi: **994 pointer** untuk **994 butir** `data`/`kutipan` (0 dilewati), dari
  **17 dokumen / 231 kartu**.
- Status pointer: `OK` **414** (42%) · `NO_REGION` **557** (56%) · residual **23** (2%):
  `L0_GAP` 11 · `TIDAK_LITERAL` 8 · `PARAFRASE` 3 · `TURUNAN` 1.
- `kutipan` **382/382 resolve**; `data` **597/612 resolve**.
- Catatan audit: **266** pointer valid (155 token angka berdiri sendiri, 54 nomor halaman,
  57 kemunculan ganda).
- Rujukan hukum per kartu: 19 temuan di 5 dokumen (`DICABUT` 7, `SEBAGIAN` 9, `ERRATA` 3);
  level halaman: 50 temuan, termasuk 7 `HUKUM_TIDAK_TERDAFTAR`.
- Rekonsiliasi B1: **COCOK 4 · BERBEDA 7 · DI_LUAR_CAKUPAN 1**. Artinya label `L0_GAP`
  pada 7 kartu lebih kasar daripada bukti pointer.

## 2. Fakta yang menentukan desain rangkuman

1. **Hanya 42% pointer punya region/bbox.** 56% hanya menunjuk halaman. Rangkuman tidak boleh
   menyiratkan presisi spasial yang tidak ada.
2. **Residual bukan bukti.** 23 butir berlabel `L0_GAP`/`TIDAK_LITERAL`/`TURUNAN`/`PARAFRASE`
   tidak boleh dinaikkan menjadi klaim.
3. **266 pointer valid tetap perlu catatan.** Angka yang cocok ke label sumbu atau nomor
   halaman secara tekstual benar, tetapi salah konteks.
4. **231 kartu tidak semuanya layak masuk rangkuman.** Sebagian kartu hanya berisi 1–2 butir;
   memaksakan narasi akan menambah klaim tanpa bukti.

## 3. Tujuan sesi

Menghasilkan **rangkuman pointer paparan** berbahasa Indonesia dalam Markdown: setiap
pernyataan bukti menunjuk pointer L4 (halaman + kutipan), status presisi dan status hukum
ditampilkan apa adanya, dan residual dilaporkan terpisah.

**Bukan tujuan sesi ini:** analisis kebijakan baru, koreksi kartu L3, OCR/vision, impor hukum,
atau mengubah `storage/pointers/`.

## 4. Batas yang tidak boleh dilanggar

- `storage/extracted/`, `storage/normalized/`, `storage/semantic/`, `storage/pointers/`,
  `storage/geometry/`, `storage/layout/` **hanya dibaca**.
- Tidak ada `sudo`; interpreter `/home/aseps/MCP/.venv/bin/python`.
- Keluaran hanya di `storage/reports/`.
- Tidak memanggil model bahasa/vision; rangkuman disusun deterministik dari JSONL.
- Tidak mengarang kutipan; kutipan diambil dari field `sumber.kutipan_verbatim` atau
  `teks` pointer yang berstatus `OK`/`NO_REGION`.
- `--dry-run` default untuk skrip baru; tulis hanya dengan `--apply`.

## 5. Keputusan owner (D1–D9) — pertanyaan + rekomendasi

| Kode | Pertanyaan | Opsi | Rekomendasi & alasan |
| :-- | :-- | :-- | :-- |
| **D1** | Apa bentuk "rangkuman"? | A. Enumerasi bukti per dokumen → kartu + ringkasan ≤5 poin per dokumen · B. Sintesis tematik lintas dokumen · C. Enumerasi murni tanpa ringkasan | **A** — sintesis lintas dokumen berisiko menambah klaim; ringkasan per dokumen masih bisa diaudit butir-per-butir |
| **D2** | Urutan penyajian | A. Dokumen → halaman → kartu · B. Tema → dokumen · C. Kronologis tanggal | **A** — hanya urutan ini yang memetakan 1:1 ke `doc`/`page`/`card_path` di JSONL |
| **D3** | Butir mana yang dianggap bukti | A. `OK` + `NO_REGION` sebagai bukti; residual diringkas terpisah · B. Hanya `OK` · C. Semua status tanpa pembedaan | **A** — B membuang 56% bukti; C mencampur residual dengan bukti |
| **D4** | Detail bukti per butir | A. Halaman + kutipan + region/role · B. A + sha256 halaman · C. Halaman + status saja | **A** — sha256 tetap di JSONL untuk audit mesin; menaruhnya di Markdown membuat berkas berat tanpa menambah keterbacaan |
| **D5** | Status hukum | A. Tampilkan hanya yang bukan `BERLAKU` + hitungan `BERLAKU` · B. Tampilkan semua rujukan · C. Sembunyikan | **A** — 19 temuan kartu adalah sinyal, sisanya derau |
| **D6** | Catatan audit (266) | A. Penanda inline singkat + tabel per dokumen · B. Tabel saja · C. Abaikan | **A** — catatan mencegah pembaca menganggap angka label sumbu sebagai nilai data |
| **D7** | Format ID bukti | A. `[slug hlm N · data[i]]` · B. `[slug#pN#data[i]]` · C. hash pendek | **A** — terbaca manusia dan langsung dapat dicari di JSONL |
| **D8** | Berkas & generator | A. Satu `storage/reports/rangkuman-pointer.md` + `scripts/build_pointer_summary.py` (dry-run default) · B. 17 berkas per dokumen · C. Markdown + HTML | **A** — satu berkas mudah ditinjau; HTML sudah ditolak di D4 TASK-277 |
| **D9** | `inti_pesan`/`poin` kartu | A. Hanya sebagai konteks berlabel "tanpa pointer", tidak dihitung bukti · B. Dihilangkan · C. Dijadikan klaim berpointer (butuh pekerjaan baru) | **A** — memberi konteks tanpa melanggar aturan "tidak ada klaim tanpa bukti" |

**Jawaban owner:** `D1=A, D2=A, D3=A, D4=A, D5=A, D6=A, D7=A, D8=A, D9=A`
(isi ulang bila berbeda; sesi baru wajib berhenti sebelum F1 bila ada yang diubah).

## 6. Bentuk keluaran yang diusulkan

```markdown
# Rangkuman Pointer Paparan — UU 23/2014

> Ringkasan disusun dari pointer L4. Setiap butir menunjuk halaman L0. Kartu L3 tetap draft.
> `OK` = bukti punya region; `NO_REGION` = bukti tingkat halaman. Residual bukan bukti.

## Cakupan
| Dokumen | Kartu | Bukti | Residual | Catatan audit |

## 1. fgd-revisi-uu-23-2014-copy (44 kartu · 189 pointer)

### Ringkasan dokumen
- 4–5 poin, setiap poin minimal satu ID bukti.

### hlm 19 — PDRB & IPM kabupaten/kota
| Butir | Teks | Bukti | Presisi | Hukum |
| :-- | :-- | :-- | :-- | :-- |
| `data[0]` | Rp158,40 (PDRB terendah, Tambrauw) | `[fgd hlm 19 · data[0]]` | `NO_REGION` | – |

**Residual halaman ini:** `data[1]` `L0_GAP` — nilai hanya ada di citra.
**Catatan audit:** `data[3]` cocok ke token angka berdiri sendiri; cek label vs nilai.
```

## 7. Urutan kerja & gate

| Fase | Isi | Gate |
| :-- | :-- | :-- |
| **F0** | Baca JSONL + laporan, pilih 3 dokumen sampel (besar/sedang/kecil), usulkan tata letak | Sampel 3 dokumen + kontrak keluaran; 0 mutasi |
| **F1** | `scripts/build_pointer_summary.py` untuk 3 dokumen sampel | Setiap butir bukti punya ID; residual terpisah; tes unit |
| **F2** | Produksi 17 dokumen | 231 kartu / 994 butir tercakup atau sengaja dikecualikan dengan alasan; 23 residual persis |
| **F3** | Integrasi & tutup | README, `pytest`, `verify_output.py`, `tasks-check`, 0 mutasi |

## 8. Acceptance criteria

- [ ] 17 dokumen dan 231 kartu tercakup; setiap butir `data`/`kutipan` muncul atau alasan
      pengecualiannya tercatat.
- [ ] 0 klaim tanpa ID bukti; 0 kutipan yang tidak ada di `sumber.kutipan_verbatim`/`teks`.
- [ ] Residual **23** dilaporkan persis (`L0_GAP` 11, `TIDAK_LITERAL` 8, `PARAFRASE` 3,
      `TURUNAN` 1) dan tidak pernah dipakai sebagai bukti.
- [ ] Presisi ditampilkan: `OK` 414 vs `NO_REGION` 557, tanpa menyiratkan bbox untuk yang halaman.
- [ ] Catatan audit 266 diringkas dan ditandai; label sumbu tidak tampil sebagai nilai data.
- [ ] Deterministik: dua kali produksi menghasilkan sha256 identik.
- [ ] 0 mutasi `storage/{extracted,normalized,semantic,pointers}`.
- [ ] `pytest tests -q`, `verify_output.py`, dan `make -C /home/aseps/MCP tasks-check` hijau.

## 9. Perintah kanonik

```bash
V=/home/aseps/MCP/.venv/bin/python
cd /home/aseps/MCP/workspace/paparan-uu23-2026
$V scripts/build_pointer_summary.py --dry-run                 # ringkas semua, tanpa tulis
$V scripts/build_pointer_summary.py --only fgd-revisi-uu-23-2014-copy
$V scripts/build_pointer_summary.py --apply                   # tulis storage/reports/rangkuman-pointer.md
$V -m pytest tests -q
$V scripts/verify_output.py
make -C /home/aseps/MCP tasks-check
```

## 10. Prompt siap tempel

> Lanjutkan inisiatif Pipeline Paparan UU 23/2014 fase **L5 Rangkuman Pointer** (TASK-278)
> di `/home/aseps/MCP/workspace/paparan-uu23-2026`.
>
> Baca dulu, hanya ini: `tasks/04_backlog/TASK-278-rangkuman-pointer-paparan-uu23.md`,
> `workspace/paparan-uu23-2026/docs/prompt-sesi-2026-10-25-l5-rangkuman-pointer.md`,
> `workspace/paparan-uu23-2026/storage/reports/pointers.md`, dan
> `workspace/paparan-uu23-2026/storage/reports/pointers-residual.md`.
> Jangan muat ulang percakapan lama.
>
> Keputusan owner: **D1=A, D2=A, D3=A, D4=A, D5=A, D6=A, D7=A, D8=A, D9=A**
> (lihat §5; jika ada yang diubah, berhenti sebelum F1).
>
> Mulai dengan **F0 read-only**: pilih 3 dokumen sampel (terbesar, menengah, terkecil),
> usulkan tata letak rangkuman, dan tunjukkan 1 halaman contoh. Jangan mengubah L0–L3 maupun
> `storage/pointers/`. Jangan memanggil model bahasa/vision.
>
> Guardrail: tanpa `sudo`; interpreter `/home/aseps/MCP/.venv/bin/python`; keluaran hanya di
> `storage/reports/`; `--dry-run` default, tulis hanya dengan `--apply`; jangan mengarang
> kutipan; residual tidak boleh diangkat menjadi bukti.
>
> Akhiri setiap fase dengan bukti: tabel cakupan, jumlah butir, jumlah residual, sha256
> keluaran, dan hasil gate.
