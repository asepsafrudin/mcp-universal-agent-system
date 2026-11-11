# Sesi Berikutnya — Analisis & Pemetaan Residu Bagian III

**Tanggal persiapan:** 2026-10-17  
**Status:** **SELESAI** — D1–D5 disetujui, 242/242 berdisposisi, matriks terbit (Gate 4, 2026-10-18)  
**Task:** [`TASK-218`](../../../tasks/02_completed/TASK-218-analisis-pemetaan-residu-bagian-iii.md)  
**Status task:** [`TASK-218-status.md`](../../../tasks/05_status_reports/TASK-218-status.md)

---

## 1. Sasaran sesi

Menganalisis **242 record Bagian III (Apendiks Residu)** pada matriks redline dan
menentukan pemetaannya ke pasal/ayat UU 23/2014, atau klasifikasi resmi lain
(no-op / out-of-scope / ambiguous).

**Kanal arsip:**

```
http://localhost:8085/arsip/matriks-komparasi-perubahan-uu23-redline.html#bagian-iii-apendiks-residu-usulan-terkait-bab-belum-terpetakan-ke-pasal
```

Anchor HTML terverifikasi ada. Matriks terbit saat ini **802 record**; Bagian III
adalah 242 record `BATANG_TUBUH` yang belum terpetakan ke nomor pasal.

## 2. Kenapa record ini ada di residu

Generator menempatkan record `BATANG_TUBUH` ke Bagian III bila `extract_pasal()`
tidak menemukan nomor pasal pada `rujukan_pasal`. Isinya bukan sampah: sebagian
hanya memberi indikasi **BAB**, sebagian menyebut pasal di dalam narasi, sebagian
tidak menyebut lokus sama sekali, dan sebagian adalah **no-op** (`Tetap Dipertahankan`).

## 3. Inventaris awal (read-only)

| Klasifikasi | Prioritas | Jumlah | Tindakan sesi |
| :--- | :---: | ---: | :--- |
| `EXPLICIT_PASAL` | P1 | **13** | verifikasi nomor pasal + kutipan; kunci mapping |
| `BAB_ONLY` | P2 | **77** | turunkan BAB → pasal/ayat dengan bukti |
| `NO_LOCUS` | P3 | **103** | analisis substantif: pasal / out-of-scope / ambiguous |
| `NO_OP` | P4 | **49** | putuskan display/no-op (D2) |
| **Total** | | **242** | |

- **29** record tanpa `rujukan_pasal`.
- Sebaran tipe: MODIFIKASI 160 · TETAP_DIPERTAHANKAN 49 · HARMONISASI_REGULASI 11 ·
  RESTRUKTURISASI_SUBBIDANG 9 · RELOKASI 5 · PENGHAPUSAN 3 · lain-lain 5.
- Dokumen terbesar: Kalbar 37 · Gunungkidul 32 · Tapanuli Tengah 28 · Jatim 23 ·
  Sulsel 20 · Madiun 16 · Bandung 14 · Natuna 11 · Bali 10.

**Artefak inventaris:**
- `workspace/evaluasi-uu23-2014/storage/reports/task-218-inventaris-residu.csv` (242 baris)
- `workspace/evaluasi-uu23-2014/storage/reports/task-218-inventaris-residu.json`
- Builder: `workspace/evaluasi-uu23-2014/scripts/build_residu_inventory.py`

Kolom CSV: `id_usulan, kategori_sumber, asal_instansi, dokumen_sumber,
halaman_sumber, target_uu23, tipe_perubahan, rujukan_pasal, bab_label,
pasal_dalam_teks, klasifikasi_awal, prioritas, ringkas_usulan, status_triage, catatan`.

## 4. Keputusan yang diminta sebelum eksekusi

| Kode | Pertanyaan | Opsi | Rekomendasi |
| :--- | :--- | :--- | :--- |
| **D1** | Granularitas target | `Pasal` saja · `Pasal + ayat` · `Pasal + naskah_asli_ref` | **Pasal + ayat bila eksplisit; fallback Pasal** |
| **D2** | 49 no-op | tetap di Bagian III · subbagian “Tetap Dipertahankan” · keluarkan | **Tetap di residu dengan label `NO_OP`** |
| **D3** | Multi-target | satu pasal utama + `pasal_terkait` · pecah record | **Satu utama + daftar terkait** |
| **D4** | Out-of-scope | tetap residu berlabel · apendiks “di luar UU 23” | **Tetap residu + label alasan** |
| **D5** | Publikasi | langsung setelah Gate 3 · tahan untuk verifikasi visual | **Tahan sampai Gate 4 + sign-off pemilik** |

Tanpa D1–D5, sesi tetap **read-only**.

## 5. Metode kerja

1. **Muat inventaris**, urutkan P1 → P2 → P3 → P4.
2. **P1 (13):** verifikasi `Pasal N` di teks terhadap `uu23_2014_naskah_asli.json`;
   simpan kutipan bukti dan tingkat keyakinan.
3. **P2 (77):** petakan BAB → daftar pasal dalam BAB tersebut; pilih pasal utama
   berdasarkan substansi; tandai pasal terkait.
4. **P3 (103):** klasifikasikan isi:
   - `MAPPED_PASAL` (substansi jelas menyasar pasal tertentu),
   - `MAPPED_BAB` (hanya arsitektur BAB),
   - `OUT_OF_SCOPE` (bukan materi UU 23/2014),
   - `AMBIGUOUS` (bukti tidak cukup; jangan dipaksa).
5. **P4 (49):** tandai `NO_OP`; terapkan keputusan D2.
6. **Patch terarah:** hanya `rujukan_pasal`/`naskah_asli_ref`/`substansi_sumber`
   pada record yang disetujui; jangan ubah `target_uu23` atau record lain.
7. **Regenerasi:** residu JSON + matriks; diff per record; hitung penurunan residu.
8. **Gate & publikasi:** checklist Jatim `html_line` baru; backup; publish public/arsip.

## 6. Bukti & keyakinan

Setiap mapping wajib memuat:
- kutipan dari record (min. 1 kalimat),
- kutipan padanan dari baseline (`uu23_2014_naskah_asli.json`),
- `confidence`: `HIGH` / `MEDIUM` / `LOW`,
- `pasal_terkait` bila multi-target.

`LOW` dan `AMBIGUOUS` tidak boleh dipaksa menjadi mapping; masuk daftar tinjauan pemilik.

## 7. Fase & gate

| Fase | Isi | Gate |
| :--- | :--- | :--- |
| 0 | Inventaris read-only | ✅ 242 baris (selesai) |
| 1 | Triase P1+P2 (90 record) | 90/90 punya bukti + confidence |
| 2 | D1–D5 + triase P3/P4 (152) | 242/242 berdisposisi |
| 3 | Patch + regenerasi + lint/diff | diff hanya record disetujui; 99/99 Jatim |
| 4 | Publikasi + verifikasi | PII 0; HTTP 200; arsip = publik; rollback |

## 8. Deliverable sesi

- `task-218-triage.csv` — inventaris terisi disposisi + pasal + confidence.
- `task-218-mapping.json` — peta `id_usulan → pasal/ayat`, bukti, confidence.
- `task-218-diff.json` + laporan Fase 3 — diff residu/matriks.
- Matriks + arsip + `public/assets` terbaru (hanya setelah Gate 4).
- Checklist Jatim `html_line` baru (jika HTML berubah).

## 9. Guardrails

- **Read-only sampai D1–D5 dijawab.**
- Jangan menyentuh 560 record di luar 242 residu.
- Jangan mengubah `target_uu23`; semua residu sudah `BATANG_TUBUH`.
- Backup sebelum patch: `storage/backups/…`.
- Jangan publikasikan tanpa Gate 4.
- Tanpa `sudo`; artefak ke `storage/`.

## 10. Cara memulai

1. Baca dokumen ini + `TASK-218` + `TASK-218-status.md`.
2. Buka inventaris CSV/JSON; sortir `prioritas`.
3. Jawab D1–D5.
4. Mulai P1 (13 record) → P2 (77) → P3 (103) → P4 (49).
5. Setelah Gate 3, baru sentuh publikasi.

> **Catatan:** TASK-216 Fase 5 / TASK-217 Fase 4 sudah selesai dan tersimpan;
> matriks 802 sudah terbit. Sesi ini adalah pekerjaan **berikutnya**, bukan
> pembatalan publikasi.
