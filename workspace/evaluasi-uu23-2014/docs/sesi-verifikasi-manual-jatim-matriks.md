# Sesi Verifikasi Manual — `02_Jatim_Matriks` pada Matriks Redline (Arsip)

> **Status:** SIAP (read-only). Dibuat 2026-10-17 untuk verifikasi manual tampilan data
> dokumen **`SARM_DAERAH_02_Jatim_Matriks`** pada kanal `/arsip/`.
> **Tidak ada mutasi dataset** dalam sesi ini; temuan dicatat, bukan diperbaiki.

## 1. Tujuan & ruang lingkup

Memverifikasi **tampilan data** 99 record Jawa Timur pada matriks redline yang disajikan
server statis proyek, khusus dokumen `02_Provinsi_Jawa_Timur_Matriks_Saran_dan_Masukan_UU_23_2014.md`.

- **Termasuk:** keberadaan record, instansi, pasal/section, tipe perubahan, teks redline
  (naskah asli vs usulan), kolom tingkat untuk Lampiran, dan perilaku redaksi PII pada versi arsip.
- **Tidak termasuk:** memperbaiki data, mengubah HTML, atau menilai konformansi M2
  (itu ranah TASK-206/207).

## 2. Artefak & URL

| Kanal | Berkas | URL / catatan |
| :--- | :--- | :--- |
| **Arsip (utama)** | `storage/reports/arsip_html_publik/matriks-komparasi-perubahan-uu23-redline.html` | Lokal: `http://localhost:8085/arsip/matriks-komparasi-perubahan-uu23-redline.html` · Tailscale: `http://100.78.237.113:8085/arsip/…` — **HTTP 200**, versi **teredaksi + sidebar** (1.354.619 byte, TASK-217 Fase 4). Nama berkas **satu** tanda hubung (`matriks-komparasi-…`) |
| Publik (pembanding) | `public/assets/matriks-komparasi-perubahan-uu23-redline.html` | Versi **tanpa sidebar** (1.346.811 byte, TASK-217 Fase 4); PII sudah diredaksi oleh renderer; pakai untuk membandingkan sidebar vs konten |
| Per-dokumen Jatim | `storage/reports/saran_masukan_html_publik/SARM_DAERAH_02_Jatim_Matriks.html` | `http://localhost:8085/dokumen/SARM_DAERAH_02_Jatim_Matriks.html` — **HTTP 200**, 297.607 byte |
| Master (acuan data) | `storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.json` | 99 record `SARM-DAERAH-02-*` |
| Sumber bersih | `workspace/evaluasi-uu23-2014/inputs/markdown/daerah/SARM_DAERAH_02_Jatim_Matriks_clean.md` | Naskah sumber dokumen |
| **Checklist** | `workspace/evaluasi-uu23-2014/storage/reports/verifikasi_jatim_matriks.csv` | 99 baris: `id`, `target`, `tipe`, `rujukan_pasal`, `bagian`, `pasal_sub` (label baris: Pasal/sub-urusan/BAB), `html_line`, `occurrences`, `bidang`, `sub_urusan`, `status_verifikasi`, `catatan` |

Server statis terverifikasi listening di `0.0.0.0:8085` (port terdaftar `evaluasi-uu23-serve`).

## 3. Populasi & sebaran (terverifikasi)

| Fakta | Nilai |
| :--- | ---: |
| Record `SARM-DAERAH-02-*` | **99** |
| — `BATANG_TUBUH` | 48 |
| — `LAMPIRAN_URUSAN` | 49 |
| — `KAJIAN_NARATIF` | 2 |
| Kemunculan ID di HTML arsip | **147** (semua 99 ID muncul; 1–2× per record) |
| Bagian I (Batang Tubuh, per pasal) | 25 |
| Bagian II (Lampiran) | 49 |
| Bagian II-C (Kajian) | 2 |
| Bagian III (Apendiks residu) | 23 |
| Tipe perubahan | `MODIFIKASI` 81 · `PENAMBAHAN_AYAT` 7 · `RESTRUKTURISASI_SUBBIDANG` 5 · `PENGHAPUSAN` 3 · `TETAP_DIPERTAHANKAN` 3 |

> **Penting:** matriks diurutkan **per pasal/urusan**, bukan per dokumen. Baris Jatim
> berselang-seling dengan instansi lain. Gunakan kotak pencarian di topbar HTML
> (mis. `SARM-DAERAH-02-004`) atau kolom `html_line` di CSV.

## 4. Checklist per record

Untuk setiap ID di CSV, tandai `status_verifikasi` = `OK` atau `TEMUAN`, lalu isi `catatan`:

- [ ] ID dan instansi **Pemerintah Provinsi Jawa Timur** tampil pada baris yang benar.
- [ ] `target_uu23` sesuai penempatan: Batang Tubuh (Bagian I/III), Lampiran (Bagian II), Kajian (II-C).
- [ ] `tipe_perubahan` dan `rujukan_pasal`/judul section konsisten dengan master.
- [ ] Teks **naskah asli** dan **usulan** utuh; tidak ada kalimat terpotong/tertukar.
- [ ] Untuk Lampiran: kolom **Pusat / Provinsi / Kab-Kota** terisi pada tingkat yang benar.
- [ ] Penandaan redline (coret/merah) sesuai tipe perubahan (`PENGHAPUSAN`, `MODIFIKASI`, dll.).
- [ ] Versi arsip **teredaksi**; bila ada teks bermasker, cek versi publik untuk memastikan itu redaksi, bukan data hilang.
- [ ] Tidak ada PII yang lolos di versi arsip.

## 5. Peta bagian & daftar ID

**Bagian I — Batang Tubuh (25):**
`02-004`–`02-009`, `02-012`, `02-014`, `02-018`–`02-026`, `02-028`, `02-033`–`02-037`, `02-045`, `02-046`

**Bagian II — Lampiran (49):**
`02-047`–`02-071`, `02-075`–`02-081`, `02-083`–`02-099`
(termasuk `02-096`, `02-097`, `02-099` yang bertipe `TETAP_DIPERTAHANKAN`)

**Bagian II-C — Kajian (2):**
`02-074`, `02-082`

**Bagian III — Apendiks residu (23):**
`02-001`–`02-003`, `02-010`, `02-011`, `02-013`, `02-015`–`02-017`, `02-027`,
`02-029`–`02-032`, `02-038`–`02-044`, `02-072`, `02-073`

## 6. Prioritaskan pemeriksaan ini

| ID | Alasan |
| :--- | :--- |
| `02-096`, `02-097` | `TETAP_DIPERTAHANKAN`, tetapi sel berisi **kutipan** naskah asli — cek apakah tampil sebagai kutipan, bukan “tidak berubah” |
| `02-099` | `TETAP_DIPERTAHANKAN`, tetapi isinya **formulasi baru** — cek penandaan redline |
| `02-093` | Kandidat tinjauan manual TASK-207 (token coverage Lampiran ~0,85) |
| `02-001`–`02-003`, `02-010`, `02-011`, `02-013`, `02-015`–`02-017` | Berada di **Apendiks residu (Bagian III)**, bukan di pasal — pastikan tidak “hilang” dari tampilan |
| `02-074`, `02-082` | `KAJIAN_NARATIF` di Bagian II-C |
| `02-047`–`02-049` | Contoh Lampiran (Bidang Sosial) — cek kolom 3 tingkat |

## 7. Cara mencatat hasil

1. Buka CSV checklist, isi kolom `status_verifikasi` (`OK`/`TEMUAN`) dan `catatan`.
2. Untuk temuan, sertakan: ID, bagian/pasal, kutipan tampilan, dan ekspektasi dari master/sumber.
3. Bila perlu atestasi mesin-terbaca, tambahkan JSONL di
   `workspace/evaluasi-uu23-2014/storage/attestations/arsip/verifikasi_manual_jatim_matriks.jsonl`
   dengan bentuk:
   `{"id_usulan":"SARM-DAERAH-02-xxx","status":"OK|TEMUAN","bagian":"...","catatan":"...","diverifikasi_pada":"2026-10-17"}`.
4. **Jangan** mengubah HTML/dataset pada sesi ini.

## 8. Catatan & jebakan

- **Arsip ≠ publik:** arsip punya sidebar/nav tambahan; ukuran berbeda ±7,6 KB. Perbedaan teks belum tentu cacat data; bandingkan `<main>` untuk konten.
- **Kolom `bidang` di CSV berasal dari master**, bukan judul tampilan. Beberapa record Lampiran menunjukkan `bidang_urusan` yang tidak selaras dengan heading matriks (mis. Lampiran Sosial terbaca `PENDIDIKAN`). **Acuan tampilan = `pasal_sub` (label baris HTML) atau heading section**, bukan kolom `bidang` CSV. Ini kandidat temuan higiene data untuk TASK-206, bukan temuan tampilan.
- **`html_line` mengacu pada berkas arsip TASK-217 Fase 4** (2026-10-17, 1.354.619 byte). 69 dari 99 baris bergeser dan sudah disegarkan; bila HTML diregenerasi lagi, gunakan ID + kotak pencarian sebagai acuan utama.
- **Dua dokumen Jatim berbeda:** `01_Jatim` = surat pengantar; `02_Jatim_Matriks` = matriks saran/masukan (99 record). Jangan tertukar.
- Sidebar matriks menautkan `SARM_DAERAH_02_Jatim_Matriks` ke kanal `/dokumen/` — itu tampilan per-dokumen, bukan matriks lintas-pasal.

## 9. Bukti reproduksi

```bash
cd /home/aseps/MCP
ss -tuln | grep 8085
curl -s -o /dev/null -w '%{http_code}\n' \
  http://localhost:8085/arsip/matriks-komparasi-perubahan-uu23-redline.html
curl -s -o /dev/null -w '%{http_code}\n' \
  http://localhost:8085/dokumen/SARM_DAERAH_02_Jatim_Matriks.html
```

Hasil terverifikasi: port **listening**, kedua URL **HTTP 200**, 99/99 ID Jatim ada di HTML arsip.

## 10. Setelah verifikasi

- Bila semua `OK`: catat ringkasan “99/99 tampil benar” di CSV dan tutup sesi.
- Bila ada `TEMUAN`: kelompokkan per jenis (hilang, salah pasal, teks terpotong, salah tingkat,
  redaksi berlebih) dan ajukan sebagai bahan TASK-206 Fase 2–4 — **tanpa** mutasi langsung.
