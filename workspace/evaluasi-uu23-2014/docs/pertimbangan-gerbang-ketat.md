# Pertimbangan Keputusan — Definisi Gerbang Ketat ≥ 0,90

> **Status:** **DIPUTUSKAN — P-A + M2** (keputusan **#20**, 2026-10-16) · **Disusun:** 2026-10-16 · **Sifat:** bahan pertimbangan (read-only, tanpa mutasi)
> **Pertanyaan asal:** "Scope gerbang ketat ≥0,90 — mencakup **8 dokumen** (termasuk `05` & `29` yang
> mewarisi format berkas induk) atau tetap **7**?" (keputusan #18 / `keputusan.md` §B.9, §C)
> **Kesimpulan penyusun:** pertanyaan itu **bukan pertanyaan yang menentukan**. Yang menentukan adalah
> **definisi metrik** gerbang — dan itu sudah dinyatakan perlu didefinisikan ulang oleh laporan
> klasifikasi TASK-206 Fase 1 sendiri.

---

## 0. Ringkasan (baca ini dulu)

1. **Label 7 vs 8 dokumen tidak mengubah satu angka pun.** Skrip gerbang tidak membaca manifest,
   tidak membaca `redline_per_sel_mungkin`, dan tidak membaca daftar dokumen. Ia menyeleksi lewat
   `target_uu23 == LAMPIRAN_URUSAN` → **297 record / 492 atom**.
2. **`05` & `29` sudah berada di dalam populasi itu hari ini** — 14 record lampiran, **14/14
   terpetakan** ke sub-urusan resmi, artinya keduanya sudah ikut dihitung (suka atau tidak).
3. **Yang benar-benar perlu diputuskan:** metrik gerbang. Target `≥0,90` pada definisi sekarang
   **terbukti tidak tercapai** (proyeksi terbaik setelah pembersihan: **56,8%** atas 74 atom) dan
   laporan klasifikasi Fase 1 sudah merekomendasikan **redefinisi metrik 3-kelas**.
4. **Rekomendasi penyusun: P-A + M2** (§4) — tulis ulang scope agar cocok dengan apa yang benar-benar
   diukur, lalu ganti metrik ke 3 kelas eksplisit.

---

## 1. Apa yang sebenarnya diukur gerbang hari ini (bukti)

Sumber: `scripts/audit_atom_lampiran_uu23.py` (`--phase 1|2|3`, read-only) + laporannya
`storage/reports/audit_konformansi_atom_lampiran_uu23.{md,json}`.

| Fakta | Nilai | Bukti |
| :--- | :--- | :--- |
| Seleksi populasi | `target_uu23 == "LAMPIRAN_URUSAN"` | `audit_atom_lampiran_uu23.py:118` |
| Record lampiran | **297** (dari 837) | laporan §1 |
| Atom (unit analisis) | **492** = 164 sub-urusan × 3 tingkat | laporan §1 |
| Terpetakan ke sub-urusan resmi | **181** record | `ctx["rec_map"]` (dijalankan ulang) |
| Tidak terpetakan (usulan sub-urusan baru) | **116** record | `ctx["unmapped"]` |
| Atom komparabel | **140** dari 492 (28%) | laporan §1 |
| Konformansi ketat / longgar | **30,7%** (43/140) · **54,3%** (76/140) | laporan §1 |
| Keputusan TASK-205 | **NO-GO** | laporan §7 |
| Integritas baseline PG | `count(*)` 492 · 164/164/164 · 11 mismatch JSON↔PG | laporan §6 |

**Skrip tidak menyentuh manifest.** Pencarian `manifest|redline_per_sel|artefak_komparasi` pada
skrip gerbang: **tidak ada hasil**. Jadi `manifests/dokumen_sumber.json` (dan seluruh taksonomi dua
sumbu) adalah **lapisan pelaporan**, bukan lapisan pengukuran.

---

## 2. Pertanyaan asli (7 vs 8 dokumen) — mengapa menjadi tidak material

Kontribusi `05` + `29` ke populasi gerbang (dihitung ulang dengan `run_phase1()` kanonik):

| Dokumen | Record lampiran | Terpetakan | Kontribusi maksimum |
| :--- | ---: | ---: | ---: |
| `05_…Kalbar_Surat_Sekda…` | 13 | **13** | ≤ 39 atom |
| `29_…Perumahan…` | 1 | **1** | ≤ 3 atom |
| **Total** | **14** (4,7% dari 297) | **14** | **≤ 42 atom (8,5% dari 492)** |

Konsekuensi:

- Keduanya **sudah masuk denominator** gerbang. "Tetap 7 dokumen" tidak mengeluarkan mereka dari
  perhitungan — ia hanya membuat **dokumen tertulis tidak sinkron dengan pengukuran**.
- Untuk benar-benar mengeluarkan mereka, skrip gerbang harus **diubah** agar membuang 42 atom.
  Itu berarti **mempersempit cakupan audit tanpa alasan teknis**, di saat masalah utamanya justru
  sel-sel yang belum terukur.
- Karena itu: **7 vs 8 adalah keputusan dokumentasi, bukan keputusan metode.**

### 2.1 Satu kekeliruan yang perlu ditegaskan

`redline_per_sel_mungkin = true` pada `05`/`29` menyatakan **kapabilitas format** berkas induknya
(berkas `06`/`28` memuat pola "semula→menjadi"), **bukan** bahwa isi sel mereka setia menyalin
naskah asli UU. Dua hal ini berbeda dan mudah tertukar — di sinilah pertanyaan 7-vs-8 lahir.
Bukti bahwa kesetiaan isi memang bermasalah ada di §3, dan itu berlaku merata, tak terkecuali `05`/`29`.

---

## 3. Kontradiksi yang harus direkonsiliasi (bukan diabaikan)

Tiga dokumen kanonik saat ini saling bertentangan:

| Sumber | Pernyataan |
| :--- | :--- |
| `keputusan.md` #8 + AC TASK-206 | gerbang = **konformansi ketat ≥ 0,90** (per tingkat & keseluruhan) |
| `storage/reports/klasifikasi_sumber_kewenangan_uu23.md` §5–§6 | angka ini **dapat menembus ≥0,90 tanpa menambah kebenaran** (hanya memindahkan sel tak-konforman keluar denominator); proyeksi terbaik **56,8%** atas 74 atom |
| `storage/reports/klasifikasi_sumber_kewenangan_uu23.md` §6 | keputusan gate Fase 1: **"metrik gerbang wajib didefinisikan ulang"** + usul 3 kelas |

Akar masalahnya struktural, bukan galat ekstraksi: pada blok lampiran, kolom hulu bernama
**"Usulan Rumusan Kewenangan"** — **tidak ada kolom naskah asli/eksisting** (kolom eksisting hanya
ada pada blok Batang Tubuh). Jadi `kewenangan_*` **secara desain** memuat formulasi usulan pengusul.

| Kelas sel `kewenangan_*` (891 sel) | Jumlah |
| :--- | ---: |
| `KUTIPAN_VERBATIM` | 61 |
| `KUTIPAN_SEBAGIAN` | 42 |
| `RUMUSAN_USULAN` | 271 |
| `TANPA_BASELINE` (sub-urusan usulan baru) | 182 |
| `PLACEHOLDER` | 48 |
| `KOSONG` | 287 |

**Kesimpulan:** apa pun keputusan 7-vs-8, **#8 tetap harus ditulis ulang** — karena targetnya
terukur atas premis yang salah kategori.

---

## 4. Opsi keputusan

### 4a. Scope/populasi gerbang (menjawab pertanyaan asli)

| Opsi | Isi | Konsekuensi | Biaya |
| :--- | :--- | :--- | :--- |
| **P-A** ⭐ | Tulis ulang #8: gerbang berlaku atas **seluruh 297 record `LAMPIRAN_URUSAN` (492 atom)**; daftar 8 dokumen menjadi **dimensi pelaporan** (`per_artefak`), bukan definisi scope | dokumentasi = pengukuran; 0 atom tercecer; `05`/`29` terukur apa adanya | 0 kode, ±3 baris dokumen |
| **P-B** | Pertahankan "7 dokumen" sebagai scope | **tidak sinkron** dengan skrip; untuk konsisten skrip harus mengubah diri agar membuang 42 atom → cakupan menyempit tanpa alasan | perubahan kode + kehilangan cakupan |
| **P-C** | Tetap "7 dokumen" sebagai **fokus kerja HITL**, tapi audit tetap atas 297 record; `05`/`29` dilaporkan menempel pada dokumen induknya | tidak ada angka terpisah untuk `05`/`29`; tetap ada risiko salah baca | 1 baris dokumen |

### 4b. Metrik (inti sebenarnya)

| Opsi | Isi | Konsekuensi | Biaya |
| :--- | :--- | :--- | :--- |
| **M1** | Status quo: `%SAMA` ketat atas 140 atom, target ≥0,90 | **deadlock**: proyeksi terbaik 56,8% ⇒ gerbang tidak akan pernah lulus; TASK-206 Fase 5 pasti gagal | 0 |
| **M2** ⭐ | **3 kelas eksplisit**: `VERBATIM` (wajib setia) · `TIDAK_BERUBAH` (wajib cocok baseline) · `USULAN_BARU` (dinilai sebagai perubahan, bukan galat). `%SAMA` hanya atas `VERBATIM`+`TIDAK_BERUBAH` | target ≥0,90 menjadi **bermakna** dan tidak menghukum usulan baru; sesuai rekomendasi laporan Fase 1 | perubahan `audit_atom_lampiran_uu23.py` + pelabelan kelas |
| **M3** | Tetap 140 atom, tapi target diturunkan ke angka realistis + `USULAN_BARU` dilaporkan sebagai metrik terpisah | cepat, tapi menyimpan denominator yang secara kategori campur | sedang |

⭐ = rekomendasi penyusun.

---

## 5. Checklist konfirmasi (K1–K4)

- **K1** — Scope: **P-A / P-B / P-C**.
- **K2** — Metrik: **M1 / M2 / M3**.
- **K3** — Bila M2: apakah **3 kelas** itu benar (`VERBATIM` · `TIDAK_BERUBAH` · `USULAN_BARU`), atau ada kelas ke-4 yang Anda anggap perlu (mis. `PLACEHOLDER` tersendiri)?
- **K4** — Apakah membuka **task turunan** ("redefinisi metrik gerbang + pelabelan 3 kelas") sesuai konvensi `tasks/` (TASK-NNN, template, manifest), dan apakah TASK-206 Fase 5 (re-run audit & keputusan go/no-go) **ditahan** sampai metrik baru berlaku?

---

## 6. Lampiran — langkah eksekusi bila **P-A + M2** disetujui

1. Tulis ulang `keputusan.md` #8 (scope 297 record / 492 atom; daftar 8 dokumen sebagai dimensi
   pelaporan) + selaraskan `README.md` §4–§5 dan AC TASK-206 §5.
2. Task turunan: ubah `scripts/audit_atom_lampiran_uu23.py` agar melaporkan `%SAMA` per kelas
   (`VERBATIM`/`TIDAK_BERUBAH`/`USULAN_BARU`) — gate ketat dihitung atas dua kelas pertama.
3. Baru jalankan Fase 2–4 TASK-206 (normalisasi placeholder 48 sel, sel kosong 287 sel, mitigasi
   drift 4 kasus, sinkronisasi 11 atom JSON↔PG), lalu evaluasi ≥0,90 pada metrik baru.
4. Bukti gerbang lama dipertahankan sebagai pembanding (`30,7%` ketat / `54,3%` longgar / `140` atom
   komparabel) agar perubahan metrik tidak menghapus jejak.

## 7. Log

| Tanggal | Perubahan |
| :--- | :--- |
| 2026-10-16 | Disusun atas permintaan pemilik. Temuan: (a) skrip gerbang tidak membaca manifest; (b) `05`+`29` = 14/297 lampiran, 14/14 terpetakan, ≤42 atom; (c) laporan Fase 1 TASK-206 sudah menyatakan gerbang lama perlu didefinisikan ulang |
| 2026-10-16 | **Diputuskan pemilik: P-A + M2** (keputusan **#20**). Eksekusi M2 dibuka sebagai **TASK-207** (backlog); **Fase 5 TASK-206 ditahan** sampai metrik baru berlaku. Definisi #8 ditulis ulang (scope 297 record/492 atom; daftar dokumen turun pangkat jadi dimensi pelaporan) |
