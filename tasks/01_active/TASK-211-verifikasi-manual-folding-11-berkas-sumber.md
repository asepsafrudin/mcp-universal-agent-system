# TASK-211: Verifikasi Manual Pelipatan Berkas Sumber Tanpa Record (11 Berkas)

**Dibuat:** 2026-10-17
**Status:** ACTIVE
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

### Fase A — Rekon read-only 11 berkas (bahan sudah tersedia)
- [ ] A.1 Jalankan `scripts/audit_folding_sumber.py` → tabel `rows`/`lipat`/`container`.
- [ ] A.2 Buka tiap berkas sumber; konfirmasi tidak ada usulan atomik bernomor.
- [ ] A.3 Bandingkan teks berkas dengan `clean.md` container (Bagian I untuk `front`, III untuk `narrative`).
- **Gate A:** klasifikasi per berkas + rekomendasi. **Nol perubahan.**

### Fase B — Keputusan & tindak lanjut (menunggu go-ahead pemilik)
- [ ] B.1 Bila semua `by-design`: catat atestasi/keputusan; opsi **perluas registry `NOL_BUTIR`** agar
      ke-11 berkas terdaftar eksplisit (tanpa mengubah agregat record).
- [ ] B.2 Bila ada `ada-terlewat`: rencana **atomize + ingest** bergerbang (`.bak` + dry-run + `--apply` +
      persetujuan), lalu `stage_inputs.py`.
- **Gate B:** lint kanonik hijau; baseline PG `492`/`164-164-164` terjaga; snapshot tersegarkan; bukti disertakan.

---

## 5. Acceptance Criteria (Definisi Selesai)

- [ ] Tiap 11 berkas **terkonfirmasi manusia**: `by-design (folding)` atau `ada-terlewat` (+rencana).
- [ ] Tidak ada perubahan `inputs/` selain via `stage_inputs.py`.
- [ ] Bila ingest dijalankan: lint **hijau**, baseline PG terjaga, diff terbatas, bukti disertakan.
- [ ] Temuan/rekomendasi tercatat (keputusan di `docs/keputusan.md` bila pemilik menyetujui).

## 6. Subtasks

- [ ] TASK-211-A: Rekon read-only 11 berkas + klasifikasi (Fase A).
- [ ] TASK-211-B: Tindak lanjut terpilih (perluas registry nol-butir dan/atau atomize+ingest) (Fase B).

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
  **entri duplikat** di hulu.
- Jalankan lewat `/home/aseps/MCP/.venv/bin/python` (tanpa `sudo`). Proyek **tidak dilacak git**.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-10-17 | ACTIVE | Command Code Agent | Dibuat atas permintaan pemilik ("siapkan sesi baru untuk verifikasi manual"); handoff di `docs/sesi-verifikasi-folding-11-berkas.md`; bukti precompute via `scripts/audit_folding_sumber.py` |
