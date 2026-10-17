# TASK-210: Review Manual Berkas Klaster Nol-Record (SARM_KL_02_Kemhan & SARM_KL_14_Kemenhub_Suplemen)

**Dibuat:** 2026-10-17
**Status:** COMPLETED (2026-10-17)
**Priority:** MEDIUM (P2 — penjaga integritas data; menyamakan persepsi ekstraksi vs fakta)
**Assignee:** Command Code Agent
**Inisiatif:** Legal Regulatory Intelligence — Komparasi 3-Tingkat Kewenangan (Pusat/Provinsi/Kab-Kota)

**Target Komponen:**
- Sumber verbatim: `workspace/evaluasi-uu23-2014/inputs/markdown/kl/SARM_KL_02_Kemhan_clean.md`,
  `…/SARM_KL_14_Kemenhub_Suplemen_clean.md`
- Dataset kanonik: `storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.{json,jsonl}` + snapshot `inputs/master/`
- Titik mulai sesi: `workspace/evaluasi-uu23-2014/docs/sesi-review-nol-record.md`

---

## 1. Latar Belakang & Justifikasi

Dua berkas klaster **ada di `markdown/` tetapi nol record** di dataset kanonik, dan **tidak ada di
`manifests/dokumen_sumber.json`** (manifest berbasis record). Fakta awal (belum diverifikasi manusia):

| Berkas | Kode | Klaim header | Record master |
| :--- | :--- | :--- | ---: |
| `SARM_KL_02_Kemhan_clean.md` | `SARM-KL-02` | **2 butir** | **0** |
| `SARM_KL_14_Kemenhub_Suplemen_clean.md` | `SARM-KL-14` | **0 butir** | **0** |

Dugaan: `KL-02` memuat usulan yang **belum ter-ingest**; `KL-14` adalah surat pengantar (matriksnya
ada di berkas 15/`SARM_KL_15`) sehingga **0-butir sah**. Perlu **review manual vs sumber** untuk
menyamakan persepsi agar ekstraksi sesuai fakta.

---

## 2. Tujuan

Memutuskan, per berkas, klasifikasi **`ada-terlewat`** atau **`nol-butir sah`** (atau konsolidasi),
beserta tindak lanjut yang benar — tanpa mengubah `inputs/` dan tanpa mengarang data.

---

## 3. Ruang Lingkup

**Termasuk:** verifikasi isi vs klaim header vs dataset; klasifikasi; rencana tindak lanjut (ingest
atau dokumentasi nol-butir).

**Non-goals:** mengubah `inputs/`; mengetik ulang isi; menambah skema keempat; mengubah berkas
ber-record lain.

---

## 4. Fase Kerja (bergate)

### Fase A — Rekon read-only kedua berkas (**mulai dari sini**, tanpa perubahan)
- [x] A.1 Buka kedua sumber verbatim; hitung butir nyata (heading `📌 [SARM-…-NNN]`).
- [x] A.2 Konfirmasi 0 record (grep `SARM-KL-02-\|SARM-KL-14-` pada `inputs/master/`).
- [x] A.3 Periksa jejak atomizer (`scripts/atomize_saran_kl_squad2.py`) untuk `KL-02`/`KL-14`.
- **Gate A:** klasifikasi per berkas + rekomendasi. **Nol perubahan.** — **SELESAI 2026-10-17**
  - `KL-02` = **`ada-terlewat`** (2 usulan nyata; berasal dari harness uji, bukan atomizer produksi).
  - `KL-14` = **`nol-butir sah`** (surat pengantar; matriks di berkas `KL_15`).
  - Catatan: `grep` tool mengabaikan `.gitignore` (`workspace/**`) → verifikasi via `grep` shell path eksplisit.

### Fase B — Keputusan & tindak lanjut (menunggu go-ahead pemilik) — **SELESAI 2026-10-17**
- [x] B.1 `KL-14`: dokumentasikan **nol-butir sah** (catatan/manifest), bila pemilik setuju. — **SELESAI 2026-10-17** (keputusan **#24**, §B.11) — registry `NOL_BUTIR` di `build_doc_manifest.py` → entri `dokumen_nol_butir` (`nol_butir: true`, `merujuk_ke: KL_15`); agregat record tak berubah.
- [x] B.2 `KL-02`: bila usulan terbukti terlewat → rencana **atomize + ingest** bergerbang
      (`.bak` + dry-run + `--apply` + persetujuan), lalu `stage_inputs.py`. — **SELESAI 2026-10-17** (keputusan **#23**)
- **Gate B:** lint kanonik hijau; baseline PG terjaga; snapshot tersegarkan; bukti disertakan. — **TERPENUHI**
  - master 837→**839** (diff +2 KL-02 saja, 0 record lama berubah); lint **839 LOLOS**;
    baseline PG **492 · 164/164/164**; manifest **44 dok**; snapshot `stage_inputs.py` COPY 3 / SKIP 66.

---

## 5. Acceptance Criteria (Definisi Selesai)

- [x] Tiap berkas **terkonfirmasi manusia**: `KL-02` = `ada-terlewat` (+dieksekusi); `KL-14` = `nol-butir sah` (menunggu pendaftaran).
- [x] Tidak ada perubahan `inputs/` selain via `stage_inputs.py`.
- [x] Ingest dijalankan (`KL-02`): lint **hijau** (839), baseline PG `492`/`164/164/164` terjaga, diff terbatas (+2), bukti disertakan.
- [x] Temuan/rekomendasi tercatat: keputusan **#23** + §B.10 di `docs/keputusan.md`.

## 6. Subtasks

- [x] TASK-210-A: Rekon read-only kedua berkas + klasifikasi (Fase A).
- [x] TASK-210-B: Tindak lanjut terpilih — `KL-02` (atomize+ingest) **SELESAI**; `KL-14` (nol-butir sah, terdaftar) **SELESAI**.

## 7. Dependensi

- Depends on: None (bahan & atomizer sudah ada).
- Blocks: None. Terkait: TASK-206 (`tak_terpetakan`/konsolidasi), TASK-208/209 (kanal baca).

## 8. Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| Mengubah data tanpa dasar fakta | Review manual vs sumber; keputusan eksplisit; gerbang mutasi (`.bak`+dry-run+`--apply`) |
| Snapshot beku jadi basi pasca-ingest | `stage_inputs.py` + verifikasi hash |
| Tumpang tindih dengan berkas induk | Cek `container_number`/`dikonolidasi_ke` sebelum ingest |

## Catatan

- Harness `build_review_page.py` **tidak berlaku** untuk berkas 0-record (butuh record) — review = manual.
- Jalankan lewat `/home/aseps/MCP/.venv/bin/python` (tanpa `sudo`).

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-10-17 | ACTIVE | Command Code Agent | Dibuat atas permintaan pemilik ("review manual dokumen atomik yang belum terpetakan"); handoff di `docs/sesi-review-nol-record.md` |
| 2026-10-17 | ACTIVE | Command Code Agent | **Fase A + KL-02 Fase B SELESAI** (go-ahead pemilik "setuju opsi 1"): `KL-02` dipromosikan via `scripts/batch_extract_pertahanan.py` → master **839**, lint hijau, PG 492 terjaga, manifest **44 dok** (keputusan **#23**, §B.10). `KL-14` (nol-butir sah) + isolasi output harness uji menunggu keputusan |
| 2026-10-17 | ACTIVE | Command Code Agent | **KL-14 SELESAI** (keputusan **#24**, §B.11): terverifikasi manusia = surat pengantar tanpa butir muatan → didaftarkan `nol-butir sah` lewat registry `NOL_BUTIR` di `build_doc_manifest.py` (entri `dokumen_nol_butir`, `nol_butir: true`, `merujuk_ke: KL_15`); agregat record tak berubah (44/839/297). Kanal publik redline juga terbit (839). Sisa: keputusan arsip task + isolasi output harness uji |
| 2026-10-17 | COMPLETED | Command Code Agent | **TASK DIARSIPKAN** (`01_active` → `02_completed`). Penyelesaian sisa: output harness uji `test_architecture_consistency.py` **diisolasi** ke `storage/…/test_output/`; label keluarga kanal `/dokumen/` disegarkan; berkas rollback `*.pre-task210.bak` dibersihkan. Master tetap **839** · lint hijau · PG 492 terjaga |
