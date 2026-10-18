# TASK-219: Remediasi Fragmen Record Master SARM (Kontaminasi Tabel, Truncation & Record Terbelah)

**Dibuat:** 2026-10-18
**Status:** SELESAI (Fase 0–5) — baseline master 787 record
**Priority:** HIGH (P1 — integritas isi record yang sudah terbit di kanal publik)
**Assignee:** TBD
**Inisiatif:** Evaluasi UU 23/2014 — Integritas Dataset Atomik
**Terkait:** lanjutan [TASK-218](../02_completed/TASK-218-analisis-pemetaan-residu-bagian-iii.md)

**Target Komponen:**
- Master: `storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.json` (+`.jsonl`)
- Auditor: `workspace/evaluasi-uu23-2014/scripts/audit_fragmen_lanjutan.py`
- Laporan audit: `storage/reports/audit-fragmen-lanjutan.md`
- Artefak: `storage/reports/audit_fragmen_lanjutan.{json,csv}`
- Sumber hulu: `storage/reports/saran_masukan_{daerah,kl}_extracted/`
- PDF sumber: `storage/reports/gdrive_materi_uu23/…`, `storage/raw_documents/gdrive_data/…`
- Turunan: matriks redline `storage/reports/matriks-komparasi-perubahan-uu23-redline.html`,
  `public/assets/…`, `storage/reports/arsip_html_publik/…`

---

## 1. Latar Belakang & Justifikasi

Audit TASK-218 hanya memeriksa **13 record**. Audit lanjutan (2026-10-18, read-only)
memindai **802/802 record** dengan sembilan sinyal terkalibrasi dan menemukan
**59 record bertemuan: 22 P1 + 37 P3**, **tanpa overlap P1** dengan 13 record TASK-218.

Tiga kelas cacat baru:

| Kelas | Record | Asal |
| :--- | ---: | :--- |
| Teks terpotong (`TRUNC_TAIL`/`TRUNC_HEAD`) | 18 | 13 hulu · 5 master |
| Tabel markdown bocor ke field (`PIPA_TABEL`) | 3 | master |
| Ekor teks terduplikasi (`DUPLIKASI_EKOR`) | 1 | hulu |
| Record terbelah + label pasal salah | 2 | hulu |

Temuan paling berdampak:

1. **`SARM-KL-26-003`** menyerap lampiran daftar nama tim penyusun (2.308 char,
   36 pipe) beserta **4 NIP 18 digit**. Publikasi sudah meredaksi
   (`«NIP/NIK teredaksi»`), tetapi master masih menyimpan identitas mentah.
2. **`SARM-KL-30-005`/`006`** menyimpan seluruh tabel markdown sebagai nilai field.
3. **`SARM-DAERAH-02-027`** adalah baris lanjutan (kolom `Substansi` kosong) yang
   memuat ekor kalimat Pasal 279, tetapi diberi `rujukan_pasal` **Pasal 289 ayat (4)**
   (label baris berikutnya). Record Pasal 289 yang sah adalah `02-028`.

## 2. Tujuan

Memulihkan isi 22 record P1 tanpa menambah/menghilangkan record, lalu membuktikan
dengan auditor yang sama (exit 0 untuk P1) serta gerbang repo yang sudah ada.

## 3. Ruang Lingkup

**Termasuk:** 22 record P1; higiene NIP pada master; regenerasi matriks + kanal publik;
verifikasi Jatim & PII.

**Di luar lingkup:** 37 temuan P3 (kosmetik); re-ekstraksi massal seluruh korpus;
perubahan skema; record yang tidak tercantum pada laporan audit.

## 4. Rencana Kerja Bertahap (tiap fase bergate)

### Fase 0 — Audit read-only (SELESAI 2026-10-18)
- [x] 0.1 Bangun `audit_fragmen_lanjutan.py` (9 sinyal, klasifikasi asal HULU/MASTER).
- [x] 0.2 Pindai 802 record → 59 temuan (22 P1 · 37 P3).
- [x] 0.3 Verifikasi manual terhadap markdown sumber & PDF untuk 22 P1.
- [x] 0.4 Terbitkan `storage/reports/audit-fragmen-lanjutan.md`.
- **Gate 0:** laporan + artefak tersedia; nol mutasi.

### Fase 1 — Higiene kontaminasi tabel & PII (patch master)
- [x] 1.1 `KL-26-003`: buang tabel daftar tim + NIP; sisakan kalimat implikasi yuridis.
- [x] 1.2 `KL-30-005`/`006`: buang dump tabel; ekstrak ringkasan usulan per sub-urusan.
- [x] 1.3 Redaksi NIP di master (kebijakan sama dengan publikasi).
- **Gate 1:** lint master hijau; nol `PIPA_TABEL`; nol pola NIP 18 digit.
- **Hasil:** 8 field / 3 record di master + batch; `PIPA_TABEL` 0; PII 18-digit 0;
  lint master + 9 batch hijau. Backup `task-219-fase1-20261018_155009`.

### Fase 2 — Re-ekstraksi 13 record ber-`HULU`
- [x] 2.1 Petakan tiap record ke halaman PDF sumber (Jatim, Sulsel, Kalbar, Kemendag).
- [x] 2.2 Re-ekstraksi segmen terpotong; verifikasi kutipan verbatim.
- [x] 2.3 Patch: `02-017` (fragmen yatim), `02-026` (ekor dari PDF hal. 19),
  `02-089` (koma→titik), `08-095` (+kawasan pelestarian alam), `08-118` (+daya saing),
  `KL-12-011` (hapus fragmen duplikat).
- **Gate 2:** nol `TRUNC_*_MASTER`; sisa `TRUNC_*_HULU` hanya yang terverifikasi
  terpecah ke record bersebelahan (P2).
- **Catatan:** rantai halaman Kemendag (003–005, 006–007, 008–009, 010–014, 016–018)
  melebihi patch per-record → dipindah ke **Fase 5**.

### Fase 3 — Patch 5 record ber-`MASTER` + belahan record
- [x] 3.1 Patch `06-021`, `06-092`, `08-012`, `08-014` dari markdown yang ada.
- [x] 3.2 Gabungkan `02-027`→`02-026`; `KL-12-002`→`KL-12-001` (rekonstruksi
  berurutan Pusat→Provinsi→Kab/Kota).
- [x] 3.3 Hapus duplikasi ekor `02-031` (707→353 char).
- **Gate 3:** nol `TRUNC_*_MASTER`, `LABEL_BARIS_KOSONG`, `DUPLIKASI_EKOR`;
  jumlah record **802 → 800** (2 record lanjutan dihapus setelah isinya digabung).
- **Hasil:** master 800; batch squad1 337, squad3 75, squad5 275.

### Fase 4 — Regenerasi & verifikasi
- [x] 4.1 Regenerasi matriks redline + kanal publik + arsip.
- [x] 4.2 Gerbang: lint master & batch, Jatim 98/98, PII 0, zero-loss 316/274/82/128 = 800.
- [x] 4.3 Jalankan `audit_fragmen_lanjutan.py --strict` → **exit 0**.
- **Gate 4:** semua bukti terbit; rollback tersedia.
- **Hasil:** publik = arsip (sha identik), `<main>` identik, 800 ID unik (saat itu), PII 0.
  Setelah Fase 5 baseline menjadi 787.

### Fase 5 — Re-segmentasi dokumen Kemendag (SELESAI 2026-10-18)
- [x] 5.1 Ekstraksi tabel PDF (`PyMuPDF find_tables`) + stitching baris lanjutan.
- [x] 5.2 9 baris logis → 9 record; 22 record lama digabung (001, 003–005, 006–007,
  008–009, 010–015, 016–018, 019, 020–021, 022–023).
- [x] 5.3 Record non-substantif (`KL-12-020/021/022/023`) digantikan record dari
  baris tabel yang utuh (konten Pusat/Provinsi/Kabupaten-Kota terpulihkan).
- **Hasil:** 22 → **9 record** Kemendag; master 800 → **787**; seluruh 9 record
  `LAMPIRAN_URUSAN`; backup `task-219-fase5-20261018_164014`.

## 5. Acceptance Criteria

- [x] 22/22 record P1 dipulihkan/diklasifikasikan ulang.
- [x] `audit_fragmen_lanjutan.py --strict` exit 0 (nol P1; 2 P2 terverifikasi).
- [x] Nol pola NIP 18 digit di master.
- [x] Matriks 316/274/69/128 = 787 (rekon OK); Jatim 98/98; PII publik 0.
- [x] Setiap mutasi memakai backup + dry-run + `--apply` + persetujuan eksplisit.
- [x] `make gate` hijau.
- [x] Fase 5 (Kemendag) selesai.

## 6. Subtasks

- [x] TASK-219-A: Audit lanjutan 802 record (Fase 0).
- [x] TASK-219-B: Higiene kontaminasi tabel & PII (Fase 1).
- [x] TASK-219-C: Re-ekstraksi record hulu (Fase 2).
- [x] TASK-219-D: Patch record master + belahan record (Fase 3).
- [x] TASK-219-E: Regenerasi & verifikasi (Fase 4).
- [x] TASK-219-F: Re-segmentasi dokumen Kemendag (Fase 5).

## 7. Dependensi

- Depends on: TASK-218 (selesai), TASK-212 (selesai — dedup penuh).
- Blocks: publikasi ulang kanal matriks yang bersih.

## 8. Risiko & Mitigasi

| Risiko | Mitigasi |
| :--- | :--- |
| Re-ekstraksi memasukkan teks di luar scope | Batasi 13 record; verifikasi kutipan ke PDF per record |
| Merge `02-026`/`02-027` mengubah jumlah record | Persetujuan pemilik; gate rekon `total == n record`; baseline 800 dicatat di laporan |
| Regenerasi menggeser `html_line` Jatim | Checklist Jatim disegarkan (pola TASK-218) |
| NIP kembali masuk saat re-ekstraksi | Pindai ulang pola 18 digit di gate Fase 1 & 4 |

## 9. Catatan

- Auditor bersifat read-only; satu-satunya tulisan adalah artefak di `storage/reports/`.
- Jalankan lewat `/home/aseps/MCP/.venv/bin/python`; tanpa `sudo`.
- Temuan P3 (kurung timbang, placeholder setia) sengaja **tidak** diremediasi.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-10-18 | BACKLOG | Command Code Agent | Fase 0 selesai: auditor 9 sinyal + laporan; 802 record dipindai, 22 P1 (18 truncation, 3 kontaminasi tabel, 1 duplikasi ekor) + 37 P3; nol overlap P1 dengan TASK-218. Fase 1+ menunggu go-ahead. |
| 2026-10-18 | SELESAI (F0–F4) | Command Code Agent | Go-ahead pemilik. F1: 8 field/3 record dibersihkan, NIP 0. F2: 6 record dipulihkan dari PDF. F3: 4 record MASTER dipatch, `02-027`→`02-026`, `KL-12-002`→`KL-12-001`, dedupe `02-031`; master **802→800**. F4: matriks **316/274/82/128 = 800**, publik=arsip (sha identik), PII 0, Jatim 98/98, `--strict` exit 0 (P1 0 · P2 5 terverifikasi). Backup: `task-219-fase1-*`, `task-219-fase23-*`, `task-219-regen-*`. **F5 (rantai Kemendag) menunggu keputusan.** |
| 2026-10-18 | SELESAI (F5) | Command Code Agent | Re-segmentasi Kemendag berbasis tabel: 9 baris logis dari PDF (stitching 14 baris lanjutan) → 22 record lama digabung menjadi **9**. Master **800→787**; matriks **316/274/69/128 = 787**; publik=arsip; PII 0; Jatim 98/98; `--strict` exit 0 (P1 0 · P2 2). Backup `task-219-fase5-20261018_164014`. |
