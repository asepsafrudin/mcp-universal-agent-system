# TASK-205: Audit Konformansi Atomik Kewenangan Lampiran UU 23/2014 (Baseline ↔ Ekstraksi Saran/Masukan)

**Dibuat:** 2026-10-16
**Status:** COMPLETED
**Priority:** HIGH (P2 — fondasi kelayakan model komparasi per-tingkat kewenangan)
**Assignee:** Command Code Agent
**Inisiatif:** Legal Regulatory Intelligence — Komparasi 3-Tingkat Kewenangan (Pusat/Provinsi/Kab-Kota)

**Target Komponen:**
- Baseline (naskah asli): `storage/reports/matriks_komparasi_lampiran_uu23.json`; tabel PG `uu23_lampiran_kewenangan` (492 baris), `uu23_lampiran_kewenangan_butir` (565 baris)
- Ekstraksi usulan: `storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.json` (field `kewenangan_pusat`, `kewenangan_provinsi`, `kewenangan_kab_kota`, `substansi_sumber`, `sub_bidang_urusan`)
- Skema: `config/schemas/sarmak_atomik.schema.json`
- Pipeline terkait: `workspace/korespondensi-server/docs/PIPELINE_MATRIKS_KOMPARASI_REDLINE.md`

---

## 1. Latar Belakang & Ide

Lampiran UU 23/2014 **secara hakiki bersifat atomik per tingkat kewenangan**: setiap sub-urusan memiliki 3 sel (Pemerintah Pusat, Daerah Provinsi, Daerah Kab/Kota). Baseline kita sudah menyimpan bentuk atom ini: **164 sub-urusan × 3 = 492 atom kewenangan**.

Ide yang perlu diuji: **jadikan atom `(bidang, sub-urusan, tingkat kewenangan)` sebagai unit komparasi** — bukan `(bidang, sub-urusan)` seperti sekarang. Manfaat bila layak:
- Redline sejati per sel (Pusat-vs-Pusat, Prov-vs-Prov, Kab-vs-Kab).
- Klasifikasi otomatis & defensibel (usulan yang hanya menyentuh sel Provinsi = modifikasi tingkat Provinsi, dst.).
- Deteksi geseran kewenangan antar-tingkat dan analisis cakupan (atom tanpa usulan / diperebutkan).

**Prasyarat mutlak (hipotesis yang HARUS dibuktikan, bukan diasumsikan):** data ekstraksi saran/masukan K/L & Daerah diyakini *sama* dengan naskah asli pada level sel. Karena model atom **memperkuat galat** — satu sel yang salah ekstraksi merambat menjadi "perubahan" palsu.

---

## 2. Tujuan

Menghasilkan **skor konformansi faktual** antara teks kewenangan hasil ekstraksi (sisi usulan) dan naskah asli baseline (sisi referensi), per atom `(bidang, sub-urusan, tingkat)`, sebagai **go/no-go** untuk membangun/ menolak model komparasi 3-tingkat.

---

## 3. Definisi Atom & Metrik

- **Atom baseline:** 492 sel (`bidang` × `sub-urusan` × `tingkat`). Sumber: `matriks_komparasi_lampiran_uu23.json` (`sub_urusan_list[].kewenangan_eksisting.{pusat,provinsi,kab_kota}`).
- **Sisi usulan:** record `sarmak_master_atomik.json` dengan `target_uu23 = LAMPIRAN_URUSAN` yang punya salah satu field `kewenangan_*` terisi.
- **Metrik yang wajib dihitung:**
  1. **Cakupan per tingkat** — % record usulan yang mengisi `kewenangan_pusat/provinsi/kab_kota`. (Baseline awal: 67% / 76% / 59%.)
  2. **Konformansi per atom** — untuk sel yang terisi di kedua sisi, bandingkan teks (normalisasi → kesamaan/containment) → status `SAMA` / `BEDA` / `TAK_ADA_DI_EKSTRAKSI` / `TAK_ADA_DI_BASELINE`.
  3. **Integritas kolom** — deteksi tertukarnya tingkat (mis. teks Pusat muncul di sel Provinsi) = *level drift*.
  4. **Skor ringkas** — `%SAMA` per tingkat dan keseluruhan.

---

## 4. Rencana Kerja Bertahap (Phased Workplan, chunking <300 baris diff)

### Fase 1 — Bangun Indeks Atom & Kunci Join
- [x] 1.1 Tulis `scripts/audit_atom_lampiran_uu23.py`: bangun indeks 492 atom dari `matriks_komparasi_lampiran_uu23.json`.
- [x] 1.2 Normalisasi kunci: `(kode_bidang, norm(sub_urusan), tingkat)`.
- [x] 1.3 Petakan record usulan ke atom via `(bidang, sub_bidang_urusan)` + `kewenangan_*` (reuse resolver `resolve_bidang`/`lookup_sub` dari `generate_matriks_komparasi_redline_v4.py`).
- **Gate Fase 1:** indeks 492 atom terbentuk; jumlah record usulan yang terpetakan dilaporkan.

### Fase 2 — Ukur Cakupan & Konformansi
- [x] 2.1 Hitung cakupan per tingkat (Pusat/Provinsi/Kab-Kota).
- [x] 2.2 Bandingkan teks per atom kedua sisi → status `SAMA/BEDA/TAK_ADA_*` (similarity + containment).
- [x] 2.3 Deteksi *level drift* (uji silang: teks tingkat X di sel tingkat Y).
- **Gate Fase 2:** tabel konformansi per atom + skor %SAMA.

### Fase 3 — Laporan & Rekomendasi Go/No-Go
- [x] 3.1 Terbitkan `storage/reports/audit_konformansi_atom_lampiran_uu23.md` (skor, sebaran, contoh atom `BEDA` teratas).
- [x] 3.2 Rekomendasi eksplisit: (a) model atom **layak** (mulai bangun), atau (b) **perbaiki ekstraksi dulu** + rencana remediasi.
- [x] 3.3 Bila perlu, usulkan pembaruan skema/field (mis. bucket `tingkat_tidak_spesifik`).
- **Gate Fase 3:** laporan + keputusan tertulis; TASK-205 ditutup atau lanjut ke task implementasi baru.

---

## 5. Acceptance Criteria (Definisi Selesai)

- [x] Indeks 492 atom kewenangan terbentuk & dapat direproduksi (script deterministik).
- [x] Skor konformansi per tingkat + keseluruhan dilaporkan dengan bukti faktual (output script).
- [x] Deteksi *level drift* dijalankan (≥1 metode uji; laporkan temuan).
- [x] Laporan `audit_konformansi_atom_lampiran_uu23.md` terbit, memuat rekomendasi go/no-go.
- [x] Tidak mengubah dataset/data produksi tanpa persetujuan (task ini **read-only** terhadap data).

## 6. Subtasks

- [x] TASK-205-A: Bangun indeks atom + kunci join (Fase 1).
- [x] TASK-205-B: Ukur cakupan & konformansi per atom + level drift (Fase 2).
- [x] TASK-205-C: Laporan + rekomendasi go/no-go (Fase 3).

## 7. Dependensi

- Depends on: `TASK-204` (audit ekstraksi UU 23 — selesai; baseline terverifikasi).
- Blocks: `TASK-206` (remediasi konformansi atomik) → task implementasi model komparasi 3-tingkat (dibuat hanya bila gerbang lulus).

## 8. Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| Premis "ekstraksi == naskah asli" ternyata salah | Audit ini adalah gerbangnya; bila skor rendah → perbaiki ekstraksi dulu, jangan bangun model. |
| Presisi palsu pada usulan naratif | Pisahkan jalur non-atomik (Bagian II-C / `KAJIAN_NARATIF`, 86 record) — jangan paksa jadi sel. |
| Kesalahan normalisasi (typo/HTML/`<br>`) | Normalisasi agresif + *containment* + fuzzy (≥0.85), seperti pada `_best_sub`. |
| Field `kewenangan_*` tidak lengkap (59–76%) | Laporkan sebagai `TAK_ADA_DI_EKSTRAKSI`, jangan dianggap "tidak ada perubahan". |
| Cakupan data berubah saat task berjalan | Pelajari pipeline TASK-205 agar tidak tumpang tindih dengan perubahan dataset lain. |

---

## 9. Hasil Audit (Ringkasan Faktual)

**Artifak terbit:**
- `scripts/audit_atom_lampiran_uu23.py` — script audit 3-fase (`--phase 1|2|3`), read-only.
- `storage/reports/audit_konformansi_atom_lampiran_uu23.json` — hasil mesin (atom_status, drift, cross-check PG).
- `storage/reports/audit_konformansi_atom_lampiran_uu23.md` — laporan + rekomendasi.

**Temuan utama:**
- Indeks **492 atom** terbentuk (32 bidang otentik × 164 sub-urusan × 3 tingkat); 297 record `LAMPIRAN_URUSAN` diproses, **181 terpetakan** ke sub-urusan resmi, **116** tidak (sub-urusan usulan baru).
- Cakupan (placeholder dibuang): **Pusat 63.6% · Provinsi 73.1% · Kab/Kota 55.6%** — konsisten dengan referensi awal 67/76/59%.
- **Konformansi per atom** (140 atom komparabel): **ketat 30.7% (43/140)**, **longgar 54.3% (76/140)** → hipotesis "ekstraksi == naskah asli" **TIDAK terbukti**.
- **Level drift:** 4 kasus (kab_kota→provinsi 2, provinsi→kab_kota 2).
- **Cross-check PG:** 492 baris kewenangan + 565 butir terverifikasi; **11 atom** JSON↔DB tak sinkron (JSON punya teks, DB menandai kosong).
- **Keputusan: NO-GO** — perbaiki ekstraksi `kewenangan_*` lebih dulu (lihat §7 laporan); target remediasi konformansi ketat ≥ 0.90 sebelum membangun model komparasi 3-tingkat.

## Catatan

- Task ini **audit/read-only**: hanya membaca data, menulis laporan & script audit baru.
- Ikuti gate verifikasi `.agents/workflows/task-management-system.md` sebelum menyatakan selesai.
- Jalankan lewat `.venv/bin/python` bila butuh library tambahan.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-10-16 | BACKLOG | Command Code Agent | Task dibuat atas permintaan pemilik (cabang pemikiran model atomik) |
| 2026-10-16 | COMPLETED | Command Code Agent | Audit selesai: 492 atom, konformansi ketat 30.7% / longgar 54.3%, drift 4, mismatch PG 11 → **NO-GO** (remediasi ekstraksi dulu). Artefak: script audit + JSON + laporan MD |
