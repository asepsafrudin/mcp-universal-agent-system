# F1 — Kontrak Kolom Matriks K1 (6 Kolom)

**Task:** [TASK-239](../../../tasks/01_active/TASK-239-rencana-renderer-k1-matriks-6-kolom.md) · **Fase:** 239-F1
**Tanggal:** 2026-10-21 · **Status:** DISETUJUI & DITERAPKAN (F2–F3); publikasi menunggu persetujuan
**Sifat:** dokumen desain. F1 sendiri tidak mengubah kode; penerapan F2–F3 dicatat di TASK-239.
**Sumber data (read-only):** `strict-presentasi.jsonl` (75 record K1), `sarmak_master_atomik.json`,
`matriks_komparasi_lampiran_uu23.json`, `manifest_ekstraksi.json` (KL + Daerah).

---

## 1. Prinsip

1. **Non-normatif.** K1 adalah kajian; tidak menambah norma redline. Harus terlihat beda dari I/II.
2. **Zero-loss.** Tidak ada field sumber yang dibuang; yang tidak muat di kolom utama masuk kolom
   "Data Kajian Lain" (collapsible), bukan dipotong.
3. **Tanpa pemotongan.** Tidak ada `_clip(900)`/`_clip(170)`; teks panjang dipendekkan hanya lewat
   UI (collapse), bukan truncation data.
4. **Jujur soal ketiadaan.** Nilai kosong diberi label spesifik ("belum terpetakan di baseline",
   "tidak dinyatakan"), bukan `—` yang ambigu.
5. **Read-only.** Master atomik dan peta presentasi tidak diubah.

---

## 2. Definisi Kolom

| # | Kolom | Lebar | Isi wajib |
| :-: | :--- | ---: | :--- |
| C1 | **No** | 7% | `K1-001` + badge `KAJIAN (non-normatif)` |
| C2 | **Lokus Usulan (kandidat)** | 15% | `kode · BIDANG`, label pengusul, **badge tipe perubahan**, status keyakinan |
| C3 | **Naskah Asli Eksisting UU 23/2014** | 26% | eksisting per sub-urusan, target-first, hitungan butir + satu `<details>` |
| C4 | **Pertimbangan Pengusul** | 34% | bunyi penuh + pokok masalah + keterangan + substansi unik + kolom asli |
| C5 | **Pengusul & Sumber Verifikasi** | 18% | instansi, surat, tanggal, penandatangan, lokasi, tautan, ID |

Kolom "Data Kajian Lain" **dihapus** (keputusan 2026-10-21): seluruh isinya duplikat kolom lain,
kecuali `kolom_tambahan` (14 record) dan `substansi_sumber` unik (10 record) yang dipindah ke C4.

Lebar di atas persentase terhadap `min-width: 1180px`; di bawah 1180px tabel berubah menjadi
kartu bertumpuk (label kolom di kiri, nilai di kanan).

---

## 3. Peta Field → Kolom

### C1 — No

| Sumber | Aturan |
| :--- | :--- |
| urutan `strict-presentasi.jsonl` (filter `section=K1_KAJIAN_EKSPLISIT`) | nomor tampilan `K1-{nnn:03d}`; urutan deterministik diurutkan `id_usulan` |
| `alasan` | badge sekunder `NARATIF_EKSPLISIT` (75/75) |
| anchor | `<tr id="k1-001">` dipertahankan + anchor tambahan `k1-{id_usulan}` |

> Nomor tampilan **bukan** kunci; kunci stabil = `id_usulan`.

### C2 — Lokus Usulan (kandidat)

| Urutan | Sumber | Aturan | Status |
| :-: | :--- | :--- | :--- |
| 1 | teks record (`bunyi_rekomendasi_saran`, `usulan_norma_baru`, `pokok_masalah`, `keterangan`, `substansi_sumber`) | pola eksplisit sasaran: `perubahan ... pada Pasal N` **dan** `UU (Nomor) 23 Tahun 2014` dalam jarak ≤ 80 karakter | `EKSPLISIT-PASAL` |
| 2 | `bidang_urusan` → `canon_norm`/`norm_key` → `bidang_map` | tampilkan `kode · nama kanonik baseline` | `INFERENSI-BIDANG` |
| 3 | `sub_bidang_urusan` | tampilkan sebagai **kutipan label pengusul** (`"…”`), bukan posisi baseline | pelengkap |
| 4 | tidak ada `bidang_urusan` | badge `TANPA LOKUS` | `TANPA-LOKUS` |

**Hasil pada data sekarang:** `EKSPLISIT-PASAL` 1 (lihat catatan), `INFERENSI-BIDANG` 74, `TANPA-LOKUS` 1
(`SARM-DAERAH-06-059`).

**Aturan penolakan rujukan pasal.** Penyebutan pasal **tidak otomatis** menjadi lokus:

- `SARM-DAERAH-02-101` menyebut `Pasal 12 ayat (2) huruf i UU 23/2014` sebagai **dasar hukum**, bukan sasaran perubahan → bukan lokus.
- `SARM-KL-07-010` menyebut `Pasal 31 UU 20/2023` → rujukan eksternal, pindah ke C5.
- `SARM-KL-26-003` menyebut `Perubahan UU 23/2014 pada Pasal 11, Pasal 12, Pasal 24` → **kandidat `EKSPLISIT-PASAL`** (butuh konfirmasi owner, lihat §8).

### C3 — Naskah Asli Eksisting UU 23/2014

| Sumber | Aturan |
| :--- | :--- |
| `bidang_map[kode]["subs"]` (`_teks_levels_eksisting`) | render per sub-urusan |
| tingkat target | diturunkan dari prefiks teks (`Kabupaten/Kota:`, `Provinsi:`, `Pusat:`) **atau** field `kewenangan_*` terisi |
| **target-first** | bila target tepat satu tingkat: tampilkan **hanya tingkat itu**. Bila target kosong/multi/tidak dinyatakan: tampilkan tiga tingkat |
| tampilan | baris ringkas berisi **hitungan butir** (`Pusat 5 butir · Provinsi 4 butir`) + satu `<details>` berisi butir lengkap. Tidak ada ringkasan teks yang diulang di details |
| target kosong | bila tingkat target tidak berisi butir: tampilkan `Kabupaten/Kota belum diatur` **tanpa** details |
| sub-urusan tanpa `kewenangan_eksisting` | label `belum terpetakan di baseline` |
| bidang tidak ditemukan (1 record) | label `bidang tidak terpetakan` + C2 = `TANPA LOKUS` |
| panjang teks | **tidak dipotong**; semua butir ada di `<details>` |

**Hasil pada data sekarang:** bidang terpetakan 74/75; 391 sub-blok eksisting · 391 details;
tanpa baris `Tingkat target` dan tanpa duplikasi teks. ESDM contoh: 5 sub-urusan, `kab_kota = —`
pada 5/5 (mendukung usulan K1-001).

### C4 — Pertimbangan Pengusul

| Urutan | Sumber | Label | Catatan |
| :-: | :--- | :--- | :--- |
| 1 | `bunyi_rekomendasi_saran` (73/75) | `Pertimbangan:` | teks penuh, tanpa `_clip` |
| 2 | `pokok_masalah` (51/75) | `Pokok masalah:` | multi-baris dipertahankan |
| 3 | `keterangan` (12/75) | `Keterangan:` | saat ini tidak tampil |
| 4 | fallback `usulan_norma_baru` (73/75) | `Usulan:` | hanya bila bunyi kosong |

Catatan: pada K1, `bunyi_rekomendasi_saran` dan `usulan_norma_baru` identik untuk 73 record;
jangan tampilkan keduanya sebagai dua blok.

### C5 — Data Kajian Lain (DIHAPUS)

Dihapus 2026-10-21. Alasan terukur: `kewenangan_*` 31/31 termuat verbatim di C4; `isu_strategis`
27/48 identik bidang; `rujukan_pasal` dan `keputusan manual` 0/75; `keterangan` dan `pokok_masalah`
sudah tampil di C4; `alasan` sudah jadi badge C1; `reason`/`tipe`/`old` tetap ada di audit JSON.
Yang diselamatkan: `substansi_sumber` unik (10 record) → blok di C4; `kolom_tambahan`
(14 record, 26.621 karakter) → `<details class="k1-asli">` di C4; `tipe_perubahan` → badge C2.

### C6 — Pengusul & Sumber Verifikasi

| Field | Cakupan | Tampilan |
| :--- | ---: | :--- |
| `instansi` | 75/75 | baris pertama, tebal |
| `nomor_surat` (manifest) | 71/75 | `Surat: …` |
| `tanggal_surat` (manifest) | 57/75 | `Tanggal: …` |
| `penandatangan` (manifest) | 58/75 | `Penandatangan: …` — **NIP dibuang** via `clean_pii_text`, bukan diganti penanda redaksi |
| `halaman_sumber` | 75/75 | `Lokasi sumber: …` (di K1-001 isinya "3.7 Bidang ESDM" — lokasi bagian, bukan nomor halaman) |
| `gdrive` (manifest) | 75/75 | tautan `Naskah sumber` |
| `id_usulan` | 75/75 | `ID` sebagai kunci/backlink di kaki sel |

**Status verifikasi:** belum ada ledger verifikasi per record. Kontrak: **jangan mengarang status**.
C6 hanya menampilkan provenance. Bila kelak ada ledger (`attestations`), tambahkan baris
`Verifikasi: <status> · <tanggal>` — di luar lingkup TASK-239.

---

## 4. Aturan Visual & Aksesibilitas

1. Badge `KAJIAN (non-normatif)` di C1, border kiri berbeda dari I/II, dan catatan bagian
   "tidak menambah norma redline" dipertahankan.
2. `<th scope="col">` untuk 5 kolom; ringkasan collapsible memakai `<details>`, bukan JS.
3. Cetak: `details` dibuka paksa (`@media print { details{display:block} }`), tabel tidak dipecah
   di tengah baris (`break-inside: avoid`).
4. PII: nama/NIK tetap teredaksi sesuai gate TASK-238 (0 temuan), aturan redaksi tidak diubah.

---

## 5. Kontrak Pengujian (dipakai di F4)

| Gate | Kriteria |
| :--- | :--- |
| G1 jumlah | 75 baris K1, 5 sel per baris |
| G2 lokus | 73 baris `INFERENSI-BIDANG`, 1 `EKSPLISIT-PASAL`, 1 `TANPA-LOKUS` |
| G3 eksisting | 391 sub-blok baseline; 1 baris `bidang tidak terpetakan`; target-first 15 baris |
| G4 tanpa potong | 0 truncation; butir lengkap hanya di `<details>` |
| G5 non-normatif | setiap baris memuat badge; tidak ada teks redline I/II di K1 |
| G6 rekonsiliasi | total record 778, 0 duplikat, 0 hilang |
| G7 kanal | HTTP 200 `/arsip/...`; PII 0; pytest hijau |
| G8 sanitasi | 0 artefak markdown/HTML di tabel K1; 75 badge tipe; 14 `k1-asli`; 10 substansi unik |

---

## 6. Contoh Render (K1-001 / SARM-DAERAH-02-074)

- **C1:** `K1-001` `KAJIAN (non-normatif)` `NARATIF_EKSPLISIT`
- **C2:** `CC · ENERGI DAN SUMBER DAYA MINERAL` — status `INFERENSI-BIDANG`; badge `🔄 Modifikasi`; label pengusul: tidak ada
- **C3:** 5 sub-urusan (Geologi, Mineral dan Batubara, Minyak dan Gas Bumi, Energi Baru Terbarukan,
  Ketenagalistrikan); target `KABUPATEN/KOTA` → tiap sub tampil `Kabupaten/Kota belum diatur`
  tanpa `details` (target-first, tanpa duplikasi)
- **C4:** `Kabupaten/Kota: Saran agar Kabupaten/Kota juga melaksanakan kewenangan bidang energi dan
  sumber daya mineral.`
- **C5:** Pemerintah Provinsi Jawa Timur · Surat … · Lokasi sumber `3.7 Bidang ESDM` ·
  Naskah sumber · ID `SARM-DAERAH-02-074`

---

## 7. Yang Tidak Berubah

- Master atomik (791 record) dan peta presentasi (778) — read-only.
- Struktur I/II, K2, K3, K4 dan rekonsiliasi 778.
- Aturan PII, kanal publik, dan alur publish/arsip TASK-238.

---

## 8. Keputusan Owner (disetujui 2026-10-21)

1. **Pasal eksplisit:** diterima sebagai `EKSPLISIT-PASAL` + badge (kandidat: `SARM-KL-26-003`).
2. **Tingkat target:** bila tidak dinyatakan, tampilkan tiga tingkat setara (tanpa inferensi target).
3. **C3 default:** ringkas (1–2 butir per sub-urusan) + `details` untuk butir lengkap.
4. **C5 default:** collapsed pada semua baris + penanda jumlah field/isi.

---

## Log

| Tanggal | Status | Catatan |
| :--- | :--- | :--- |
| 2026-10-21 | DRAFT | Kontrak kolom disusun dari audit 75 record K1; belum ada kode |
