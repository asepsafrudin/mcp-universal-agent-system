# TASK-207: Redefinisi Metrik Gerbang Konformansi Atomik (3 Kelas) — Lampiran UU 23/2014

**Dibuat:** 2026-10-16
**Status:** BACKLOG
**Priority:** HIGH (P1 — prasyarat Fase 5 TASK-206; tanpa ini gerbang mustahil lulus)
**Assignee:** TBD
**Inisiatif:** Legal Regulatory Intelligence — Komparasi 3-Tingkat Kewenangan (Pusat/Provinsi/Kab-Kota)

**Target Komponen:**
- Skrip gerbang: `scripts/audit_atom_lampiran_uu23.py` (metrik & pelaporan per kelas)
- Klasifikasi sel (basis pelabelan): `scripts/classify_kewenangan_sources.py`, `storage/reports/klasifikasi_sumber_kewenangan_uu23.json`
- Dataset: `storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.json` (+`.jsonl`) — *hanya* bila field kelas diputuskan disimpan (default: **tidak**)
- Skema: `config/schemas/sarmak_atomik.schema.json` (field kelas opsional, bila diperlukan)
- Laporan: `storage/reports/audit_konformansi_atom_lampiran_uu23.{json,md}`
- Dasar keputusan: `workspace/evaluasi-uu23-2014/docs/pertimbangan-gerbang-ketat.md` (**P-A + M2**, keputusan **#20**)

---

## 1. Latar Belakang & Justifikasi

TASK-205 (audit) → **NO-GO** dengan konformansi ketat **30,7%** (43/140 atom komparabel) dan longgar
**54,3%** (76/140). TASK-206 Fase 1 (klasifikasi) kemudian membuktikan **akarnya bukan galat ekstraksi**,
melainkan **mismatch kategori**: pada blok lampiran, kolom hulu bernama *"Usulan Rumusan Kewenangan"* dan
**tidak ada kolom naskah asli/eksisting** — jadi `kewenangan_*` memang memuat formulasi usulan by design.

| Kelas sel `kewenangan_*` (891 sel) | Jumlah |
| :--- | ---: |
| `KUTIPAN_VERBATIM` | 61 |
| `KUTIPAN_SEBAGIAN` | 42 |
| `RUMUSAN_USULAN` | 271 |
| `TANPA_BASELINE` | 182 |
| `PLACEHOLDER` | 48 |
| `KOSONG` | 287 |

Konsekuensi yang sudah dinyatakan laporan klasifikasi (`klasifikasi_sumber_kewenangan_uu23.md` §5–§6):

- Target `≥0,90` pada definisi lama **tidak akan tercapai** — proyeksi terbaik **56,8%** (42 dari 74 atom).
- Angka itu bahkan **dapat menembus ≥0,90 tanpa menambah kebenaran baru**, hanya dengan memindahkan sel
  tak-konforman keluar dari denominator ("lulus kosmetik") — sehingga **tidak sah** sebagai bukti kelayakan.
- Rekomendasi laporan: ganti metrik ke **3 kelas eksplisit**.

Keputusan pemilik **#20** (2026-10-16) menetapkan: **P-A** (scope = seluruh 297 record `LAMPIRAN_URUSAN` /
492 atom, bukan daftar dokumen) + **M2** (metrik 3 kelas). Task ini mengeksekusi **M2**.

**Mengapa scope P-A penting di sini:** skrip gerbang memilih populasi lewat
`target_uu23 == "LAMPIRAN_URUSAN"` dan **tidak pernah membaca manifest** — jadi metrik baru pun harus
didefinisikan atas 297 record/492 atom, bukan atas daftar dokumen. (Rincian + bukti: `docs/pertimbangan-gerbang-ketat.md` §1–§2.)

---

## 2. Tujuan

Mengganti metrik gerbang menjadi 3 kelas sehingga:

1. `%SAMA` bermakna (dihitung hanya atas sel yang memang *seharusnya* setia pada naskah asli), dan
2. usulan yang **memang baru** tidak dihukum sebagai galat, dan
3. Fase 5 TASK-206 dapat dijalankan dengan target yang sahih.

---

## 3. Ruang Lingkup

**Termasuk:** definisi operasional 3 kelas; pemetaan 6 kelas klasifikasi lama → 3 kelas baru; pelaporan
`%SAMA` per kelas & per tingkat; gate dihitung atas `VERBATIM` + `TIDAK_BERUBAH`; laporan gerbang baru;
regresi perilaku lama.

**Di luar lingkup:** normalisasi placeholder/kosong, mitigasi level drift, sinkronisasi baseline JSON↔PG
(semua itu **TASK-206 Fase 2–4**); pembangunan model komparasi 3-tingkat (hanya bila gerbang lulus).

---

## 4. Rencana Kerja Bertahap (tiap fase bergate, diff < 300 baris)

### Fase 1 — Definisi operasional 3 kelas (read-only, tanpa mutasi)
- [ ] 1.1 Tetapkan kriteria kelas: `VERBATIM` (teks = sel naskah asli; wajib setia) ·
      `TIDAK_BERUBAH` (pengusul menegaskan tanpa perubahan; wajib cocok baseline) ·
      `USULAN_BARU` (formulasi baru **by design**; dinilai sebagai *perubahan*, bukan galat).
- [ ] 1.2 Susun tabel pemetaan **aditif** dari 6 kelas lama → 3 kelas baru, dengan syarat
      **total tetap 891 sel** (tidak ada sel hilang/diam-diam dibuang).
- **Gate Fase 1:** dokumen definisi kelas + tabel pemetaan (891 = 891) + keputusan pemetaan untuk
  `KUTIPAN_SEBAGIAN` (42) dan `TANPA_BASELINE` (182) dinyatakan eksplisit, bukan diasumsikan.

### Fase 2 — Implementasi pelaporan per kelas (read-only terhadap dataset)
- [ ] 2.1 Ubah `scripts/audit_atom_lampiran_uu23.py` agar melaporkan `%SAMA` **per kelas** dan per tingkat.
- [ ] 2.2 Gate dihitung atas `VERBATIM` + `TIDAK_BERUBAH`; `USULAN_BARU` dilaporkan **terpisah** sebagai
      metrik perubahan (bukan kegagalan).
- [ ] 2.3 Pertahankan metrik lama (140 atom) sebagai pembanding berdampingan — jangan dihapus.
- **Gate Fase 2:** `ruff` bersih; skrip jalan tanpa error; kedua metrik muncul di laporan;
  angka lama direproduksi identik (bukti regresi).

### Fase 3 — Terbitkan laporan gerbang baru & keputusan go/no-go
- [ ] 3.1 Terbitkan laporan gerbang baru (`storage/reports/audit_konformansi_atom_lampiran_uu23.{json,md}`)
      dengan tabel sebelum/sesudah.
- [ ] 3.2 Keputusan tertulis: lulus → lanjut Fase 5 TASK-206; gagal → identifikasi blokir terukur
      (kandidat utama: 42 sel `KUTIPAN_SEBAGIAN`).
- **Gate Fase 3:** laporan + keputusan tertulis; TASK-206 Fase 5 dapat dilepas tahanannya.

---

## 5. Acceptance Criteria (Definisi Selesai)

- [ ] Definisi 3 kelas tertulis & dapat diuji; pemetaan dari 6 kelas lama **aditif** dengan total tetap **891 sel**.
- [ ] `%SAMA` dilaporkan **per kelas** & per tingkat; gate dihitung atas `VERBATIM` + `TIDAK_BERUBAH`.
- [ ] `USULAN_BARU` dilaporkan sebagai metrik perubahan tersendiri (tidak masuk denominator gerbang).
- [ ] Metrik lama (**30,7%** ketat / **54,3%** longgar / **140** atom komparabel) **tetap terbit** sebagai pembanding.
- [ ] Scope dinyatakan atas **297 record `LAMPIRAN_URUSAN` / 492 atom** (bukan daftar dokumen) — keputusan #20.
- [ ] Regresi: perilaku `--phase 1|2|3` lama dapat direproduksi (bukti output dikutip).
- [ ] **Tidak ada mutasi dataset** pada default; bila field kelas hendak disimpan ke dataset kanonik →
      `.bak` + dry-run + `--apply` + **persetujuan eksplisit pemilik** lebih dulu.
- [ ] `make gate` hijau (lint + test + hooks + tasks + global-rules).

## 6. Subtasks

- [ ] TASK-207-A: Definisi operasional 3 kelas + tabel pemetaan aditif (Fase 1).
- [ ] TASK-207-B: Implementasi pelaporan per kelas di `audit_atom_lampiran_uu23.py` (Fase 2).
- [ ] TASK-207-C: Terbitkan laporan gerbang baru + keputusan go/no-go (Fase 3).

## 7. Dependensi

- Depends on: `TASK-205` (audit konformansi — **selesai**), `TASK-206` Fase 1 (klasifikasi sumber — **selesai**),
  keputusan **#20** (`docs/pertimbangan-gerbang-ketat.md`).
- Blocks: `TASK-206` **Fase 5** (re-run audit gerbang & keputusan akhir).

## 8. Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| Metrik baru jatuh jadi "lulus kosmetik" | Gate dihitung per kelas & dilaporkan **berdampingan** dengan metrik lama; perubahan denominator harus terbukti menambah kebenaran, bukan memindahkan sel |
| Pelabelan kelas ikut mengubah dataset kanonik | Default **read-only**: kelas hidup di laporan; penulisan ke dataset butuh `.bak` + dry-run + `--apply` + persetujuan |
| Target ≥0,90 tetap tak tercapai di kelas `VERBATIM` | Fase 3 memutuskan secara tertulis; bila gagal, identifikasi blokir terukur (mis. 42 sel `KUTIPAN_SEBAGIAN`) |
| Pemetaan kelas lama→baru kehilangan sel | Uji aditivitas: total wajib tetap **891**; selisih = gagal gate |

## 9. Konteks Sesi Sebelumnya (mulai bersih)

**Bacaan wajib:** `workspace/evaluasi-uu23-2014/docs/pertimbangan-gerbang-ketat.md` (bahan keputusan) ·
`workspace/evaluasi-uu23-2014/docs/keputusan.md` (#8, #20, §B.9) · `storage/reports/klasifikasi_sumber_kewenangan_uu23.md`.

**Artefak yang dapat dipakai ulang (jangan bangun ulang):**
- `scripts/classify_kewenangan_sources.py` — sudah memuat `PLACEHOLDER_TOKENS`, `CLASSES`, `PREFIX_GROUPS`
  dan memuat modul audit via `load_audit_module()`.
- `scripts/audit_atom_lampiran_uu23.py` → `run_phase1(verbose=False)` mengembalikan ctx dengan kunci:
  `rec_map` (181 record terpetakan), `unmapped` (116), `atoms` (492), `cell`, `record_levels`,
  `lampiran_records` (297), `bidang_map`, `canon_norm`.
- Laporan gaya repo: `storage/reports/audit_konformansi_atom_lampiran_uu23.md`.

**Angka kunci (terverifikasi 2026-10-16):** 297 record lampiran / 492 atom · 140 atom komparabel (28%) ·
181 terpetakan · 116 tidak terpetakan · kelas sel 61/42/271/182/48/287 · ketat 30,7% · longgar 54,3% ·
proyeksi re-label 74 atom → 56,8% · dataset master 837 record (454 batang tubuh, 297 lampiran, 86 kajian) ·
`uu23_lampiran_kewenangan` `count(*)` 492 · 164/164/164 · 11 mismatch JSON↔PG.

## Catatan

- Task ini **default read-only** terhadap dataset: perubahan utamanya ada di skrip audit + laporan.
- Ikuti gate verifikasi `.agents/workflows/task-management-system.md` sebelum menyatakan tiap fase selesai.
- Jalankan lewat `.venv/bin/python`.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-10-16 | BACKLOG | Command Code Agent | Dibuat menindaklanjuti **keputusan #20** (P-A + M2) dari `docs/pertimbangan-gerbang-ketat.md` |
