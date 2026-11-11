# Prompt Sesi Baru — L6 Registry Sumber & Outline Paparan (TASK-279)

Dibuat: 2026-10-25
Status: **SELESAI DIEKSEKUSI 2026-10-25** (F0–F3; hasil ada di `storage/reports/`)
Task: `tasks/02_completed/TASK-279-registry-sumber-dan-outline-paparan-uu23.md`
Proyek: `/home/aseps/MCP/workspace/paparan-uu23-2026`

**Hasil eksekusi:** `sumber-paparan.json` (17 SRC · 311 halaman/slide · 0/17 pemilik
terverifikasi) + `outline-paparan.md` (214 slide kandidat · 971 bukti · 23 residual ·
16 kartu tanpa butir). Selisih 215 kartu berbutir vs 214 slide: `SRC-009 · hlm 11`
hanya residual `L0_GAP`. sha256 dan gate ada di §11 TASK-279 / README §L6.

## 0. Baca hanya ini (hemat konteks)

1. `tasks/04_backlog/TASK-279-registry-sumber-dan-outline-paparan-uu23.md` — rencana, fase, AC.
2. Dokumen ini — konteks ringkas, keputusan, prompt siap tempel.
3. `workspace/paparan-uu23-2026/README.md` §L5 — kontrak rangkuman pointer dan batasnya.
4. `workspace/paparan-uu23-2026/storage/reports/rangkuman-pointer.md` — keluaran L5 (kanonik).
5. `workspace/paparan-uu23-2026/manifests/sumber.json` — 17 berkas sumber + sha256.

Jangan memuat ulang percakapan lama; semua angka ada di §1 dan §2.

## 1. Baseline yang tidak boleh diubah (2026-10-25)

L0–L5 sudah selesai dan **beku** untuk sesi ini:

- L0 **17/17 PASS**; L3 **231 kartu**; L4 **994 pointer**; L5 **971 bukti + 23 residual**.
- `pytest tests -q` **290 passed**; `verify_output.py` hijau.
- L5 sha256: `219ba4fc06939e684d17543522416841a8003cb1805c1a38c135c4800cfde763`.
- Presisi: `OK` **414** (42%) · `NO_REGION` **557** (56%) · residual **23** (2%).
- Catatan audit: **266** (angka 155, halaman 54, ganda 57).
- Format sumber: **13 PDF · 4 PPTX** (`.pptx` = `SRC-004`, `SRC-008`, `SRC-009`, `SRC-010`).
- Rujukan hukum per butir: `BERLAKU` 16 · `SEBAGIAN` 1 · `INFO` 2 (15 butir).
  Rujukan hukum per kartu: 19 temuan — **tidak** direkonsiliasi di L6.

## 2. Fakta yang menentukan desain

1. **Pemilik tidak terstruktur.** `asal_instansi` = `Tidak Disebutkan` di **17/17** frontmatter.
   Nama/institusi hanya ada sebagai teks halaman 1, mis.:
   - `evaluasi-uu-23-tahun-2014` hlm 1: "Febriany Triwijayanti, S.H., M.H. — Direktorat Jenderal Peraturan Perundang-undangan".
   - `materi-fitra-fgd-dagri-uu-23-tahun-2014` hlm 1: "Oleh: Gurnadi Ridwan Seknas FITRA".
   - `share-bappenas-...` hlm 1: "Direktorat Pemerintahan, Keuangan Daerah, dan Transfer ke Daerah … Kementerian PPN / Bappenas".
   - `0583-surat-...` hlm 1: "KEMENTERIAN DALAM NEGERI … DIREKTORAT JENDERAL OTONOMI DAERAH".
   Karena itu pemilik harus berstatus **kandidat**, bukan fakta.
2. **Hanya 42% bukti punya region/bbox.** Outline tidak boleh menyiratkan presisi spasial
   yang tidak ada untuk 557 butir.
3. **Residual bukan bukti.** 23 butir tidak boleh muncul sebagai bullet slide.
4. **Slide PPTX.** Untuk 4 PPTX, `page` = nomor slide; `pages` manifest bernilai `0`,
   sehingga jumlah slide diambil dari `total_halaman`/`model_cards` dan selisihnya dilaporkan.
5. **Seleksi itu editorial.** 231 kartu tidak otomatis menjadi 231 slide final; L6 hanya
   menghasilkan **kandidat**, bukan deck.

## 3. Tujuan sesi

Menghasilkan dua berkas deterministik:

1. **Registry sumber** `storage/reports/sumber-paparan.json` — 17 entri `SRC-001`…`SRC-017`
   berisi slug, berkas, format, sha256, jumlah halaman/slide, perihal, dan kandidat pemilik
   dengan `terverifikasi: false`.
2. **Outline paparan** `storage/reports/outline-paparan.md` — kandidat slide per halaman
   berbukti, dengan judul kartu (draft), bullet kutipan verbatim ber-ID, status presisi,
   status hukum non-`BERLAKU`, catatan audit, dan blok residual terpisah.

**Bukan tujuan sesi ini:** memilih slide final, menulis narasi baru, membuat `.pptx`/HTML,
memperbaiki kartu L3, OCR/vision, atau mengubah `storage/pointers/`.

## 4. Batas yang tidak boleh dilanggar

- `storage/extracted/`, `storage/normalized/`, `storage/semantic/`, `storage/pointers/`,
  `storage/geometry/`, `storage/layout/` **hanya dibaca**.
- Tidak ada `sudo`; interpreter `/home/aseps/MCP/.venv/bin/python`.
- Keluaran hanya di `storage/reports/`.
- Tidak memanggil model bahasa/vision; semua disusun deterministik.
- Tidak mengarang kutipan; bullet diambil dari `teks` butir berstatus `OK`/`NO_REGION`.
- `--dry-run` default; tulis hanya dengan `--apply`.
- Kandidat pemilik **wajib** `terverifikasi: false` sampai owner menyetujui.

## 5. Keputusan owner (D1–D9) — pertanyaan + rekomendasi

| Kode | Pertanyaan | Opsi | Rekomendasi & alasan |
| :-- | :-- | :-- | :-- |
| **D1** | Cakupan lapisan | A. Registry sumber + outline kandidat slide · B. Registry saja · C. Outline saja | **A** — kredit butuh registry; kepatuhan butuh outline yang menunjuk registry |
| **D2** | Format ID sumber | A. `SRC-001`…`SRC-017` urut slug, dipatok sha256 · B. `SRC-<hash8>` · C. urut manifest | **A** — stabil saat dokumen baru ditambahkan di akhir; hash menjaga integritas |
| **D3** | Identitas pemilik | A. Kandidat halaman 1 + `terverifikasi:false` + tabel konfirmasi · B. Kosongkan sampai owner isi · C. Tebak dari nama berkas | **A** — memberi bahan kerja tanpa mengklaim fakta; B memindahkan beban penuh ke owner |
| **D4** | Penanda bagian spesifik | A. `hlm N · card_path · region/role` (+bbox hanya `OK`) · B. Halaman saja · C. Bbox wajib | **A** — 42% punya region; C membuang 557 bukti |
| **D5** | Aturan bukti slide | A. `OK`+`NO_REGION` sebagai bukti, residual terpisah · B. Hanya `OK` · C. Semua status | **A** — B membuang 56% bukti; C mencampur residual |
| **D6** | Judul slide | A. Judul kartu L3 berlabel "draft" · B. Judul hasil sintesis · C. Tanpa judul | **A** — B menambah klaim; C menghilangkan navigasi |
| **D7** | Bentuk keluaran | A. `sumber-paparan.json` + `outline-paparan.md` · B. Satu JSON · C. Langsung PPTX | **A** — JSON untuk mesin, Markdown untuk tinjauan; C di luar batas L6 |
| **D8** | Seleksi slide | A. Semua halaman berbukti (215) sebagai kandidat · B. Top-N per dokumen · C. Manual owner | **A** — seleksi adalah keputusan editorial dan tidak boleh disamarkan sebagai otomatisasi |
| **D9** | Kredit & hak cipta | A. Blok atribusi per sumber + disclaimer verifikasi lisensi · B. Hanya ID · C. Tanpa kredit | **A** — bahan pemerintah tetap butuh atribusi; status lisensi tidak ada di data |

**Jawaban owner:** **D1=A, D2=A, D3=A, D4=A, D5=A, D6=A, D7=A, D8=A, D9=A**
(dikonfirmasi 2026-10-25; seluruh rekomendasi diterima tanpa perubahan).

## 6. Bentuk keluaran yang diusulkan

### 6a. `storage/reports/sumber-paparan.json`

```json
{
  "schema_version": "1.0.0",
  "generated_from": "manifests/sumber.json",
  "sources": [
    {
      "source_id": "SRC-007",
      "slug": "evaluasi-uu-23-tahun-2014",
      "berkas": "Evaluasi UU 23 Tahun 2014.pdf",
      "format": ".pdf",
      "sha256": "…",
      "halaman_atau_slide": 10,
      "perihal": "Evaluasi UU 23 Tahun 2014",
      "pemilik_kandidat": {
        "nama": "Febriany Triwijayanti, S.H., M.H.",
        "institusi": "Direktorat Jenderal Peraturan Perundang-undangan",
        "bukti_halaman": 1,
        "kutipan": "…Febriany Triwijayanti, S.H., M.H. Direktorat Jenderal Peraturan Perundang-undangan…",
        "terverifikasi": false
      }
    }
  ]
}
```

### 6b. `storage/reports/outline-paparan.md`

```markdown
# Outline Paparan UU 23/2014 — KANDIDAT

> Setiap slide adalah **kandidat** dari 1 halaman kartu L3. Bullet = kutipan butir
> `OK`/`NO_REGION`; residual bukan bukti. Judul kartu masih draft. Pemilik berstatus
> kandidat sampai dikonfirmasi. Outline ini bukan deck final.

## Ringkasan
| Item | Jumlah |
| :-- | --: |
| Sumber (SRC) | 17 |
| Halaman berbukti (kandidat slide) | 215 |
| Bukti | 971 (`OK` 414 · `NO_REGION` 557) |
| Residual (tidak dipakai) | 23 |
| Pemilik terverifikasi | 0/17 |

## S-012 · c.. Evaluasi Rancangan Perda
[SRC-007] · hlm 7 · `kutipan[0]` · region `body` · `OK`
Pemilik kandidat: Febriany Triwijayanti, S.H., M.H. — Ditjen Peraturan Perundang-undangan
**belum terverifikasi**

- "Pasal 245 Undang-Undang 23 Tahun 2014 …" `[SRC-007 hlm 7 · kutipan[0]]`
- Catatan audit: – · Hukum: `SEBAGIAN` → UU-1-2022 Pasal 189 ayat (1)

**Residual halaman ini:** – (tidak ada)
```

Kaidah format:

- Nomor slide `S-001`… global, deterministik (dokumen urut `SRC`, halaman menaik).
- Footer setiap slide wajib memuat `[SRC-xxx]` + halaman + `card_path`.
- Blok `## Sumber` di akhir berkas memuat 17 baris: `SRC-xxx · slug · sha256 · pemilik kandidat · status`.
- Disclaimer di kepala dan ekor: "kutipan untuk bahan internal; verifikasi lisensi dan kredit".

## 7. Urutan kerja & gate

| Fase | Isi | Gate |
| :-- | :-- | :-- |
| **F0** | Petakan kandidat pemilik 17 dokumen dari halaman 1; usulkan format registry + 3 contoh slide | Tabel 17 baris + 3 contoh; 0 mutasi |
| **F1** | `scripts/build_source_manifest.py` + tes | 17 SRC unik; sha256 cocok manifest; 17 baris `terverifikasi` eksplisit |
| **F2** | `scripts/build_deck_outline.py` + produksi | 215 slide kandidat / 971 bukti ber-ID; residual 23 terpisah; deterministik |
| **F3** | Integrasi & tutup | README §L6, `pytest`, `verify_output.py`, `tasks-check`, 0 mutasi |

## 8. Acceptance criteria

- [ ] 17 entri `SRC-xxx` unik; setiap `sha256` sama dengan `manifests/sumber.json`.
- [ ] Setiap slide kandidat punya `[SRC-xxx · hlm N · card_path]`; 0 bullet tanpa ID.
- [ ] 971 bukti tercakup; residual **23** dilaporkan terpisah dan **0** muncul di bullet.
- [ ] Pemilik: 17 baris dengan status eksplisit; **0** ditandai terverifikasi tanpa bukti halaman 1.
- [ ] Tidak ada bbox yang diklaim untuk `NO_REGION`.
- [ ] Deterministik: dua kali produksi menghasilkan sha256 identik untuk kedua berkas.
- [ ] 0 mutasi `storage/{extracted,normalized,semantic,pointers,geometry,layout}`.
- [ ] `pytest tests -q`, `verify_output.py`, dan `make -C /home/aseps/MCP tasks-check` hijau.

## 9. Perintah kanonik

```bash
V=/home/aseps/MCP/.venv/bin/python
cd /home/aseps/MCP/workspace/paparan-uu23-2026
$V scripts/build_source_manifest.py --dry-run
$V scripts/build_source_manifest.py --apply
$V scripts/build_deck_outline.py --dry-run --preview 60
$V scripts/build_deck_outline.py --only SRC-007 --preview 80
$V scripts/build_deck_outline.py --apply
$V -m pytest tests -q
$V scripts/verify_output.py
make -C /home/aseps/MCP tasks-check
```

## 10. Prompt siap tempel

> Lanjutkan inisiatif Pipeline Paparan UU 23/2014 fase **L6 Registry Sumber & Outline Paparan**
> (TASK-279) di `/home/aseps/MCP/workspace/paparan-uu23-2026`.
>
> Baca dulu, hanya ini: `tasks/04_backlog/TASK-279-registry-sumber-dan-outline-paparan-uu23.md`,
> `workspace/paparan-uu23-2026/docs/prompt-sesi-2026-10-25-l6-registry-sumber-dan-outline.md`,
> `workspace/paparan-uu23-2026/storage/reports/rangkuman-pointer.md` (bagian Cakupan + 1 dokumen),
> dan `workspace/paparan-uu23-2026/manifests/sumber.json`. Jangan muat ulang percakapan lama.
>
> Keputusan owner: **D1=A, D2=A, D3=A, D4=A, D5=A, D6=A, D7=A, D8=A, D9=A**
> (lihat §5; jika ada yang diubah, berhenti sebelum F1 dan tanyakan ulang).
>
> Mulai dengan **F0 read-only**: petakan kandidat pemilik 17 dokumen dari halaman 1
> (nama + institusi + kutipan bukti + `terverifikasi:false`), usulkan format registry, dan
> tunjukkan 3 contoh slide. Jangan mengubah L0–L5 maupun `storage/pointers/`. Jangan memanggil
> model bahasa/vision. Jangan memilih slide final.
>
> Guardrail: tanpa `sudo`; interpreter `/home/aseps/MCP/.venv/bin/python`; keluaran hanya di
> `storage/reports/`; `--dry-run` default, tulis hanya dengan `--apply`; jangan mengarang
> kutipan atau identitas; residual tidak boleh diangkat menjadi bukti; `NO_REGION` tidak boleh
> menampilkan bbox.
>
> Akhiri setiap fase dengan bukti: tabel cakupan, jumlah slide kandidat, jumlah bukti, jumlah
> residual, status verifikasi pemilik, sha256 kedua keluaran, dan hasil gate.
