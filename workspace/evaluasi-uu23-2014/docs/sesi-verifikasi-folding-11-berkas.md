# Sesi Verifikasi — Pelipatan 11 Berkas Sumber Tanpa Record (Titik Mulai)

> **Baca berkas ini lebih dulu.** Titik serah terima untuk sesi **verifikasi manual** atas **11 berkas
> sumber** di direktori ekstraksi hulu yang **nol record** di dataset kanonik. Dibuat: **2026-10-17**.
> Latar: keputusan **#24** (`docs/keputusan.md` §B.11) mendaftarkan `KL-14` sebagai nol-butir; sesi ini
> memperluas pemeriksaan ke **semua** berkas sumber tanpa record.

## 1. Tujuan sesi

Memverifikasi **satu per satu** 11 berkas sumber tanpa record: memastikan bahwa ketiadaan record
**bukan** karena usulan terlewat, melainkan karena berkasnya memang **surat pengantar / lampiran
pendukung** yang muatannya telah **dilipat** ke `clean.md` berkas induk (container). Prinsip sama
seperti TASK-210: **ekstraksi harus sesuai fakta**; jangan menambah record kosong; keputusan dicatat
sebagai **atestasi** yang dapat diaudit.

## 2. Fakta awal — bukti ter-precompute (read-only, belum diverifikasi manusia)

Dijalankan lewat `scripts/audit_folding_sumber.py`. Untuk kesebelas berkas:

- **0 baris** pada tabel "usulan" bernomor → tidak ada baris matriks yang bisa hilang.
- **Teks berkas terbukti muncul** di `clean.md` container-nya (probe ≥45 char, ternormalisasi).

Artinya secara data: **tidak ada usulan terlewat**; sisanya adalah konfirmasi manusia per berkas.

## 3. Daftar 11 berkas + container

| # | Berkas sumber (absolut) | Peran | Container (`clean.md`) | Rec |
| :-: | :--- | :--- | :--- | ---: |
| 1 | `/home/aseps/MCP/storage/reports/saran_masukan_kl_extracted/08_Badan_Pangan_Nasional_Penyampaian_Saran_dan_Masuka.md` | `front` | `SARM_KL_09_Bapanas_clean.md` | 5 |
| 2 | `/home/aseps/MCP/storage/reports/saran_masukan_kl_extracted/14_Kementerian_Perhubungan_Surat_Rakomendasi_Arah_Keb.md` | container sendiri | `SARM_KL_14_Kemenhub_Suplemen_clean.md` (**nol-butir**, #24) | 0 |
| 3 | `/home/aseps/MCP/storage/reports/saran_masukan_daerah_extracted/15_Kab_Kulon_Progo_Surat_Pengantar_Masukan.md` | `front` | `SARM_DAERAH_16_Kulon_Progo_clean.md` | 22 |
| 4 | `/home/aseps/MCP/storage/reports/saran_masukan_kl_extracted/16_Bappenas_B-16849_Surat_Penyampaian_Masukan_Revisi_.md` | `front` | `SARM_KL_17_Bappenas_clean.md` | 22 |
| 5 | `/home/aseps/MCP/storage/reports/saran_masukan_kl_extracted/20_Kementerian_Pemuda_dan_Olahraga_matriks.md` | `narrative` | `SARM_KL_19_Kemenpora_clean.md` | 3 |
| 6 | `/home/aseps/MCP/storage/reports/saran_masukan_kl_extracted/21_Kementerian_Pemuda_dan_Olahraga_penyampaian_nama_p.md` | `front` | `SARM_KL_19_Kemenpora_clean.md` | 3 |
| 7 | `/home/aseps/MCP/storage/reports/saran_masukan_kl_extracted/22_Kementerian_Pemuda_dan_Olahraga_penyampaian_masuka.md` | `front` | `SARM_KL_19_Kemenpora_clean.md` | 3 |
| 8 | `/home/aseps/MCP/storage/reports/saran_masukan_kl_extracted/25_Kementerian_Ekonomi_Kreatif_Bagi_Surat_Penyampaian.md` | `front` | `SARM_KL_26_Kemenekraf_clean.md` | 6 |
| 9 | `/home/aseps/MCP/storage/reports/saran_masukan_kl_extracted/32_BPOM_Surat_Masukan_BPOM_terkait_Rekomendasi_Arah_K.md` | `front` | `SARM_KL_31_BPOM_clean.md` | 9 |
| 10 | `/home/aseps/MCP/storage/reports/saran_masukan_kl_extracted/34_Kementerian_Kependudukan_Kajian_Akademik_Urusan_Ke.md` | `narrative` | `SARM_KL_35_BKKBN_clean.md` | 9 |
| 11 | `/home/aseps/MCP/storage/reports/saran_masukan_kl_extracted/36_Kementerian_Kependudukan_BKKBN_jawaban_surat_ke_ke.md` | `front` | `SARM_KL_35_BKKBN_clean.md` | 9 |

Direktori `clean.md`: `/home/aseps/MCP/storage/processed/saran_masukan_atomik/markdown/{kl,daerah}/`.

> **Catatan khusus #8** (`25_Kemenekraf`): hulu menandainya sebagai **entri duplikat** (probe teks memuat
> "catatan deduplikasi … entri duplikat"); layak dikonfirmasi manual apakah memang duplikat berkas lain.

> 2 berkas lain di direktori ekstraksi (`AUDIT_KESESUAIAN_FORMAT.md`, `INDEX.md`) **bukan dokumen sumber** — abaikan.

## 4. Pertanyaan yang harus dijawab per berkas

1. **Isi fakta:** apakah berkasnya benar **tanpa butir usulan atomik**? (surat pengantar/kajian, atau
   tabel matriks?) — bandingkan dengan angka "0 baris" di §2.
2. **Pelipatan:** apakah muatannya benar muncul di `clean.md` container (Bagian I untuk `front`,
   Bagian III untuk `narrative`)?
3. **Klasifikasi:** `by-design (folding)` / `ada-terlewat` / `nol-butir sah`.
4. **Tindakan:** bila `ada-terlewat` → rencana atomize+ingest bergerbang; bila `by-design` → catat
   atestasi (mis. perluas registry `NOL_BUTIR` agar **semua** berkas `front`/`narrative` terdaftar).

## 5. Alat & lokasi data

- **Generator bukti (read-only):** `scripts/audit_folding_sumber.py` (di proyek ini).
  Jalankan: `.venv/bin/python scripts/audit_folding_sumber.py` (dari `workspace/evaluasi-uu23-2014`).
- **Sumber verbatim (beku):** `storage/reports/saran_masukan_kl_extracted/`,
  `storage/reports/saran_masukan_daerah_extracted/` (jangan disunting).
- **Container:** `storage/processed/saran_masukan_atomik/markdown/{kl,daerah}/*_clean.md`.
- **Dataset kanonik:** `storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.{json,jsonl}`.
- **Peran (front/narrative/split):** config atomizer `scripts/atomize_saran_kl_squad2.py` (grup `OUTPUTS`).
- **Manifest:** `manifests/dokumen_sumber.json` (lihat `summary.nol_butir` & `dokumen_nol_butir`).
- **Skema + linter:** `config/schemas/sarmak_atomik.schema.json` · `scripts/lint_sarmak_atomik.py`.

## 6. Protokol kerja (per berkas)

1. Buka berkas sumber; konfirmasi tidak ada usulan atomik bernomor (heading / baris matriks).
2. Cari teksnya di `clean.md` container (Bagian I/III) → bukti pelipatan.
3. Klasifikasikan + catat atestasi (boleh sebagai naskah keputusan baru di `docs/keputusan.md`).
4. Bila perlu mutasi apa pun: ikuti gerbang (`.bak` + dry-run default + `--apply` + persetujuan pemilik).
5. Segarkan snapshot bila dataset berubah: `.venv/bin/python scripts/stage_inputs.py` (idempoten).

## 7. Definisi "selesai"

- Tiap berkas **terkonfirmasi manusia**: `by-design (folding)` atau `ada-terlewat`.
- Bila ada yang `ada-terlewat` → keputusan + rencana ingest bergerbang tercatat.
- Temuan/rekomendasi tercatat di `docs/keputusan.md` (keputusan baru) + task.

## 8. Bacaan wajib sebelum mulai

1. `docs/keputusan.md` — **#23/#24/#25** + §B.10/§B.11 (konteks nol-record & registry `NOL_BUTIR`).
2. `docs/lanjutan.md` — status & konvensi proyek.
3. `README.md` §4 (taksonomi) & §6 (temuan terbuka).
4. Berkas task: **TASK-211** — verifikasi manual pelipatan berkas sumber tanpa record.

## 9. Angka/rujukan cepat

- Berkas sumber diperiksa: **11** (10 `front`/`narrative` + 1 container nol-butir `KL-14`).
- Dataset: **839 record** · target **456/297/86** · manifest **44 dok** · `nol_butir: 1` (`KL-14`).
- Container yang relevan: `KL_09`, `KL_14`, `KL_17`, `KL_19`, `KL_26`, `KL_31`, `KL_35`, `DAERAH_16`.
- Interpreter: `/home/aseps/MCP/.venv/bin/python` (tanpa `sudo`). Proyek **tidak dilacak git**.
