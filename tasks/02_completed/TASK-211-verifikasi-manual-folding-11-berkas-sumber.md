# TASK-211: Verifikasi Manual Pelipatan Berkas Sumber Tanpa Record (11 Berkas)

**Dibuat:** 2026-10-17
**Status:** COMPLETED
**Priority:** MEDIUM (P2 — penjaga integritas data; menutup kelas risiko "usulan terlewat" pada berkas nol-record)
**Assignee:** (pemilik — verifikasi manual)
**Inisiatif:** Legal Regulatory Intelligence — Komparasi 3-Tingkat Kewenangan (Pusat/Provinsi/Kab-Kota)

**Target Komponen:**
- Berkas sumber: `storage/reports/saran_masukan_kl_extracted/` & `…_daerah_extracted/` (11 berkas, lihat daftar)
- Container: `storage/processed/saran_masukan_atomik/markdown/{kl,daerah}/*_clean.md`
- Dataset kanonik: `storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.{json,jsonl}` + snapshot `inputs/master/`
- Titik mulai sesi: `workspace/evaluasi-uu23-2014/docs/sesi-verifikasi-folding-11-berkas.md`

---

## 1. Latar Belakang & Justifikasi

TASK-210 (#23/#24) menyelesaikan dua berkas klaster nol-record (`KL-02`, `KL-14`). Rekognisi lanjutan
menemukan **11 berkas sumber** di direktori ekstraksi hulu yang **nol record** di dataset kanonik — 10
di antaranya adalah berkas `front`/`narrative` yang muatannya **dilipat** ke berkas induk (container),
dan 1 (`KL-14`) sudah didaftarkan sebagai `nol-butir sah`. Bukti precompute (read-only) menunjukkan ke-11
berkas **0 baris tabel usulan** dan teksnya **terbukti ada** di `clean.md` container. Perlu konfirmasi
manusia per berkas agar "nol-butir" tidak pernah tersamar dengan "lupa diekstraksi".

---

## 2. Tujuan

Memverifikasi, per berkas, bahwa ketiadaan record = **`by-design (folding)`** (bukan `ada-terlewat`),
beserta tindak lanjut yang benar — tanpa mengubah `inputs/` dan tanpa mengarang data.

---

## 3. Ruang Lingkup

**Termasuk:** verifikasi isi vs klaim "0 baris usulan"; bukti pelipatan ke container; klasifikasi;
rekomendasi (mis. memperluas registry `NOL_BUTIR` agar berkas `front`/`narrative` ikut terdaftar).

**Non-goals:** mengubah `inputs/`; mengetik ulang isi; menambah skema keempat; mengubah berkas ber-record.

---

## 4. Fase Kerja (bergate)

### Fase A — Rekon read-only 11 berkas (bahan sudah tersedia) — SELESAI 2026-10-17
- [x] A.1 Jalankan `scripts/audit_folding_sumber.py` → tabel `rows`/`lipat`/`container`.
- [x] A.2 Buka tiap berkas sumber; konfirmasi tidak ada usulan atomik bernomor.
- [x] A.3 Bandingkan teks berkas dengan `clean.md` container (Bagian I untuk `front`, III untuk `narrative`).
- **Gate A:** klasifikasi per berkas + rekomendasi. **Nol perubahan.**

### Fase B — Keputusan & tindak lanjut — SELESAI 2026-10-17
- [x] B.1 Semua `by-design`: catat atestasi/keputusan; registry `NOL_BUTIR` **tidak** diperluas
      (berkas ini komponen `front`/`narrative`, bukan dokumen mandiri di manifest).
- [x] B.2 Tidak ada `ada-terlewat` → tidak ada atomize/ingest.
- **Gate B:** tidak ada mutasi dataset sehingga baseline PG tetap; snapshot tidak perlu disegarkan.

---

## 5. Acceptance Criteria (Definisi Selesai)

- [x] Tiap 11 berkas **terkonfirmasi**: `by-design (folding)` atau `ada-terlewat` (+rencana).
- [x] Tidak ada perubahan `inputs/` selain via `stage_inputs.py` (tidak ada mutasi dataset).
- [x] Bila ingest dijalankan: lint **hijau**, baseline PG terjaga, diff terbatas, bukti disertakan
      (**tidak dijalankan** — tidak ada `ada-terlewat`).
- [x] Temuan/rekomendasi tercatat (keputusan **#26** di `docs/keputusan.md`).

### Klasifikasi final 11 berkas

| # | Berkas | Klasifikasi | Container |
| :-: | :--- | :--- | :--- |
| 1 | `08_Bapanas` | `by-design (front)` | `SARM_KL_09` |
| 2 | `14_Kemenhub` | `nol-butir sah` (#24) | `SARM_KL_14` |
| 3 | `15_Kulon_Progo` | `by-design (front)` | `SARM_DAERAH_16` |
| 4 | `16_Bappenas` | `by-design (front)` | `SARM_KL_17` |
| 5 | `20_Kemenpora` | `by-design (duplikat hulu B19)` | `SARM_KL_19` |
| 6 | `21_Kemenpora` | `by-design (front)` | `SARM_KL_19` |
| 7 | `22_Kemenpora` | `by-design (front)` | `SARM_KL_19` |
| 8 | `25_Kemenekraf` | `by-design (duplikat hulu B26)` | `SARM_KL_26` |
| 9 | `32_BPOM` | `by-design (front)` | `SARM_KL_31` |
| 10 | `34_BKKBN` | `by-design (narrative/kajian 230 hal)` | `SARM_KL_35` |
| 11 | `36_BKKBN` | `by-design (front)` | `SARM_KL_35` |

## 6. Subtasks

- [x] TASK-211-A: Rekon read-only 11 berkas + klasifikasi (Fase A).
- [x] TASK-211-B: Tindak lanjut terpilih (atestasi; registry nol-butir **tidak** diperluas) (Fase B).

## 7. Dependensi

- Depends on: TASK-210 (#23/#24 — registry `NOL_BUTIR` & dataset 839).
- Blocks: None. Terkait: TASK-208/209 (kanal baca), TASK-206 (konsolidasi).

## 8. Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| Menganggap "0 baris" = pasti aman | Verifikasi manusia per berkas; cek teks muncul di container |
| Snapshot beku jadi basi pasca-mutasi | `stage_inputs.py` + verifikasi hash |
| Berkas duplikat (mis. `25_Kemenekraf`) salah dilipat | Konfirmasi manual duplikasi hulu |

## Catatan

- Bukti precompute: semua 11 berkas `rows=0` && `folded=True`. Satu temuan: `25_Kemenekraf` ditandai
  **entri duplikat** di hulu (dikonfirmasi: stub 1.975 char vs Berkas 26 6.695 char).
- Atestasi mesin-terbaca: `storage/attestations/TASK-211_folding_11_berkas.jsonl` (11 entri; sha256
  sumber & container; reviewer = agent atas instruksi pemilik).
- Jalankan lewat `/home/aseps/MCP/.venv/bin/python` (tanpa `sudo`). Proyek **tidak dilacak git**.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-10-17 | ACTIVE | Command Code Agent | Dibuat atas permintaan pemilik ("siapkan sesi baru untuk verifikasi manual"); handoff di `docs/sesi-verifikasi-folding-11-berkas.md`; bukti precompute via `scripts/audit_folding_sumber.py` |
| 2026-10-17 | COMPLETED | Command Code Agent | Fase A+B selesai atas instruksi pemilik. 7 berkas sisa diverifikasi: `20/21/22` (20 duplikat hulu B19; 21/22 front), `25` (duplikat hulu B26), `32` (front), `34` (narrative 230 hal; Tabel 3.1–3.25 + BAB VI terbukti di container), `36` (front). **11/11 `by-design`**; 0 `ada-terlewat`; nol mutasi dataset. Atestasi: `storage/attestations/TASK-211_folding_11_berkas.jsonl`. Keputusan **#26**; task diarsipkan. |
