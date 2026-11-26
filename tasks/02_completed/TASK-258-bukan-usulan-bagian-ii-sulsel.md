# TASK-258: Pindahkan Saran Umum Sulsel (BAGIAN II) dari Redline ke K2

**Dibuat:** 2026-10-21
**Status:** DONE — diterapkan & terbit; menunggu verifikasi visual owner.
**Priority:** HIGH
**Assignee:** TBD
**Inisiatif:** Evaluasi UU 23/2014 — Kualitas Redline Batang Tubuh
**Terkait:** TASK-256 (pembersihan Bagian I), TASK-244 (preseden `bukan usulan`), TASK-238 (renderer strict)

---

## 1. Temuan

`SARM-DAERAH-08-132` tampil di Bagian I (`Pasal 13`) dengan teks:

> **Fokus pada Hubungan Kewenangan Pusat dan Daerah:**
> Perubahan Undang-Undang Nomor 23 Tahun 2014 tentang Pemerintahan Daerah khusus
> mengatur terkait hubungan antara kewenangan pemerintah pusat dan pemerintah daerah.

Verifikasi sumber membuktikan baris ini **bukan usulan pasal/ayat**:

- Berasal dari **BAGIAN II: SARAN DAN MASUKAN UMUM ARAH KEBIJAKAN PENYELENGGARAAN
  OTONOMI DAERAH** `08_Prov_Sulawesi_Selatan_Surat_Penyampaian_Usulan_UU_Pemda.md`
  (`SARM_DAERAH_08_Sulsel_clean.md:3185`, poin 7 dari 8). Dokumen yang sama menempatkan
  usulan batang tubuh di **BAGIAN III**.
- Ekstraksi bersih menulis heading `[SARM-DAERAH-08-132] Batang Tubuh: -` — sumber
  tidak mengklaim pasal apa pun.
- `rujukan_pasal: Pasal 13` adalah inferensi pipeline dari topik "hubungan kewenangan",
  bukan klaim sumber.

Blok sumber yang sama terbelah ke tiga seksi berbeda (8 titik, sifat identik):

| ID | Pokok saran umum | Sebelum |
| :--- | :--- | :--- |
| `08-126` | Pengaturan teknis via Perkada | K2 · TELAAH |
| `08-127` | Implementasi PP/Perpres teknis | K4 · TANPA_LOKUS |
| `08-128` | Fleksibilitas realokasi APBD | **I · REDLINE_PASAL** |
| `08-129` | Kemandirian BLUD/BMD/BUMD | **I · REDLINE_PASAL** |
| `08-130` | Kewenangan penuh & diskresi KDH | **I · REDLINE_PASAL** |
| `08-131` | Cegah tumpang tindih sektoral | **I · REDLINE_PASAL** |
| `08-132` | Fokus hubungan Pusat–Daerah | **I · REDLINE_PASAL** |
| `08-133` | Penguatan regulasi lokal | K2 · REKOMENDASI |

## 2. Keputusan owner

Kelima baris dipindah **I → K2** dengan `reason`/`alasan` = `REKOMENDASI`, disertai badge
`Arahan kebijakan umum — bukan usulan pasal/ayat (lokus inferensi pipeline)`.
Lokus pasal tidak dihapus (struktur tetap), tetapi statusnya dinyatakan sebagai inferensi.
Master **tidak** diubah.

## 3. Penerapan

- Skrip: `workspace/evaluasi-uu23-2014/scripts/apply_rekomendasi_kebijakan.py`
  (guard: `--sumber` wajib cocok dengan `halaman_sumber` — di sini `BAGIAN II`; wajib masih
  `I`/`REDLINE_PASAL`; default DRY-RUN).
- Peta strict: `workspace/evaluasi-uu23-2014/storage/reports/strict-presentasi.jsonl`.
- Ledger HITL: `storage/attestations/task-256-bagian-i-hitl.jsonl` — kelima ID memang sudah
  terdaftar sebagai baris ambigu dengan default `PERTAHANKAN_I`; keputusannya diubah menjadi
  `PINDAH_K2`. Jumlah baris tetap 39 (**34 `PERTAHANKAN_I` · 5 `PINDAH_K2`**).

## 4. Hasil

- Seksi: **I 129 · II 224 · K1 75 · K2 151 · K3 99 · K4 100 = 778** (rekonsiliasi 778 = 778).
- Bagian I: 130 `<tr>` (1 header + 129 baris), header menyatakan "129 butir".
- K2: 151 baris; 5 baris menampilkan badge arahan kebijakan.
- K2 header: **122 batang tubuh** (75 pasal · 47 BAB) · **29 Lampiran**.
- Tes: 33 passed; ruff bersih; PII publik 0; footer `INTERNAL-ONLY` 0 di aset publik.
- Manifest publik: `sha256`/`bytes` dan ringkasan seksi disegarkan.

## 5. Acceptance Criteria

- [x] Kelima ID tidak lagi berada di Bagian I.
- [x] Kelima ID tampil di K2 dengan alasan `REKOMENDASI` + badge penanda.
- [x] Ledger HITL konsisten (tidak ada `PINDAH_K2` yang masih di I).
- [x] Rekonsiliasi 778, tes 33 passed, ruff bersih, PII 0.
- [x] HTML, kanal publik, dan arsip dirender ulang.
- [ ] Verifikasi visual owner pada anchor `#bagian-k2-kajian-permasalahan`.

## 6. Referensi

- Backup sebelum patch: `storage/backups/task-258-bukan-usulan-bagian-ii-20261021_180449`
- Backup saat apply: `storage/backups/task-258-apply-20261021_180536`
- Laporan gate: `storage/reports/task-258-gate-bukan-usulan.md`
- Sumber: `storage/processed/saran_masukan_atomik/markdown/daerah/SARM_DAERAH_08_Sulsel_clean.md`

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
| :--- | :--- | :--- | :--- |
| 2026-10-21 | DONE | agent | 5 baris BAGIAN II → K2/REKOMENDASI + badge; I 129 · K2 151 · 778; tes 33; terbit |

<!-- prune-backup-note-20261126 -->
> **Catatan pemangkasan (26 Nov 2026):** sebagian rujukan `storage/backups/...` pada
> dokumen ini sudah dipangkas saat pembersihan backup. Jejak lengkap (nama, ukuran,
> umur) ada di `storage/reports/prune-backups-20261126.txt`; kronologi dan alasannya di
> `storage/reports/INSIDEN-prune-backup-20261126.md`.
