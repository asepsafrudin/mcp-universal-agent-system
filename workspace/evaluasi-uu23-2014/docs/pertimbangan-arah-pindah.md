# Pertimbangan Desain “Arah Pindah” — Enum `RELOKASI` + Field `pindah_ke`

> **Status:** **DIIMPLEMENTASIKAN 2026-10-17** (Opsi A disetujui; keputusan #28). Bahan putusan
> TASK-215 Fase A. Read-only saat disusun; implementasi Fase C tercatat di §9.
> Dibuat: **2026-10-17**. Inventaris dasar: `storage/reports/audit_arah_pindah.{md,json}`
> (`scripts/audit_arah_pindah.py`).

## 1. Masalah yang diselesaikan

Label `tipe_perubahan` yang ada **tidak dapat membedakan penghapusan dari perpindahan**.
Contoh nyata: `SARM-KL-09-001` berlabel `PENGHAPUSAN`, padahal substansinya **relokasi** —
butir `c. pangan` dihapus dari **Pasal 12 ayat (2)** dan disisipkan sebagai **`g. pangan`**
pada **Pasal 12 ayat (1)** (redline tambah + coret). Tanpa dimensi arah, pertanyaan
**“pindah kemana?”** tidak terjawab oleh dataset.

Desain yang sudah disepakati sebelumnya (Q1–Q3):

| # | Keputusan | Isi |
| :-: | :--- | :--- |
| Q1 | Granularitas | **Terstruktur dalam ruang UU 23, datar/minimal** — field `pindah_ke`, disertai teks verbatim |
| Q2 | Cakupan | **Hanya UU 23/2014**. Rujukan instrumen luar (UU 18/2012, PP, Perpres, dll.) tetap di `keterangan` sebagai dasar hukum, **bukan** tujuan |
| Q3 | Metode | **Inventaris dulu** (selesai: 40 kandidat) |

## 2. Inventaris kandidat (batas bawah, berbasis pola teks)

| Tier | Definisi | Jumlah | Unik pasca-dedup TASK-212 |
| :--- | :--- | ---: | ---: |
| **A** | Relokasi eksplisit — tujuan ter-resolve ke alamat UU 23 | **5** | 5 |
| **B** | Tipe bergerak (`RESTRUKTURISASI_SUBBIDANG`) tanpa tujuan eksplisit | **26** | **24** |
| **D** | Perubahan status urusan wajib (dasar ↔ non-dasar) | **6** | 6 |
| **C** | Verba pindah, tetapi target bukan alamat UU 23 | **3** | 3 |
| **Total** | | **40** | **38** |

> **Catatan koordinasi:** tier B memuat 2 pasang duplikat penuh (`KL-17-002≡013`,
> `KL-26-001≡004`) yang akan hilang setelah **TASK-212 Fase B**. Urutan kerja: **dedup dulu**,
> lalu relabel. Angka acuan pasca-dedup: **B = 24**.

### 2.1 Tier A — relokasi eksplisit (5, siap relabel)

| ID | Label sekarang | Arah yang terbaca | `pindah_ke` usulan |
| :--- | :--- | :--- | :--- |
| `SARM-KL-09-001` | `PENGHAPUSAN` | Pasal 12 ayat (2) `c. pangan` → ayat (1) `g. pangan` | `Pasal 12 ayat (1) huruf g` |
| `SARM-KL-09-003` | `RESTRUKTURISASI_SUBBIDANG` | Sub Urusan “Penyelenggaraan ketahanan pangan” diserap ke Sub Bidang 1 | `Sub Bidang 1 — Peningkatan Ketahanan Pangan… huruf a–h` |
| `SARM-KL-09-004` | `RESTRUKTURISASI_SUBBIDANG` | Sub Urusan “Penanganan Kerawanan Pangan” diserap ke Sub Bidang 1 | `Sub Bidang 1 … huruf c, d, e` |
| `SARM-KL-09-005` | `RESTRUKTURISASI_SUBBIDANG` | Sub Urusan “Keamanan pangan” diserap ke Sub Bidang 1 | `Sub Bidang 1 … huruf g` |
| `SARM-KL-31-003` | `PENGHAPUSAN` | Kewenangan makanan-minuman dipindah ke Sub Urusan tersendiri | `Sub Urusan Makanan dan Minuman` |

### 2.2 Tier D — perubahan status dasar ↔ non-dasar (6, siap setelah verifikasi manual)

`DAERAH-06-054`, `DAERAH-06-074`, `DAERAH-06-112`, `KL-06-003`, `KL-15-001`, `KL-23-002`.
Arahnya **Pasal 12 ayat (2) → ayat (1)** (naik menjadi urusan wajib berkaitan pelayanan dasar).
`pindah_ke` diisi `Pasal 12 ayat (1)` + nama bidang dari `substansi_sumber`/`beban` record.
**Tier D tetap perlu konfirmasi manusia per record** karena polanya bisa juga berarti penegasan
status tanpa perpindahan slot.

### 2.3 Tier B — 24 kandidat (tinjau manual, **jangan** relabel massal)

Tujuan belum eksplisit; perlu derivasi dari struktur tabel (`sub_bidang_urusan`, `kolom_tambahan`,
heading sumber). Contoh: `DAERAH-02-047/048/049` (Bidang Sosial), `KL-12-001/019` (Kemendag),
`KL-30-005/006` (Kemendikdasmen), `KL-35-001/002` (BKKBN). **Rekomendasi:** relabel hanya setelah
tujuan per record dibaca manusia; jangan mengisi `pindah_ke` dari tebakan.

### 2.4 Tier C — 3 kandidat (tidak direlabel)

`DAERAH-07-001` (`diintegrasikan`), `KL-11-004` (`dikeluarkan`), `KL-31-001` (`dipindah`).
Targetnya bukan alamat UU 23 atau tidak spesifik → **tidak** mendapat `pindah_ke`;
instrumen/tujuan luar tetap di `keterangan` (Q2).

## 3. Opsi desain

| Opsi | Bentuk | Kelebihan | Kelemahan |
| :--- | :--- | :--- | :--- |
| **A (rekomendasi)** | Enum `RELOKASI` + field opsional `pindah_ke` (string alamat ringkas) | Datar, non-breaking, dapat difilter/dihitung; sesuai Q1 | Alamat tidak terpecah per komponen (pasal/ayat/huruf) |
| B | `RELOKASI` + `pindah_ke` berupa objek `{jenis, pasal, ayat, huruf, sub_bidang, sub_urusan}` | Presisi mesin tinggi | Skema & konsumen berubah; diff lebih besar; over-engineering untuk 11 record |
| C | Tetap `PENGHAPUSAN` + field `pindah_ke` saja | Paling murah | Semantik salah; hilang/relokasi tak bisa dibedakan — masalah awal tidak terpecahkan |
| D | Boolean `relokasi` + `pindah_ke`, enum tidak diubah | Non-breaking penuh | Dua dimensi paralel; rawan inkonsistensi enum vs boolean |

**Rekomendasi: Opsi A.** Satu nilai enum baru + satu field string opsional; teks verbatim
sudah tersimpan di `substansi_sumber` / `bunyi_rekomendasi_saran` / `kolom_tambahan`, sehingga
tidak perlu field verbatim tambahan.

## 4. Format & guard yang diusulkan

**Format `pindah_ke`** (string, opsional, ≤200 char) — alamat ringkas dalam ruang UU 23:

```
Pasal <n>[ ayat (<n>)][ huruf <x>]
Lampiran <HURUF>
Sub Bidang <n>[ — <nama>][ huruf <a–h>]
Sub Urusan <nama>
```

Lebih dari satu tujuan diperbolehkan dengan pemisah ` / ` (contoh:
`Sub Bidang 1 huruf c, d, e / Sub Bidang 2 huruf a`).

**Guard lint (fail-fast):**

1. `tipe_perubahan == RELOKASI` **wajib** punya `pindah_ke` non-kosong.
2. `pindah_ke` **wajib** diawali salah satu: `Pasal `, `Lampiran `, `Sub Bidang `, `Sub Urusan `.
3. `pindah_ke` **dilarang** memuat instrumen luar (`UU `, `Undang-Undang `, `PP `, `Perpres `,
   `Permen `, `Perda `) — pelanggaran → lint gagal; pindahkan ke `keterangan` (Q2).
4. Record non-`RELOKASI` dengan `pindah_ke` terisi → lint gagal (mencegah field nyasar).

**Non-goals:** tidak menambah record; tidak mengubah agregat; tidak menargetkan instrumen luar;
tidak mengubah `target_uu23`; tidak menyentuh tier B secara massal.

## 5. Rencana implementasi Fase C (setelah go-ahead)

1. **Tunggu TASK-212 Fase B** (dedup 14 record) — agar tidak ada relabel pada record yang akan dihapus.
2. **Skema:** tambah `RELOKASI` di enum `tipe_perubahan` + properti `pindah_ke`
   (`type: ["string","null"]`, opsional, `maxLength: 200`). Perbarui **dua salinan identik**:
   `config/schemas/sarmak_atomik.schema.json` dan `inputs/schema/sarmak_atomik.schema.json`
   (sha256 saat ini `929e8362…`).
3. **Linter:** implementasikan 4 guard di atas (`scripts/lint_sarmak_atomik.py`).
4. **Patch data bergerbang:** skrip `--dry-run` default + `.bak` + `--apply`; hanya tier **A (5)**
   dan **D (6)** yang direlabel; tier B menunggu tinjauan manual; tier C tidak disentuh.
   Diff yang diharapkan: **11 record**, hanya field `tipe_perubahan` + `pindah_ke`; 0 record
   ditambah/dihapus.
5. **Gate:** lint kanonik hijau; agregat **825** (baseline pasca TASK-212) **tidak berubah**; baseline PG
   `492 · 164/164/164`; manifest & `stage_inputs.py`; kanal publik disegarkan.
6. **Dokumentasi:** keputusan pemilik dicatat di `docs/keputusan.md`; diff per-field disertakan.

## 6. Checklist keputusan pemilik

- [x] **D1** Setujui **Opsi A** (enum `RELOKASI` + `pindah_ke` string opsional).
- [x] **D2** Setujui format alamat (`Pasal … / Lampiran … / Sub Bidang … / Sub Urusan …`).
- [x] **D3** Setujui 4 guard lint (wajib isi, prefiks alamat, larangan instrumen luar, larangan field nyasar).
- [x] **D4** Setujui cakupan relabel Fase C: **tier A (5) + D (6)**; tier B manual; tier C tidak.
- [x] **D5** Konfirmasi urutan: **TASK-212 dedup dulu**, baru relabel.
- [x] **D6** Setujui gerbang mutasi (`.bak` + dry-run + `--apply` + bukti diff per-field).

## 7. Risiko & mitigasi

| Risiko | Mitigasi |
| :--- | :--- |
| Relabel salah pada tier B | Tier B tidak direlabel massal; hanya A/D; B menunggu tinjauan per record |
| Tumpang tindih dengan dedup TASK-212 | Urutan D5: dedup dulu; angka B pasca-dedup 24 |
| Skema berubah memecah konsumen | Field opsional + enum aditif (non-breaking); uji lint & konsumen |
| `pindah_ke` diisi tebakan | Hanya alamat yang terbaca eksplisit dari redline/prosa bertarget; selain itu kosong + tinjauan |
| Instrumen luar masuk `pindah_ke` | Guard #3 menolak pola instrumen luar |

## 8. Angka/rujukan cepat

- Kandidat: **A=5 · B=26 (24 unik pasca-dedup) · D=6 · C=3** = 40 (38 unik).
- Contoh utama: `SARM-KL-09-001`, `SARM-KL-31-003`.
- Inventaris: `storage/reports/audit_arah_pindah.md` · JSON: `…json`.
- Alat inventaris: `scripts/audit_arah_pindah.py` (read-only).
- Interpreter: `/home/aseps/MCP/.venv/bin/python` (tanpa `sudo`).

## 9. Hasil implementasi Fase C (2026-10-17, keputusan #28)

| Komponen | Hasil |
| :--- | :--- |
| Skema | `RELOKASI` + `pindah_ke` di `config/schemas` **dan** `inputs/schema` (sha identik `6a881ee2…`) |
| Guard | 4 guard di `scripts/lint_sarmak_atomik.py`; diuji 5 fixture (4 negatif, 2 positif) |
| Enricher | `scripts/enrich_arah_pindah.py` — dry-run default, `--apply`, `.bak`, idempoten; dipanggil `compile --apply` |
| Record | **11** relabel (A=5, D=6) · `added=0` · `removed=0` · `changed=11` |
| Field diff | hanya `tipe_perubahan` + `pindah_ke` |
| Agregat | master tetap **825** · `RELOKASI` **11 (1.3%)** |
| Container | 6 `clean.md` diselaraskan (label + baris `Arah Pindah`) |
| Kanal publik | halaman `SARM_KL_09_Bapanas` menampilkan `RELOKASI` + arah |
| Determinisme | `compile --apply` ulang → master **byte-identik** |
| Tier B/C | **tidak disentuh** (B=24 unik menunggu tinjauan manual) |
