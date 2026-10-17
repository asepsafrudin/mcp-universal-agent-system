# TASK-215: Cabang Desain "Arah Pindah" — Enum `RELOKASI` + Field `pindah_ke` (Bahan Putusan + Implementasi Bergerbang)

**Dibuat:** 2026-10-17
**Status:** BACKLOG
**Priority:** MEDIUM (kualitas pemetaan; keputusan pemilik)
**Assignee:** (agent; keputusan & go-ahead pemilik)
**Inisiatif:** Legal Regulatory Intelligence — pemetaan record ke struktur UU 23/2014.

**Target Komponen:**
- Skema: `workspace/evaluasi-uu23-2014/inputs/schema/sarmak_atomik.schema.json`
- Dataset kanonik: `storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.{json,jsonl}`
- Atomizer: `scripts/atomize_saran_kl_squad2.py` (`ENUM_TIPE`, `guess_tipe`)
- Inventaris (read-only): `workspace/evaluasi-uu23-2014/scripts/audit_arah_pindah.py` + `storage/reports/audit_arah_pindah.{md,json}`
- Bahan putusan (baru): `workspace/evaluasi-uu23-2014/docs/pertimbangan-arah-pindah.md`

---

## 1. Latar Belakang & Justifikasi

Saat verifikasi `08_Bapanas`, record `SARM-KL-09-001` dilabeli `PENGHAPUSAN` padahal substansinya **relokasi** (Pasal 12 ayat (2) `c. pangan` → ayat (1) `g. pangan`, redline tambah+coret). Pemilik menyetujui enum **"pindah"**, dengan syarat harus menjawab **"pindah kemana?"** — yaitu **petunjuk arah tujuan**.

**Keputusan desain yang sudah disepakati** (prinsip: *memetakan kembali berdasar kaidah yang sudah disiapkan*):
- **Q1 Granularitas** → **terstruktur dalam ruang UU 23, datar/minimal** (field `pindah_ke`), disertai teks verbatim.
- **Q2 Cakupan** → **hanya UU 23/2014**; rujukan instrumen luar (UU 18/2012, PP, dll.) tetap di `keterangan` (dasar hukum), **bukan** tujuan.
- **Q3** → wajib **inventaris dulu** (selesai: **A=5 · B=26 · D=6 · C=3 = 40 kandidat**).

## 2. Tujuan

Menjadikan dimensi **"arah pindah"** terukur: enum `RELOKASI` (bedakan dari `PENGHAPUSAN`) + **field tujuan** yang eksplisit.

## 3. Ruang Lingkup

**Termasuk:** bahan putusan (read-only) → keputusan pemilik → implementasi skema + data (bergerbang).
**Non-goals:** menargetkan luar UU 23; mengarang record; mengubah **agregat** record (hanya enum/field).

## 4. Fase Kerja (bergate)

### Fase A — Bahan putusan (read-only)
- [ ] A.1 Tulis `docs/pertimbangan-arah-pindah.md`: inventaris (A/B/C/D) + opsi A/B/C + rekomendasi + checklist keputusan.
- **Gate A:** bahan putusan tersedia; **nol perubahan** data.

### Fase B — Keputusan (pemilik)
- [ ] B.1 Pemilik memutuskan: (enum `RELOKASI`) + `pindah_ke` (nama/format) + pola guard.

### Fase C — Implementasi (setelah go-ahead)
- [ ] C.1 Skema: tambah enum `RELOKASI` + field `pindah_ke` (opsional/non-breaking).
- [ ] C.2 Relabel + isi tujuan: tier **A (5)** & tier **D (6)**; tier B (26) ditinjau manual terpisah.
- [ ] C.3 Guard fail-fast: `tipe=RELOKASI` tanpa `pindah_ke` → lint **gagal**.
- [ ] C.4 `--apply` bergerbang + lint kanonik **hijau**; diff terbatas & terverifikasi.
- **Gate C:** lint hijau; agregat record tak berubah; bukti disertakan.

---

## 5. Acceptance Criteria (Definisi Selesai, terukur)

- [ ] `docs/pertimbangan-arah-pindah.md` memuat inventaris + opsi + rekomendasi + checklist keputusan.
- [ ] Setelah keputusan: enum `RELOKASI` + field `pindah_ke` ada di skema; record tier A/D ter-relabel + tujuan terisi; **lint hijau**.
- [ ] **Agregat record tidak berubah** kecuali enum/field; diff terbatas & terverifikasi.
- [ ] Guard: `RELOKASI` tanpa `pindah_ke` → **lint gagal**.
- [ ] Instrumen luar tetap di `keterangan` (tidak masuk `pindah_ke`).

## 6. Subtasks

- [ ] TASK-215-A: Bahan putusan `docs/pertimbangan-arah-pindah.md` (Fase A).
- [ ] TASK-215-B: Implementasi skema + relabel + guard (Fase C).

## 7. Dependensi

- Depends on: None (Fase A). Terkait: **TASK-212** (dedup mengubah record KL-17/26 — koordinasikan urutan), TASK-206/207 (metrik konformansi).

## 8. Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| Perubahan skema memecah konsumen | Field **opsional** (non-breaking) + lint skema; uji konsumen |
| Relabel massal salah | Hanya tier A/D yang teraudit; tier B ditinjau manual, tidak direlabel massal |
| Tumpang tindih dengan dedup TASK-212 | Urutkan: **dedup (TASK-212) dulu**, lalu relabel |
| Arah tujuan intra-pasal ambigu | `pindah_ke` = alamat ringkas (mis. "Pasal 12 ayat (1) huruf g"), divalidasi manual |

## 9. Catatan

- Dataset kanonik di hub; setiap mutasi: `.bak` + dry-run default + `--apply` + persetujuan pemilik.
- Interpreter `/home/aseps/MCP/.venv/bin/python` (tanpa `sudo`).

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-10-17 | BACKLOG | Command Code Agent | Dibuat dari cabang desain "arah pindah" saat verifikasi TASK-211; inventaris 40 kandidat sudah siap (`scripts/audit_arah_pindah.py`) |
