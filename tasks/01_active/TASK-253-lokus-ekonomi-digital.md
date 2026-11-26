# TASK-253: Lokus Klaster "Ekonomi Digital" (Kemenko Perekonomian)

**Dibuat:** 2026-10-21
**Status:** WAITING_VERIFICATION 2026-11-26 — terbit 2026-10-21; menunggu verifikasi owner.
**Priority:** MEDIUM
**Assignee:** TBD
**Inisiatif:** Evaluasi UU 23/2014 — Penentuan Lokus Semantik
**Terkait:** TASK-251 (Bappenas), TASK-252 (Kemendukbangga)

---

## 1. Analisis Semantik

Metode: embedding `nomic-embed-text` (Ollama) atas seluruh teks kewenangan baseline
(33 bidang + 164 sub-urusan), dibandingkan dengan teks klaster Ekonomi Digital
(13-005 induk + 13-006/007 lanjutan).

**Bidang terdekat:**

| Skor | Bidang |
| ---: | :--- |
| **0,767** | **Komunikasi dan Informatika** |
| 0,751 | Perpustakaan |
| 0,720 | Kepemudaan dan Olahraga |
| 0,715 | Perdagangan |
| 0,714 | Persandian |

**Sub-urusan terdekat:** Kominfo / *Penyelenggaraan, Sumber Daya, dan Perangkat Pos, serta
Informatika* (0,755); Kominfo / *Informasi dan Komunikasi Publik* (0,726);
Persandian / *Persandian untuk Pengamanan Informasi* (0,679).

**Kesimpulan:** tidak ada bidang/sub-urusan bernama "Ekonomi Digital". Bidang terdekat
adalah **Komunikasi dan Informatika**; karena materi mencakup literasi digital, keamanan
siber, digitalisasi layanan publik/keuangan, dan investasi digital lintas sektor, lokus
ditetapkan pada **level bidang** dengan status **`LOKUS_INFERENSI`** (bukan sub-urusan).
Aspek keamanan siber juga bersinggungan dengan Persandian, sedangkan UMKM/pariwisata
digital bersinggungan dengan Q/Z — dicatat sebagai locus sekunder, tidak dipilih.

## 2. Perubahan

| ID | Peran | Seksi akhir | Lokus |
| :--- | :--- | :--- | :--- |
| `SARM-KL-13-005` | induk (Hal. 4) | K2 `TELAAH` | Komunikasi dan Informatika |
| `SARM-KL-13-006` | lanjutan (Hal. 5) | K2 `TELAAH` (dari K4) | Komunikasi dan Informatika |
| `SARM-KL-13-007` | lanjutan (Hal. 6) | K2 `TELAAH` (dari K4) | Komunikasi dan Informatika |

- Data: `bidang_urusan=Komunikasi dan Informatika`, `sub_bidang_urusan=null`, `target_uu23=LAMPIRAN_URUSAN`.
- Peta strict: `level=LAMPIRAN`, `lokus_status=LOKUS_INFERENSI`.
- 13-006/007 sebelumnya `TANPA_LOKUS` di K4; kini menjadi lanjutan kajian di K2.

## 3. Hasil

- Seksi: **I 158 · II 224 · K1 75 · K2 121 · K3 99 · K4 101 = 778**.
- K4 tanpa lokus **5 → 3 baris** (6 sel).
- C3 menampilkan baseline Kominfo (Penyelenggaraan, Sumber Daya, dan Perangkat Pos, serta
  Informatika; Informasi dan Komunikasi Publik; Aplikasi Informatika).
- pytest 33 passed; ruff bersih; PII 0.

## 4. Referensi

- Skrip: `workspace/evaluasi-uu23-2014/scripts/apply_lokus_kemenko_ekonomi_digital.py`
- Backup data: `storage/backups/task-253-ekodigital-20261021_140503`
- Backup publikasi: `storage/backups/task-253-publish-20261021_140630`

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
| :--- | :--- | :--- | :--- |
| 2026-10-21 | ACTIVE | agent | 13-005/006/007 → lokus Kominfo (LOKUS_INFERENSI); 006/007 pindah K2; K2 121 · K4 101 |

<!-- prune-backup-note-20261126 -->
> **Catatan pemangkasan (26 Nov 2026):** sebagian rujukan `storage/backups/...` pada
> dokumen ini sudah dipangkas saat pembersihan backup. Jejak lengkap (nama, ukuran,
> umur) ada di `storage/reports/prune-backups-20261126.txt`; kronologi dan alasannya di
> `storage/reports/INSIDEN-prune-backup-20261126.md`.
