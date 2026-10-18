# TASK-215: Cabang Desain "Arah Pindah" — Enum `RELOKASI` + Field `pindah_ke` (Bahan Putusan + Implementasi Bergerbang)

**Dibuat:** 2026-10-17
**Status:** COMPLETED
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

### Fase A — Bahan putusan (read-only) — SELESAI 2026-10-17
- [x] A.1 Tulis `docs/pertimbangan-arah-pindah.md`: inventaris (A/B/C/D) + opsi A/B/C + rekomendasi + checklist keputusan.
- **Gate A:** bahan putusan tersedia; **nol perubahan** data.
  → [`workspace/evaluasi-uu23-2014/docs/pertimbangan-arah-pindah.md`](../../workspace/evaluasi-uu23-2014/docs/pertimbangan-arah-pindah.md)

### Fase B — Keputusan (pemilik) — SELESAI 2026-10-17
- [x] B.1 Pemilik memutuskan: (enum `RELOKASI`) + `pindah_ke` (nama/format) + pola guard.
      Checklist D1–D6 disetujui via go-ahead ("go ahead").

### Fase C — Implementasi (setelah go-ahead) — SELESAI 2026-10-17
- [x] C.1 Skema: tambah enum `RELOKASI` + field `pindah_ke` (opsional/non-breaking).
- [x] C.2 Relabel + isi tujuan: tier **A (5)** & tier **D (6)**; tier B (24 unik) ditinjau manual terpisah.
- [x] C.3 Guard fail-fast: `tipe=RELOKASI` tanpa `pindah_ke` → lint **gagal**.
- [x] C.4 `--apply` bergerbang + lint kanonik **hijau**; diff terbatas & terverifikasi.
- **Gate C:** lint hijau; agregat record tak berubah; bukti disertakan.

---

## 5. Acceptance Criteria (Definisi Selesai, terukur)

- [x] `docs/pertimbangan-arah-pindah.md` memuat inventaris + opsi + rekomendasi + checklist keputusan.
- [x] Setelah keputusan: enum `RELOKASI` + field `pindah_ke` ada di skema; record tier A/D ter-relabel + tujuan terisi; **lint hijau**.
- [x] **Agregat record tidak berubah** kecuali enum/field; diff terbatas & terverifikasi (`changed=11`, `added=0`, `removed=0`).
- [x] Guard: `RELOKASI` tanpa `pindah_ke` → **lint gagal** (4 guard diuji 5 fixture).
- [x] Instrumen luar tetap di `keterangan` (tidak masuk `pindah_ke`; guard menolak).

## 6. Subtasks

- [x] TASK-215-A: Bahan putusan `docs/pertimbangan-arah-pindah.md` (Fase A).
- [x] TASK-215-B: Implementasi skema + relabel + guard (Fase C).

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
| 2026-10-17 | ACTIVE | Command Code Agent | **Fase A SELESAI (read-only).** `docs/pertimbangan-arah-pindah.md` memuat inventaris A=5 · B=26 (24 unik pasca-dedup TASK-212) · D=6 · C=3, opsi A–D, rekomendasi **Opsi A** (`RELOKASI` + `pindah_ke` string), format alamat, 4 guard lint, dan checklist keputusan **D1–D6**. **Fase B menunggu keputusan pemilik**; Fase C belum dijalankan (nol mutasi skema/data). |
| 2026-10-17 | COMPLETED | Command Code Agent | **Fase B+C SELESAI (go-ahead pemilik).** Skema `RELOKASI` + `pindah_ke` (kanonik + mirror `inputs/schema`, sha identik `6a881ee2…`); 4 guard lint teruji; enricher `scripts/enrich_arah_pindah.py` (dry-run default, `--apply`, idempoten, integrasi `compile --apply`). Relabel **11 record** (A=5, D=6): `added=0`, `removed=0`, `changed=11`, field hanya `tipe_perubahan` + `pindah_ke`; master tetap **825**; lint **825 LOLOS**; container `clean.md` 6 berkas diselaraskan (+`Arah Pindah`); halaman publik menampilkan `RELOKASI`; PG **492 · 164/164/164**; `compile --apply` ulang → master **byte-identik**. Keputusan **#28**. |
